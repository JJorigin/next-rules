"""Verify distribution against an independently trusted checkout. Never touch a running profile."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import tempfile
import os

import health

ROOT=Path(__file__).resolve().parents[1]


def catalog():
    return health.distribution(json.loads((ROOT/"rules/manifest.json").read_bytes()),
                               (ROOT/"next-rules.yaml").read_bytes(),(ROOT/"next-rules.js").read_bytes())


def filename(key,item):
    return key+Path(item["path"]).suffix


def matches(data,item):
    return len(data)==item["bytes"] and health.sha(data)==item["sha256"]


def collect(files,mode="local",folder=None):
    def probe(pair):
        key,item=pair
        try:
            if mode=="cdn":
                data=health.load(item["url"])
            elif mode=="cache":
                file=folder/filename(key,item)
                if file.is_symlink() or not file.is_file() or file.stat().st_size!=item["bytes"]:
                    return key,None
                data=file.read_bytes()
            elif mode=="local":
                data=(ROOT/item["path"]).read_bytes()
            else:
                raise ValueError("unknown collection mode")
            return key,data if matches(data,item) else None
        except (OSError,ValueError):
            return key,None
    with ThreadPoolExecutor(max_workers=5) as pool:
        checked=dict(pool.map(probe,files.items()))
    bad=sorted(k for k,v in checked.items() if v is None)
    if bad:
        raise ValueError("Not ready. Missing or mismatched providers: "+", ".join(bad))
    return checked


def stage(files,destination):
    if destination.exists() or destination.is_symlink():
        raise FileExistsError("Output must be a new staging directory")
    checked=collect(files)
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        base=Path(temp)/"bundle"
        folder=base/"providers/next-rules"
        folder.mkdir(parents=True)
        for k,item in files.items():
            (folder/filename(k,item)).write_bytes(checked[k])
        for name in PROOF:
            target=base/name
            target.parent.mkdir(exist_ok=True,parents=True)
            target.write_bytes((ROOT/name).read_bytes())
        check_bundle(base.absolute(),files)
        if destination.exists() or destination.is_symlink():
            raise FileExistsError("Staging destination already present")
        os.rename(base,destination)



def compare_merge(before,after):
    """Check dependencies without printing DNS servers, nodes or subscription data."""
    import re
    def refs(value):
        if isinstance(value,dict):
            for k,v in value.items():
                yield from refs(k)
                yield from refs(v)
        elif isinstance(value,list):
            for v in value:yield from refs(v)
        elif isinstance(value,str):
            for match in re.finditer(r"\brule-set:\s*([^#;]+)",value,re.I):
                yield from (k.strip() for k in match.group(1).split(",") if k.strip())
            yield from re.findall(r"\bRULE-SET,\s*([^,\s)]+)",value,re.I)
    for field in ("dns","tun","ipv6","hosts","sub-rules"):
        if before.get(field)!=after.get(field):
            raise ValueError("profile settings changed")
    orig=before.get("rule-providers") or {}
    actual=after.get("rule-providers") or {}
    normalized=lambda x:os.path.normpath(x.replace("\\","/")).replace("\\","/").casefold()
    for key in set(refs([before.get(f) for f in ("dns","tun","sub-rules")])):
        if key not in orig or actual.get(key)!=orig[key]:raise ValueError("missing or reassigned dependency")
        filename=orig[key].get("path")
        if filename and any(k!=key and x.get("path") and normalized(x["path"])==normalized(filename)
                            for k,x in actual.items()):
            raise ValueError("shared dependency cache path")
    def groups(profile):
        rows=profile.get("proxy-groups",[])
        mapping={item["name"]:item for item in rows}
        if len(mapping)!=len(rows):raise ValueError("duplicate proxy groups")
        return mapping
    old,new=groups(before),groups(after)
    seen=set()
    def validate_chain(target):
        if not isinstance(target,str) or target in seen:return
        seen.add(target)
        if target in old or target in new:
            if target not in old or old[target]!=new.get(target):
                raise ValueError("proxy chain changed")
            for option in old[target].get("proxies",[]):validate_chain(option)
    def validate_dns(value):
        if isinstance(value,dict):
            for item in value.values():validate_dns(item)
        elif isinstance(value,list):
            for item in value:validate_dns(item)
        elif isinstance(value,str) and "#" in value:
            from urllib.parse import unquote
            for param in value.split("#",1)[1].split("&"):
                validate_chain(unquote(param))
    validate_dns(before.get("dns"))
    for node in before.get("proxies",[]):validate_chain(node.get("dialer-proxy"))
    for source in (before.get("proxy-providers") or {}).values():
        validate_chain(source.get("proxy"))
        validate_chain((source.get("override") or {}).get("dialer-proxy"))
    for key,item in orig.items():
        target=item.get("proxy")
        if key in actual:validate_chain(target)
    if not after.get("proxies") and not after.get("proxy-providers"):
        raise ValueError("no subscription nodes")
    for key in ("proxies","proxy-providers"):
        if (before.get(key) or None)!=(after.get(key) or None):
            raise ValueError("subscription node sources changed")


def check_groups(fragment,after):
    """Accept the shipped template and the two explicit node expansions."""
    import re
    groups={x["name"]:x for x in after["proxy-groups"]}
    if len(groups)!=len(after["proxy-groups"]):
        raise ValueError("duplicate selector")
    nodes=after.get("proxies") or []
    providers=list(after.get("proxy-providers") or {})
    names=[n["name"] for n in nodes]
    if (len(set(names))!=len(names) or any(not isinstance(n,str) or not n.strip() for n in names)
            or set(names).intersection(groups.keys() | {"DIRECT","PASS","REJECT","REJECT-DROP","GLOBAL"})):
        raise ValueError("ambiguous node name")
    base=fragment["proxy-groups"]
    auto=next(g for g in base if g["type"]=="url-test")
    excluded=re.compile(auto["exclude-filter"])
    blocked=set(auto["exclude-type"].lower().split("|"))
    usable=[n["name"] for n in nodes if n["type"].lower() not in blocked and not excluded.search(n["name"])]
    if not usable and not providers:
        raise ValueError("no selectable nodes")
    # One consistent representation per subscription. A selector pointing only
    # at the automatic group can hide a failed panel expansion.
    styles={"template","expanded","script"}
    for expected in base:
        g=groups.get(expected["name"])
        if not g:raise ValueError("missing selector")
        if not expected.get("include-all"):
            if g!=expected:raise ValueError("changed fixed group")
            continue
        if g!=expected:styles.discard("template")
        manual={k:v for k,v in expected.items() if k!="include-all"}
        prefix=manual.pop("proxies",[])
        expanded={k:v for k,v in manual.items() if k not in {"exclude-type","exclude-filter"}}
        expanded["proxies"]=prefix+usable
        if g!=expanded or providers:styles.discard("expanded")
        if providers:manual["use"]=providers
        entries=[x for x in prefix if x!="REJECT"]+usable
        if entries:manual["proxies"]=entries
        if g!=manual:styles.discard("script")
    if not styles:raise ValueError("changed selector policy or missing nodes")


def check_delivery(original,rendered):
    import yaml
    try:
        class Unique(yaml.SafeLoader):
            def construct_mapping(self,node,deep=False):
                names=[self.construct_object(k,deep=deep) for k,_ in node.value
                       if k.tag!="tag:yaml.org,2002:merge"]
                if len(set(names))!=len(names):raise ValueError("duplicate key")
                return super().construct_mapping(node,deep)
        before,after=[yaml.load(path.read_bytes(),Loader=Unique) for path in (original,rendered)]
        compare_merge(before,after)
        fragment=yaml.safe_load((ROOT/"next-rules.yaml").read_bytes())
        if any((after.get("rule-providers") or {}).get(k)!=item for k,item in fragment["rule-providers"].items()):
            raise ValueError("rule provider set modified")
        if after["rules"]!=fragment["rules"]:raise ValueError("routing changed")
        for name,item in after.get("rule-providers",{}).items():
            if name in fragment["rule-providers"] or not item.get("path"):continue
            path=os.path.normpath(item["path"].replace("\\","/")).casefold()
            if any(path==os.path.normpath(r["path"]).casefold() for r in fragment["rule-providers"].values()):
                raise ValueError("cache path collision")
        check_groups(fragment,after)
    except Exception:
        raise SystemExit("STOP. Check DNS bindings, cache paths, data sources, groups, nodes and routes before rollout.") from None
    print("Subscription settings and provider bindings match. Check actual routes separately.")

# This is an opt-in gate for a deployment tool, not a live client controller.
# Only copy public artifacts. Never save node credentials, API responses or logs.
PROOF=("next-rules.yaml","next-rules.js","rules/manifest.json","data/state/verified.json")
POINTER="current-next-rules.json"


def identity():
    return {p:health.sha((ROOT/p).read_bytes()) for p in PROOF}


def check_bundle(base,files):
    if base.is_symlink() or base.resolve()!=base.absolute():
        raise ValueError("unsafe bundle path")
    folder=base/"providers/next-rules"
    if folder.resolve()!=folder or any(x.is_symlink() for x in (folder,folder.parent)):
        raise ValueError("unsafe cache directory")
    collect(files,"cache",folder)
    expected=identity()
    proof=json.loads((ROOT/PROOF[-1]).read_bytes())
    if proof["schema"]!=2 or any(proof["inputs"].get(k)!=expected[k] for k in PROOF[:-1]):
        raise ValueError("stale generation receipt")
    if any(proof["artifacts"][r["path"]]["sha256"]!=r["sha256"] for r in files.values()):
        raise ValueError("unconfirmed provider manifest")
    for name,digest in expected.items():
        path=base/name
        if path.resolve()!=path or path.is_symlink() or health.sha(path.read_bytes())!=digest:
            raise ValueError("unverified bundle component: "+name)
    return expected


def runtime_check(files,query):
    import yaml
    cfg=yaml.safe_load((ROOT/"next-rules.yaml").read_bytes())
    if query("/configs")["mode"].lower()!="rule":
        raise ValueError("core not in rule mode")
    active=query("/providers/rules")["providers"]
    for key,item in files.items():
        if active.get("next-rules-"+key,{}).get("ruleCount")!=item["count"]:
            raise ValueError("runtime provider mismatch: "+key)
    runtime=query("/rules")["rules"]
    if len(runtime)!=len(cfg["rules"]):
        raise ValueError("unexpected rule count")
    for idx,(raw,actual) in enumerate(zip(cfg["rules"],runtime)):
        body,proxy=raw.replace(",no-resolve","").rsplit(",",1)
        kind,_,payload=body.partition(",")
        kind={"RULE-SET":"RuleSet","AND":"AND","MATCH":"Match"}[kind]
        payload=payload.replace("RULE-SET,","RuleSet,").replace("NETWORK,UDP","Network,udp").replace("),(",") && (")
        if (actual.get("index")!=idx or actual.get("type")!=kind or actual.get("payload")!=payload
                or actual.get("proxy")!=proxy or (actual.get("extra") or {}).get("disabled",False)):
            raise ValueError("unexpected routing instruction at index "+str(idx))
    proxies=query("/proxies")["proxies"]
    def outbound(name):
        visited=set()
        while name in proxies and name not in visited:
            visited.add(name)
            node=proxies[name]
            kind=node["type"].lower()
            if kind in {"direct","pass","reject","rejectdrop","compatible","dns"}:
                return False
            if "all" not in node:
                return bool(kind) and node.get("alive",True) and kind not in {"selector","urltest","fallback","loadbalance"}
            chosen=node.get("now")
            if not chosen or chosen not in node["all"]:return False
            name=chosen
        return False
    auto=next(g["name"] for g in cfg["proxy-groups"] if g["type"]=="url-test")
    automatic=proxies.get(auto,{})
    nodes=set(automatic.get("all",[]))
    if automatic.get("type")!="URLTest" or not nodes or not outbound(auto):
        raise ValueError("automatic group unavailable")
    if any(n not in proxies or "all" in proxies[n] or proxies[n]["type"].lower() in
           {"direct","pass","reject","rejectdrop","compatible","dns"} for n in nodes):
        raise ValueError("unexpected automatic group member")
    for g in cfg["proxy-groups"]:
        if not g.get("include-all") or g["type"]!="select":continue
        key=g["name"]
        group=proxies.get(key,{})
        choices=set(group.get("all",[]))
        required=nodes | (set(g["proxies"])-{"REJECT"})
        if group.get("type")!="Selector" or not outbound(key) or not required<=choices:
            raise ValueError("no usable selection or missing proxy for "+key)
        if key==cfg["proxy-groups"][0]["name"] and "DIRECT" in choices:
            raise ValueError("direct fallback in default selector")


def controller(port):
    import http.client
    secret=os.environ.get("NEXT_RULES_PROBE_SECRET","")
    if not secret or not 1024<=port<=65535:
        raise ValueError("use an authenticated, isolated loopback controller")
    def query(path):
        request=http.client.HTTPConnection("127.0.0.1",port,timeout=5)
        try:
            request.request("GET",path,headers={"Authorization":"Bearer "+secret})
            response=request.getresponse()
            if response.status!=200:raise ValueError("inspection failed")
            data=response.read(8*1024**2)
            if len(data)>=8*1024**2:raise ValueError("oversized inspection result")
            return json.loads(data)
        finally:
            request.close()
    return query


def approved_path(store,proof):
    if not store.is_dir() or store.is_symlink() or store.resolve()!=store.absolute():
        raise ValueError("use an existing, separate deployment directory")
    return store/("verified-"+health.sha(json.dumps(proof,sort_keys=True).encode()))


def activate(files,base,store,query):
    # The pointer is the only commit point. The previous generation remains
    # intact, even when a copy, a later inspection or the final rename fails.
    proof=check_bundle(base,files)
    dest=approved_path(store,proof)
    current=store/POINTER
    if base==dest or store==base or base in store.parents or current.is_symlink():
        raise ValueError("use separate working and approved directories")
    if current.exists():
        prior=json.loads(current.read_bytes())
        if prior.get("owner")!="next-rules" or prior.get("schema")!=1:raise ValueError("unknown pointer")
    runtime_check(files,query)
    if not dest.exists():stage(files,dest)
    if check_bundle(dest,files)!=proof or check_bundle(base,files)!=proof:
        raise ValueError("concurrent source change")
    data={"owner":"next-rules","schema":1,"folder":dest.name,"digests":proof}
    with tempfile.TemporaryDirectory(dir=store) as tmp:
        path=Path(tmp)/"pointer"
        path.write_text(json.dumps(data,sort_keys=True)+"\n",encoding="utf8")
        os.replace(path,current)


def check_active(files,store):
    proof=identity()
    dest=approved_path(store,proof)
    path=store/POINTER
    if path.is_symlink() or json.loads(path.read_bytes())!={"owner":"next-rules","schema":1,"folder":dest.name,"digests":proof}:
        raise ValueError("unexpected managed selection")
    if check_bundle(dest,files)!=proof:raise ValueError("inconsistent managed selection")
    return dest


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument("--check-cdn",action="store_true",help="Test actual CDN URLs after staging the public data")
    modes.add_argument("--check-cache",type=Path,help="Check the directory containing provider files")
    modes.add_argument("--prepare-cache",type=Path,help="Export to a new isolated directory, never a live client")
    modes.add_argument("--check-merge",type=Path,nargs=2,metavar=("BEFORE","AFTER"))
    modes.add_argument("--activate-cache",nargs=3,metavar=("STAGE","STORE","PORT"),
                       help="Admit a verified generation for an external deployment tool")
    modes.add_argument("--check-active",type=Path,help="Verify the selected managed generation")
    args=parser.parse_args()
    if args.check_merge:
        check_delivery(*args.check_merge)
        raise SystemExit(0)
    files=catalog()
    if args.activate_cache:
        work,store,port=args.activate_cache
        activate(files,Path(work).absolute(),Path(store).absolute(),controller(int(port)))
        print("Managed bundle approved. No running client has been modified.")
        raise SystemExit(0)
    if args.check_active:
        print(check_active(files,args.check_active.absolute()))
        raise SystemExit(0)
    if args.prepare_cache:
        stage(files,args.prepare_cache)
    elif args.check_cdn:
        collect(files,"cdn")
    elif args.check_cache:
        collect(files,"cache",args.check_cache)
    else:
        collect(files)
    print("Content verified:",len(files),"providers. Runtime and selected routes require a separate check.")
