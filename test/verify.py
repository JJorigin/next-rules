"""Run the same serial integration suite locally and on GitHub's Windows runner."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

root=Path(__file__).resolve().parents[1]
os.chdir(root)
cache=root/".cache"
cache.mkdir(exist_ok=True)
os.environ.update(PYTHONUTF8="1",PYTHONDONTWRITEBYTECODE="1")
checks=0
runs=0
start=time.monotonic()


def run(*cmd):
    global checks,runs
    print("Running",*cmd,flush=True)
    command=[sys.executable,"-B",*cmd[1:]] if cmd[0]=="python" else cmd
    result=subprocess.run(command,capture_output=True,timeout=480)
    log=result.stdout+b"\n"+result.stderr
    if result.returncode:
        (cache/"failure.log").write_bytes(log)
        if os.getenv("GITHUB_ACTIONS"):
            # No IP, subscription, config or raw untrusted output in the public log.
            import re
            for line in log.decode("utf8","replace").splitlines():
                if re.match(r"^(?:AssertionError|Error:|TypeError:|ValueError:|FAIL:|urllib.error.|Traceback|    at )",line):
                    print(" |",re.sub(r"(?:\d+\.){3}\d+|[0-9a-fA-F]*:[0-9a-fA-F:]+:[0-9a-fA-F:]*|https?://\S+","[redacted]",line)[:145])
        sys.exit("Check failed: "+" ".join(cmd))
    if cmd[0]=="node" and cmd[1].startswith("test/"):
        runs+=1
        try:
            count=json.loads(result.stdout.decode().strip().splitlines()[-1]).get("checks",0)
            checks+=count
            print("Passed",count,"checks",flush=True)
        except (ValueError,IndexError):
            print("Passed",flush=True)


def real(variants):
    for v in variants:
        run("node","test/regression.cjs",v)
        if v in ("verge260","1.19.36"):
            run("node","test/regression.cjs",v,"--mmwx")
        for args in ([],["--metadb"],["--ipv6"],["--metadb","--ipv6"]):
            run("node","test/ip-resolution.cjs",v,*args)
        if v!="flclash":
            run("node","test/http-update.cjs",v)
    for mode in ("panel","mmwx","empty","cold","offline","download","prefill","missing-primary","missing-pair","missing-pair-2","missing-six","missing-ten","missing-asn","recover-asn","empty-regex"):
        run("node","test/concord.cjs",mode)


for cmd in ["python tools/sync-rules.py","python tools/check-layout.py","python test/layout.py","python test/sync-validation.py","python test/automation.py","python test/independent.py","python test/lifecycle.py","python tools/distribution.py",
            "node tools/build.cjs --check","node --check next-rules.js","node tools/check.cjs","python test/check-yaml.py"]:
    run(*cmd.split())
run("python","test/check-panel-source.py")
run("python","test/build-mmwx.py")
run("go","build","-o",".cache/panel-merge.exe","./test/panel-merge.go")
run("python","test/fetch-resources.py")
run("node","test/boa.cjs")
for variant in ("verge260","1.19.36"):
    run("node","test/dns-upgrade.cjs",variant)
real(["verge260","1.19.36","1.19.35","1.19.34","1.19.33","flclash"])
for mode in ("panel","mmwx","empty","cold","offline","download"):
    run("node","test/concord.cjs",mode,"--legacy")
def db():
    return {k:v["sha256"] for k,v in json.loads((cache/"resources/manifest.json").read_bytes())["files"].items()}
baseline=db()
if "--live" in sys.argv:
    run("python","test/check-panel-source.py","--live")
    run("python","test/fetch-resources.py","--live")
if db()!=baseline:
    print("Checking latest release databases separately",flush=True)
    real(["verge260","1.19.36"])
summary=dict(live="--live" in sys.argv,executions=runs,counted_assertions=checks,live_databases=db(),elapsed=round(time.monotonic()-start))
(cache/"validation.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf8")
print(json.dumps(summary))
