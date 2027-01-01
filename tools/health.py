"""Read-only checks. Can run independently on any host with Python 3.11+."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import hashlib
import http.client
import urllib.error
from pathlib import Path
import json
import os
import re
import sys
import time
import urllib.request
from urllib.parse import quote, urlsplit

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
        except (OSError,ValueError,http.client.HTTPException) as exc:
            if isinstance(exc,urllib.error.HTTPError):
                limited=(exc.code==403 and (exc.headers.get("X-RateLimit-Remaining")=="0"
                         or exc.headers.get("Retry-After") is not None))
                if exc.code in {400,401,403,410} and not limited:
                    raise
                delay=exc.headers.get("Retry-After","")
                if delay:
                    if attempt==2 or not delay.isdecimal() or int(delay)>20:raise
                    time.sleep(max(1,int(delay)))
                    continue
            if attempt==2:
                raise
            time.sleep(3*(attempt+1))


def api(repo,path):
    return json.loads(load(API+repo+path))


def sha(body):
    return hashlib.sha256(body).hexdigest()


CDN="https://cdn.jsdelivr.net/gh/"+REPO+"@main/"
MMWX="mmwx-group/mmwX-plugins"
RENDERER="2b1f9bd6e1944cb0c64b10b14046172a75ca45a5"
BASELINES={"clash-verge-rev/clash-verge-rev":"v2.6.0","concord-net/FlClash":"v0.9.7",
           "MetaCubeX/mihomo":"v1.19.36","MHSanaei/3x-ui":"v3.13.5"}


def distribution(manifest,yaml,js):
    files=manifest["files"]
    catalog=json.loads((Path(__file__).resolve().parents[1]/"config/provider-contract.json").read_bytes())
    if manifest["schema"]!=2 or set(files)!=set(catalog) or len(files)!=52:
        raise ValueError("incomplete distribution catalog")
    urls=set()
    for key,entry in files.items():
        if (not re.fullmatch(r"[a-z0-9-]+",key) or
                not re.fullmatch(r"rules/sets/[a-z0-9-]+/[a-z0-9-]+\.(?:txt|yaml)",entry["path"]) or
                entry["url"]!=CDN+entry["path"] or
                any(entry[k]!=v for k,v in catalog[key].items()) or
                not re.fullmatch(r"[0-9a-f]{64}",entry["sha256"]) or entry["count"]<=0 or
                entry["bytes"]<=0 or entry["format"] not in {"text","yaml"} or
                entry["behavior"] not in {"classical","domain","ipcidr"}):
            raise ValueError("unsafe or missing route data")
        urls.add(entry["url"])
    for text in (yaml,js):
        actual=re.findall(r'(?m)^\s*"?url"?:\s*"(https://cdn\.jsdelivr\.net/gh/[^"\s]+)"',text.decode())
        if len(urls)!=len(files) or len(actual)!=len(files) or set(actual)!=urls:
            raise ValueError("template and distribution manifest disagree")
    return files


def check_evidence(record):
    age=lambda s:NOW-datetime.fromisoformat(s)
    if (record["schema"]!=2 or len(record["sources"])!=37
            or not timedelta(minutes=-5)<=age(record["sampled_at"])<=timedelta(days=18)):
        ERROR.append("Missing or stale upstream verification sample")
    for k,v in record["sources"].items():
        stale=not v["last_success"] or not timedelta(minutes=-5)<=age(v["last_success"])<=timedelta(days=18)
        if stale:
            ERROR.append("Source has not been validated recently: "+k)
        elif v["state"]!="checked":
            elapsed=age(v["since"])
            urgent=v["state"].startswith("held") and elapsed>=timedelta(hours=72)
            (ERROR if urgent else WARN).append(k+" "+v["state"]+" since "+v["since"])



def probes(files,templates,record):
    requests=[]
    for name,entry in files.items():
        requests.append((RAW+"main/"+entry["path"],entry["sha256"],False,entry["path"]))
        requests.append((entry["url"],entry["sha256"],True,entry["path"]))
    for k,blob in templates.items():
        requests.extend([(RAW+"main/"+k,sha(blob),False,k),(CDN+k,sha(blob),True,k)])
    for _,digest,_,path in requests:
        if record["artifacts"][path]["sha256"]!=digest:
            raise ValueError("distribution digest inconsistent")
    return requests


def verify_snapshot(ref):
    if not re.fullmatch("[a-f0-9]{40}",ref):
        raise ValueError("invalid branch ref")
    exact=RAW+ref+"/"
    record=json.loads(load(exact+"data/state/verified.json"))
    check_evidence(record)
    names=("data/meta/manifest.json","data/sources/index.json","rules/manifest.json","next-rules.yaml","next-rules.js")
    allowed=json.loads((Path(__file__).resolve().parents[1]/"config/layout.json").read_bytes())["allowed"]
    paths=sorted((set(allowed)-{"data/state/verified.json"})|set(names))
    deadline=time.monotonic()+300
    def fetch_input(k):
        if time.monotonic()>deadline:raise TimeoutError("snapshot budget expired")
        return load(exact+k)
    with ThreadPoolExecutor(max_workers=6) as pool:
        artifacts=dict(zip(paths,pool.map(fetch_input,paths)))
    if record["inputs"]!={k:sha(v) for k,v in artifacts.items()}:
        raise ValueError("published release does not match validation")
    groups=json.loads(artifacts[names[0]])["groups"]
    sources=json.loads(artifacts[names[1]])["sources"]
    required={"meta-"+k for k in groups} | (set(sources)-{"crypto"}) | {"telegram-official","patterns","suffixes","ai-cn","meta-ai-cn","meta-cn-overlap"}
    if required!=set(record["sources"]):
        raise ValueError("incomplete source verification")
    pending=json.loads(artifacts["data/state/pending.json"])["items"]
    for threshold in (7,30):
        count=sum(NOW-datetime.fromisoformat(item["first_seen"])>=timedelta(days=threshold)
                  for item in pending.values())
        if count:WARN.append(f"{count} unresolved entries for at least {threshold} days")
    templates={k:artifacts[k] for k in names[3:]}
    files=distribution(json.loads(artifacts[names[2]]),*templates.values())
    return probes(files,templates,record),record


def check_branch(ref,require_current=True,strict=False):
    todo,record=verify_snapshot(ref)
    started=time.monotonic()
    observations={}

    def probe(args):
        url,digest,cdn,path=args
        try:
            if time.monotonic()-started>420:return False,"Probe budget expired: "+path
            actual=sha(load(url))
            observations[url]={"digest":actual,"verified":actual==digest}
            if actual==digest:
                return
        except (OSError,ValueError,http.client.HTTPException):
            return False, "Unavailable: "+path
        item=record["artifacts"][path]
        replaced=item["changed_at"] if actual==item.get("previous") else item.get("history",{}).get(actual)
        known=bool(replaced)
        delayed=known and timedelta(0)<=NOW-datetime.fromisoformat(replaced)<timedelta(hours=15 if cdn else 0.25)
        return delayed and not strict, ("CDN" if cdn else "Raw")+(" previous copy: " if known else " unverified response: ")+path
    with ThreadPoolExecutor(max_workers=5) as pool:
        failures=list(filter(None,pool.map(probe,todo)))
    for grace,message in failures:
        (WARN if grace else ERROR).append(message)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf8") as f:
            print("Commit",ref,NOW.isoformat(),file=f)
            for url,digest,cdn,path in todo:
                actual=observations.get(url,{}).get("digest","unavailable")
                print("-","CDN" if cdn else "Raw",path,"confirmed" if actual==digest else "pending",actual,file=f)
    print("Distribution URLs checked",len(todo),"mismatches",len(failures))


def watch_health():
    """Check the watchdog's own schedule without making two jobs depend on each other's success."""
    path = "/actions/workflows/health.yml"
    job = api(REPO, path)
    if job["state"] != "active":
        ERROR.append("Published-rule monitoring is disabled")
        return
    runs = api(REPO, path + "/runs?event=schedule&branch=main&status=completed&per_page=1")["workflow_runs"]
    if not runs:
        # The new workflow may not have reached its first scheduled window.
        age = NOW - datetime.fromisoformat(job["created_at"])
        (WARN if age <= timedelta(hours=52) else ERROR).append("Waiting for first scheduled health check")
        return
    if NOW - datetime.fromisoformat(runs[0]["created_at"]) > timedelta(hours=52):
        ERROR.append("Scheduled health check overdue")
    elif runs[0]["conclusion"] != "success":
        # The health job itself reports the error. A circular failure here would
        # prevent either job from recovering after the original issue is fixed.
        WARN.append("Latest scheduled health check did not pass")


def workflow(name):
    endpoint="/actions/workflows/"+name+".yml"
    job=api(REPO,endpoint)
    if job.get("path")!=".github/workflows/"+name+".yml" or job.get("state")!="active":
        raise ValueError("workflow disabled or moved: "+name)
    return endpoint,job["id"]


def receipts(name,event=None,commit=None):
    endpoint,identity=workflow(name)
    query="?branch=main&per_page=30"
    if event:query+="&event="+event
    if commit:
        if not re.fullmatch("[0-9a-f]{40}",commit):raise ValueError("invalid commit")
        query+="&head_sha="+commit
    runs=api(REPO,endpoint+"/runs"+query)["workflow_runs"]
    events={"schedule","workflow_dispatch"}
    if name=="verify":events.add("push")
    return [r for r in runs if r["workflow_id"]==identity and r["head_branch"]=="main" and
            r["event"] in events and r.get("path")==".github/workflows/"+name+".yml" and
            (r.get("head_repository") or {}).get("full_name")==REPO and
            re.fullmatch("[0-9a-f]{40}",r["head_sha"]) and
            (not event or r["event"]==event) and (not commit or r["head_sha"]==commit)]


def has_receipt(run,step):
    if run["status"]!="completed" or run["conclusion"]!="success":return False
    jobs=api(REPO,"/actions/runs/"+str(run["id"])+"/jobs?filter=latest&per_page=100")["jobs"]
    required={step}
    if step=="Validate fixed and live data":
        required.add("Confirm no uncommitted output")
    for job in jobs:
        if (job["conclusion"]!="success" or job["run_id"]!=run["id"] or
                job["head_sha"]!=run["head_sha"] or job["run_attempt"]!=run["run_attempt"]):
            continue
        if required<={s["name"] for s in job["steps"] if s["conclusion"]=="success"}:
            return True
    return False


def workflow_age(name,event=None,commit=None):
    expected={"verify":"Validate fixed and live data", "sync-rules":"Record verified sync outcome",
              "health":"Read back 3.1 distribution"}[name]
    for r in receipts(name,event,commit):
        if r["status"]=="completed" and has_receipt(r,expected):
            age=NOW-datetime.fromisoformat(r["created_at"])
            if age<timedelta(minutes=-5):raise ValueError("future verification receipt")
            return age
    return timedelta.max


def schedule_health():
    for name,soft,hard in [("sync-rules",12,28),("verify",36,52)]:
        try:
            age=workflow_age(name,"schedule")
            any_age=workflow_age(name)
            if age>timedelta(hours=hard):
                ERROR.append("Missing successful scheduled receipt: "+name)
            elif age>timedelta(hours=soft):
                WARN.append("Scheduled verification delayed: "+name)
            if any_age>timedelta(hours=soft):
                WARN.append("No recent verified run of any type: "+name)
        except (OSError,KeyError,ValueError):
            ERROR.append("Schedule status unknown: "+name)


def should_recover():
    repo=api(REPO,"")
    if repo["full_name"]!=REPO or repo["archived"] or repo["default_branch"]!="main":
        raise ValueError("repository identity or branch changed")
    items=receipts("sync-rules")
    if not items or any(r["status"]!="completed" for r in items):return False
    for i,r in enumerate(items):
        dispatched=r["event"]=="workflow_dispatch"
        # Never retry a dispatch by itself. A verified recovery followed
        # by a fresh scheduled failure is a different incident.
        if dispatched and not i:return False
        if has_receipt(r,"Record verified sync outcome"):
            age=NOW-datetime.fromisoformat(r["created_at"])
            if age<timedelta(minutes=-5):raise ValueError("future verification receipt")
            return age>=timedelta(hours=18)
        if dispatched:return False
    return False


def retry_candidate():
    with open(os.environ["GITHUB_OUTPUT"],"a",encoding="utf-8") as f:print("rebuild=true",file=f)
    raise ValueError("stale base or expired artifact, regenerate from current main")


def publish_gate():
    if os.environ["GITHUB_REPOSITORY"]!=REPO or os.environ["GITHUB_REF"]!="refs/heads/main":
        raise ValueError("unexpected publishing environment")
    repo=api(REPO,"")
    if repo["full_name"]!=REPO or repo["archived"] or repo["default_branch"]!="main":
        raise ValueError("repository not available for synchronization")
    ident=os.environ["ART_ID"]
    if not ident.isdigit() or not re.fullmatch(r"[0-9a-f]{64}",os.environ["PATCH_DIGEST"]):
        raise ValueError("missing immutable artifact identity")
    try:
        a=api(REPO,"/actions/artifacts/"+ident)
    except urllib.error.HTTPError as e:
        if e.code==404:retry_candidate()
        raise
    if a["expired"]:retry_candidate()
    run=os.environ["GITHUB_RUN_ID"]
    digest=os.environ["ART_DIGEST"].removeprefix("sha256:")
    if (not re.fullmatch("[0-9a-f]{64}",digest) or a["digest"]!="sha256:"+digest or
            a["name"]!="data-"+run+"-"+os.environ["ART_ATTEMPT"] or str(a["id"])!=ident or
            str(a["workflow_run"]["id"])!=run):
        raise ValueError("untrusted artifact")
    if api(REPO,"/commits/main")["sha"]!=os.environ["PATCH_BASE"]:retry_candidate()
    if (os.environ["GITHUB_SHA"]!=os.environ["PATCH_BASE"] or
            a["workflow_run"]["head_sha"]!=os.environ["PATCH_BASE"]):
        retry_candidate()
    if workflow_age("verify")>timedelta(hours=72):
        raise ValueError("live compatibility receipt missing or expired")
    recent=next((r for r in receipts("verify") if r["status"]=="completed"),None)
    if not recent or not has_receipt(recent,"Validate fixed and live data"):
        raise ValueError("latest compatibility check is not green")


def media_freshness(sources):
    # Track the actual file rather than unrelated activity in an upstream project.
    for name,source in sources.items():
        if not name.startswith("media-"):
            continue
        try:
            ref=urlsplit(source["url"])
            owner,repo,branch,filename=ref.path[1:].split("/",3)
            project=owner+"/"+repo
            if ref.hostname!="raw.githubusercontent.com" or project not in {"liandu2024/clash","blackmatrix7/ios_rule_script"}:
                raise ValueError("unapproved media project")
            recent=api(project,"/commits?sha="+quote(branch,safe="")+"&path="+quote(filename,safe="/")+"&per_page=1")
            stamp=datetime.fromisoformat(recent[0]["commit"]["committer"]["date"])
            if NOW-stamp>timedelta(days=365):
                WARN.append("No upstream file changes in a year: "+name+" since "+stamp.date().isoformat())
        except (OSError,ValueError,KeyError,IndexError):
            WARN.append("File change history unavailable: "+name)


def releases():
    for repo,version in {**BASELINES,MMWX:RENDERER}.items():
        try:
            latest=api(repo,"/commits/main")["sha"] if repo==MMWX else api(repo,"/releases/latest")["tag_name"]
            if latest!=version:
                WARN.append("Unverified new release, keep testing the pinned build: "+repo)
        except (OSError,ValueError,KeyError):
            ERROR.append("Release discovery unavailable: "+repo)


def main():
    if "--publish-gate" in sys.argv:
        return publish_gate()
    if "--release-gate" in sys.argv:
        if workflow_age("verify","push",os.environ["EXPECTED_SHA"])>timedelta(hours=72):
            raise ValueError("no successful verification of this release")
        return
    if "--recovery" in sys.argv:
        if should_recover():
            with open(os.environ["GITHUB_OUTPUT"],"a",encoding="utf8") as f:print("due=true",file=f)
        return
    if "--watch-health" in sys.argv:
        watch_health()
        if workflow_age("health","schedule")>timedelta(hours=52):
            WARN.append("No confirmed 3.1 health check")
    else:
        head=api(REPO,"/commits/main")
        requested=os.getenv("EXPECTED_SHA",head["sha"])
        if requested!=head["sha"]:
            if not re.fullmatch("[0-9a-f]{40}",requested):raise ValueError("invalid commit")
            verify_snapshot(requested)
            ERROR.append("Separate main verification required after head change")
        age=NOW-datetime.fromisoformat(head["commit"]["committer"]["date"])
        check_branch(head["sha"],age>timedelta(minutes=15),"--strict" in sys.argv)
        if api(REPO,"/commits/main")["sha"]!=requested:
            raise ValueError("main changed during readback")
        if "--files-only" not in sys.argv:
            schedule_health()
            if "--external-status" in sys.argv:
                watch_health()
                if workflow_age("health","schedule")>timedelta(hours=52):
                    ERROR.append("No recent independent health receipt")
            releases()
            media_freshness(json.loads(load(RAW+head["sha"]+"/data/sources/index.json"))["sources"])
    for msg in WARN:
        print("::warning::"+msg)
    for msg in ERROR:
        print("::error::"+msg)
    if ERROR:
        sys.exit(1)


def report_status(path,send,unknown=False):
    """Keep one incident record on an independent host. Retry on failed delivery."""
    import tempfile
    if path.is_symlink():raise ValueError("use a private regular state file")
    previous=json.loads(path.read_bytes()) if path.exists() else {}
    if previous and previous.get("owner")!=REPO:raise ValueError("unknown state")
    level="unknown" if unknown else "error" if ERROR else "warning" if WARN else "ok"
    issues=sorted(set(ERROR+WARN))
    signature=sha(json.dumps([level,issues],ensure_ascii=True).encode())
    prior=previous.get("level")
    recovered=(prior in {"error","unknown"} and level in {"ok","warning"}) or (prior=="warning" and level=="ok")
    if signature!=previous.get("signature"):
        event={"repository":REPO,"level":level,"recovery":recovered,"issues":issues,
               "checked_at":NOW.isoformat(),"fingerprint":signature}
        send(event)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        new=Path(tmp)/"status"
        new.write_bytes(json.dumps(dict(owner=REPO,level=level,signature=signature,checked_at=NOW.isoformat())).encode())
        os.replace(new,path)


def post_status(event):
    target=urlsplit(os.environ["NEXT_RULES_ALERT_URL"])
    if target.scheme!="https" or not target.hostname or target.username or target.password or target.fragment:
        raise ValueError("use a private HTTPS webhook")
    connection=http.client.HTTPSConnection(target.hostname,target.port or 443,timeout=12)
    try:
        endpoint=(target.path or "/")+("?"+target.query if target.query else "")
        connection.request("POST",endpoint,body=json.dumps(event).encode(),
                           headers={"Content-Type":"application/json","User-Agent":"Next-Rules-monitor/3"})
        if not 200<=connection.getresponse().status<300:raise ValueError("notification not acknowledged")
    finally:
        connection.close()


def external(path):
    unknown=False
    try:
        main()
    except SystemExit as exc:
        if not ERROR or exc.code!=1:raise
    except Exception:
        unknown=True
        ERROR.append("Unable to verify current distribution or schedule")
    try:
        report_status(path,post_status,unknown)
    except Exception:
        raise SystemExit("Independent notification or local state write failed") from None
    if ERROR:raise SystemExit(1)


if __name__=="__main__":
    if "--external-status" in sys.argv:
        if len(sys.argv)!=3 or sys.argv[1]!="--external-status":
            raise SystemExit("Use --external-status PATH on its own")
        external(Path(sys.argv[2]))
    else:
        main()
