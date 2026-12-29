"""Read-only checks. Can run independently on any host with Python 3.11+."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
import re
import sys
import time
import urllib.request

REPO="JJorigin/next-rules"
API="https://api.github.com/repos/"
RAW="https://raw.githubusercontent.com/"+REPO+"/"
NOW=datetime.now(timezone.utc)
WARN=[]
ERROR=[]


def load(url):
    for attempt in range(3):
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"Next-Rules-monitor/3","Cache-Control":"no-cache"})
            token=os.getenv("NEXT_RULES_GITHUB_TOKEN")
            if token and url.startswith(API):
                req.add_unredirected_header("Authorization","Bearer "+token)
            with urllib.request.urlopen(req,timeout=20) as r:
                data=r.read(8*1024**2)
                if r.status!=200 or not data or len(data)>=8*1024**2:
                    raise ValueError("invalid response")
                return data
        except (OSError,ValueError):
            if attempt==2:
                raise
            time.sleep(3*(attempt+1))


def api(repo,path):
    return json.loads(load(API+repo+path))


def sha(body):
    return hashlib.sha256(body).hexdigest()


def check_branch(ref,require_current=True):
    exact=RAW+ref+"/"
    evidence=json.loads(load(exact+"rules/verified.json"))
    if NOW-datetime.fromisoformat(evidence["checked_at"])>timedelta(days=18):
        ERROR.append("Last complete upstream validation is over 18 days old")
    manifest=json.loads(load(exact+"rules/meta/manifest.json"))
    expected={m["path"]:m["sha256"] for m in manifest["groups"].values()}
    template=load(exact+"next-rules.yaml")
    paths=set(re.findall(re.escape(RAW+"main/")+r"(rules/[a-z0-9./-]+)",template.decode()))
    if not set(expected).difference({"rules/meta/crypto.txt"}).issubset(paths) or len(paths)<25:
        raise ValueError("incomplete routing entry point")
    for name in sorted(paths.union(["next-rules.js","next-rules.yaml","rules/verified.json"])):
        if name not in expected:
            expected[name]=sha(load(exact+name))
    # Compare the actual public branch, not just a GitHub API status.
    def probe(name):
        try:
            if sha(load(RAW+"main/"+name))!=expected[name]:
                return name
        except OSError:
            return name
    with ThreadPoolExecutor(max_workers=4) as pool:
        mismatches=list(filter(None,pool.map(probe,sorted(expected))))
    if mismatches:
        (ERROR if require_current else WARN).append("Raw content not current: "+", ".join(mismatches))
    try:
        if sha(load("https://cdn.jsdelivr.net/gh/"+REPO+"@main/next-rules.yaml"))!=sha(template):
            WARN.append("jsDelivr backup is behind GitHub Raw")
    except (OSError,ValueError):
        WARN.append("jsDelivr backup unavailable")
    print("Raw checks",len(expected),"mismatches",len(mismatches))


def main():
    head=api(REPO,"/commits/main")
    age=NOW-datetime.fromisoformat(head["commit"]["committer"]["date"])
    check_branch(head["sha"],age>timedelta(minutes=15))
    if "--raw-only" not in sys.argv:
        for name,limit in [("sync-rules",28),("verify-v2",52)]:
            runs=api(REPO,"/actions/workflows/"+name+".yml/runs?branch=main&status=success&per_page=1")["workflow_runs"]
            if not runs or NOW-datetime.fromisoformat(runs[0]["updated_at"])>timedelta(hours=limit):
                ERROR.append("Stale or missing successful run: "+name)
        for repo,version in {"clash-verge-rev/clash-verge-rev":"v2.6.0","concord-net/FlClash":"v0.9.7",
                             "MetaCubeX/mihomo":"v1.19.36","MHSanaei/3x-ui":"v3.13.0"}.items():
            try:
                if api(repo,"/releases/latest")["tag_name"]!=version:
                    WARN.append("Compatibility baseline differs from latest release: "+repo)
            except (OSError,ValueError,KeyError):
                WARN.append("Release discovery unavailable: "+repo)
    for msg in WARN:
        print("::warning::"+msg)
    for msg in ERROR:
        print("::error::"+msg)
    if ERROR:
        sys.exit(1)


if __name__=="__main__":
    main()
