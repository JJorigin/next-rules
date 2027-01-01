"""Only generated rule data and its deterministic entry points may cross the publishing boundary."""
from datetime import datetime, timezone, timedelta
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

root=Path(__file__).resolve().parents[1]
os.chdir(root)
patch=Path(".cache/data.patch")
stamp=Path("rules/verified.json")
allowed=re.compile(
    r"(?:(?:rules/|v2/)?next-rules\.(?:js|yaml)|v2/data/(?:ai-native|source-cache|cn-conflicts)\.json|"
    r"test/fixtures/openai-voice\.json|rules/(?:crypto\.yaml|(?:sources|verified)\.json|"
    r"ai/(?:upstream-global|context|domains-exact|domains-regex|voice-ip)\.yaml|"
    r"media/(?:[a-z0-9-]+-domains\.yaml|upstream/[a-z0-9-]+\.(?:txt|yaml))|"
    r"meta/(?:manifest\.json|[a-z0-9-]+\.txt)))"
)

def git(*args):
    return subprocess.check_output(["git",*args])


def sha(b):
    return hashlib.sha256(b).hexdigest()


def paths(*opts):
    raw=git("diff",*opts,"--raw","--no-renames","-z").decode().split("\0")
    if raw[-1] or len(raw)%2!=1:
        raise ValueError("invalid git records")
    for info,path in zip(raw[::2],raw[1::2]):
        if not info.startswith(":100644 100644 ") or not info.endswith(" M") or not allowed.fullmatch(path):
            raise ValueError("unexpected path, file type or mode")
    return set(raw[1::2])


def evidence():
    inputs={file:sha(Path(file).read_bytes()) for file in ("rules/sources.json","rules/meta/manifest.json","next-rules.yaml","next-rules.js")}
    return {"inputs":inputs,"schema":1}


def output(**values):
    with open(os.environ["GITHUB_OUTPUT"],"a",encoding="utf8") as out:
        for name,value in values.items():
            print(f"{name}={value}",file=out)


def prepare():
    status=json.loads(Path(".cache/source-status.json").read_bytes())
    degraded=any(s.startswith("held") for s in status.values())
    complete=not degraded and all(s in ("checked","updated") for s in status.values())
    if len(status)<26:
        raise ValueError("missing source results")
    now=datetime.now(timezone.utc)
    old=json.loads(stamp.read_bytes())
    record=evidence()
    if complete and (old["inputs"]!=record["inputs"] or now-datetime.fromisoformat(old["checked_at"])>=timedelta(days=14)):
        record["checked_at"]=now.replace(microsecond=0).isoformat()
        stamp.write_bytes((json.dumps(record,indent=2)+"\n").encode())
    if git("ls-files","--others","--exclude-standard") or paths("--cached"):
        raise ValueError("unexpected new or staged file")
    changed=paths()
    data=git("diff","--binary","--full-index","--no-color","--no-ext-diff","--no-renames")
    if bool(changed)!=bool(data) or len(data)>16*1024**2:
        raise ValueError("empty or oversized patch")
    patch.write_bytes(data)
    output(changed=str(bool(changed)).lower(),digest=sha(data),degraded=str(degraded).lower())
    print("Validated",len(changed),"modified paths")


def apply():
    if sha(patch.read_bytes())!=os.environ["PATCH_DIGEST"] or paths() or paths("--cached"):
        raise ValueError("incorrect artifact or dirty checkout")
    git("apply","--index","--whitespace=nowarn",str(patch))
    if not paths("--cached") or paths():
        raise ValueError("invalid staged result")
    # Deliberately never launch generated code in the write job.


if __name__=="__main__":
    {"prepare":prepare,"apply":apply}[sys.argv[1]]()
