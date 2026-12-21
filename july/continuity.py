"""Full-rate inspection, character notes, per-take reuse and review."""
import base64
import hashlib
import io

import numpy as np
from PIL import Image

from . import media, providers
from .storage import digest, encode


def boundaries(src, n):
    if n>12000:
        raise ValueError('请将素材拆至 12000 帧以内')
    raw = media.ff('-i',src,'-frames:v',n,'-vf','scale=64:36','-fps_mode','passthrough',
                   '-pix_fmt','rgb24','-f','rawvideo','pipe:1')
    frames = np.frombuffer(raw,'u1').reshape(-1,36,64,3)
    if len(frames)!=n:
        raise ValueError('无法逐帧对齐')
    def measure(fr):
        diff = np.diff(fr[:,4:-4].astype('f'),axis=0)
        # Changes common to the whole frame often come from exposure or a flash.
        residual = diff-diff.mean((1,2),keepdims=True)
        return (.4*abs(diff)+.6*abs(residual)).mean((1,2,3))
    changes = np.concatenate([measure(frames[i:i+129]) for i in range(0,n-1,128)])
    cuts = []
    for i,d in enumerate(changes):
        if d<9:
            continue
        around = np.r_[changes[max(0,i-8):i], changes[i+1:i+9]]
        if d<max(11,1.85*np.median(around)) or d<max(changes[max(0,i-1):i+2]):
            continue
        if cuts and i+1-cuts[-1]<3:
            if d>changes[cuts[-1]-1]:
                cuts[-1]=i+1
        else:
            cuts.append(i+1)
    return cuts


def thumb(path):
    b = io.BytesIO()
    with Image.open(path) as im:
        im.thumbnail((768,768))
        im.convert('RGB').save(b,'JPEG',quality=90)
    return base64.b64encode(b.getvalue()).decode()


def required(obj,key):
    x = obj.get(key)
    if not isinstance(x,str) or not x.strip() or len(x)>500:
        raise ValueError('视觉合同缺项 '+key)
    return x.strip()


def develop(board, root, model):
    images = [thumb(root/a['file']) for a in board['assets']]
    request = dict(subject=board['subject'],theme=board['theme'],
                   beats=[s['camera'] for s in board['shots'][:6]])
    result = providers.ollama(model,
        '逐图提取身份特征，区分同人多视角和不同角色，记录五官、比例、服装、产品标签与不可改项。'
        '为主体写一个具体事件，有目标、阻力、反转、兑现。禁止虚构功效，禁止猜测真实身份。'
        '返回 JSON，locks 是逐图字符串数组，line 为不超过 18 字的中文收尾，'
        'actions 是每镜一个对象的数组，每项含 action、continuity、sound 三个字符串，写动作、动作接点、声音。',request,images)
    if not isinstance(result.get('locks'),list) or len(result['locks'])!=len(images):
        raise ValueError('缺少身份记录')
    board['locks'] = [required({'id':x},'id') for x in result['locks']]
    if board['mode']=='create':
        line = required(result,'line')
        if len(line)>18:
            raise ValueError('旁白过长')
        if board['voice']:
            board['voice']=line
        for shot,beat in zip(board['shots'],result['actions'],strict=True):
            for key in ('action','continuity','sound'):
                shot[key]=required(beat,key)
            shot['prompt'] += shot['action']+'。衔接：'+shot['continuity']
    for s in board['shots']:
        s['prompt'] += '。身份约束：'+'；'.join(board['locks'])


def review(model,assets,clip,seconds,shot):
    images = [thumb(p) for p in assets]
    for fraction in (.1,.5,.9):
        jpg = media.ff('-ss',seconds*fraction,'-i',clip,'-frames:v',1,'-vf','scale=512:-2','-f','mjpeg','pipe:1')
        if not jpg:
            raise ValueError('缺少审片帧')
        images.append(base64.b64encode(jpg).decode())
    check = providers.ollama(model,
        '前面为身份图，最后三张是同一镜头的首中尾抽帧。审核身份漂移、接触穿模、动作、标签变形和画面逻辑。'
        '不确定时拒绝。返回 JSON 对象，pass 为布尔值，issues 为字符串数组。',shot,images)
    if check.get('pass') is not True or check.get('issues')!=[]:
        raise ValueError('退回此镜：'+str(check.get('issues'))[:300])


def reuse(folder, spec, assets, graph, output, produce):
    key = hashlib.sha256(encode([spec,list(map(digest,assets)),digest(graph)]).encode()).hexdigest()
    cache = folder/'takes'
    cache.mkdir(exist_ok=True)
    clip = cache/(key+'.mp4')
    receipt = cache/(key+'.sha256')
    if not clip.is_file() or not receipt.is_file() or digest(clip)!=receipt.read_text():
        produce(output)
        output.replace(clip)
        receipt.write_text(digest(clip))
    return clip
