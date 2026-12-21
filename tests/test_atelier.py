import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

from july import atelier, continuity, media, porcelain


class Atelier(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.pic = self.root/'p.png'
        Image.new('RGB',(80,120),'red').save(self.pic)
        self.out = self.root/'out'

    def test_private(self):
        b = atelier.direct(self.out,[self.pic],'scent','<script>')
        self.assertNotIn('<script>',(self.out/'index.html').read_text('utf8'))
        self.assertEqual(b['assets'][0]['palette'],['#ff0000'])
        self.assertEqual(len(b['shots']),6)
        with self.assertRaises(FileExistsError):
            atelier.direct(self.out,[self.pic],'scent','test')

    def test_graph(self):
        g = {'slots':{'image0':['4','image']},'graph':{'4':{'inputs':{'image':''}}}}
        with self.assertRaises(ValueError):
            atelier.bind(g,{'source':'bad'})
        self.assertEqual(atelier.bind(g,{'image0':'i.png'})['graph']['4']['inputs']['image'],'i.png')

    @patch('july.providers.ollama')
    def test_contract(self,agent):
        agent.return_value = dict(locks=['红杯'],line='一杯。',actions=[dict(
            action='转身',sound='风',continuity='向右')]*6)
        b = atelier.direct(self.out,[self.pic],'portal','cup',model='local')
        self.assertIn('红杯',b['shots'][0]['prompt'])
        agent.return_value['locks']=[]
        with self.assertRaises(ValueError):
            continuity.develop(b,self.out,'local')

    def test_cache(self):
        calls = []
        def produce(p):
            calls.append(p)
            p.write_bytes(b'take')
        def take(x):
            return continuity.reuse(self.root,x,[self.pic],self.pic,self.out,produce)
        take(1)
        take(1).write_bytes(b'corrupt')
        take(1)
        take(2)
        self.assertEqual(len(calls),3)

    @unittest.skipUnless(shutil.which('cc'),'requires C compiler')
    def test_geometry(self):
        first,last = list(porcelain.frames(self.pic,[0,9],270))
        self.assertGreater(np.abs(np.asarray(first,float)-np.asarray(last)).mean(),10)

    @unittest.skipUnless(shutil.which('ffprobe'),'requires ffprobe')
    def test_merge(self):
        def clip(name,expr):
            p = self.root/(name+'.mp4')
            media.ff('-f','lavfi','-i',expr,'-frames:v',36,'-c:v','libx264',p)
            return p
        src = clip('source','color=black:s=128x72:r=24')
        plate = clip('actor','color=white:s=128x72:r=24')
        mask = clip('mask','color=black:s=128x72:r=24,drawbox=32:16:64:36:white:t=fill')
        dst = self.root/'out.mp4'
        self.assertEqual(atelier.composite(src,plate,mask,dst)['active_frames'],36)
        with self.assertRaises(ValueError):
            atelier.composite(src,plate,src,dst)
        with self.assertRaises(ValueError):
            atelier.composite(src,src,mask,dst)

    def test_fast_cuts(self):
        path = self.root/'fast.mp4'
        media.ff('-f','lavfi','-i','color=black:s=128x72:r=25,negate=enable=between(n\\,8\\,11)',
                 '-frames:v',30,'-c:v','libx264',path)
        self.assertEqual(continuity.boundaries(path,30),[8,12])

    @unittest.skipUnless(shutil.which('ffprobe'),'requires ffprobe')
    @patch('july.local_graph.generate')
    @patch.dict('os.environ',{'JULY_TRUST_LOCAL':'1'})
    def test_offline_edit(self,gen):
        # Stand-in only for model inference. Exercise actual staging, FFmpeg and mix.
        import json
        b = atelier.direct(self.out,[self.pic],'sport','runner')
        graph = self.root/'graph.json'
        graph.write_text(json.dumps(dict(slots={'image0':['1','image']},
                                        graph={'1':dict(inputs={'image':''})})))
        def sample(kind,spec,path,request):
            name = json.loads(request.read_text())['graph']['1']['inputs']['image']
            self.assertTrue((self.root/name).is_file())
            media.ff('-f','lavfi','-i','testsrc2=s=864x480:r=24','-t',spec['seconds'],
                     '-c:v','libx264',path)
        gen.side_effect = sample
        b['shots']=b['shots'][:2]
        atelier.generate(b,self.out,graph,self.root)
        song = self.root/'score.wav'
        porcelain.score(song)
        atelier.mix(b,self.out,music=song)
        movie = self.out/'review.mp4'
        self.assertEqual(atelier.probe(movie)[3],48)
        self.assertGreater(abs(media.samples(movie)).max(),.01)
        self.assertFalse(list(self.root.glob('atelier-*')))
