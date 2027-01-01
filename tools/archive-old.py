"""Snapshot only files at a pinned base commit. Do not change existing historical files."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)


def archive(base,version,write=False):
    if not re.fullmatch(r"[a-f0-9]{40}",base) or not re.fullmatch(r"[0-9]+\.[0-9]+(?:\.[0-9]+)?",version):
        raise ValueError("expected a full commit and an unprefixed version")
    if git("cat-file","-t",base).strip()!=b"commit":
        raise ValueError("not a commit")
    prefix="old/"+version+"/"
    index="old/index/"+version+".json"
    files={}
    previous=set()
    entries=[]
    seen=set()
    for value in git("ls-tree","-rz",base).split(b"\0"):
        if not value:continue
        meta,source=value.decode("utf-8").split("\t",1)
        mode,kind,blob=meta.split()
        if kind!="blob" or mode not in {"100644","100755"} or any(s in (".","..",".git","") or "\\" in s or ":" in s for s in source.split("/")):
            raise ValueError("unsafe historical entry")
        if source.startswith(prefix) or source==index:
            raise ValueError("version already archived")
        target=source if source.startswith("old/") else prefix+source
        p=ROOT/target
        if target.casefold() in seen or p.is_symlink() or p.resolve()!=p:
            raise ValueError("link or name collision")
        seen.add(target.casefold())
        content=git("cat-file","blob",blob)
        if source.startswith("old/"):
            if not p.is_file() or p.read_bytes()!=content:
                raise ValueError("historical change "+source)
            previous.add(source)
            continue
        files[target]=content
        entries.append(dict(source=source,path=target,mode=mode,blob=blob,bytes=len(content),
                            sha256=hashlib.sha256(content).hexdigest()))
    if not files[prefix+"next-rules.yaml"].startswith(("# Next-Rules "+version+" ").encode()):
        raise ValueError("base version mismatch")
    files[index]=(json.dumps(dict(base=base,version=version,files=entries),indent=2,ensure_ascii=False)+"\n").encode()
    surplus={p.relative_to(ROOT).as_posix() for p in (ROOT/"old").rglob("*") if p.is_file()}-previous-files.keys()
    if surplus:raise ValueError("extra history "+min(surplus))
    for path,data in files.items():
        p=ROOT/path
        if p.is_symlink() or p.resolve()!=p or (p.exists() and p.read_bytes()!=data):
            raise ValueError("refusing to overwrite "+path)
    for path,data in files.items():
        p=ROOT/path
        if write and not p.exists():
            p.parent.mkdir(parents=True,exist_ok=True)
            with p.open("xb") as f:f.write(data)
        if p.read_bytes()!=data:raise ValueError("archive mismatch "+path)
    if write:
        subprocess.run(["git","add","-f","--",prefix,index],check=True,cwd=ROOT)
        for item in entries:
            if item["mode"]=="100755":
                subprocess.run(["git","update-index","--chmod=+x","--",item["path"]],check=True,cwd=ROOT)
    tracked={k:(m,b) for m,b,k in (r.decode().replace("\t"," ").split(" ",3)[0:2]+[r.decode().split("\t",1)[1]]
              for r in git("ls-files","--stage","-z","--","old").split(b"\0") if r)}
    if any(tracked.get(e["path"])!=(e["mode"],e["blob"]) for e in entries):
        raise ValueError("archive object or mode changed")
    print(json.dumps(dict(base=base,entries=len(entries),previous=len(previous),bytes=sum(map(len,files.values())),
                          index=hashlib.sha256(files[index]).hexdigest())))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("--version",default="3.0")
    parser.add_argument("--write",action="store_true")
    args=parser.parse_args()
    archive(args.base,args.version,args.write)
