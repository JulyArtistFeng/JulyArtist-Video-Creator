"""Photo briefs and source-locked commercial edits. Nothing is published here."""
import argparse
import html
import json
import os
import shutil
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from . import continuity, local_graph, media
from .storage import digest, save

# Moves describe a desired camera, never an inferred focal length.
STYLES = {
    'drive': ('速度与克制','低频起势，呼吸引出机械声，尾标前收掉鼓组','',
              [2,2,1,1,2,4],['远景俯冲逼近弯道','贴地平行追随','微距越过反光边缘',
              '视线反打，落点接上镜','长焦压缩背景，主体冲出阴影','固定远景，余光停在轮廓']),
    'scent': ('让风贯穿空间','先听见风，稀疏琴音，落版只留空气','风经过，留下了你。',
              [2,3,2,3,2,4],['逆光微距捕捉纤维振动','缓推至第一缕光掠过主体',
              '侧移越过前景，接同向飘动','从近景拉开，露出地平线','贴近表面追随一滴水','平视静置，光斑移出画面']),
    'sport': ('动作与第二身份','用脚步建立拍点，切场保留同一节拍，短句放在空拍','下一拍，换我。',
              [1,1,2,1,2,3],['超低机位靠近运动轨迹','顶拍同向接动作','肩高横移跟随加速',
              '极近景停在撞击点','匹配剪辑切换场地，保留动势','镜头后退，主体迎光停下']),
    'portal': ('日常里的不可能','保留房间底噪，碰撞后停半拍，再展开弦乐','一口，换个季节。',
              [2,2,2,1,3,4],['长焦压缩闷热的室内','缓慢推近异常反光','移焦到画面深处的裂纹',
              '撞击瞬间遮满镜头','擦镜后拉到雪线远景','平移至静止主体，雪粒从前景落下']),
    'myth': ('尺度与重生','长音垫底，由暗到亮，转折后再开口','春天，从一道裂缝开始。',
             [3,3,3,4,3,4],['高位俯视冷雾','缓推至表面纹理','沿纹理穿行至环形亮点',
              '匹配圆形切到微观世界','缓慢升起，冷色转暖','回到首镜机位，远处出现新生的光']),
    'drama': ('错过与重逢','环境先入，脚步停下才给对白，保留尾音','原来，你也在等。',
              [2,3,2,2,3,4],['隔玻璃看第一位角色的倒影','沿街平移，前景短暂遮挡',
              '近景跟随转头，视线向右','反打视线落点，保持轴线','双层构图拉焦，让等待的人显影','静止中景，留出一个未答的停顿'])
}


def photo(src, dest):
    with Image.open(src) as raw:
        if raw.width*raw.height > 40000000:
            raise ValueError('照片超过 4000 万像素')
        im = ImageOps.exif_transpose(raw).convert('RGBA')
    base = Image.new('RGB', im.size, '#777777')
    base.paste(im,mask=im.getchannel('A'))
    base.thumbnail((3072,3072))
    base.save(dest)
    thumb = base.resize((96,96))
    rgb = np.asarray(thumb).astype(float)
    gray = rgb.mean(2)
    energy = np.hypot(*np.gradient(gray))
    y,x = np.indices(gray.shape)
    cx,cy = [round(float((energy*a).sum()/max(energy.sum(),.001)/96),3) for a in (x,y)]
    pal = thumb.quantize(4).convert('RGB')
    return dict(file=dest.name,sha256=digest(dest),size=base.size,
                palette=['#%02x%02x%02x'%c for _,c in sorted(pal.getcolors(),reverse=True)],
                detail_center=[cx,cy],contrast=round(float(gray.std()),1),
                warn='建议换高清原图' if min(base.size)<640 else '')


def probe(src):
    data = json.loads(subprocess.check_output(['ffprobe','-v','error','-protocol_whitelist','file,pipe',
        '-select_streams','v:0','-show_streams','-of','json',str(Path(src).resolve())]))
    stream = data['streams'][0]
    return stream['width'],stream['height'],Fraction(stream['avg_frame_rate']),int(stream['nb_frames'])


def direct(out, images, style, subject, ref=None, recast=False, model=None):
    if not 1<=len(images)<=8 or not subject.strip() or (recast and not ref):
        raise ValueError('需要主体说明和 1 至 8 张照片，换角还需要参考片')
    out.mkdir(parents=True,exist_ok=False)
    if ref and recast and not Path(ref).is_file():
        raise FileNotFoundError(ref)
    assets = [photo(p,out/f'asset{i}.png') for i,p in enumerate(images)]
    theme,music,line,lengths,moves = STYLES[style]
    report = None
    if ref:
        report = media.analyze(ref,seconds=180)
        save(out/'reference.json',report)
        if recast:
            w,h,fps,count = probe(ref)
            if count/fps>180:
                raise ValueError('请先分段至三分钟内')
            spans = [0]+continuity.boundaries(ref,count)+[count]
            if len(spans)>401:
                raise ValueError('候选过多，请拆分片段')
            lengths = [float((b-a)/fps) for a,b in zip(spans,spans[1:])]
            moves = ['保留原镜头轴线、景别、运动、遮挡和光向']*len(lengths)
            music,line = '保留原声，公开使用前核对权限',''
        else:
            pace = np.clip(report['median_segment_s']/np.median(lengths),.7,1.3)
            lengths = [round(x*pace*4)/4 for x in lengths]
    lock = '；'.join(f'图{i+1} 主色{a["palette"][0]} 细节中心{a["detail_center"]}' for i,a in enumerate(assets))
    shots = []
    start = 0
    for i,(duration,move) in enumerate(zip(lengths,moves)):
        prompt = f'{subject}。{theme}。{move}。{lock}。保持参考图身份、轮廓、材质、文字和比例，不新增标识或字幕。'
        shot = dict(index=i+1,start=round(start,4),seconds=round(duration,5),camera=move,prompt=prompt)
        if ref:
            t = (spans[i]+(spans[i+1]-spans[i]-1)//2)/float(fps) if recast else report['sample_seconds']*(i+.5)/len(moves)
            shot['guide_s'] = round(t,3)
            shot['guide'] = f'guide{i}.jpg'
            media.ff('-ss',t,'-i',ref,'-frames:v',1,'-vf','scale=384:-2',out/shot['guide'])
        if recast:
            shot.update(first=spans[i],stop=spans[i+1],check='核对脸、背影、倒影、手、遮挡、乘员')
        shots.append(shot)
        start += duration
    board = dict(subject=subject,style=style,theme=theme,music=music,voice=line,
                 assets=assets,shots=shots,mode='recast' if recast else 'create',
                 source_hash=digest(ref) if ref else None,approval='需要人工审片')
    if model:
        continuity.develop(board,out,model)
        line = board['voice']
    save(out/'board.json',board)
    show = html.escape
    page = '''<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width">
    <style>body{background:#10191a;color:#ebe7da;font:17px/1.7 system-ui;max-width:960px;margin:5% auto;padding:18px}
    b,h2{color:#e2b978}article{border-top:1px solid #566;padding:20px 0}img{max-width:100%;height:145px;object-fit:contain;margin-right:6px}</style>'''
    page += f'<b>JULYARTIST　/　导演工作本</b><h1>{show(subject)}</h1><h2>{theme}</h2>'
    for a in assets:
        page += f'<img src="{a["file"]}">{a["warn"]}'
    page += f'<p>{music}　·　{line or "无新增旁白"}　·　{start:.2f} 秒</p>'
    for s in shots:
        page += f'<article><b>{s["index"]:02}　{ s["start"]:.2f}s　+{s["seconds"]:.2f}s</b><h3>{s["camera"]}</h3>'
        if ref:
            page += f'<img src="{s["guide"]}"><br>参考位置 {s["guide_s"]} 秒　{s.get("check","")}'
        if 'sound' in s:
            page += f'<p>{show(s["action"])}　·　{show(s["continuity"])}　·　{show(s["sound"])}</p>'
        page += f'<details><summary>镜头指令</summary>{show(s["prompt"])}</details></article>'
    (out/'index.html').write_text(page,encoding='utf8')
    return board


def bind(template, files):
    """Require an explicit loader for each image, base clip and travelling matte."""
    graph = template['graph']
    slots = template['slots']
    if set(files)!=set(slots) or len(set(map(tuple,slots.values())))!=len(files):
        raise ValueError('工作流与素材槽位不匹配')
    for key,(node,field) in slots.items():
        target = graph[str(node)]['inputs']
        if field not in target or not isinstance(target[field],str):
            raise ValueError('只能绑定文件名输入')
        target[field] = files[key]
    return template


def composite(source, plate, mask, dest):
    """One matte per actor. Fail on missing frames or a no-op generation."""
    w,h,fps,n = probe(source)
    for path in (plate,mask):
        if probe(path)!=(w,h,fps,n):
            raise ValueError('替换层尺寸、帧率或帧数错误')
    raw = media.ff('-i',mask,'-vf','scale=64:36,format=gray','-f','rawvideo','pipe:1')
    matte = np.frombuffer(raw,np.uint8).reshape(-1,36,64)
    active = (matte>96).any((1,2))
    if len(active)!=n or not active.any() or np.any((matte>96).mean((1,2))>.94):
        raise ValueError('遮罩为空、不完整或覆盖整帧')
    pending = dest.with_name(dest.stem+'.pending.mp4')
    media.ff('-i',source,'-i',plate,'-i',mask,'-filter_complex',
             '[0:v]setpts=PTS-STARTPTS,format=gbrp[a];[1:v]setpts=PTS-STARTPTS,format=gbrp[b];'
             '[2:v]setpts=PTS-STARTPTS,format=gray,format=gbrp[m];[a][b][m]maskedmerge[out]',
             '-map','[out]','-map','0:a?','-c:a','copy','-c:v','libx264','-crf',14,
             '-r',str(fps),'-fps_mode','cfr','-pix_fmt','yuv420p',pending,timeout=900)
    if probe(pending)!=(w,h,fps,n):
        raise ValueError('时间线漂移')
    def read(p):
        return np.frombuffer(media.ff('-i',p,'-vf','scale=64:36,format=gray','-f','rawvideo','pipe:1'),
                             np.uint8).reshape(n,36,64).astype('f')
    delta = abs(read(source)-read(pending))
    inside = matte>96
    changed = ((delta>7)&inside).any((1,2))
    if np.any(active&~changed):
        raise ValueError('遮罩内存在未产生明显变化的帧')
    protect = matte<3
    if protect.any() and delta[protect].mean()>4:
        raise ValueError('遮罩外变化过大')
    pending.replace(dest)
    return dict(active_frames=int(active.sum()),frames=n,approval='需逐帧检查人物、遮挡与反射')


def generate(board, root, graph, inputs, source=None, masks=(), model=None, cache=None):
    if os.getenv('JULY_TRUST_LOCAL')!='1' or not inputs.is_dir():
        raise PermissionError('需要已核验的本机离线图和本机输入目录')
    recast = board['mode']=='recast'
    assets = [root/a['file'] for a in board['assets']]
    if recast and (not source or digest(source)!=board['source_hash'] or len(masks)!=len(assets)):
        raise ValueError('需原始参考片和每位演员的独立遮罩')
    template = json.loads(graph.read_text('utf-8-sig'))
    def run(files,spec,path):
        with tempfile.TemporaryDirectory(dir=inputs,prefix='atelier-') as folder:
            names = {}
            for key,src in files.items():
                p = Path(folder)/(key+src.suffix.lower())
                shutil.copyfile(src,p)
                names[key]=p.parent.name+'/'+p.name
            config = root/'request.json'
            save(config,bind(template,names))
            local_graph.generate('video',spec,path,config)
    if recast:
        base = source
        for i,(actor,mask) in enumerate(zip(assets,masks,strict=True)):
            plate = root/f'plate{i}.mp4'
            spec = dict(prompt=board['subject']+board.get('locks',['']*len(assets))[i]+f'。仅替换遮罩内第{i+1}位角色，保持姿态、视线和原镜头。',
                        seconds=sum(s['seconds'] for s in board['shots']))
            run(dict(actor=actor,source=base,mask=mask),spec,plate)
            result = root/f'pass{i}.mp4'
            save(root/f'check{i}.json',composite(base,plate,mask,result))
            base = result
        shutil.copyfile(base,root/'review.mp4')
        return
    clips = []
    for shot in board['shots']:
        candidate = root/f'shot{len(clips)}.mp4'
        def produce(path):
            run({f'image{i}':p for i,p in enumerate(assets)},shot,path)
            w,h,fps,n = probe(path)
            if n/fps < shot['seconds']-.05 or min(w,h)<480:
                raise ValueError('镜头过短或分辨率过低')
            raw = media.ff('-i',path,'-t',shot['seconds'],'-vf','fps=12,scale=96:54',
                           '-pix_fmt','gray','-f','rawvideo','pipe:1')
            decoded = np.frombuffer(raw,'u1').reshape(-1,54,96)
            if len(decoded)<3:
                raise ValueError('镜头帧数不足')
            motion = np.abs(np.diff(decoded.astype('f'),axis=0))
            if motion.mean()<.7:
                raise ValueError('镜头运动不足，需重做')
            if model:
                continuity.review(model,assets,path,shot['seconds'],shot)
        if cache:
            candidate = continuity.reuse(cache,[shot,model],assets,graph,candidate,produce)
        else:
            produce(candidate)
        normal = root/f'clip{len(clips)}.mp4'
        media.ff('-i',candidate,'-an','-vf','fps=24,scale=1920:1080:force_original_aspect_ratio=decrease,'
                 'pad=1920:1080:(ow-iw)/2:(oh-ih)/2,setsar=1','-t',shot['seconds'],
                 '-pix_fmt','yuv420p','-c:v','libx264','-crf',15,normal)
        clips.append(normal)
    listing = root/'edit.txt'
    listing.write_text(''.join(f"file '{p.name}'\n" for p in clips),'ascii')
    media.ff('-f','concat','-safe',1,'-i',listing,'-c','copy',root/'silent-review.mp4')


def mix(board,root,music=None,voice=None,speaker=None):
    if speaker is not None and board['voice']:
        from .speech import synthesize
        voice = root/'line.wav'
        synthesize([voice],[board['voice']],speed=.97,sid=speaker)
    if not voice and not music:
        return
    seconds = sum(s['seconds'] for s in board['shots'])
    audio = np.zeros((round(seconds*media.RATE),2),'f')
    if music:
        data = media.ff('-i',music,'-t',seconds,'-ar',media.RATE,'-ac',2,'-f','f32le','pipe:1')
        bed = np.frombuffer(data,'<f4').reshape(-1,2)
        if len(bed)<len(audio)-2400:
            raise ValueError('配乐长度不足')
        audio[:len(bed)] = bed[:len(audio)]*.45
    time = np.arange(len(audio))/media.RATE
    if voice:
        take = media.samples(voice,seconds)
        start = len(audio)-len(take)-int(.32*media.RATE)
        if start<0 or not len(take) or max(abs(take))<.001:
            raise ValueError('配音无效或过长')
        audio *= (1-.67*np.clip((time-start/media.RATE+.28)/.28,0,1))[:,None]
        audio[start:start+len(take)] += take[:,None]*(.53/max(abs(take)))
    audio *= np.clip((seconds-time)*4,0,1)[:,None]
    pcm = root/'mix.f32'
    pcm.write_bytes(np.tanh(audio).astype('<f4').tobytes())
    media.ff('-i',root/'silent-review.mp4','-f','f32le','-ar',media.RATE,'-ac',2,'-i',pcm,
             '-c:v','copy','-c:a','aac','-b:a','224k',root/'review.mp4')
    pcm.unlink()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('out',type=Path)
    p.add_argument('images',nargs='+',type=Path)
    p.add_argument('--subject',required=True)
    p.add_argument('--style',choices=STYLES,default='scent')
    p.add_argument('--ref',type=Path)
    p.add_argument('--recast',action='store_true')
    p.add_argument('--mask',type=Path,action='append',default=[])
    p.add_argument('--graph',type=Path)
    p.add_argument('--inputs',type=Path)
    p.add_argument('--vision')
    p.add_argument('--cache',type=Path)
    p.add_argument('--voice',type=Path)
    p.add_argument('--music',type=Path)
    p.add_argument('--speaker',type=int)
    a = p.parse_args()
    board = direct(a.out,a.images,a.style,a.subject,a.ref,a.recast,a.vision)
    if a.graph:
        if not a.inputs:
            p.error('需要 --inputs')
        generate(board,a.out,a.graph,a.inputs,a.ref,a.mask,a.vision,a.cache)
        if not a.recast:
            mix(board,a.out,a.music,a.voice,a.speaker)


if __name__=='__main__':
    main()
