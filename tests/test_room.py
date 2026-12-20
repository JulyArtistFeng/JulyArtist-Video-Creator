import unittest
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory
import numpy as np

from july import comparison, dialogue, drop, media, room


def row(i,n=500,k=380,group="A"):
    return {"sha256":str(i),"cuts_in_opening":i,"sample_seconds":15,"median_segment_s":2,
            "retention":{"cohort":group,"starts":n,"at_3s":k}}


def multipart(parts):
    return b"".join(b'--sep\r\nContent-Disposition: form-data; name="'+key.encode()+
                    b'"\r\n\r\n'+data+b'\r\n' for key,data in parts)+b"--sep--\r\n"


class ReviewRoom(unittest.TestCase):
    def test_pairs_are_conservative(self):
        a,b=row(1),row(2,k=230)
        data=comparison.evidence([a,b,a])
        self.assertEqual(data["samples"],2)
        self.assertEqual(data["pairs"][0]["difference_pp"],30)
        self.assertFalse(comparison.evidence([a,b],"1")["pairs"])
        for other in [row(2,k=379), row(2,k=120,group="B"), row(2,n=30,k=0)]:
            self.assertFalse(comparison.evidence([a,other])["pairs"])
        for bad in [row(1,k=70),row(2,k=600),row(2,k=True)]:
            with self.assertRaises(ValueError):
                comparison.evidence([a,bad])

    def test_spectral_and_silence_timing(self):
        high=.3*np.sin(2*np.pi*6200*np.arange(9600)/48000)
        levels,events=room.sound_events(np.r_[high,np.zeros(48000)])
        self.assertEqual(len(levels),12)
        self.assertEqual([(x["title"],x["t"]) for x in events],[("高频集中",0),("持续静音",.2)])

    def test_voice_ducking(self):
        tone=.1*np.cos(np.arange(24000)/8)
        music=np.full((120000,2),.18)
        out=dialogue.duck(music,tone,1)
        self.assertTrue(np.array_equal(out[:40000],music[:40000]))
        self.assertTrue(np.array_equal(out[-20000:],music[-20000:]))
        self.assertLess(out[48000:72000].mean(),.09)
        for t in (-1,2.3):
            with self.assertRaises(ValueError):
                dialogue.duck(music,tone,t)

    def test_permission_hash_and_non_file(self):
        with self.assertRaises(PermissionError):
            room.reference_files(["private.mp4"],False)
        with TemporaryDirectory() as root:
            p=Path(root)/"clip.mp4"
            p.write_bytes(b"not a movie")
            with self.assertRaises(ValueError):
                room.build(p,[],"test","old hash")

    def test_multipart_cleanup_and_rights(self):
        mime="multipart/form-data; boundary=sep"
        data=b"0000ftyp0000000000"
        parts=[("source",data),("nonce",b"ok"),("rights",b"yes")]
        with patch("july.room.build",return_value=b"ok") as build:
            self.assertEqual(drop.receive(mime,multipart(parts),"ok"),b"ok")
            self.assertFalse(build.call_args.args[0].exists())
        for bad in (parts[:-1],parts+[("source",data)],parts+[("references",b"bad")]):
            with self.assertRaises((ValueError,PermissionError)):
                drop.receive(mime,multipart(bad),"ok")
        with self.assertRaises(PermissionError):
            drop.receive(mime,multipart(parts),"other")
