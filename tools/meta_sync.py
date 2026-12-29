"""Build service lists from one immutable MetaCubeX snapshot. Never import executable code."""
from __future__ import annotations

import hashlib
import io
import ipaddress
import json
from pathlib import Path
import re
import tarfile

ROOT = Path(__file__).resolve().parents[1]
META = "MetaCubeX/meta-rules-dat"
TELEGRAM = "https://core.telegram.org/resources/cidr.txt"
RAW = "https://raw.githubusercontent.com/JJorigin/next-rules/main/"
INDEX = "rules/meta/manifest.json"
AI_TAGS = "openai anthropic google-gemini cursor github-copilot perplexity poe windsurf elevenlabs".split()
SOFTWARE = {
    "steam": ("steampowered.com", "steamcommunity.com", "steamusercontent.com", "steamstatic.com", "steam-chat.com", "steam-api.com", "steamserver.net", "steamconnecttest.com", "s.team"),
    "discord": ("discord.com", "discord.gg", "discordapp.com", "discordapp.net", "discordcdn.com", "discord.media", "discordstatus.com", "dis.gd"),
    "epicgames": ("epicgames.com", "epicgames.dev", "epicgamescdn.com"),
    "whatsapp": ("whatsapp.com", "whatsapp.net", "wa.me"),
}
WATCHED = ("google.com", "youtube.com", "openai.com", "claude.ai", "chatgpt.com", "telegram.org",
           "login.microsoftonline.com", "netflix.com", "binance.com", "accounts.google.com", "github.com",
           "paypal.com", "stripe.com", "icloud.com", "microsoft.com", "googleapis.com")
DOMESTIC = ("baidu.com", "qq.com", "alipay.com", "taobao.com", "jd.com", "mi.com", "bilibili.com",
            "deepseek.com", "kimi.com", "doubao.com", "weixin.qq.com", "163.com", "gov.cn", "sina.cn")
DANGEROUS = {"co.uk", "co.jp", "com.cn", "net.cn", "org.cn", "gov.cn", "com.tw", "com.hk", "com.au",
             "amazonaws.com", "cloudfront.net", "azurewebsites.net", "appspot.com", "vercel.app", "pages.dev",
             "github.io", "workers.dev", "myqcloud.com", "volces.com", "aliyuncs.com", "googleusercontent.com",
             "cloudflare.com", "akamaized.net", "googleapis.com", "run.app", "s3.amazonaws.com", "azure.com"}
HOST = re.compile(r"[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9_])?(?:\.[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9_])?)*")
NET = ipaddress.ip_network


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()


def domains(rows):
    if not rows:
        raise ValueError("empty domain group")
    for row in rows:
        host = row.removeprefix("+.")
        if len(host) > 253 or not HOST.fullmatch(host) or host.rsplit(".", 1)[-1].isdigit():
            raise ValueError("invalid domain or unsupported rule type")
    return set(rows)


def parent(host, base):
    return host == base or host.endswith("." + base)


def covered(host, rules, suffix=False):
    labels = host.split(".")
    return (not suffix and host in rules) or any("+."+".".join(labels[i:]) in rules for i in range(len(labels)))


def networks(rows):
    raw = [NET(s) for s in rows]
    if not raw or any(n.prefixlen == 0 or n.is_multicast or n.is_loopback or n.is_unspecified for n in raw):
        raise ValueError("missing or unsafe network list")
    return [ip for v in (4, 6) for ip in ipaddress.collapse_addresses(n for n in raw if n.version == v)]


def overlap(first, second):
    # Both sides are canonical, sorted and disjoint internally.
    i = j = 0
    while i < len(first) and j < len(second):
        a, b = first[i], second[j]
        if a.version == b.version and a.overlaps(b):
            yield str(a if a.prefixlen >= b.prefixlen else b)
        if (a.version, int(a.broadcast_address)) < (b.version, int(b.broadcast_address)):
            i += 1
        else:
            j += 1


def schema():
    catalog = json.loads((ROOT/"v2/data/media-platforms.json").read_bytes())
    media = lambda group: [item["geosite"] for item in catalog[group] if "geosite" in item]
    return {
        "cn": ["cn", "apple-cn", "microsoft@cn", "steam@cn"],
        "ads": ["category-ads-all"], "youtube": ["youtube"], "google": ["google"],
        "microsoft": ["microsoft"], "apple": ["apple"], "telegram": ["telegram"],
        "media-global": media("global"), "media-apac": media("apac"),
        "software": list(SOFTWARE), "crypto": ["category-cryptocurrency"],
        "ai": ["category-ai-!cn", "envato", "liveperson"], "ai-native": AI_TAGS,
        "cn-ip": ["cn"], "google-ip": ["google"], "netflix-ip": ["netflix"], "telegram-ip": ["telegram"],
    }


def source_paths(groups):
    return {("geo/geoip/" if key.endswith("-ip") else "geo/geosite/")+tag+".list"
            for key, tags in groups.items() for tag in tags}


def extract(blob, wanted):
    output = {}
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r|gz") as archive:
        for i, member in enumerate(archive):
            if i > 300000 or member.offset_data + member.size > 512*1024**2:
                raise ValueError("oversized metadata archive")
            path = member.name.partition("/")[2]
            if path in wanted:
                if not member.isfile() or path in output or not 0 < member.size <= 4*1024**2:
                    raise ValueError("invalid metadata member")
                output[path] = archive.extractfile(member).read()
    return output


def project(name, tags, sources, official):
    ip = name.endswith("-ip")
    base = "geo/geoip/" if ip else "geo/geosite/"
    src = {tag: sources[base+tag+".list"].decode("utf-8-sig").splitlines() for tag in tags}
    if ip:
        result = networks(src[tags[0]])
        if name == "telegram-ip":
            addresses = networks(official.decode("utf-8-sig").split())
            if not all(n.is_global and n.prefixlen >= (16 if n.version == 4 else 28)
                       and any(n.version == g.version and n.subnet_of(g) for g in result) for n in addresses):
                raise ValueError("unconfirmed Telegram ranges")
            if {n.version for n in addresses} != {4, 6}:
                raise ValueError("missing Telegram address family")
            result = addresses
        return list(map(str, result))
    items = {tag: domains(lines) for tag, lines in src.items()}
    if name == "software":
        return sorted({row for tag, labels in SOFTWARE.items() for row in items[tag]
                       if any(parent(row.removeprefix("+."), h) for h in labels)})
    if name == "ai":
        excluded = items["envato"] | items["liveperson"]
        return sorted(r for r in items["category-ai-!cn"] if not covered(r.removeprefix("+."), excluded))
    return sorted(set.union(*items.values()))


def validate_delta(name, old, rows):
    if not rows or len(rows) != len(set(rows)):
        raise ValueError("empty or duplicate classification")
    before, after = set(old), set(rows)
    plus, minus = after - before, before - after
    if not old:
        raise ValueError("untrusted empty baseline")
    if len(plus) > max(4, len(old)//5) or len(minus) > max(1, len(old)//10) or len(rows)*10 < len(old)*7:
        raise ValueError("classification changed too much")
    if name.endswith("-ip"):
        for family in (4, 6):
            size = lambda s: sum(n.num_addresses for n in map(NET, s) if n.version == family)
            a, b = size(before), size(after)
            if a and (b*10 < a*7 or b*10 > a*14):
                raise ValueError("network coverage shifted")
            if not a and b:
                raise ValueError("new address family")
        for net in map(NET, plus):
            if net.prefixlen < (8 if net.version == 4 else 16) or not net.is_global:
                raise ValueError("unexpected network scope")
    else:
        domains(rows)
        for row in plus:
            h = row.removeprefix("+.")
            if "." not in h or h in DANGEROUS:
                raise ValueError("new public or shared suffix")
        for host in WATCHED + DOMESTIC:
            if covered(host, before) != covered(host, after):
                raise ValueError("changed protected classification")
        if any(covered(h, plus) for h in WATCHED + DOMESTIC):
            raise ValueError("reclassification of protected domain")
        if name == "software" and any(not any(parent(r.removeprefix("+."), root) for values in SOFTWARE.values() for root in values) for r in rows):
            raise ValueError("unexpected software scope")


def read_state():
    meta = json.loads((ROOT/INDEX).read_bytes())
    if set(meta["groups"]) != set(schema()):
        raise ValueError("incomplete classification manifest")
    rows = {}
    for name, m in meta["groups"].items():
        path = "rules/meta/"+name+".txt"
        body = (ROOT/path).read_bytes()
        if m["sha256"] != digest(body) or m["path"] != path or not re.fullmatch("[0-9a-f]{40}",m["commit"]):
            raise ValueError("untrusted local classification: "+name)
        rows[name] = body.decode().splitlines()
        if m["count"] != len(rows[name]):
            raise ValueError("invalid local count")
        validate_delta(name, rows[name], rows[name])
    return rows, meta


def guard_cross(name, prev, data, protected_ai):
    if name.endswith("-ip"):
        if name != "cn-ip" and list(overlap(networks(prev["cn-ip"]), networks(data))) != list(
                overlap(networks(prev["cn-ip"]), networks(prev[name]))):
            raise ValueError("changed overlap with domestic networks")
        return
    additions = set(data) - set(prev[name])
    if not additions:
        return
    # A feed may not move a known foreign service to DIRECT or silently absorb a domestic service.
    zone = set(prev["cn"])
    if name in {"cn","ads","ai-native","ai","crypto","software"}:
        protected = set().union(*(v for k,v in prev.items() if k not in {name,"cn","ads"} and not k.endswith("-ip")))
        if name in {"cn","ads"}:
            protected.update(protected_ai)
        if name in {"ai","ai-native"}:
            protected.difference_update(set(prev["ai"]) | set(prev["ai-native"]))
    else:
        protected = set()
    for row in additions:
        host = row.removeprefix("+.")
        if name != "cn" and (covered(host,zone) or any(parent(host,d) for d in DOMESTIC)):
            raise ValueError("new domestic overlap")
        if covered(host,protected) or any(parent(host,d) for d in WATCHED) and name in {"cn","ads","crypto","software"}:
            raise ValueError("conflicting classification")
    if any(covered(row.removeprefix("+."),additions) for row in protected):
        raise ValueError("new parent absorbs protected hostname")


def candidate(prev, meta, commit, sources, official, status, protected_ai=(), voice=()):
    groups = schema()
    items = dict(prev)
    info = dict(meta["groups"])
    for name, tags in groups.items():
        try:
            data = project(name, tags, sources, official)
            validate_delta(name, prev[name], data)
            guard_cross(name, prev, data, protected_ai)
            if name == "cn-ip" and voice and list(overlap(networks(data),networks(voice))):
                raise ValueError("domestic network overlaps voice")
            if data != prev[name]:
                items[name] = data
                info[name] = record(name, data, commit, sources, official)
            status["meta-"+name] = "updated" if data != prev[name] else "checked"
        except (ValueError, KeyError, UnicodeError) as exc:
            status["meta-"+name] = "held:"+type(exc).__name__
    return items, {"schema": 1, "groups": info}


def record(name, data, commit, sources, official):
    files = source_paths({name:schema()[name]})
    return {"path":"rules/meta/"+name+".txt", "commit":commit, "count":len(data),
            "sha256":digest(lines(data)), "inputs":{f:digest(sources[f]) for f in sorted(files)},
            **({"official":TELEGRAM, "official_sha256":digest(official)} if name=="telegram-ip" else {})}


def lines(data):
    return ("\n".join(data)+"\n").encode()


def outputs(rows, meta):
    return {INDEX: encode(meta), **{meta["groups"][name]["path"]:lines(data) for name,data in rows.items()}}


def seeds(views, active):
    # Only dedicated native AI classes can safely replace a startup entry before the domestic rule.
    # Keep exact vs suffix semantics, and retain all overlaps even when both databases know a host.
    native, cn = set(views["ai-native"]), set(views["cn"])
    # Old clients do not necessarily have a newly added native category entry yet.
    # Only shrink the tested exemption list automatically. New services keep a cold-start seed.
    tested = set(json.loads((ROOT/"v2/data/ai-native.json").read_bytes()))
    return [row for row in active if row in tested and (lambda kind,h:
            covered(h,native,kind=="DOMAIN-SUFFIX") and not covered(h,cn))(*row.split(",",1))]
