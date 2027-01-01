"""Only generated rule data and its verification record may be published by the scheduled job."""
from datetime import datetime, timezone, timedelta
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

root=Path(__file__).resolve().parents[1]
os.chdir(root)
patch=Path(".cache/data.patch")
stamp=Path("data/state/verified.json")
approved=set(json.loads(Path("config/layout.json").read_bytes())["allowed"])
if len(approved)!=82 or any(not k.startswith(("rules/","data/")) or ".." in k for k in approved):
    raise ValueError("Untrusted path manifest")
allowed=re.compile("(?:"+"|".join(re.escape(x) for x in sorted(approved))+")")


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
    inputs={file:sha(Path(file).read_bytes()) for file in sorted((approved-{stamp.as_posix()}) | {"next-rules.yaml","next-rules.js"})}
    return {"inputs":inputs,"schema":2}


def expected_status():
    groups=json.loads(Path("data/meta/manifest.json").read_bytes())["groups"]
    sources=json.loads(Path("data/sources/index.json").read_bytes())["sources"]
    return {"meta-"+k for k in groups} | (set(sources)-{"crypto"}) | {"telegram-official","patterns","suffixes","ai-cn","meta-ai-cn","meta-cn-overlap"}


def revision(prior,digest,now):
    # A CDN edge may miss more than one six-hour update. Keep the original
    # replacement time for every old hash, never extend its grace period.
    if prior.get("sha256")==digest:
        return prior
    entry={"sha256":digest,"changed_at":now.replace(microsecond=0).isoformat()}
    if prior:
        entry["previous"]=prior["sha256"]
        history=dict(prior.get("history",{}))
        if "previous" in prior:
            history[prior["previous"]]=prior["changed_at"]
        recent={k:v for k,v in history.items() if k not in (digest,entry["previous"])
                and timedelta(0)<=now-datetime.fromisoformat(v)<timedelta(hours=15)}
        if recent:
            entry["history"]=dict(sorted(recent.items(),key=lambda pair:pair[1])[-8:])
    return entry


def verification(old,status,now):
    if set(status)!=expected_status() or any(not re.fullmatch(
            r"checked|updated|held:[A-Za-z][A-Za-z0-9_]*|quarantined:[1-9][0-9]*",s) for s in status.values()):
        raise ValueError("unexpected or incomplete source result")
    sample=now.replace(microsecond=0).isoformat()
    record=evidence()
    previous=old.get("sources",{})
    states={}
    for key,s in sorted(status.items()):
        prior=previous.get(key,{})
        state="checked" if s=="updated" else s
        one={"state":state,"last_success":prior.get("last_success") if s.startswith("held") else sample}
        if state!="checked":
            one["since"]=prior.get("since",sample) if state.split(":")[0]==prior.get("state","").split(":")[0] else sample
        states[key]=one
    values=lambda table:{k:v["state"] for k,v in table.items()}
    if (old.get("schema")==2 and values(states)==values(previous) and old["inputs"]==record["inputs"]
            and now-datetime.fromisoformat(old["sampled_at"])<timedelta(days=14)):
        return old
    complete=all(v["state"]=="checked" for v in states.values())
    record.update(sampled_at=sample,checked_at=sample if complete else old.get("checked_at"),sources=states)
    # Date each artifact independently. An unrelated fresh change must not mask stale CDN copies.
    artifacts={i["path"]:i["sha256"] for i in json.loads(Path("rules/manifest.json").read_bytes())["files"].values()}
    artifacts.update({k:v for k,v in record["inputs"].items() if k.startswith("next-rules.")})
    old_files=old.get("artifacts",{})
    record["artifacts"]={k:revision(old_files.get(k,{}),v,now) for k,v in sorted(artifacts.items())}
    return record


def output(**values):
    with open(os.environ["GITHUB_OUTPUT"],"a",encoding="utf8") as out:
        for name,value in values.items():
            print(f"{name}={value}",file=out)


def prepare():
    if git("ls-files","--others","--exclude-standard") or paths("--cached"):
        raise ValueError("unexpected new or staged file")
    paths()
    status=json.loads(Path(".cache/source-status.json").read_bytes())
    degraded=any(s.startswith("held") for s in status.values())
    old=json.loads(stamp.read_bytes())
    record=verification(old,status,datetime.now(timezone.utc))
    original=stamp.read_bytes()
    try:
        if old!=record:
            stamp.write_bytes((json.dumps(record,indent=2)+"\n").encode())
        changed=paths()
        data=git("diff","--binary","--full-index","--no-color","--no-ext-diff","--no-renames")
        if bool(changed)!=bool(data) or len(data)>16*1024**2:
            raise ValueError("empty or oversized patch")
        patch.write_bytes(data)
    except Exception:
        if stamp.read_bytes()!=original:stamp.write_bytes(original)
        raise
    output(changed=str(bool(changed)).lower(),digest=sha(data),degraded=str(degraded).lower(),base=git("rev-parse","HEAD").decode().strip())
    print("Validated",len(changed),"modified paths")


def apply():
    if git("ls-files","--others","--exclude-standard") or patch.stat().st_size>16*1024**2:
        raise ValueError("dirty workspace or oversized patch")
    if git("rev-parse","HEAD").decode().strip()!=os.environ["PATCH_BASE"]:
        raise ValueError("stale patch")
    if sha(patch.read_bytes())!=os.environ["PATCH_DIGEST"] or paths() or paths("--cached"):
        raise ValueError("incorrect artifact or dirty checkout")
    # Validate the full patch against a temporary index before touching tracked files.
    original=os.environ.get("GIT_INDEX_FILE")
    with tempfile.TemporaryDirectory(dir=patch.parent) as temp:
        try:
            os.environ["GIT_INDEX_FILE"]=str(Path(temp).resolve()/"scratch")
            git("read-tree","HEAD")
            git("apply","--cached","--whitespace=nowarn",str(patch))
            staged=paths("--cached")
            if not staged or stamp.as_posix() not in staged:
                raise ValueError("verification record missing")
            expected=evidence()["inputs"]
            for name in staged-{stamp.as_posix()}:
                expected[name]=sha(git("show",":"+name))
            receipt=json.loads(git("show",":"+stamp.as_posix()))
            manifest=json.loads(git("show",":rules/manifest.json"))["files"]
            wanted={v["path"] for v in manifest.values()}|{"next-rules.yaml","next-rules.js"}
            if (set(receipt["artifacts"])!=wanted or
                    any(expected[i["path"]]!=i["sha256"] for i in manifest.values()) or
                    receipt["inputs"]!=expected or set(receipt["sources"])!=expected_status()
                    or receipt["schema"]!=2 or len(receipt["artifacts"])!=54 or
                    any(expected[name]!=entry["sha256"] for name,entry in receipt["artifacts"].items())):
                raise ValueError("unverified staged data")
        finally:
            if original is None:os.environ.pop("GIT_INDEX_FILE",None)
            else:os.environ["GIT_INDEX_FILE"]=original
    git("apply","--index","--whitespace=nowarn",str(patch))
    if not paths("--cached") or paths() or json.loads(stamp.read_bytes())["inputs"]!=evidence()["inputs"]:
        raise ValueError("invalid staged result")
    # Deliberately never launch generated code in the write job.


if __name__=="__main__":
    {"prepare":prepare,"apply":apply}[sys.argv[1]]()
