"""Build service lists from one immutable MetaCubeX snapshot. Never import executable code."""
from __future__ import annotations

from bisect import bisect_left
import hashlib
import io
import ipaddress
import json
from pathlib import Path
import re
import tarfile

import boundaries as boundary

ROOT = Path(__file__).resolve().parents[1]
META = "MetaCubeX/meta-rules-dat"
TELEGRAM = "https://core.telegram.org/resources/cidr.txt"
LOCATIONS={'cn': 'rules/sets/meta/cn.txt', 'ads': 'rules/sets/meta/ads.txt', 'youtube': 'rules/sets/meta/youtube.txt', 'google': 'rules/sets/meta/google.txt', 'microsoft': 'rules/sets/meta/microsoft.txt', 'apple': 'rules/sets/meta/apple.txt', 'telegram': 'rules/sets/meta/telegram.txt', 'media-global': 'rules/sets/meta/media-global.txt', 'media-apac': 'rules/sets/meta/media-apac.txt', 'software': 'rules/sets/meta/software.txt', 'crypto': 'data/meta/crypto.txt', 'ai': 'rules/sets/meta/ai.txt', 'ai-native': 'rules/sets/meta/ai-native.txt', 'cn-ip': 'rules/sets/meta/cn-ip.txt', 'google-ip': 'rules/sets/meta/google-ip.txt', 'netflix-ip': 'rules/sets/meta/netflix-ip.txt', 'telegram-ip': 'rules/sets/meta/telegram-ip.txt', 'apac-priority': 'rules/sets/meta/apac-priority.txt', 'cn-priority': 'rules/sets/meta/cn-priority.txt', 'stun': 'rules/sets/meta/stun.txt', 'telegram-service-ip': 'rules/sets/meta/telegram-service-ip.txt'}
INDEX = "data/meta/manifest.json"
CONTROL = json.loads((ROOT/"config/sources.json").read_bytes())
CN_PAIR = CONTROL["cn_pair"]
# This list nominates possible overlaps. It never grants a direct route.
CN_OVERLAP = "geo/geosite/category-cn-expat.list"
# Service tags nominate names only. The accepted CN view remains authoritative.
CN_SERVICES = frozenset("geo/geosite/"+tag+".list" for tag in CONTROL["cn_service_tags"])
AI_TAGS = "openai anthropic google-gemini cursor github-copilot perplexity poe windsurf elevenlabs".split()
SOFTWARE = {
    "steam": ("steampowered.com", "steamcommunity.com", "steamusercontent.com", "steamstatic.com", "steam-chat.com", "steam-api.com", "steamserver.net", "steamconnecttest.com", "s.team"),
    "discord": ("discord.com", "discord.gg", "discordapp.com", "discordapp.net", "discordcdn.com", "discord.media", "discordstatus.com", "dis.gd"),
    "epicgames": ("epicgames.com", "epicgames.dev", "epicgamescdn.com"),
    "whatsapp": ("whatsapp.com", "whatsapp.net", "wa.me"),
}
WATCHED = ("google.com", "youtube.com", "openai.com", "claude.ai", "chatgpt.com", "telegram.org",
           "login.microsoftonline.com", "netflix.com", "binance.com", "accounts.google.com", "github.com",
           "paypal.com", "stripe.com", "icloud.com", "microsoft.com", "googleapis.com", "apple.com",
           "tiktok.com", "tiktokcdn.com", "tiktokv.com")
DOMESTIC = ("iqiyi.com", "baidu.com", "qq.com", "alipay.com", "taobao.com", "jd.com", "mi.com", "bilibili.com",
            "deepseek.com", "kimi.com", "doubao.com", "weixin.qq.com", "163.com", "gov.cn", "sina.cn")
CN_ROOTS = frozenset({"+.cn", "+.xn--fiqs8s", "+.xn--fiqz9s"})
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


def canonical(host):
    if not isinstance(host,str) or host.startswith(".") or host.endswith(".."):
        raise ValueError("invalid host")
    labels=host.removesuffix(".").lower().split(".")
    return ".".join(label.encode("idna").decode("ascii") for label in labels)


def domains(rows):
    if not rows:
        raise ValueError("empty domain group")
    clean=set()
    for row in rows:
        host = row.removeprefix("+.")
        if not host.isascii() or host!=host.lower() or host.endswith("."):
            host=canonical(host)
        clean.add(("+." if row.startswith("+.") else "")+host)
        if len(host) > 253 or not HOST.fullmatch(host) or host.rsplit(".", 1)[-1].isdigit():
            raise ValueError("invalid domain or unsupported rule type")
    return clean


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
    catalog = json.loads((ROOT/"config/media-platforms.json").read_bytes())
    media = lambda group: [item["geosite"] for item in catalog[group] if "geosite" in item]
    return {
        "cn": ["cn", "apple-cn", "microsoft@cn", "steam@cn"],
        "ads": ["category-ads-all"], "youtube": ["youtube"], "google": ["google"],
        "microsoft": ["microsoft"], "apple": ["apple"], "telegram": ["telegram"],
        "media-global": media("global"), "media-apac": media("apac"),
        "apac-priority": [item["geosite"] for item in catalog["apac"] if item.get("beforeCN")],
        "cn-priority": ["apple-cn", "microsoft@cn", "steam@cn"],
        "stun": ["category-stun"], "telegram-service-ip": ["telegram"],
        "software": list(SOFTWARE), "crypto": ["category-cryptocurrency"],
        "ai": ["category-ai-!cn", "envato", "liveperson"], "ai-native": AI_TAGS,
        "cn-ip": ["cn"], "google-ip": ["google"], "netflix-ip": ["netflix"], "telegram-ip": ["telegram"],
    }


PATTERN_GROUPS = ("cn", "ads", "google", "microsoft", "media-global", "media-apac", "ai-native")


def pattern_inputs():
    return {"geo/geosite/classical/"+tag+".list" for k in PATTERN_GROUPS for tag in schema()[k]}


# Keep the producer inputs separately from the effective (screened) views. Cached
# inputs are rechecked on every use, never routed verbatim or treated as fresh evidence.
MEMBERS = "data/meta/members.json"

def member_paths():
    combined = {k: tags for k,tags in schema().items() if len(tags)>1}
    # The exceptionally large CN base is already covered by the checked-in CN view.
    return {CN_PAIR,CN_OVERLAP} | CN_SERVICES | {p for p in source_paths(combined) | pattern_inputs()
            if not p.endswith("/cn.list")} | {
        p.replace("/classical/", "/") for p in pattern_inputs() if not p.endswith("/cn.list")}

def check_member(name, body, classical=None, before=None):
    raw = body.decode("utf-8-sig").splitlines()
    values = domains(raw)
    if len(values) != len(raw):
        raise ValueError("Duplicate service domain")
    if classical is not None:
        flat = {r.replace("DOMAIN-SUFFIX,", "+.").removeprefix("DOMAIN,")
                for r in classical.decode("utf-8-sig").splitlines()
                if r.startswith(("DOMAIN,", "DOMAIN-SUFFIX,"))}
        if flat != values:
            raise ValueError("Incomplete service pair")
    if name in CN_SERVICES and (len(body)>256*1024 or len(values)>4000):
        raise ValueError("Domestic service input over budget")
    if before:
        old = set(before.decode("utf-8-sig").splitlines())
        if (len(old-values)>max(1,len(old)//10)
                or len(values)*10 < len(old)*7):
            raise ValueError("Unexpected single-service change")

def checked_members(source, previous):
    """Recover only the failed platform. Its siblings must still be able to change."""
    required = member_paths()
    if previous and set(previous)!=required:
        raise ValueError("Incomplete service cache")
    result, frozen = dict(source),set()
    for key in sorted(required):
        if "/classical/" in key:
            continue
        extra=key.replace("/geosite/","/geosite/classical/")
        paths=[key,extra] if extra in required else [key]
        try:
            check_member(key,source[key],source[extra] if extra in required else None,
                         previous.get(key))
        except (ValueError,KeyError,UnicodeError):
            if not previous:
                raise
            check_member(key,previous[key],previous.get(extra))
            for item in paths:
                result[item]=previous[item]
                frozen.add(item)
    return result, frozen

def read_members():
    values = json.loads((ROOT/MEMBERS).read_bytes())
    if set(values)!=member_paths() or not all(isinstance(x,str) and x for x in values.values()):
        raise ValueError("Bad platform cache")
    return {k:v.encode() for k,v in values.items()}

def member_bytes(records):
    return encode({k:records[k].decode() for k in sorted(member_paths())})

def accepted_members(previous, supplied, status):
    # Never ratchet a baseline across a rejected aggregate or unreviewed pattern.
    result=dict(previous)
    unavailable=set()
    for name,tags in schema().items():
        if status.get("meta-"+name,"").startswith("held"):
            unavailable.update(source_paths({name:tags}))
    for k in previous:
        plain=k.replace("/classical/","/")
        extra=plain.replace("/geosite/","/geosite/classical/")
        if plain in unavailable or (extra in previous and status.get("patterns","").startswith("held")):
            continue
        result[k]=supplied[k]
    return result

def bound_service_growth(previous,selected):
    # Apply reductions first, then small changes. Only hold the service
    # that no longer fits. The CN decision is recomputed even when held.
    def cost(body):
        return len(body),body.count(b"\n") + int(not body.endswith(b"\n"))
    size,rows=map(sum,zip(*(cost(previous[k]) for k in CN_SERVICES)))
    changes=[]
    for k in CN_SERVICES:
        before,count=cost(previous[k])
        after,n=cost(selected[k])
        changes.append((after-before,n-count,k))
    kept=set()
    for db,dr,key in sorted(changes):
        if size+db>192*1024 or rows+dr>9500:
            kept.add(key)
            selected[key]=previous[key]
        else:
            size+=db
            rows+=dr
    return kept


def degrade_members(frozen, status):
    for name,tags in schema().items():
        key="meta-"+name
        if frozen.intersection(source_paths({name:tags})):
            status[key]="held:PartialSource"
    if frozen.intersection(CN_SERVICES | {CN_OVERLAP}):
        status["meta-cn-overlap"]="held:PartialSource"
    if frozen.intersection(pattern_inputs()):
        status["patterns"]="held:PartialSource"


def current_patterns(sources, previous, status):
    # Only audited expressions can enter a routing view. New upstream regexes are not executable policy.
    known = json.loads((ROOT/"config/approved-patterns.json").read_bytes())
    projected = {}
    pending = 0
    for group in PATTERN_GROUPS:
        found = set()
        for tag in schema()[group]:
            rows = sources["geo/geosite/classical/"+tag+".list"].decode("utf-8-sig").splitlines()
            plain = set(sources["geo/geosite/"+tag+".list"].decode("utf-8-sig").splitlines())
            comparable = {r.replace("DOMAIN-SUFFIX,", "+.").removeprefix("DOMAIN,")
                          for r in rows if r.startswith(("DOMAIN,", "DOMAIN-SUFFIX,"))}
            if not plain or comparable != plain:
                raise ValueError("inconsistent extended rules")
            for row in rows:
                if row.startswith(("DOMAIN,","DOMAIN-SUFFIX,")):
                    continue
                if row.startswith("DOMAIN-REGEX,") and row in known.get(tag, ()):
                    found.add(row)
                else:
                    pending += 1
        projected[group]=sorted(found)
    if previous and sum(map(len,projected.values())) < sum(map(len,previous.values())) * .7:
        raise ValueError("large pattern withdrawal")
    status["patterns"]=("quarantined:"+str(pending) if pending else "updated" if projected!=previous else "checked")
    return projected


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


def software_service(tag, row):
    host = row.removeprefix("+.")
    if any(parent(host, h) for h in SOFTWARE[tag]):
        return True
    # Follow the brand across suffixes only within its own upstream category.
    # Do not accept names like brand.example.com or unrelated games owned by the publisher.
    brands = {"discord":{"discord","discordapp","discordactivities","discord-activities","discordsays"},
              "steam":{"steam","steamdeck","steamgames","steamos"},
              "whatsapp":{"whatsapp","whatsappbrand"}, "epicgames":{"epicgames"}}
    parts = host.split(".")
    return (boundary.eligible(host) and parts[-1] != "cn" and any(
        label in brands[tag] and ".".join(parts[i+1:]) in boundary.exact
        for i,label in enumerate(parts[:-1])))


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
        return sorted({row for tag in SOFTWARE for row in items[tag]
                       if software_service(tag, row)})
    if name in {"ai", "ai-native"}:
        excluded = items["envato"] | items["liveperson"] if name == "ai" else set()
        base = items["category-ai-!cn"] if name == "ai" else set.union(*items.values())
        return sorted(r for r in base if not covered(r.removeprefix("+."), excluded)
                      and not boundary.shared_ai(r.removeprefix("+.")))
    return sorted(set.union(*items.values()))


def validate_delta(name, old, rows):
    if not rows or len(rows) != len(set(rows)):
        raise ValueError("empty or duplicate classification")
    before, after = set(old), set(rows)
    plus, minus = after - before, before - after
    if not old:
        raise ValueError("untrusted empty baseline")
    if not name.endswith("-ip") and (len(minus) > max(1, len(old)//10) or len(rows)*10 < len(old)*7):
        raise ValueError("classification changed too much")
    if name.endswith("-ip"):
        # Compare real covered addresses. Equal totals can hide the replacement of
        # an entire allocation. Canonicalize both tables before measuring overlap.
        if plus or minus:
            # Equivalent CIDR splits and merges are a representation change.
            before_norm, after_norm = networks(before), networks(after)
            if before_norm == after_norm:
                return
        if not plus and not minus:
            networks(after)  # Validate persisted rows even if the upstream did not change.
        else:
            first, second = networks(before), networks(after)
            shared = [NET(prefix) for prefix in overlap(first, second)]
            for family in (4, 6):
                def size(nets):
                    return sum(n.num_addresses for n in nets if n.version == family)
                a, b, common = size(first), size(second), size(shared)
                if not a and b:
                    raise ValueError("new address family")
                if a and (common * 10 < a * 7 or (b-common) * 10 > a * 4):
                    raise ValueError("network coverage shifted")
        for net in map(NET, plus):
            if net.prefixlen < (8 if net.version == 4 else 16) or not net.is_global:
                raise ValueError("unexpected network scope")
    else:
        domains(rows)
        if name == "cn" and CN_ROOTS.intersection(minus):
            raise ValueError("protected country suffix removed")
        for row in plus:
            h = row.removeprefix("+.")
            if boundary.is_suffix(h) or h in DANGEROUS:
                raise ValueError("new public or shared suffix")
        for host in WATCHED + DOMESTIC:
            if covered(host, before) != covered(host, after):
                raise ValueError("changed protected classification")
        if any(covered(h, plus) for h in WATCHED + DOMESTIC):
            raise ValueError("reclassification of protected domain")
        if name == "software" and any(not any(software_service(tag, r) for tag in SOFTWARE) for r in rows):
            raise ValueError("unexpected software scope")


def validate_patterns(entry):
    known = json.loads((ROOT/"config/approved-patterns.json").read_bytes())
    if not re.fullmatch("[0-9a-f]{40}",entry["commit"]) or set(entry["rows"]) != set(PATTERN_GROUPS):
        raise ValueError("invalid pattern inventory")
    for k, rows in entry["rows"].items():
        approved = {r for tag in schema()[k] for r in known.get(tag,[]) if r.startswith("DOMAIN-REGEX,")}
        if sorted(set(rows)) != rows or not set(rows).issubset(approved):
            raise ValueError("unexpected expression in classification")


def read_state():
    meta = json.loads((ROOT/INDEX).read_bytes())
    if set(meta["groups"]) != set(schema()):
        raise ValueError("incomplete classification manifest")
    rows = {}
    for name, m in meta["groups"].items():
        path = LOCATIONS[name]
        body = (ROOT/path).read_bytes()
        if m["sha256"] != digest(body) or m["path"] != path or not re.fullmatch("[0-9a-f]{40}",m["commit"]):
            raise ValueError("untrusted local classification: "+name)
        rows[name] = body.decode().splitlines()
        if m["count"] != len(rows[name]):
            raise ValueError("invalid local count")
        validate_delta(name, rows[name], rows[name])
    validate_patterns(meta["patterns"])
    return rows, meta


class DomainIndex:
    """An exact name and a suffix intersect in either direction, including descendants."""
    def __init__(self, rows):
        self.rows = set(rows)
        self.reverse = sorted(r.removeprefix("+.")[::-1] for r in self.rows)

    def hits(self, row):
        h = row.removeprefix("+.")
        if covered(h, self.rows):
            return True
        if row.startswith("+."):
            prefix = h[::-1] + "."
            i = bisect_left(self.reverse, prefix)
            return i < len(self.reverse) and self.reverse[i].startswith(prefix)
        return False


def owner(group):
    # These projections deliberately overlap the parent classification.
    return {"cn-priority":"cn","apac-priority":"media-apac","ai-native":"ai",
            "telegram-service-ip":"telegram-ip"}.get(group,group)


def product_overlap(a,b,row,common,priorities):
    """Same row, current inputs, established order. Never infer ownership from substrings."""
    pair=frozenset((owner(a),owner(b)))
    return row in common.get(pair,()) and row in priorities.get(pair,())


def conflicts(prev, proposed, protected_ai=(), voice=(), ai_confirmed=(), tags=None, supplements=None):
    # Check both snapshots, so removals cannot conceal reclassification in one batch.
    changed = {k:set(rows)-set(prev[k]) for k,rows in proposed.items() if rows != prev[k]}
    bad = {k:set() for k in changed}
    if any(v for k,v in changed.items() if not k.endswith("-ip")):
        supplements = supplements or {}
        index = {k:DomainIndex(set(rows).union(prev[k],supplements.get(k,())))
                 for k,rows in proposed.items() if not k.endswith("-ip")}
        foreign = DomainIndex(list(protected_ai) + ["+."+r for r in WATCHED])
        other_services = DomainIndex(set().union(*supplements.values()))
        confirmed_ai = DomainIndex(ai_confirmed)
        # A previously approved AI service may be listed by both a product and
        # its parent company. Never authorize a broader parent suffix this way.
        domestic = DomainIndex(["+."+r for r in DOMESTIC] + ["+.cn"])
        tags=tags or {}
        def values(name):
            return set(proposed.get(name,()))
        def attributed(tag):
            return set(tags.get("geo/geosite/"+tag+".list",b"").decode("utf-8-sig").splitlines())
        verified=set(ai_confirmed) & values("ai-native") & values("ai")
        priorities={
            frozenset(("google","youtube")):values("youtube"),
            frozenset(("google","ai")):verified,
            frozenset(("microsoft","ai")):verified,
            frozenset(("media-global","apple")):attributed("apple-tvplus"),
            # Only new rows jointly listed by these two current service feeds.
            # A reassignment of a known host still requires a confirmed transfer.
            frozenset(("media-global","media-apac")):(
                (attributed("hotstar") & attributed("disney"))
                - set(prev.get("media-global",())) - set(prev.get("media-apac",()))),
            frozenset(("cn","apple")):attributed("apple-cn") & values("cn-priority"),
            frozenset(("cn","microsoft")):attributed("microsoft@cn") & values("cn-priority"),
            frozenset(("cn","software")):attributed("steam@cn") & values("cn-priority"),
        }
        common={pair:set.intersection(*(values(key) for key in pair)) for pair in priorities}
        # A specific product can be included in its parent. Never route login,
        # shared hosting, or a domestic suffix to an overseas group that way.
        sensitive=DomainIndex(["+.accounts.google.com","+.login.microsoftonline.com",
                               "+.appleid.apple.com","+.account.apple.com","+.idmsa.apple.com",
                               "+.tiktok.com","+.tiktokcdn.com","+.tiktokv.com"])
        for k, rows in changed.items():
            if k not in index:
                continue
            for row in rows:
                h = row.removeprefix("+.")
                if (boundary.is_suffix(h) or h in DANGEROUS or boundary.shared(h) or
                    (owner(k)=="ai" and boundary.shared_ai(h))):
                    bad[k].add(row)
                    continue
                if k == "stun":
                    # This list only moves already-domestic UDP out of direct routing.
                    # Never authorize a new parent suffix merely because it appears in STUN.
                    if row.startswith("+.") or foreign.hits(row) or other_services.hits(row):
                        bad[k].add(row)
                    continue
                # Include VPSDance-only hosts when checking every non-AI service.
                # A product feed can corroborate an existing exact AI entry, not a wider parent.
                if owner(k) != "ai" and confirmed_ai.hits(row) and not (
                        k in {"google","microsoft"} and row in verified):
                    bad[k].add(row)
                    continue
                if ((owner(k) != "cn" and (domestic.hits(row) or sensitive.hits(row))) or
                        (owner(k) in {"cn","ads","crypto","software"} and foreign.hits(row))):
                    bad[k].add(row)
                    continue
                for other, guard in index.items():
                    if other == "stun" or owner(other) == owner(k):
                        continue
                    if guard.hits(row):
                        if (product_overlap(k,other,row,common,priorities)
                                and not sensitive.hits(row) and not boundary.shared_ai(h)):
                            continue
                        bad[k].add(row)
                        break
    if any(v for k,v in changed.items() if k.endswith("-ip")):
        import bisect
        tables = {}
        for k,rows in proposed.items():
            if not k.endswith("-ip"):
                continue
            nets = networks(set(rows).union(prev[k]))
            for version in (4,6):
                entries = [n for n in nets if n.version == version]
                tables[k,version] = ([int(r.network_address) for r in entries],
                                     [int(r.broadcast_address) for r in entries])
        for k,rows in changed.items():
            if not k.endswith("-ip"):
                continue
            for row in rows:
                net = NET(row)
                for (other,version),(starts,ends) in tables.items():
                    if owner(other) == owner(k) or version != net.version:
                        continue
                    i = bisect.bisect_right(starts, int(net.broadcast_address))
                    if i and ends[i-1] >= int(net.network_address):
                        bad[k].add(row)
                if k == "cn-ip" and any(n.version==net.version and n.overlaps(net) for n in map(NET,voice)):
                    bad[k].add(row)
    return {k:rows for k,rows in bad.items() if rows}


def guard_cross(name, prev, data, protected_ai):
    if conflicts(prev, {**prev,name:data}, protected_ai):
        raise ValueError("conflicting classification")


def media_moves(prev, proposed, blocked, evidence, commit, protected, fresh):
    """Only an unchanged, unambiguous global/APAC transfer can self-resolve.
    Different commits are observations, not two independent authorities.
    """
    pair = ("media-global","media-apac")
    pending={}
    if not fresh:
        return dict(evidence)
    if not any(k in blocked for k in pair):
        return pending
    outside=set(protected) | {"+."+x for x in WATCHED+DOMESTIC} | {"+.cn"}
    for name in prev:
        if not name.endswith("-ip") and name not in pair:
            outside.update(prev[name])
            outside.update(proposed[name])
    boundary_index = DomainIndex(outside)
    for src,dst in (pair,pair[::-1]):
        if proposed[src] is prev[src] or proposed[dst] is prev[dst]:
            continue
        old=set(prev[src])
        left=DomainIndex(proposed[src])
        for row in sorted(blocked.get(dst,set()) & (old - set(proposed[src]))):
            if (left.hits(row) or boundary_index.hits(row) or
                    not boundary.eligible(row.removeprefix("+."))):
                continue
            key=dst+"|"+row
            first=evidence.get(key)
            if isinstance(commit,dict):
                relevant={path:rev for path,rev in commit.items()
                          if row in getattr(commit,"claims",{}).get(path,set())}
                if not relevant:
                    # Without a product-specific claim a transfer cannot be authorized.
                    continue
                version=digest(encode(relevant))
            else:
                version=commit
            if first and first!=version:
                blocked[dst].discard(row)
            else:
                pending[key]=version
    return pending


def safe_network_change(before, rows, forbidden):
    # A conflicting prefix may be the result of a merge. Preserve the last
    # valid coverage in that range and allow unrelated safe updates.
    cuts=networks(forbidden)
    removed=networks(set(before)-set(rows)) if set(before)-set(rows) else []
    kept=[n for n in removed if any(n.version==v.version and n.overlaps(v) for v in cuts)]
    clean=[x for x in rows if x not in forbidden]
    return list(map(str,networks(clean+list(map(str,kept))))) if clean or kept else []


def candidate(prev, meta, commit, sources, official, status, protected_ai=(), voice=(), disputed_rows=None, frozen=(), ai_confirmed=(), supplements=None, domestic_proof=()):
    groups = schema()
    proposed, items, info = dict(prev), dict(prev), dict(meta["groups"])
    quarantined = {}
    for name,tags in groups.items():
        try:
            data = project(name,tags,sources,official)
            if not name.endswith("-ip"):
                extra=set(data)-set(prev[name])
                unsafe={r for r in extra if (r.startswith("+.") and r[2:] in prev[name]) or boundary.is_suffix(r.removeprefix("+.")) or
                        r.removeprefix("+.") in DANGEROUS or boundary.shared(r.removeprefix("+.")) or
                        any(covered(name,{r}) for name in WATCHED+DOMESTIC)}
                if unsafe:
                    quarantined[name] = unsafe
                    excluded = DomainIndex(unsafe)
                    data = sorted((set(data)-unsafe) | {x for x in set(prev[name])-set(data)
                                                       if excluded.hits(x)})
            validate_delta(name, prev[name], data)
            proposed[name] = data
        except (ValueError, KeyError, UnicodeError) as exc:
            status["meta-"+name] = "held:"+type(exc).__name__
    # Do not enlarge a rule that can override domestic routing without current
    # domestic evidence. A late service like Telegram still follows the stored CN
    # view. Independent checks continue during an unrelated component outage.
    domain_stale = ("meta-cn" in status or bool(set(frozen) & source_paths({"cn":groups["cn"]})))
    suffix_stale = status.get("suffixes", "").startswith("held")
    early = {"ai","ai-native","ads","apac-priority","stun"}
    for name, rows in proposed.items():
        ip = name.endswith("-ip")
        unsafe = ((ip and name!="cn-ip" and "meta-cn-ip" in status) or
                  (not ip and (suffix_stale or (name in early and domain_stale))))
        if unsafe and rows != prev[name] and set(rows)-set(prev[name]):
            proposed[name]=prev[name]
            quarantined.pop(name,None)
            status["meta-"+name]="held:MissingBoundary"
    blocked = conflicts(prev,proposed,protected_ai,voice,ai_confirmed,
                        {k:v for k,v in sources.items() if k not in frozen}, supplements)
    if domestic_proof and not domain_stale and not suffix_stale:
        # A fresh CN master claim corroborated by a domestic product list
        # can beat a simultaneous NEW foreign claim. Never remove an existing
        # overseas assignment or expand a host to its parent by this exception.
        old_routes=DomainIndex(set(protected_ai) | set().union(*(supplements or {}).values()) |
            set().union(*(set(rows) for k,rows in prev.items() if not k.endswith("-ip") and owner(k)!="cn")) |
            {"+."+h for h in WATCHED})
        overlap=set(blocked.get("cn",())) & set(domestic_proof)
        for r in overlap-set(quarantined.get("cn",())):
            h=r.removeprefix("+.")
            if not old_routes.hits(r) and boundary.eligible(h) and h not in DANGEROUS:
                blocked["cn"].discard(r)
    media_keys=("media-global","media-apac","apac-priority")
    current=not (set(frozen) & source_paths({k:groups[k] for k in media_keys}))
    reserved = set(protected_ai).union(*(supplements or {}).values())
    media_paths=source_paths({k:groups[k] for k in media_keys})
    # Do not count an unrelated repository commit as a new platform observation.
    class ProductEvidence(dict):
        pass
    observed=ProductEvidence({path:digest(sources[path]) for path in sorted(media_paths) if path in sources})
    observed.claims={path:set(sources[path].decode("utf-8-sig").splitlines()) for path in observed}
    transfers=media_moves(prev,proposed,blocked,meta.get("transfers",{}),
                          observed,reserved,current and len(observed)==len(media_paths))
    blocked = {key:rows for key,rows in blocked.items() if rows}
    for name,unsafe in quarantined.items():
        blocked.setdefault(name,set()).update(unsafe)
    # A simultaneous deletion can be the other side of a disputed transfer.
    # Keep *only* the affected old rows until one authoritative owner remains.
    disputed = DomainIndex(row for k,rows in blocked.items() if not k.endswith("-ip") for row in rows)
    if disputed_rows is not None:
        disputed_rows.update(disputed.rows)
    disputed_nets = [r for k,rows in blocked.items() if k.endswith("-ip") for r in rows]
    for name, data in proposed.items():
        key = "meta-"+name
        if key in status:
            continue
        removed = set(prev[name])-set(data)
        if name.endswith("-ip"):
            if name in blocked or (removed and disputed_nets and
                    any(overlap(networks(removed),networks(disputed_nets)))):
                # Do not partially publish the vendor's authoritative Telegram allocation.
                if name == "telegram-ip":
                    status[key] = "held:NetworkConflict"
                    continue
                try:
                    relevant=set(blocked.get(name,set()))
                    other={x for x in removed if any(NET(x).version == NET(y).version and
                                                   NET(x).overlaps(NET(y)) for y in disputed_nets)}
                    data=safe_network_change(prev[name],data,relevant | other)
                    validate_delta(name,prev[name],data)
                    status[key]="quarantined:"+str(len(relevant|other))
                except ValueError:
                    status[key] = "held:NetworkConflict"
                    continue
        else:
            retained = {row for row in removed if disputed.hits(row)}
            rejected = blocked.get(name,set())
            if disputed_rows is not None:
                disputed_rows.update(retained)
            if retained or rejected:
                data = sorted((set(data)-rejected).union(retained))
                status[key] = "quarantined:"+str(len(rejected)+len(retained))
        if data != prev[name]:
            try:
                validate_delta(name, prev[name], data)
            except ValueError:
                # Even after rejecting a single entry the remainder may be too small.
                # Keep only this group's last validated version.
                status[key] = "held:InvalidRemainder"
                continue
            items[name] = data
            info[name] = record(name, data, commit, sources, official)
        status.setdefault(key,"updated" if data != prev[name] else "checked")
    # Subsets must not silently diverge when only the parent or the child passed validation.
    for child in ("cn-priority", "apac-priority"):
        parent_name = owner(child)
        if not set(items[child]).issubset(items[parent_name]):
            for name in (child, parent_name):
                items[name], info[name] = prev[name], meta["groups"][name]
                status["meta-"+name] = "held:PriorityMismatch"
    patterns = meta["patterns"]
    try:
        fresh = current_patterns(sources,patterns["rows"],status)
        if fresh != patterns["rows"]:
            patterns = {"commit":commit,"rows":fresh}
    except (ValueError, KeyError, UnicodeError):
        status["patterns"] = "held:InvalidExtendedData"
    return items, {"schema": 1, "groups": info, "patterns":patterns,
                   **({"transfers":transfers} if transfers else {})}


def record(name, data, commit, sources, official):
    files = source_paths({name:schema()[name]})
    return {"path":LOCATIONS[name], "commit":commit, "count":len(data),
            "sha256":digest(lines(data)), "inputs":{f:digest(sources[f]) for f in sorted(files)},
            **({"official":TELEGRAM, "official_sha256":digest(official)} if name=="telegram-ip" else {})}


def lines(data):
    return ("\n".join(data)+"\n").encode()


def outputs(rows, meta):
    return {INDEX: encode(meta), **{meta["groups"][name]["path"]:lines(data) for name,data in rows.items()}}
