"""Synchronize upstream sources and reproducible routing views."""

from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import quote, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

import yaml
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import meta_sync as meta
import boundaries as boundary


ROOT = Path(__file__).resolve().parent.parent
AI_URL = "https://raw.githubusercontent.com/VPSDance/ai-proxy-rules/main/rules/clash/global.yaml"
CLAUDE_URL = "https://platform.claude.com/docs/en/api/ip-addresses.md"
VOICE_URL = "https://openai.com/chatgpt-voice.json"
CRYPTO_URL = "https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo/geosite/category-cryptocurrency.list"
CDN_ROOT = "https://cdn.jsdelivr.net/gh/JJorigin/next-rules@main/"
CDN = CDN_ROOT + "rules/sets/"
EMPTY_REGEX = "DOMAIN-REGEX,a^"  # impossible in RE2, keeps older clients' provider parsable
REVIEWED_REGEX_SHA256 = "faf5caa7486eb8311f578499df51f95b636d91cd9c71dc8e8cded95311975e97"
DOMAIN_TYPES = {"DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-REGEX", "DOMAIN-KEYWORD", "GEOSITE"}
NETWORK_TYPES = {"IP-CIDR", "IP-CIDR6", "IP-ASN"}
# Retain the Anthropic and OpenAI allocations carried by the upstream list.
# A hosting company's ASN or an unverified address on its network is not an AI service.
DEDICATED_AI_NETWORKS = {
    ("IP-ASN", "399358"),
    ("IP-ASN", "401518"),
    ("IP-CIDR", "160.79.104.0/21"),
    ("IP-CIDR6", "2607:6bc0::/32"),
    ("IP-CIDR", "199.47.142.0/23"),
    ("IP-CIDR6", "2604:f20::/32"),
}
AI_TYPES = DOMAIN_TYPES | NETWORK_TYPES | {
    "PROCESS-NAME", "PROCESS-NAME-WILDCARD", "PROCESS-NAME-REGEX",
    "PROCESS-PATH", "PROCESS-PATH-WILDCARD", "PROCESS-PATH-REGEX",
}
MAX_BYTES = 4 * 1024 * 1024


class UniqueLoader(yaml.SafeLoader):
    """Reject duplicate mapping keys instead of silently discarding data."""


def unique_mapping(loader, node, deep=False):
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in result:
            raise ValueError("Duplicate YAML key: " + str(key))
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, unique_mapping)


class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected:
            old, new = urlsplit(req.full_url), urlsplit(newurl)
            if new.scheme != "https" or (old.scheme, old.hostname, old.port or 443) != (new.scheme, new.hostname, new.port or 443):
                redirected.remove_header("Authorization")
        return redirected


class FixedSource(SafeRedirect):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("Unexpected upstream redirect")


opener = build_opener(FixedSource())


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


# Each retry has a bounded budget, including API-specified rate limits.
import datetime as dt
import email.utils
import threading
import time
from urllib.error import HTTPError
from http.client import IncompleteRead, HTTPException

_budget_lock=threading.Lock()
_pause={}
_deadline=None

def retry_at(headers,now):
    retry=headers.get("Retry-After")
    if retry and str(retry).isdigit():return now+int(retry)
    if retry:
        try:return email.utils.parsedate_to_datetime(retry).timestamp()
        except (TypeError,ValueError,OverflowError):pass
    reset=headers.get("X-RateLimit-Reset","")
    if str(reset).isdigit() and headers.get("X-RateLimit-Remaining")=="0":
        return max(now+1,int(reset)+1)
    return now+60

def fetch(url: str, limit=MAX_BYTES) -> bytes:
    key=urlsplit(url).hostname
    for attempt in range(3):
        if _deadline is not None and time.monotonic()>=_deadline:
            raise TimeoutError("upstream time budget")
        with _budget_lock:
            if _pause.get(key,0)>time.time():raise TimeoutError("rate limited")
        try:return fetch_once(url,limit)
        except HTTPError as e:
            if e.code in (429,403):
                if e.code==403 and not (e.headers.get("Retry-After") or e.headers.get("X-RateLimit-Remaining")=="0"
                        or b"secondary rate limit" in (e.read(2048) or b"").lower()):
                    raise
                now=time.time()
                target=retry_at(e.headers,now)
                with _budget_lock:_pause[key]=max(_pause.get(key,0),target)
                if attempt==2 or target-now>40 or (_deadline and time.monotonic()+target-now>_deadline):
                    raise
                time.sleep(max(1,target-now));continue
            if attempt==2 or e.code not in (408,500,502,503,504):raise
        except (OSError,HTTPException):
            if attempt==2:raise
        time.sleep(2**attempt)
    raise TimeoutError("retry budget")

def fetch_once(url: str, limit=MAX_BYTES) -> bytes:
    if urlsplit(url).netloc not in {"api.github.com","raw.githubusercontent.com","codeload.github.com","core.telegram.org","openai.com","publicsuffix.org","platform.claude.com"} or not url.startswith("https://"):
        raise ValueError("Upstream requests must use HTTPS")
    headers = {"User-Agent": "Next-Rules-source-sync"}
    token = os.environ.get("NEXT_RULES_GITHUB_TOKEN")
    if token and urlsplit(url).hostname == "api.github.com":
        headers["Authorization"] = "Bearer " + token
    request = Request(url, headers=headers)
    with opener.open(request, timeout=60 if limit > MAX_BYTES else 25) as response:
        if response.status != 200 or not response.url.startswith("https://"):
            raise ValueError("Invalid upstream response")
        if response.url != url:
            raise ValueError("Unexpected source redirect")
        parts=[]
        total=0
        while total<=limit:
            if _deadline is not None and time.monotonic()>=_deadline:raise TimeoutError("read budget")
            block=response.read(min(256*1024,limit+1-total))
            if not block:break
            parts.append(block)
            total+=len(block)
        if response.headers.get("Content-Length") and int(response.headers["Content-Length"])!=total:
            raise IncompleteRead(b"")
        data=b"".join(parts)
    if not data or len(data) > limit:
        raise ValueError("Empty or oversized upstream file")
    return data


def parse_rows(data: bytes, format: str, allowed: set[str]) -> list[str]:
    text = data.decode("utf-8-sig")
    if format == "yaml":
        document = yaml.load(text, Loader=UniqueLoader)
        if not isinstance(document, dict) or set(document) != {"payload"}:
            raise ValueError("Expected exactly one payload mapping")
        rows = document["payload"]
    else:
        rows = [line.strip() for line in text.splitlines()
                if line.strip() and not line.lstrip().startswith(("#", "//"))]
    if not isinstance(rows, list) or not rows:
        raise ValueError("An upstream rule list must not be empty")
    for index,row in enumerate(rows):
        if not isinstance(row, str) or "\n" in row or "\r" in row:
            raise ValueError("Every rule must be a single-line string")
        kind, separator, value = row.partition(",")
        if not separator or kind not in allowed or not value.strip():
            raise ValueError("Unsupported upstream rule type: " + kind)
        if any(ord(c) < 32 or ord(c) == 127 for c in row) or len(row)>768:
            raise ValueError("Invalid rule length or control character")
        if kind in {"DOMAIN","DOMAIN-SUFFIX"}:
            if value.startswith("+."):
                raise ValueError("unexpected suffix notation")
            value=meta.canonical(value)
            rows[index]=kind+","+value
            meta.domains([value])
            if "." not in value:
                raise ValueError("A top level domain is not a service")
        elif kind in NETWORK_TYPES:
            if value.partition(",")[2] not in {"", "no-resolve"} or value.endswith(","):
                raise ValueError("Unsupported address arguments")
        elif "," in value:
            raise ValueError("Unexpected upstream parameters")
        if kind in {"IP-CIDR", "IP-CIDR6"}:
            ipaddress.ip_network(value.split(",")[0], strict=False)
        if kind == "IP-ASN" and not value.split(",")[0].isdigit():
            raise ValueError("Invalid ASN rule")
    return rows


def render_yaml(rows: list[str], title: str, source: str) -> bytes:
    # One JSON-quoted scalar per line is valid YAML and preserves regex escapes.
    lines = ["# " + title, "# 来源：" + source]
    if rows:
        lines += ["payload:", *["  - " + json.dumps(row, ensure_ascii=False) for row in rows]]
    else:
        lines += ["payload: []"]
    return ("\n".join(lines) + "\n").encode("utf-8")


def claude_prefixes(data):
    """Read only the two inbound code blocks. Never ingest outbound or retired addresses."""
    doc = data.decode("utf-8-sig").replace("\r\n","\n")
    parts = re.split(r"(?m)^## Inbound IP addresses[ \t]*$", doc)
    if len(parts)!=2:
        raise ValueError("Claude inbound section missing or duplicated")
    section = re.split(r"(?m)^## ", parts[1], maxsplit=1)[0]
    blocks = re.findall(r"(?m)^### IPv([46])[ \t]*\n\s*\x60{3}(?:text(?: wrap)?)?[ \t]*\n([^\x60]+?)\n\x60{3}[ \t]*$", section)
    if [f for f,_ in blocks] != ["4","6"] or section.count("\x60\x60\x60")!=4:
        raise ValueError("Unrecognized Claude address format")
    entries = []
    for family, block in blocks:
        for row in block.strip().splitlines():
            net = meta.NET(row.strip())
            if net.version != int(family) or len(entries)>=64:
                raise ValueError("Unexpected Claude address family or count")
            entries.append(str(net))
    return validate_inbound_prefixes(entries)


def validate_inbound_prefixes(addresses):
    if not 2<=len(addresses)<=64 or not all(isinstance(value,str) for value in addresses):
        raise ValueError("Invalid Claude address count or type")
    nets=list(map(meta.NET,addresses))
    if ({n.version for n in nets}!={4,6} or
            any(not n.is_global or n.is_multicast or n.is_reserved or
                n.prefixlen < (20 if n.version==4 else 40) for n in nets)):
        raise ValueError("Unexpected Claude address scope")
    # Adjacent prefixes can replace a larger one without changing coverage.
    # Count distinct addresses so only duplicates and actual overlaps are rejected.
    if sum(n.num_addresses for n in nets)!=sum(n.num_addresses for n in meta.networks(addresses)):
        raise ValueError("Ambiguous Claude inbound coverage")
    return addresses


def claude_snapshot(body):
    return render_yaml(claude_prefixes(body),"Claude 官方入口地址，仅限访问服务的方向",CLAUDE_URL)


def valid_inbound(data):
    payload = yaml.load(data, Loader=UniqueLoader)
    if not isinstance(payload,dict) or set(payload)!={"payload"} or not isinstance(payload["payload"],list):
        raise ValueError("Invalid Claude snapshot")
    return validate_inbound_prefixes(payload["payload"])


def voice_prefixes(data: bytes) -> list[str]:
    document = json.loads(data)
    rows = document.get("prefixes") if isinstance(document, dict) else None
    if not isinstance(rows, list) or not rows:
        raise ValueError("Official voice data contains no prefixes")
    prefixes = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid official voice prefix")
        keys = {"ipv4Prefix", "ipv6Prefix"} & row.keys()
        if len(keys) != 1:
            raise ValueError("Each official voice entry must specify one address family")
        key = keys.pop()
        if not isinstance(row[key], str):
            raise ValueError("Official voice prefixes must be strings")
        network = ipaddress.ip_network(row[key])
        if network.version != (4 if key == "ipv4Prefix" else 6) or not network.is_global or network.is_multicast or network.is_reserved:
            raise ValueError("Invalid official voice address family or scope")
        prefixes.append(str(network))
    return list(dict.fromkeys(prefixes))


def within_allocation(kind, value):
    if kind=="IP-ASN":
        return (kind,value) in DEDICATED_AI_NETWORKS
    try:
        candidate = ipaddress.ip_network(value)
    except ValueError:
        return False
    return (kind==("IP-CIDR" if candidate.version==4 else "IP-CIDR6") and
            any(candidate.subnet_of(meta.NET(scope)) for rule,scope in DEDICATED_AI_NETWORKS if kind==rule))


def stable_process(row):
    # The OS suffix and case may change, but the executable identity must not.
    kind,_,name=row.partition(",")
    return name.casefold().removesuffix(".exe") if (
        kind=="PROCESS-NAME" and re.fullmatch(r"[a-zA-Z0-9_-]{3,64}(?:\.[Ee][Xx][Ee])?",name)) else None


def is_ai_routing_rule(row: str) -> bool:
    kind, _, value = row.partition(",")
    value = value.split(",", 1)[0].lower().rstrip(".")
    if kind in NETWORK_TYPES:
        return within_allocation(kind,value)
    if kind in {"DOMAIN-KEYWORD", "GEOSITE"}:
        return False
    if kind in {"DOMAIN", "DOMAIN-SUFFIX"}:
        return (kind=="DOMAIN" and value in meta.CONTROL["ai_hosts"]) or not boundary.shared_ai(value)
    return True


def domestic_companions(views, candidates=()):
    """Only copy boundaries already served by the approved domestic table.
    Keep high-use names and overlaps on the existing secondary download. A
    new foreign service name can never create a new direct route on its own.
    """
    cn = set(views["cn"])
    selected = set(meta.CN_ROOTS)
    selected.update("+."+name for name in meta.DOMESTIC)
    # A service with multiple independently reviewed domestic assets can keep
    # its existing domestic boundary. Never infer a shared cloud or a new suffix.
    parents=Counter(host.partition(".")[2] for host in meta.CONTROL["cn_hosts"])
    for parent,count in parents.items():
        if (count>=2 and "+."+parent in cn and boundary.eligible(parent)
                and parent not in meta.DANGEROUS and not boundary.shared_ai(parent)):
            selected.add("+."+parent)
    # Require a second, exact observation AND a positive domestic classification.
    # A regional label alone may denote an international product. Never copy the
    # whole cloud zone. Shared assets receive only an exact hostname match.
    for row in candidates:
        host=row.removeprefix("+.")
        if host in meta.DANGEROUS or host in boundary.SHARED or boundary.is_suffix(host):
            continue
        suffix=(row.startswith("+.") and row in cn and boundary.eligible(host)
                and not boundary.shared_ai(host)
                and not any(meta.parent(host,x) for x in meta.DANGEROUS | set(boundary.SHARED)))
        if meta.covered(host,cn):
            selected.add(row if suffix else host)
    for group, rules in views.items():
        if group not in ("cn", "ads") and not group.endswith("-ip"):
            selected.update(rules)
    return [("DOMAIN-SUFFIX,"+row[2:] if row.startswith("+.") else "DOMAIN,"+row)
            for row in sorted(selected) if meta.covered(row.removeprefix("+."), cn, row.startswith("+."))]


def recent_domestic(previous, before, current):
    """Keep a bounded window of actual CN admissions, including same-source updates."""
    current=set(current)
    retained=[row for row in previous if row in current]
    incoming=sorted(current-set(before))
    # A previously dropped name can return. An unchanged snapshot must not
    # rotate the window or turn the whole CN source into a second provider.
    result=[]
    seen=set()
    budget=96*1024
    for row in reversed(retained+incoming):
        if row in seen:
            continue
        cost=len(row.encode("utf8"))+24
        if len(result)>=2048 or cost>budget:
            break
        budget-=cost
        seen.add(row)
        result.append(row)
    return result[::-1]


def screened_arrivals(views,rows,ai):
    # Neither the history nor a service label grants a direct route. A
    # conflict even with a child of a suffix disqualifies that whole suffix.
    veto=meta.DomainIndex(set(ai).union(*(set(items) for name,items in views.items()
                           if name not in ("cn","cn-priority") and not name.endswith("-ip"))))
    return {row for row in rows if not veto.hits(row)}


def service_companions(views, candidates, existing):
    # Only repeat an existing exact rule or suffix. Do not infer a tenant
    # from a parent, override an international host or copy a cloud zone.
    cn=set(views["cn"])
    existing=set(existing)
    shared=meta.DANGEROUS | set(boundary.SHARED)
    extra=[]
    for row in sorted(candidates & cn):
        host=row.removeprefix("+.")
        if (not boundary.eligible(host) or boundary.shared_ai(host) or
                any(meta.parent(host,name) for name in shared)):
            continue
        rule=("DOMAIN-SUFFIX," if row.startswith("+.") else "DOMAIN,")+host
        if rule not in existing:
            extra.append(rule)
    return extra


def retained_apex(previous, rows, pending, views, disputed):
    # A service can become a private suffix. Retain the already approved apex,
    # never give a new tenant wildcard coverage under that host.
    reserved=meta.DomainIndex(set(views["cn"])|set(views["ads"])|set(disputed)|{"+.cn"})
    known=set(previous.get("approved",()))|set(previous.get("narrowed",()))
    return sorted(r for r in known.intersection(rows,pending) if r.startswith("DOMAIN-SUFFIX,")
                  and (host:=r.partition(",")[2]) in boundary.private and boundary.is_suffix(host)
                  and host not in boundary.SHARED and host not in meta.DANGEROUS and not reserved.hits(host)
                  and not boundary.shared_ai(host))


def build(raw: dict[str, bytes], source_info: dict[str, dict], views=None, patterns=None, evidence=None) -> dict[str, bytes]:
    if views is None:
        views, _ = meta.read_state()
    catalog = json.loads((ROOT / "config/media-platforms.json").read_text(encoding="utf-8"))
    if patterns is None:
        patterns = json.loads((ROOT/meta.INDEX).read_bytes())["patterns"]
    meta.validate_patterns(patterns)
    ai_rows = parse_rows(raw["ai"], "yaml", AI_TYPES)
    approved = set(source_info["ai"]["approved"])

    active = [row for row in ai_rows if row in approved and is_ai_routing_rule(row)]
    excluded = [row for row in ai_rows if row not in approved or not is_ai_routing_rule(row)]
    exact = [row for row in active if row.startswith(("DOMAIN,", "DOMAIN-SUFFIX,"))]
    regex = [row for row in active if row.startswith("DOMAIN-REGEX,")]
    deferred = [row for row in active if not row.startswith(("DOMAIN,", "DOMAIN-SUFFIX,", "DOMAIN-REGEX,"))]
    if not exact or Counter(exact + regex + deferred + excluded) != Counter(ai_rows):
        raise ValueError("AI type partition is incomplete")
    narrowed=source_info["ai"].get("narrowed",[])
    for row in narrowed:
        if row not in excluded or not row.startswith("DOMAIN-SUFFIX,"):
            raise ValueError("invalid apex conversion")
        apex="DOMAIN,"+row.partition(",")[2]
        if apex not in exact:exact.append(apex)
    regex_count = len(regex)
    if not regex:
        regex = [EMPTY_REGEX]
    voice = voice_prefixes(raw["voice"])
    claude = valid_inbound(raw["claude"])
    crypto = parse_rows(raw["crypto"], "yaml", DOMAIN_TYPES)
    contract=json.loads((ROOT/"config/provider-contract.json").read_bytes())
    def path(key):
        return contract[key]["url"].removeprefix(CDN_ROOT)
    outputs={
        "data/sources/ai/upstream-global.yaml":raw["ai"],
        "data/sources/ai/openai-voice.json":raw["voice"],
        "data/sources/ai/claude-inbound.yaml":raw["claude"],
        path("ai-domain"):render_yaml(exact, "AI 服务域名", AI_URL),
        path("ai-context"):render_yaml(deferred, "AI 服务补充条件", AI_URL),
        path("ai-voice"):render_yaml(voice, "ChatGPT 语音 IP", VOICE_URL),
        path("claude-inbound"):raw["claude"], path("crypto"):raw["crypto"],
    }
    cache={k:{**contract[k],"payload":v} for k,v in
           (("ai-domain",exact),("ai-regex",regex),("ai-context",deferred),
            ("ai-voice",voice),("claude-inbound",claude),("crypto",crypto))}
    counts = {"ai_total": len(ai_rows), "ai_exact": len(exact), "ai_regex": regex_count,
              "ai_deferred": len(deferred), "ai_excluded": len(excluded), "voice_official": len(voice)}
    for section in ("global", "apac"):
        for item in catalog[section]:
            if "url" not in item:
                continue
            key = "media-" + item["id"]
            format = item.get("format", "yaml")
            rows = media_rows(raw[key],format,source_info[key])
            domains = [row for row in rows if row.split(",", 1)[0] in DOMAIN_TYPES]
            if not domains:
                raise ValueError("No domain rules for " + key)
            snapshot = "data/sources/media/" + item["id"] + (".txt" if format == "text" else ".yaml")
            outputs[snapshot] = raw[key]
            generated = path(key) if key=="media-crunchyroll" else "data/media/" + item["id"] + "-domains.yaml"
            outputs[generated] = render_yaml(domains, item["name"] + " 域名", item["url"])
            cache[key] = {**contract[key],"payload":rows}
            if key=="media-crunchyroll" and len(domains)!=len(rows):
                raise ValueError("unexpected mixed media source")
            if key=="media-linetv":
                cache[key+"-domain"] = {**contract[key+"-domain"],"payload":domains}
            if not item.get("excludeSuffixes") and key!="media-crunchyroll":
                outputs[path(key)] = (render_yaml(rows,item["name"],item["url"]) if source_info[key].get("pending") else raw[key])
            if item.get("excludeSuffixes"):
                # Keep whole shared networks out of positive matches, including process matches.
                excluded_hosts = item["excludeSuffixes"]
                def screened(rules):
                    output = []
                    for rule in rules:
                        kind, value = rule.split(",", 1)
                        if kind in {"DOMAIN", "DOMAIN-SUFFIX"}:
                            if any(meta.parent(value, host) for host in excluded_hosts):
                                continue
                            if kind == "DOMAIN-SUFFIX" and any(meta.parent(host, value) for host in excluded_hosts):
                                raise ValueError("Shared parent expanded")
                            output.append(rule)
                        elif kind == "PROCESS-NAME" and re.fullmatch(r"[a-z0-9.]+", value):
                            guards = "".join(",(NOT,((DOMAIN-SUFFIX," + h + ")))" for h in excluded_hosts)
                            output.append("AND,((" + rule + ")" + guards + ")")
                        else:
                            raise ValueError("Review mixed domains and process match")
                    if not output:
                        raise ValueError("Unusable screened media source")
                    return output
                for name in (key, key+"-domain"):
                    if name not in cache:
                        continue
                    clean = screened(cache[name]["payload"])
                    location = path(name)
                    outputs[location] = render_yaml(clean, item["name"]+" 专用规则，不匹配共享服务", item["url"])
                    cache[name]["payload"]=clean
    # Stable entry points per precedence level. Project-owned exceptions are reviewed data.
    policy = policy_lists()
    for group, rows in patterns["rows"].items():
        policy["extra-"+group] = ("MetaCubeX 已核验的分类补充表达式", rows or [EMPTY_REGEX])
    if evidence is None:
        evidence={meta.MEMBERS:(ROOT/meta.MEMBERS).read_bytes(),
                  meta.CONTROL["cn_evidence_path"]:(ROOT/meta.CONTROL["cn_evidence_path"]).read_bytes()}
    members=json.loads(evidence[meta.MEMBERS])
    observed=claims(parse_rows(evidence[meta.CONTROL["cn_evidence_path"]],"yaml",AI_TYPES))
    for key in (meta.CN_PAIR, meta.CN_OVERLAP):
        observed.update(meta.domains(members[key].splitlines()))
    # A service tag alone cannot add a direct route, including on a cold start.
    service_candidates=set()
    for key in sorted(meta.CN_SERVICES):
        service_candidates.update(meta.domains(members[key].splitlines()))
    observed.update(r.removeprefix("+.") for r in claims(excluded))
    observed.update(boundary.SHARED_AI_HOSTS)
    # High-use domestic video service. The upstream decision remains mandatory.
    observed.update("+."+name for name in meta.CONTROL["cn_media"])
    core=domestic_companions(views,observed)
    source="data/state/claims.json"
    evidence_state=json.loads(evidence[source]) if source in evidence else read_json(source)
    recent=evidence_state.get("recent_cn",[])
    service_candidates.update(screened_arrivals(views,recent,claims(exact)))
    more=service_companions(views,service_candidates,core)
    policy["extra-cn"] = ("国内常用和近期新增服务，仅补充国内主表已确认的目标",
                          patterns["rows"]["cn"] + core + more)
    # Positive stops. An old snapshot cannot cancel a newer stop. A missing
    # provider matches nothing and therefore cannot reject all domestic traffic.
    # The two views also cover loss of the primary and one companion on first use.
    scope={("+." if r.startswith("DOMAIN-SUFFIX,") else "")+r.split(",",1)[1] for r in exact}
    primary = set(scope)
    domestic=meta.DomainIndex(views["cn"])
    screened={r for r in views["ai"] if not domestic.hits(r)}
    scope |= set(views["ai-native"]) | screened
    def checks(items):
        return [("DOMAIN-SUFFIX,"+r[2:] if r.startswith("+.") else "DOMAIN,"+r)
                for r in sorted(meta.domains(items))]
    # Each fallback is a positive service match, never a wildcard permit.
    # Only the audited expression and previously approved names are eligible.
    # Keep the expression first. No upstream regex may silently enter this tier.
    if any(r!=EMPTY_REGEX and sha(r.encode())!=REVIEWED_REGEX_SHA256 for r in regex):
        raise ValueError("unexpected AI expression at domestic boundary")
    supplemental=[*regex,*checks(scope)]
    cache["ai-regex"]["payload"]=supplemental
    outputs[path("ai-regex")]=render_yaml(supplemental, "AI 专用主机匹配和已核实的海外服务，防止多份名单缺失时误直连",
                                            "VPSDance 与 MetaCubeX 已核实名单")
    policy["ai-stop"] = ("核对已确认的 AI 服务，阻止名单缺失或不同步时误走其他线路",checks(scope))
    policy["ai-check"] = ("主表的域名边界。仅用于阻止误分流，不选择出口", checks(primary))
    # Only hosts whose intended route is earlier than this guard may be added.
    priority = set(scope)
    priority.update(r for r in views["apac-priority"] if domestic.hits(r))
    priority.update(r.replace("DOMAIN-SUFFIX,","+.").removeprefix("DOMAIN,")
                    for r in policy["crypto-priority"][1] if r.startswith(("DOMAIN,","DOMAIN-SUFFIX,")))
    # A known CN address can also hide a foreign name if all stops fail.
    # Supply the verified AI complement to the native list and the confirmed
    # cross-region service exceptions, with no new independent source of names.
    domestic_priority=meta.DomainIndex(views["cn-priority"])
    services={
        "extra-ai-native":(primary - set(views["ai-native"])) | {r for r in scope if domestic.hits(r)},
        "extra-media-apac":set(views["apac-priority"]) & priority,
        "crypto-late":claims(policy["crypto-priority"][1]) & priority,
    }
    if not services["crypto-late"]<=claims(crypto) or not services["extra-media-apac"]<=set(views["media-apac"]):
        raise ValueError("missing service evidence for cross-region exception")
    # A late-only market API must never be pulled ahead of domestic IP checks.
    if any(meta.DomainIndex(claims(crypto)).hits(r) for r in claims(policy["crypto-late"][1])):
        raise ValueError("market API priority changed")
    for key,special in services.items():
        old_title,base_rows=policy[key]
        if special:
            label="已核实的海外 AI 服务补充，防止缺表时按国内 IP 直连" if key=="extra-ai-native" else old_title+"，含已核实的海外专用目标"
            policy[key]=(label,list(dict.fromkeys([*base_rows,*checks(special)])))
    if any(domestic_priority.hits(r) for r in priority):
        raise ValueError("priority guard conflicts with domestic priority")
    policy["priority-guard"]=("海外专用主机保护，防止误走国内出口",checks(priority))
    cnrows=policy["extra-cn"][1]
    for h in meta.CONTROL["cn_hosts"]:
        if "DOMAIN,"+h not in cnrows:cnrows.append("DOMAIN,"+h)
    policy["default-traffic"] = ("有可用规则时允许其他连接进入默认代理",["NETWORK,TCP","NETWORK,UDP"])
    for key, (title, rows) in policy.items():
        outputs[path(key)] = render_yaml(rows, title, "Next-Rules · 项目审核名单")
        cache[key]={**contract[key],"payload":rows}
    for name,rows in views.items():
        if name=="crypto":continue
        key = name if name=="telegram-ip" else "meta-"+name
        if path(key)!=meta.LOCATIONS[name]:raise ValueError("metadata path mismatch")
        cache[key]={**contract[key],"snapshot":path(key)}
        outputs[path(key)]=meta.lines(rows)
    manifest={}
    for key,entry in cache.items():
        body=outputs[path(key)]
        manifest[key]={"url":entry["url"],"path":path(key),"sha256":sha(body),"bytes":len(body),
                       "count":len(entry["payload"]) if "payload"in entry else len(body.splitlines()),
                       "behavior":entry["behavior"],"format":entry["format"]}
    outputs["rules/manifest.json"]=json_bytes({"schema":2,"files":manifest})
    cn = meta.networks(views["cn-ip"])
    overlaps = set()
    for name in ("google-ip","netflix-ip","telegram-ip"):
        overlaps.update(meta.overlap(cn,meta.networks(views[name])))
    if list(meta.overlap(cn,meta.networks(claude))):
        raise ValueError("Conflicting official Claude address")
    if list(meta.overlap(cn,meta.networks(voice))):
        raise ValueError("Conflicting voice network")
    if len(overlaps)>64:
        raise ValueError("Unexpected number of shared networks")
    outputs["data/state/cn-conflicts.json"] = json_bytes(sorted(overlaps))
    outputs["data/sources/source-cache.json"] = json_bytes({
        "schema": 2, "upstream_ai": {"url": AI_URL, "payload": ai_rows, "excluded": excluded},
        "counts": counts, "providers": cache,
    })
    outputs["data/sources/index.json"] = json_bytes({"schema": 1, "sources": source_info, "counts": counts})
    return outputs


def from_checkout() -> tuple[dict[str, bytes], dict[str, dict]]:
    info = json.loads((ROOT / "data/sources/index.json").read_text(encoding="utf-8"))["sources"]
    data = {"ai": (ROOT / "data/sources/ai/upstream-global.yaml").read_bytes(),
            "voice": (ROOT / "data/sources/ai/openai-voice.json").read_bytes(),
            "claude": (ROOT / "data/sources/ai/claude-inbound.yaml").read_bytes(),
            "crypto": crypto_view(meta.read_state()[0])}
    for key in info:
        if key.startswith("media-"):
            prefix = ROOT / ("data/sources/media/" + key.removeprefix("media-"))
            paths = [Path(str(prefix) + suffix) for suffix in (".yaml", ".txt")]
            data[key] = next(file for file in paths if file.exists()).read_bytes()
    for key, contents in data.items():
        if sha(contents) != info[key]["sha256"]:
            raise ValueError("Source digest mismatch: " + key)
    return data, info


def validate_update(previous: dict, current: dict) -> None:
    for key, item in previous.items():
        if key not in current:
            # A pure domain source can replace its previously split domain view.
            base = current.get(key.removesuffix("-domain"))
            if key.startswith("media-") and key.endswith("-domain") and base and all(
                row.split(",", 1)[0] in DOMAIN_TYPES for row in base["payload"]
            ):
                continue
            raise ValueError("Missing provider: " + key)
        if "snapshot" in item:
            if current[key] != item:
                raise ValueError("Unexpected provider path or type")
            continue
        old = len(item["payload"])
        new = len(current[key]["payload"])
        if key.startswith("extra-") or key=="ai-regex":
            continue
        if new < old * 0.7 and key not in {"ai-domain","ai-stop","ai-check","priority-guard","ai-context"}:
            raise ValueError("Unusual rule count change needs review: " + key)
    for key in ("ai-domain", "ai-voice", "claude-inbound", "crypto"):
        if not current.get(key, {}).get("payload"):
            raise ValueError("Empty required provider: " + key)


def revision(repo, branch):
    sha1 = json.loads(fetch(f"https://api.github.com/repos/{repo}/commits/{branch}"))["sha"]
    if not re.fullmatch("[a-f0-9]{40}", sha1):
        raise ValueError("invalid revision")
    return sha1


def policy_lists():
    # Only project-reviewed process identities. Never trust process wildcards from downloads.
    doc = json.loads((ROOT/"config/routing-exceptions.json").read_bytes())
    names = doc["software"]
    if set(k.lower() for k in names) != set(meta.SOFTWARE) or len(names) != len(meta.SOFTWARE):
        raise ValueError("Process list disagrees with approved software families")
    if not all(re.fullmatch("[A-Za-z0-9]{4,40}", k) for k in names):
        raise ValueError("Overbroad process identity")
    result = {"software": ("按进程补充识别软件，已匹配的国内连接不受影响",
                           ["PROCESS-NAME-WILDCARD,*" + k + "*" for k in names])}
    for key, title in [("crypto-priority", "优先识别与国内分类重叠的币圈服务"),
                       ("crypto-late", "已识别的国内地址直连，其余行情接口走币圈组")]:
        rows = doc[key]
        if not rows or len(rows) != len(set(rows)) or not all(
                re.fullmatch(r"DOMAIN(?:-SUFFIX)?,[a-z0-9-]+(?:\.[a-z0-9-]+)+", x) for x in rows):
            raise ValueError("Bad project exception")
        result[key] = (title, rows)
    # The matcher and its payload are distributed together. No group names or outbound actions.
    result.update({
        "local-ip": ("仅匹配已知的本地网络地址", ["GEOIP,private,no-resolve"]),
        "local-host": ("本地域名", ["GEOSITE,private"]),
        "stun-pattern": ("仅用于国内 UDP 请求的 STUN 补充识别", [
            r"DOMAIN-REGEX,(?i)^(?:[a-z0-9-]+\.)*stun[0-9]*\."]),
        "voice-port": ("语音服务端口，仅与官方地址和 UDP 同时使用", ["DST-PORT,3478"]),
    })
    return result


def crypto_view(views):
    # Project-specific additions stay narrow. Gate's socket goes AFTER domestic address checks.
    doc = json.loads((ROOT/"config/routing-exceptions.json").read_bytes())
    required = {"+."+name for name in doc["crypto"]}
    required.update("+."+r.split(",")[1] for r in doc["crypto-priority"] if r.startswith("DOMAIN-SUFFIX,"))
    rows = [("DOMAIN-SUFFIX,"+s[2:] if s.startswith("+.") else "DOMAIN,"+s)
            for s in sorted(set(views["crypto"]) | required)]
    return render_yaml(rows, "交易所与行情服务，国内域名优先", CRYPTO_URL)


def validate_change(key, old, new):
    a, b = set(old), set(new)
    if key == "voice":
        if not b or len(b)!=len(new): raise ValueError("invalid voice rows")
        meta.validate_delta("voice-ip",old,new)
        if meta.networks(a)==meta.networks(b): return
        if any(n.prefixlen < (20 if n.version == 4 else 32) for n in map(meta.NET,b-a)):
            raise ValueError("unexpected broad voice network")
        return
    if not b or len(b)!=len(new) or len(b)*10 < len(a)*7:
        raise ValueError("truncated or duplicate source")
    if len(a-b)>max(1,len(a)//10):
        raise ValueError("unexpected churn")
    if key.startswith("media-"):
        if {r for r in a if not r.startswith(("DOMAIN,","DOMAIN-SUFFIX,"))} != {
                r for r in b if not r.startswith(("DOMAIN,","DOMAIN-SUFFIX,"))}:
            raise ValueError("changed media rule types")
        # Only grow within a platform's approved zones. Shared CDNs are not platform-owned.
        # The PSL excludes a public suffix itself, not the registrable service
        # below it. Private tenants and domestic suffixes stay out of scope.
        zones = [host for kind,host in (r.split(",",1) for r in old)
                 if kind=="DOMAIN-SUFFIX" and boundary.eligible(host)
                 and not meta.parent(host,"cn") and host not in meta.DANGEROUS]
        for rule in b-a:
            if not any(meta.parent(rule.split(",")[1],h) for h in zones) or (rule.startswith("DOMAIN-SUFFIX,") and "DOMAIN,"+rule.split(",")[1] in a):
                raise ValueError("unconfirmed media scope")
        if not any(r in b for r in a if r.startswith("DOMAIN-SUFFIX,")):
            raise ValueError("missing media service")


def confirmed_views(status):
    # The two AI feeds are independent. Only the domestic and ad boundaries must be fresh.
    return all(re.fullmatch(r"checked|updated|quarantined:[1-9][0-9]*", status.get(key, ""))
               for key in ("meta-cn", "meta-ads", "suffixes"))


def media_rows(raw,fmt,record):
    rows=parse_rows(raw,fmt,AI_TYPES)
    held=set(record.get("pending",[]))
    if not held<=set(rows) or len(rows)!=len(set(rows)):
        raise ValueError("invalid supplemental media evidence")
    return [row for row in rows if row not in held]


def review_media(key,old,new,guard):
    # Only isolate independent new domain assertions. Corruption, withdrawal
    # anomalies and non-domain changes must not become a partial publication.
    existing=set(old)
    if len(new)!=len(set(new)):
        raise ValueError("duplicate media source")
    base=[r for r in new if r in existing or not r.startswith(("DOMAIN,","DOMAIN-SUFFIX,"))]
    validate_change(key,old,base)
    pending=[]
    for r in new:
        if r in existing:continue
        h=r.split(",")[1]
        try:
            validate_change(key,old,base+[r])
            if not boundary.eligible(h) or guard.hits(("+." if r.startswith("DOMAIN-SUFFIX,") else "")+h):
                raise ValueError("media classification conflict")
        except ValueError:
            pending.append(r)
    return sorted(pending)


def supplemental_owners(data,info=None):
    # The main MetaCubeX views do not include every project exception or media feed.
    def claims(rows):
        return {("+." if r.startswith("DOMAIN-SUFFIX,") else "")+r.split(",")[1]
                for r in rows if r.startswith(("DOMAIN,","DOMAIN-SUFFIX,"))}
    doc = json.loads((ROOT/"config/routing-exceptions.json").read_bytes())
    result = {"crypto": {"+."+name for name in doc["crypto"]} |
                        claims(doc["crypto-priority"]+doc["crypto-late"])}
    catalog = json.loads((ROOT/"config/media-platforms.json").read_bytes())
    for section, platforms in catalog.items():
        selected = result["media-"+section] = set()
        for item in platforms:
            if "url" in item:
                key="media-"+item["id"]
                rows = media_rows(data[key],item.get("format","yaml"),(info or {}).get(key,{}))
                selected.update(claims(rows))
    return result


def transition_domains(before, after):
    # An upstream withdrawal and a new claim in the same cycle cannot be
    # accepted as independent evidence that ownership has transferred.
    return {key:(rows if key.endswith("-ip") or before[key]==rows else
                 set(before[key]).union(rows)) for key,rows in after.items()}


def media_boundary(group, views, supplements, approved, disputed):
    other = set(disputed) | set(meta.CN_ROOTS) | {"+."+d for d in meta.WATCHED+meta.DOMESTIC}
    for mapping in (views,supplements):
        for key,rows in mapping.items():
            if not key.endswith("-ip") and meta.owner(key)!=group:
                other.update(rows)
    other.update(("+." if r.startswith("DOMAIN-SUFFIX,") else "")+r.split(",")[1]
                 for r in approved if r.startswith(("DOMAIN,","DOMAIN-SUFFIX,")))
    return meta.DomainIndex(other)


def choose_ai(previous, rows, views, fresh_support=True, disputed=(), fresh_networks=True,
              supplements=None):
    old = set(previous)
    denied = set(views["cn"]) | set(views["ads"])
    other = set().union(*(views[k] for k in ("google","microsoft","apple","media-global",
                                              "media-apac","crypto","software","telegram","youtube")))
    blocked = meta.DomainIndex(denied | set(disputed) | {"+.cn"} | {"+."+r for r in meta.DOMESTIC})
    if supplements is None:
        supplements = supplemental_owners(*from_checkout())
    secondary = meta.DomainIndex(set().union(*supplements.values()))
    other_domains = meta.DomainIndex(other | {"+."+d for d in meta.WATCHED})
    allowed = {r.split(",",1)[1] for r in old.intersection(rows)
               if r.startswith("DOMAIN-SUFFIX,") and is_ai_routing_rule(r)}
    zones = {"+."+a for a in allowed}
    programs={stable_process(r) for r in old if stable_process(r)}
    domestic_nets=None
    approved, pending = [], []
    for r in rows:
        if not is_ai_routing_rule(r):
            continue
        kind,h=r.split(",",1)
        if kind in {"DOMAIN","DOMAIN-SUFFIX"}:
            token=("+." if kind=="DOMAIN-SUFFIX" else "")+h
            special=(kind=="DOMAIN" and h in meta.CONTROL["ai_hosts"])
            if special and h not in denied and "+."+h not in denied and not {h,"+."+h}.intersection(disputed):
                approved.append(r)
                continue
            if (blocked.hits(token) and r not in meta.CONTROL["ai_prior"]) or (
                    kind=="DOMAIN-SUFFIX" and "DOMAIN,"+h in old and r not in old):
                pending.append(r)
                continue
            if r in old and boundary.is_suffix(h):
                pending.append(r)
                continue
        if (r in old and kind not in NETWORK_TYPES) or (r.startswith("DOMAIN-REGEX,") and sha(r.encode()) == REVIEWED_REGEX_SHA256):
            approved.append(r)
            continue
        kind, h = r.split(",", 1)
        if kind in NETWORK_TYPES:
            # The vendor may split an audited prefix or restore it. No new ASN,
            # wider scope, domestic overlap or expansion by simple vote.
            if domestic_nets is None:
                domestic_nets=meta.networks(views["cn-ip"])
            if (((fresh_support and fresh_networks) or r in old) and (kind=="IP-ASN" or
                    not any(meta.overlap(domestic_nets,[meta.NET(h.split(",")[0])])))):
                approved.append(r)
            else:
                pending.append(r)
            continue
        if stable_process(r) in programs:
            approved.append(r)
            continue
        entry = ("+." if kind == "DOMAIN-SUFFIX" else "") + h
        inside = kind in {"DOMAIN","DOMAIN-SUFFIX"} and meta.covered(h, zones)
        # A new standalone service does not need to be in a second AI feed. A known
        # product may retain a narrower child even when the other feed is offline.
        if (kind not in {"DOMAIN","DOMAIN-SUFFIX"} or blocked.hits(entry) or secondary.hits(entry) or
                h in meta.DANGEROUS or boundary.is_suffix(h) or
                (not inside and (not fresh_support or not boundary.eligible(h) or other_domains.hits(entry)))):
            pending.append(r)
        else:
            approved.append(r)
    return approved,pending


def check_contract(cache):
    # Daily sync may change data only. A new provider, URL or parser is a release decision.
    contract = json.loads((ROOT/"config/provider-contract.json").read_bytes())
    signature = {key:{k:v for k,v in item.items() if k not in {"payload","snapshot"}}
                 for key,item in cache.items()}
    if signature != contract or any(not (x.get("payload") or x.get("snapshot")) for x in cache.values()):
        raise ValueError("Provider interface change requires a template review")
    for key in ("ai-domain","ai-context","ai-regex","ai-voice","claude-inbound","crypto","media-linetv-domain"):
        if not cache.get(key,{}).get("payload"):
            raise ValueError("missing compatibility view: "+key)
    # The stop view is generated from active VPSDance and eligible MetaCubeX data.
    # A withdrawal from one vendor must not stall unrelated feeds if still covered.
    for hosts in meta.CONTROL["approved_ai_families"]:
        if not any("DOMAIN-SUFFIX,"+h in cache["ai-stop"]["payload"] for h in hosts):
            raise ValueError("missing essential AI service")
    for name, item in cache.items():
        if not re.fullmatch(re.escape(CDN) + r"(?:[a-z0-9-]+/)*[a-z0-9-]+\.(?:txt|yaml)", item["url"]):
            raise ValueError("unapproved provider origin")
        if len(json_bytes(item.get("payload",[]))) > 512*1024:
            raise ValueError("provider budget exceeded")


def metadata_files(rev,wanted):
    if not re.fullmatch("[0-9a-f]{40}",rev) or not wanted or len(wanted)>512:
        raise ValueError("invalid metadata revision or selection")
    if not all(re.fullmatch(r"geo/(?:geosite/(?:classical/)?|geoip/)[a-zA-Z0-9_.@!-]+\.list",p)
               and ".." not in p for p in wanted):
        raise ValueError("unsafe metadata path")
    try:
        blob=fetch("https://codeload.github.com/"+meta.META+"/tar.gz/"+rev,96*1024**2)
        files=meta.extract(blob,wanted)
    except (OSError,HTTPException,ValueError,EOFError,meta.tarfile.TarError):
        files={}
    total=sum(map(len,files.values()))
    if total>128*1024**2:raise ValueError("unpacked metadata budget")
    # Recover only from the very same commit, never from a moving branch.
    missing=sorted(wanted-files.keys())
    if missing:
        def get(path):
            try:return fetch("https://raw.githubusercontent.com/"+meta.META+"/"+rev+"/"+quote(path,safe="/@!-"))
            except (OSError,HTTPException,ValueError,EOFError):return None
        with ThreadPoolExecutor(max_workers=5) as pool:
            for i in range(0,len(missing),10):
                batch=missing[i:i+10]
                for path,data in zip(batch,pool.map(get,batch)):
                    if data is not None:
                        total+=len(data)
                        if total>128*1024**2:raise ValueError("unpacked metadata budget")
                        files[path]=data
    if not files:raise ValueError("no validated source members")
    return files


def claims(rows):
    return {r.replace("DOMAIN-SUFFIX,","+.").removeprefix("DOMAIN,") for r in rows
            if r.startswith(("DOMAIN,","DOMAIN-SUFFIX,"))}


def read_json(name):
    path=ROOT/name
    return json.loads(path.read_bytes()) if path.exists() else {}


def state_files(old,old_claims,details,status,items,now,views,previous_views):
    timestamp=now.isoformat()
    prior=old.get("items",{})
    issues={}
    for source,result in sorted(status.items()):
        failed=result.startswith("held")
        if failed:
            issues.update({k:v for k,v in prior.items() if v["source"]==source})
        keys=items.get(source,[])
        if failed or (result.startswith("quarantined") and not keys):keys=[*keys,"<component>"]
        for row in keys:
            key=sha((source+"\n"+row).encode())
            issues[key]={"source":source,"row":row,
                         "first_seen":prior.get(key,{}).get("first_seen",timestamp),
                         "reason":result.split(":")[1] if failed else "needs-evidence"}
    pending=dict(schema=1,items=dict(sorted(issues.items())),
                 retry_after={k:int(v) if int(v)==v else int(v)+1 for k,v in sorted(_pause.items()) if v>now.timestamp()})
    history=read_json("data/state/history.json")
    events=history.get("events",[])
    deltas={}
    for name,rows in views.items():
        before,after=set(previous_views[name]),set(rows)
        if before!=after:
            deltas[name]=dict(added=len(after-before),removed=len(before-after),
                              expansion=sum(r.startswith("+.") and r[2:] in before for r in after-before))
    if details!=old_claims or set(issues)!=set(prior) or deltas or not events:
        events.append({"at":timestamp,"inputs":sha(json_bytes(details)),"delta":deltas,
                       "opened":len(issues.keys()-prior.keys()),"resolved":len(prior.keys()-issues.keys())})
    recent=[e for e in events if now-dt.datetime.fromisoformat(e["at"])<=dt.timedelta(days=31)]
    if not recent:recent=events[-1:]
    return {"data/state/claims.json":json_bytes(details),"data/state/pending.json":json_bytes(pending),
            "data/state/history.json":json_bytes({"schema":1,"events":recent[-256:]})}


def acquire(artifacts=None):
    global _deadline
    _deadline=time.monotonic()+660
    try:
        last=json.loads((ROOT/"data/state/pending.json").read_bytes())
    except FileNotFoundError:
        last={}
    _pause.update({k:v for k,v in last.get("retry_after",{}).items() if v>time.time()})

    data, info = from_checkout()
    views, state = meta.read_state()
    status = {}
    suffixes = boundary.refresh(fetch, status)
    members = meta.read_members()
    catalog = json.loads((ROOT/"config/media-platforms.json").read_bytes())
    # The catalog also contains GeoSite-only entries, which have neither URL nor ID.
    media = {"media-"+item["id"]:("media-"+section,item["url"])
             for section,items in catalog.items() for item in items if "url" in item}
    urls = {"ai":AI_URL,"voice":VOICE_URL,"claude":CLAUDE_URL,
            **{k:url for k,(_,url) in media.items()}}
    def held(name, exc):
        status[name] = "held:"+type(exc).__name__
    disputed = set()
    supplements = supplemental_owners(data,info)
    previous_views = views
    cn_path=meta.CONTROL["cn_evidence_path"]
    tg_path=meta.CONTROL["telegram_evidence_path"]
    vp_cn=(ROOT/cn_path).read_bytes()
    saved_official=(ROOT/tg_path).read_bytes()
    if sha(saved_official)!=state["groups"]["telegram-ip"]["official_sha256"]:
        raise ValueError("untrusted Telegram baseline")
    base_cn=set(views["cn"])
    cn_original=set()
    held_items={}
    raw_claims={}
    rejected_software={}
    proposed_cn=None
    new_pair=None
    last_claims=read_json("data/state/claims.json")

    heads = {}
    refs = {(meta.META, "meta")}
    for url in urls.values():
        if url.startswith("https://raw.githubusercontent.com/"):
            owner,repo,branch,_ = urlsplit(url).path[1:].split("/",3)
            refs.add((owner+"/"+repo,branch))
    with ThreadPoolExecutor(max_workers=5) as pool:
        jobs = {p:pool.submit(revision,*p) for p in sorted(refs)}
        for p, job in jobs.items():
            try:
                heads[p] = job.result()
            except Exception:
                # Consumers report their own failure if their immutable ref is absent.
                continue
    def snapshot(url):
        if url == VOICE_URL:
            return fetch(url),None
        if url == CLAUDE_URL:
            return claude_snapshot(fetch(url)),None
        owner,repo,branch,path = urlsplit(url).path[1:].split("/",3)
        head = heads[(owner+"/"+repo,branch)]
        return fetch(f"https://raw.githubusercontent.com/{owner}/{repo}/{head}/{path}"),head

    def meta_source():
        rev = heads[(meta.META,"meta")]
        # Even unchanged snapshots are independently revalidated for the official Telegram list.
        wanted=meta.source_paths(meta.schema()) | meta.pattern_inputs() | meta.member_paths()
        return rev, metadata_files(rev,wanted)

    with ThreadPoolExecutor(max_workers=6) as pool:
        jobs = {n:pool.submit(snapshot,u) for n,u in urls.items()}
        bundle = pool.submit(meta_source)
        tg = pool.submit(fetch,meta.TELEGRAM)
        vpc = pool.submit(snapshot,meta.CONTROL["vps_cn_url"])
        try:
            proposed_cn,pair_head=vpc.result()
            paired,global_head=jobs["ai"].result()
            if global_head!=pair_head:raise ValueError("unpaired AI evidence")
            new_cn=parse_rows(proposed_cn,"yaml",AI_TYPES)
            validate_change("cn-evidence",parse_rows(vp_cn,"yaml",AI_TYPES),new_cn)
            new_pair=claims(new_cn)
            status["ai-cn"]="checked"
        except Exception as e:
            held("ai-cn",e)
            new_pair=None
        try:
            official = tg.result()
            if not official.strip():
                raise ValueError("empty official Telegram source")
            status["telegram-official"] = "checked"
        except Exception as e:
            held("telegram-official",e)
            official = b""
        try:
            rev, lists = bundle.result()
            lists, frozen = meta.checked_members(lists, members)
            status["meta-cn-overlap"]="held:PartialSource" if meta.CN_OVERLAP in frozen else "checked"
            status["meta-ai-cn"]="held:PartialSource" if meta.CN_PAIR in frozen else "checked"
            if "geo/geosite/cn.list" in lists:
                cn_original=meta.domains(lists["geo/geosite/cn.list"].decode("utf-8-sig").splitlines())
            for tag in meta.SOFTWARE:
                path="geo/geosite/"+tag+".list"
                if path in lists:
                    rejected_software[tag]=sorted(r for r in meta.domains(lists[path].decode("utf-8-sig").splitlines())
                                                  if not meta.software_service(tag,r))
            domestic_claims=set(lists[meta.CN_PAIR].decode("utf-8-sig").splitlines())
            domestic_claims.update(new_pair or claims(parse_rows(vp_cn,"yaml",AI_TYPES)))
            disputed.update(domestic_claims)
            for key,ts in meta.schema().items():
                if key.endswith("-ip"):continue
                try:
                    wanted=set(meta.project(key,ts,lists,official))
                    raw_claims[key]=wanted-set(views[key])
                except (KeyError,ValueError):continue
            protected = [("+." if r.startswith("DOMAIN-SUFFIX,") else "") + r.split(",",1)[1]
                         for r in info["ai"]["approved"] if r.startswith(("DOMAIN,","DOMAIN-SUFFIX,"))]
            ai_confirmed=set(protected)
            reserved=voice_prefixes(data["voice"])+valid_inbound(data["claude"])+[addr for rule,addr in DEDICATED_AI_NETWORKS if rule.startswith("IP-CIDR")]
            next_views,next_state = meta.candidate(views,state,rev,lists,official,status,protected,
                                                   reserved,disputed,frozen,ai_confirmed,supplements,domestic_claims if (new_pair and meta.CN_PAIR not in frozen) else ())
            if not new_pair or meta.CN_PAIR in frozen:
                # No new high-priority AI coverage when a domestic proof is missing.
                for key in ("ai","ai-native"):
                    if set(next_views[key])-set(views[key]):
                        next_views[key]=views[key]
                        next_state["groups"][key]=state["groups"][key]
                        status["meta-"+key]="held:DomesticEvidence"
            for key in ("ai","ai-native"):
                expanded=set(next_views[key])-set(views[key])
                denied=meta.DomainIndex(domestic_claims)
                ambiguous={r for r in expanded if denied.hits(r)}
                if ambiguous:
                    kept=sorted((set(next_views[key])-ambiguous) | (set(views[key])-set(next_views[key])))
                    next_views[key]=kept
                    next_state["groups"][key]=meta.record(key,kept,rev,lists,official)
                    status["meta-"+key]="quarantined:"+str(len(ambiguous))
            selected = meta.accepted_members(members, lists, status)
            frozen.update(meta.bound_service_growth(members,selected))
            meta.degrade_members(frozen, status)
            views,state,members=next_views,next_state,selected
        except Exception as e:
            held("patterns",e)
            held("meta-ai-cn",e)
            held("meta-cn-overlap",e)
            for category in meta.schema():
                held("meta-"+category,e)
        if status["meta-telegram-ip"].startswith("held") and status["telegram-official"]=="checked":
            status["telegram-official"]="held:Unconfirmed"
        if status["telegram-official"]=="checked" and status["meta-telegram-ip"] in ("checked","updated"):
            # An equivalent split of the official ranges can change the proof without changing the routes.
            state["groups"]["telegram-ip"]["official_sha256"]=sha(official)
            saved_official=official
        data["crypto"] = crypto_view(views)
        info["crypto"] = {"url":CRYPTO_URL,"commit":state["groups"]["crypto"]["commit"],"sha256":sha(data["crypto"])}
        evidence = transition_domains(previous_views, views)
        network_current = status["meta-cn-ip"] in {"checked","updated"}
        for key,job in jobs.items():
            try:
                fresh, commit = job.result()
                rec = {"url":urls[key],"sha256":sha(fresh)}
                if commit:
                    rec["commit"] = commit
                if key == "claude":
                    prefixes=valid_inbound(fresh)
                    meta.validate_delta("claude-ip",valid_inbound(data[key]),prefixes)
                    if fresh!=data[key] and not network_current:
                        raise ValueError("Stale domestic IP classification")
                    for source in ("cn-ip","telegram-ip","telegram-service-ip","netflix-ip"):
                        if list(meta.overlap(meta.networks(views[source]),meta.networks(prefixes))):
                            raise ValueError("Conflicting Claude address range")
                elif key == "voice":
                    if fresh!=data[key] and not network_current:
                        raise ValueError("Stale domestic IP classification")
                    prefixes = voice_prefixes(fresh)
                    validate_change(key,voice_prefixes(data[key]),prefixes)
                    if list(meta.overlap(meta.networks(views["cn-ip"]),meta.networks(prefixes))):
                        raise ValueError("voice domestic overlap")
                else:
                    fmt = "text" if key=="media-crunchyroll" else "yaml"
                    old = parse_rows(data[key],fmt,AI_TYPES)
                    new = parse_rows(fresh,fmt,AI_TYPES)
                    if key=="ai":
                        validate_change(key,old,new)
                        if new_pair is None:raise ValueError("AI evidence pair incomplete")
                        if status["meta-ai-cn"].startswith("held"):
                            disputed.update(members[meta.CN_PAIR].decode("utf-8-sig").splitlines())
                        disputed.update(new_pair)
                        disputed.update(cn_original-base_cn)
                        approved,pending = choose_ai(info[key]["approved"],new,evidence,
                                                     confirmed_views(status) and status["meta-ai-cn"]=="checked",disputed,network_current,supplements)
                        rec.update(approved=approved,pending=pending,
                                   narrowed=retained_apex(info[key],new,pending,evidence,disputed))
                    elif key.startswith("media-"):
                        old=media_rows(data[key],fmt,info[key])
                        if set(new)-set(old) and not confirmed_views(status):
                            raise ValueError("Stale domain classification")
                        guard=media_boundary(media[key][0],evidence,supplements,info["ai"]["approved"],disputed)
                        held_rows=review_media(key,old,new,guard)
                        if held_rows:rec["pending"]=held_rows
                if key=="ai" and (proposed_cn!=vp_cn or fresh!=data[key]):
                    rec["cn_sha256"]=sha(proposed_cn)
                if (rec["sha256"]==info[key]["sha256"] and (key!="ai" or vp_cn==proposed_cn) and rec.get("approved")==info[key].get("approved")
                        and rec.get("pending",[])==info[key].get("pending",[])
                        and rec.get("narrowed",[])==info[key].get("narrowed",[])):
                    status[key] = "checked"
                    continue
                trial = build({**data,key:fresh},{**info,key:rec},views)
                before = json.loads(build(data,info,views)["data/sources/source-cache.json"])["providers"]
                after = json.loads(trial["data/sources/source-cache.json"])["providers"]
                validate_update(before,after)
                check_contract(after)
                data[key],info[key] = fresh,rec
                if key=="ai":
                    vp_cn=proposed_cn
                    info[key]["cn_sha256"]=sha(vp_cn)
                status[key] = "updated"
            except Exception as e:
                held(key,e)
    for key in media:
        rejected=info[key].get("pending",[])
        if rejected and not status[key].startswith("held"):
            status[key]="quarantined:"+str(len(rejected))
            held_items[key]=rejected
    pending = info["ai"].get("pending",[])
    if pending and not status["ai"].startswith("held"):
        status["ai"] = "quarantined:"+str(len(pending))
    if status["ai"].startswith("held"):status["ai-cn"]="held:Pair"
    for key,raw_rows in raw_claims.items():
        gaps=raw_rows-set(views[key])
        if gaps:held_items["meta-"+key]=sorted(gaps)
    held_items["ai"]=pending
    if artifacts is not None:
        now=dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
        details={"recent_cn":recent_domestic(last_claims.get("recent_cn",[]),previous_views["cn"],views["cn"]),
                 "ai-domestic":sorted(claims(parse_rows(vp_cn,"yaml",AI_TYPES))),
                 "meta-ai-domestic":sorted(members[meta.CN_PAIR].decode("utf-8-sig").splitlines()),
                 "software_outside_scope":rejected_software or last_claims.get("software_outside_scope",{}),
                 "domestic_pending":sorted(cn_original-set(views["cn"])) if cn_original else last_claims.get("domestic_pending",[]),
                 "ai-commit":info["ai"]["commit"],"ai-cn-sha256":sha(vp_cn),
                 "sources":{k:v["sha256"] for k,v in sorted(info.items())},
                 "meta":{k:v["sha256"] for k,v in sorted(state["groups"].items())}}
        if not status["meta-ai-cn"].startswith("held"):
            details["meta-cn-proof"]=dict(commit=rev,sha256=sha(members[meta.CN_PAIR]))
        else:details["meta-cn-proof"]=last_claims.get("meta-cn-proof")
        if (last_claims.get("meta-cn-proof") or {}).get("sha256")==sha(members[meta.CN_PAIR]):
            details["meta-cn-proof"]=last_claims["meta-cn-proof"]
        artifacts.update({cn_path:vp_cn,tg_path:saved_official})
        artifacts.update(state_files(last,last_claims,details,status,held_items,now,views,previous_views))
        artifacts.update({boundary.FILE:json_bytes(suffixes), meta.MEMBERS:meta.member_bytes(members)})
    return data,info,views,state,status


def report(status):
    (ROOT/".cache").mkdir(exist_ok=True)
    (ROOT/".cache/source-status.json").write_bytes(json_bytes(status))
    print(json.dumps(status,sort_keys=True))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf8") as stream:
            stream.write("### Source checks\n\n" + "".join(f"- {k} — {v}\n" for k,v in sorted(status.items())))
    for name,value in status.items():
        if value.startswith(("held","quarantined")):
            print(f"::warning::{name} {value}. Only approved entries can be published.")

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    extras = {}
    if args.fetch:
        raw,info,views,state,status = acquire(extras)
        report(status)
    else:
        raw,info = from_checkout()
        views,state = meta.read_state()
        members = meta.read_members()
        meta.checked_members(members, members)
        extras = {boundary.FILE:json_bytes(boundary.read()), meta.MEMBERS:meta.member_bytes(members)}
        for f in ("claims","history","pending"):
            path="data/state/"+f+".json"
            extras[path]=json_bytes(read_json(path))
        evidence=read_json("data/state/claims.json")
        for f in ("cn_evidence_path","telegram_evidence_path"):
            path=meta.CONTROL[f]
            extras[path]=(ROOT/path).read_bytes()
        if sha(extras[meta.CONTROL["cn_evidence_path"]])!=evidence["ai-cn-sha256"] or (
                sha(extras[meta.CONTROL["telegram_evidence_path"]])!=state["groups"]["telegram-ip"]["official_sha256"]):
            raise ValueError("evidence digest mismatch")
        if sha(members[meta.CN_PAIR])!=evidence["meta-cn-proof"]["sha256"]:
            raise ValueError("category evidence mismatch")
    if raw["crypto"] != crypto_view(views):
        raise ValueError("Unverified crypto view")
    outputs={}
    meta_outputs=meta.outputs(views,state)
    regular=build(raw,info,views,state["patterns"],extras)
    for category in (extras,meta_outputs,regular):
        for name,value in category.items():
            if name in outputs and outputs[name]!=value:raise ValueError("competing writes")
            outputs[name]=value

    current = json.loads(outputs["data/sources/source-cache.json"])["providers"]
    check_contract(current)
    if args.fetch:
        validate_update(json.loads((ROOT/"data/sources/source-cache.json").read_bytes())["providers"], current)
    allowed=set(read_json("config/layout.json")["allowed"])-{"data/state/verified.json"}
    limits=meta.CONTROL["control"]
    for key,value in outputs.items():
        if key.startswith("rules/sets/"):
            if len(value)>limits["max_part_bytes"]:raise ValueError("rule file exceeds deployment budget: "+key)
            if len(value)*10>=8*limits["max_part_bytes"]:print("::warning::Provider near size limit "+key)
    if sum(map(len,outputs.values()))>limits["max_total_bytes"]:raise ValueError("generation size budget")
    if set(outputs)!=allowed:
        raise ValueError("invalid output contract "+str(sorted(set(outputs)^allowed)))
    changed = []
    for name, contents in outputs.items():
        file = ROOT / name
        if file.exists() and file.read_bytes() == contents:
            continue
        if not args.fetch:
            raise ValueError("Generated source is out of sync: " + name)
        file.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=file.parent, delete=False) as stream:
            stream.write(contents)
            temporary = Path(stream.name)
        temporary.replace(file)
        changed.append(name)
    print(json.dumps({"verified": True, "changed": changed,
                      "counts": json.loads(outputs["data/sources/source-cache.json"])["counts"]}, ensure_ascii=True))


if __name__ == "__main__":
    main()
