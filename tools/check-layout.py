"""Verify distribution identities, byte digests, cache names and the writer boundary."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
import yaml
import distribution

ROOT=Path(__file__).resolve().parents[1]


def load(file):
    return json.loads((ROOT/file).read_bytes())


def validate(providers,files,contract):
    if set(providers)!={"next-rules-"+k for k in contract} or set(files)!=set(contract) or len(files)!=52:
        raise ValueError("wrong provider set")
    paths=set()
    for key,item in files.items():
        p=providers["next-rules-"+key]
        expected=contract[key]
        ext={"yaml":"yaml","text":"txt"}[expected["format"]]
        cache="./providers/next-rules/"+key+"."+ext
        if (any(p[k]!=v or item[k]!=v for k,v in expected.items()) or p["type"]!="http" or
                p["interval"]!=86400 or p["path"]!=cache or p["path"].casefold() in paths or
                "payload" in p or not item["path"].endswith("."+ext) or
                p["proxy"]!="🚀 默认代理 [自选]"):
            raise ValueError("provider contract failed: "+key)
        paths.add(cache.casefold())


def main():
    layout=load("config/layout.json")
    files=distribution.catalog()
    distribution.collect(files)
    cfg=yaml.safe_load((ROOT/"next-rules.yaml").read_bytes())
    if set(cfg)!={"rule-providers","proxy-groups","rules"} or len(cfg["proxy-groups"])!=13:
        raise ValueError("profile surface changed")
    validate(cfg["rule-providers"],files,load("config/provider-contract.json"))
    expected=set(layout["files"])
    allowed=set(layout["allowed"])
    mutable={k for k in expected if k.startswith(("data/","rules/"))}
    if (len(expected)!=150 or len(allowed)!=82 or allowed!=mutable or len(layout["allowed"])!=82 or
            len({k.casefold() for k in expected})!=150 or set(layout["entrypoints"])!={"next-rules.yaml","next-rules.js"}):
        raise ValueError("invalid path policy")
    tracked=subprocess.check_output(["git","ls-files","--cached","--others","--exclude-standard","-z"],cwd=ROOT)
    actual={p.decode() for p in tracked.split(b"\0") if p and not p.startswith(b"old/") and (ROOT/p.decode()).exists()}
    if actual!=expected:
        raise ValueError("unexpected or missing files: "+str(sorted(actual^expected)))
    for k in expected:
        path=ROOT/k
        if not path.is_file() or path.resolve()!=path or not path.is_relative_to(ROOT):
            raise ValueError("unsafe active path: "+k)
    if sorted(p.name for p in (ROOT/".github/workflows").iterdir())!=sorted(layout["workflows"]):
        raise ValueError("workflow layout mismatch")
    hashes={k:hashlib.sha256((ROOT/k).read_bytes()).hexdigest()
            for k in sorted((allowed-{"data/state/verified.json"})|set(layout["entrypoints"]))}
    if hashes!=load("data/state/verified.json")["inputs"]:
        raise ValueError("unverified snapshot")
    for k in layout["entrypoints"]:
        data=(ROOT/k).read_text(encoding="utf8")
        if re.search(r"providers/(?:v\d|verified-)|next-rules-v\d+-|raw\.githubusercontent\.com",data):
            raise ValueError("obsolete provider path")
    print("150 active files, 82 generated files, 52 verified providers, 2 entrypoints")


if __name__=="__main__":
    main()
