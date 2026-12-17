"""Measure the education reference in a temporary directory. Retain metrics only."""
import json
import subprocess
import tempfile
from pathlib import Path
from urllib.request import build_opener

from july.media import analyze
from july.research import NoRedirect
from july.storage import digest

SOURCE="https://science.nasa.gov/svs/perseverance-rovers-descent-and-touchdown-on-mars/"
MP4=("https://assets.science.nasa.gov/content/dam/science/cds/svs/"
     "a030000/a031200/a031250/Perseverance-landing-1080p.mp4")


def measure():
    with tempfile.TemporaryDirectory() as tmp:
        file=Path(tmp)/"Perseverance-landing-1080p.mp4"
        with build_opener(NoRedirect).open(MP4,timeout=45) as response, file.open("wb") as out:
            while block:=response.read(1024**2):
                if out.tell()+len(block)>450*1024**2:
                    raise ValueError("reference size exceeds limit")
                out.write(block)
        duration=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration",
            "-of","default=noprint_wrappers=1:nokey=1",str(file)]))
        if not 60<=duration<=300:
            raise ValueError(f"Unexpected duration: {duration}")
        report=analyze(file,seconds=300,hz=5)
        if abs(report["sample_seconds"]-duration)>.5 or len(report["segments"])<2:
            raise ValueError("Incomplete sample")
        return report | {"source":SOURCE,"download":MP4,"credit":"NASA/JPL-Caltech",
                         "duration":duration,"bytes":file.stat().st_size,"sha256":digest(file),
                         "audience":None,"method":"5 Hz luma differences & 200 ms audio windows. Candidate cuts only."}


if __name__=="__main__":
    result=measure()
    Path("mars-study.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k not in ("segments","cut_candidates_s")}))
    print("segments",len(result["segments"]))
