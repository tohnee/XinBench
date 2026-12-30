"""Coordinate an already running sequential driver with a separately started single-case worker.
Own files only. The sequential driver atomically publishes its input manifest before taking an
exclusive lock on it. Lock that driver's *next* empty staging inode until the single-case
worker finishes, so the sequential driver sees the completed records and does no repeat EDA.
"""
from pathlib import Path
import argparse,fcntl,json,os,time
HERE=Path(__file__).resolve().parent

def finished(k):
    for role in ("starter","oracle","submission"):
        path=HERE/"records"/k/("extended.linux."+role+".json")
        if not path.is_file():return False
        d=json.loads(path.read_text())
        if d["role"]!=role or d["id"]!=k:raise ValueError("identity mismatch")
        if role=="submission" or d["status"]!="verdict" or d["grader_passed"]!=(role=="oracle"):return True
    return False

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("queue_pid",type=int)
    a=cli.parse_args()
    k="case_9014"
    if a.queue_pid<=1 or finished(k):return
    if not list((HERE/".work").glob("case_2001-*")):raise RuntimeError("queue already advanced")
    tmp=(HERE/"inputs"/k).with_suffix(".tmp-"+str(a.queue_pid))
    deadline=time.monotonic()+9000
    with tmp.open("xb") as gate:
        try:
            fcntl.flock(gate,fcntl.LOCK_EX|fcntl.LOCK_NB)
            print("coordinating only the next manifest of this queue",a.queue_pid,flush=True)
            while time.monotonic()<deadline:
                if finished(k):break
                time.sleep(10)
        finally:
            # A replacement already renamed to the live input must never be removed.
            if tmp.exists() and tmp.stat().st_ino==os.fstat(gate.fileno()).st_ino and tmp.stat().st_size==0:
                tmp.unlink()
            print("release",k,flush=True)
if __name__=="__main__":main()
