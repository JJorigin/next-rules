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


ROOT = Path(__file__).resolve().parent.parent
AI_URL = "https://raw.githubusercontent.com/VPSDance/ai-proxy-rules/main/rules/clash/global.yaml"
VOICE_URL = "https://openai.com/chatgpt-voice.json"
CRYPTO_URL = "https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo/geosite/category-cryptocurrency.list"
CRYPTO_FILE = "rules/crypto.yaml"
OWN_RAW = "https://raw.githubusercontent.com/JJorigin/next-rules/main/"
DOMAIN_TYPES = {"DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-REGEX", "DOMAIN-KEYWORD", "GEOSITE"}
NETWORK_TYPES = {"IP-CIDR", "IP-CIDR6", "IP-ASN"}
SHARED_AI_HOSTS = {
    "lh3.googleusercontent.com", "aigc.s3.amazonaws.com", "dnznrvs05pmza.cloudfront.net",
    "static-oiioii-sg.hogiai.cn", "img-1336283408.cos.accelerate.myqcloud.com",
    "commerce-api-sg.capcut.com", "edit-api-sg.capcut.com", "frontier-sg.capcut.com", "v16-cc.capcut.com",
    "sf16-web-login-neutral.capcutstatic.com", "sf16-web-tos-buz.capcutstatic.com",
    "p16-seeyou-sg.ibyteimg.com", "p19-dreamina-sign-sg.ibyteimg.com",

    "location.microsoft.com",
    "cdn.growthbook.io",
    "cdn.usefathom.com",
    "abtestvm-sg.bytedance.com",
    "starling.zijieapi.com",
    "sf16-short-sg.bytedapm.com",
    "bing-shopping.microsoft-falcon.io",
    "developer.meta.com",
    "api.cloudflare.com",
    "google.com",
    "microsoft.com",
    "amazonaws.com",
    "googleapis.com",
    "api.statsig.com",
    "auth0.com",
    "aws.dev",
    "awsapps.com",
    "awsstatic.com",
    "byteoversea.com",
    "challenges.cloudflare.com",
    "client-telemetry.us-east-1.amazonaws.com",
    "cloudflare.com",
    "cognito-identity.us-east-1.amazonaws.com",
    "console.aws.a2z.com",
    "events.statsigapi.net",
    "featuregates.org",
    "in.appcenter.ms",
    "intercom.io",
    "intercomcdn.com",
    "lf3-static.bytednsdoc.com",
    "odc.officeapps.live.com",
    "self.events.data.microsoft.com",
    "sso.amazonaws.com",
    "statsigapi.net",
    "storage.googleapis.com",
    "stripe.com",
}
SHARED_AI_SUFFIXES = ("stripe.com", "myqcloud.com", "volces.com", "cloudflareinsights.com", "algolia.net", "launchdarkly.com", "identrust.com", "segment.io", "msn.com", "msn.cn", "cloudflareinsights.com", "datadoghq.com", "datadoghq.eu", "sentry.io")
# Datadog also serves browser telemetry from separate region-specific domains.
DATADOG_BROWSER = re.compile(r"(?:^|\.)browser-intake(?:-[a-z0-9]+)?-datadoghq\.(?:com|eu)$")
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


def fetch(url: str, limit=MAX_BYTES) -> bytes:
    from http.client import IncompleteRead
    from time import sleep
    from urllib.error import HTTPError
    for attempt in range(3):
        try:
            return fetch_once(url,limit)
        except (OSError,IncompleteRead) as exc:
            if attempt == 2 or (isinstance(exc,HTTPError) and exc.code not in (408,429,500,502,503,504)):
                raise
            sleep(2**attempt)


def fetch_once(url: str, limit=MAX_BYTES) -> bytes:
    if urlsplit(url).netloc not in {"api.github.com","raw.githubusercontent.com","codeload.github.com","core.telegram.org","openai.com"} or not url.startswith("https://"):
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
        data = response.read(limit + 1)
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
    for row in rows:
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


def is_ai_routing_rule(row: str) -> bool:
    kind, _, value = row.partition(",")
    value = value.split(",", 1)[0].lower().rstrip(".")
    if kind in NETWORK_TYPES:
        return (kind, value) in DEDICATED_AI_NETWORKS
    if kind in {"DOMAIN-KEYWORD", "GEOSITE"}:
        return False
    if kind in {"DOMAIN", "DOMAIN-SUFFIX"}:
        return value not in SHARED_AI_HOSTS and not DATADOG_BROWSER.search(value) and not any(
            value == suffix or value.endswith("." + suffix) for suffix in SHARED_AI_SUFFIXES
        )
    return True


def build(raw: dict[str, bytes], source_info: dict[str, dict], views=None) -> dict[str, bytes]:
    if views is None:
        views, _ = meta.read_state()
    catalog = json.loads((ROOT / "v2/data/media-platforms.json").read_text(encoding="utf-8"))
    ai_rows = parse_rows(raw["ai"], "yaml", AI_TYPES)
    approved = set(source_info["ai"]["approved"])
    active = [row for row in ai_rows if row in approved and is_ai_routing_rule(row)]
    excluded = [row for row in ai_rows if row not in approved or not is_ai_routing_rule(row)]
    exact = [row for row in active if row.startswith(("DOMAIN,", "DOMAIN-SUFFIX,"))]
    regex = [row for row in active if row.startswith("DOMAIN-REGEX,")]
    deferred = [row for row in active if not row.startswith(("DOMAIN,", "DOMAIN-SUFFIX,", "DOMAIN-REGEX,"))]
    if not exact or Counter(exact + regex + deferred + excluded) != Counter(ai_rows):
        raise ValueError("AI type partition is incomplete")
    voice = voice_prefixes(raw["voice"])
    crypto = parse_rows(raw["crypto"], "yaml", DOMAIN_TYPES)
    ai_context_url = OWN_RAW + "rules/ai/context.yaml"
    ai_domain_url = OWN_RAW + "rules/ai/domains-exact.yaml"
    outputs = {
        "v2/data/ai-native.json": json_bytes(meta.seeds(views,exact)),
        "rules/ai/upstream-global.yaml": raw["ai"],
        "rules/ai/domains-exact.yaml": render_yaml(exact, "AI 服务域名", AI_URL),
        "rules/ai/domains-regex.yaml": render_yaml(regex, "AI 服务域名匹配", AI_URL),
        "rules/ai/context.yaml": render_yaml(deferred, "AI 服务补充条件", AI_URL),
        "rules/ai/voice-ip.yaml": render_yaml(voice, "ChatGPT 语音 IP", VOICE_URL),
        "test/fixtures/openai-voice.json": raw["voice"],
        CRYPTO_FILE: raw["crypto"],
    }
    cache = {
        # URL and local path migrations keep old AI views out of the current cache.
        "ai-context": {"url": ai_context_url + "?v=3.0", "legacyUrl": ai_context_url,
                       "behavior": "classical", "format": "yaml", "payload": deferred},
        "ai-domain": {"url": ai_domain_url + "?v=3.0", "legacyUrl": ai_domain_url,
                      "behavior": "classical", "format": "yaml", "payload": exact},
        "ai-regex": {"url": OWN_RAW + "rules/ai/domains-regex.yaml", "behavior": "classical", "format": "yaml", "payload": regex},
        "ai-voice": {"url": OWN_RAW + "rules/ai/voice-ip.yaml", "behavior": "ipcidr", "format": "yaml", "payload": voice},
        "crypto": {"url": OWN_RAW + CRYPTO_FILE + "?v=3.0", "legacyUrl": CRYPTO_URL,
                   "behavior": "classical", "format": "yaml", "payload": crypto},
    }
    counts = {"ai_total": len(ai_rows), "ai_exact": len(exact), "ai_regex": len(regex),
              "ai_deferred": len(deferred), "ai_excluded": len(excluded), "voice_official": len(voice)}
    for section in ("global", "apac"):
        for item in catalog[section]:
            if "url" not in item:
                continue
            key = "media-" + item["id"]
            format = item.get("format", "yaml")
            rows = parse_rows(raw[key], format, AI_TYPES)
            domains = [row for row in rows if row.split(",", 1)[0] in DOMAIN_TYPES]
            if not domains:
                raise ValueError("No domain rules for " + key)
            snapshot = "rules/media/upstream/" + item["id"] + (".txt" if format == "text" else ".yaml")
            outputs[snapshot] = raw[key]
            generated = "rules/media/" + item["id"] + "-domains.yaml"
            outputs[generated] = render_yaml(domains, item["name"] + " 域名", item["url"])
            cache[key] = {"url": OWN_RAW + snapshot, "legacyUrl": item["url"],
                          "behavior": "classical", "format": format, "payload": rows}
            # Concord 0.9.6 counts cold text seeds but does not route them.
            # Use the normalized domain-only YAML while retaining the original source.
            if key == "media-crunchyroll":
                if len(domains) != len(rows):
                    raise ValueError("Review Crunchyroll before adding network rules")
                cache[key].update(url=OWN_RAW + generated, format="yaml")
            if key == "media-linetv" or len(domains) != len(rows):
                cache[key + "-domain"] = {"url": OWN_RAW + generated, "behavior": "classical", "format": "yaml", "payload": domains}
    # Store the long lists only once. The test harness reads these exact public files.
    for name, rows in views.items():
        if name == "crypto":
            continue
        key = name if name == "telegram-ip" else "meta-" + name
        cache[key] = {"url": OWN_RAW + "rules/meta/" + name + ".txt",
                      "behavior": "ipcidr" if name.endswith("-ip") else "domain",
                      "format": "text", "snapshot": "rules/meta/" + name + ".txt"}
    cn = meta.networks(views["cn-ip"])
    overlaps = set()
    for name in ("google-ip","netflix-ip","telegram-ip"):
        overlaps.update(meta.overlap(cn,meta.networks(views[name])))
    if list(meta.overlap(cn,meta.networks(voice))):
        raise ValueError("Conflicting voice network")
    if len(overlaps)>64:
        raise ValueError("Unexpected number of shared networks")
    outputs["v2/data/cn-conflicts.json"] = json_bytes(sorted(overlaps))
    outputs["v2/data/source-cache.json"] = json_bytes({
        "schema": 2, "upstream_ai": {"url": AI_URL, "payload": ai_rows, "excluded": excluded},
        "counts": counts, "providers": cache,
    })
    outputs["rules/sources.json"] = json_bytes({"schema": 1, "sources": source_info, "counts": counts})
    return outputs


def from_checkout() -> tuple[dict[str, bytes], dict[str, dict]]:
    info = json.loads((ROOT / "rules/sources.json").read_text(encoding="utf-8"))["sources"]
    data = {"ai": (ROOT / "rules/ai/upstream-global.yaml").read_bytes(),
            "voice": (ROOT / "test/fixtures/openai-voice.json").read_bytes(),
            "crypto": (ROOT / CRYPTO_FILE).read_bytes()}
    for key in info:
        if key.startswith("media-"):
            prefix = ROOT / ("rules/media/upstream/" + key.removeprefix("media-"))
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
        if new < old * 0.7 or new > max(old * 2, old + 10):
            raise ValueError("Unusual rule count change needs review: " + key)
    for key in ("ai-domain", "ai-voice", "crypto"):
        if not current.get(key, {}).get("payload"):
            raise ValueError("Empty required provider: " + key)


def revision(repo, branch):
    sha1 = json.loads(fetch(f"https://api.github.com/repos/{repo}/commits/{branch}"))["sha"]
    if not re.fullmatch("[a-f0-9]{40}", sha1):
        raise ValueError("invalid revision")
    return sha1


def crypto_view(views):
    # Project-specific additions stay narrow. Gate's socket goes AFTER domestic address checks.
    required = {"+."+name for name in ("aicoin.com","aicoinstorge.com","solscan.io","dydx.trade","bitmart.com")}
    rows = [("DOMAIN-SUFFIX,"+s[2:] if s.startswith("+.") else "DOMAIN,"+s)
            for s in sorted(set(views["crypto"]) | required)]
    return render_yaml(rows, "交易所与行情服务，国内域名优先", CRYPTO_URL)


def validate_change(key, old, new):
    a, b = set(old), set(new)
    if not b or len(b)!=len(new) or len(b)*10 < len(a)*7:
        raise ValueError("truncated or duplicate source")
    if len(a-b)>max(1,len(a)//10) or len(b-a)>max(3,len(a)//4):
        raise ValueError("unexpected churn")
    if key == "voice":
        meta.validate_delta("voice-ip", old, new)
        if any(n.prefixlen < (20 if n.version == 4 else 32) for n in map(meta.NET, b-a)):
            raise ValueError("unexpected broad voice network")
        return
    if key.startswith("media-"):
        if {r for r in a if not r.startswith(("DOMAIN,","DOMAIN-SUFFIX,"))} != {
                r for r in b if not r.startswith(("DOMAIN,","DOMAIN-SUFFIX,"))}:
            raise ValueError("changed media rule types")
        # Only grow within a platform's approved zones. Shared CDNs are not platform-owned.
        zones = [r.split(",")[1] for r in old if r.startswith("DOMAIN-SUFFIX,") and
                 not any(meta.parent(r.split(",")[1],x) for x in meta.DANGEROUS)]
        for rule in b-a:
            if not any(meta.parent(rule.split(",")[1],h) for h in zones):
                raise ValueError("unconfirmed media scope")
        if not any(r in b for r in a if r.startswith("DOMAIN-SUFFIX,")):
            raise ValueError("missing media service")


def choose_ai(previous, rows, views):
    old = set(previous)
    denied = set(views["cn"]) | set(views["ads"])
    support = set(views["ai"]) | set(views["ai-native"])
    other = set().union(*(views[k] for k in ("google","microsoft","apple","media-global","media-apac","crypto","software","telegram","youtube")))
    allowed = {r.split(",",1)[1] for r in old if r.startswith("DOMAIN-SUFFIX,") and is_ai_routing_rule(r)}
    approved, pending = [], []
    for r in rows:
        if not is_ai_routing_rule(r):
            continue
        if r in old:
            approved.append(r)
            continue
        kind, h = r.split(",", 1)
        # No newly discovered network, regex, process, generic CDN or shared root is authorized by one feed.
        if kind not in {"DOMAIN","DOMAIN-SUFFIX"} or meta.covered(h, denied) or h in meta.DANGEROUS:
            pending.append(r)
            continue
        inside = any(meta.parent(h,base) for base in allowed)
        corroborated = meta.covered(h,support,kind=="DOMAIN-SUFFIX")
        if (inside or (corroborated and not meta.covered(h,other))) and not any(
                meta.parent(h,zone) and not inside for zone in meta.DANGEROUS):
            approved.append(r)
        else:
            pending.append(r)
    return approved,pending


def check_contract(cache):
    for key in ("ai-domain","ai-context","ai-regex","ai-voice","crypto","media-linetv-domain"):
        if not cache.get(key,{}).get("payload"):
            raise ValueError("missing compatibility view: "+key)
    for host in ("openai.com","chatgpt.com","claude.ai","grokusercontent.com","spacexsi.com"):
        if "DOMAIN-SUFFIX,"+host not in cache["ai-domain"]["payload"]:
            raise ValueError("missing essential AI service")
    for name, item in cache.items():
        if item["url"].split("?")[0].startswith(OWN_RAW+"rules/") is False:
            raise ValueError("unapproved provider origin")
        if len(json_bytes(item.get("payload",[]))) > 512*1024:
            raise ValueError("provider budget exceeded")


def acquire():
    data, info = from_checkout()
    views, state = meta.read_state()
    status = {}
    catalog = json.loads((ROOT/"v2/data/media-platforms.json").read_bytes())
    urls = {"ai":AI_URL,"voice":VOICE_URL, **{"media-"+item["id"]:item["url"]
            for section in catalog.values() for item in section if "url" in item}}
    def held(name, exc):
        status[name] = "held:"+type(exc).__name__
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
            except Exception as e:
                held(p[0],e)
    def snapshot(url):
        if url == VOICE_URL:
            return fetch(url),None
        owner,repo,branch,path = urlsplit(url).path[1:].split("/",3)
        head = heads[(owner+"/"+repo,branch)]
        return fetch(f"https://raw.githubusercontent.com/{owner}/{repo}/{head}/{path}"),head

    def meta_source():
        rev = heads[(meta.META,"meta")]
        # Even unchanged snapshots are independently revalidated for the official Telegram list.
        raw = fetch("https://codeload.github.com/"+meta.META+"/tar.gz/"+rev, 96*1024*1024)
        return rev, meta.extract(raw,meta.source_paths(meta.schema()))

    with ThreadPoolExecutor(max_workers=6) as pool:
        jobs = {n:pool.submit(snapshot,u) for n,u in urls.items()}
        bundle = pool.submit(meta_source)
        tg = pool.submit(fetch,meta.TELEGRAM)
        try:
            official = tg.result()
        except Exception as e:
            held("telegram-official",e)
            official = b""
        try:
            rev, lists = bundle.result()
            protected = [("+." if r.startswith("DOMAIN-SUFFIX,") else "") + r.split(",",1)[1]
                         for r in info["ai"]["approved"] if r.startswith(("DOMAIN,","DOMAIN-SUFFIX,"))]
            views,state = meta.candidate(views,state,rev,lists,official,status,protected,voice_prefixes(data["voice"]))
        except Exception as e:
            held("meta",e)
        data["crypto"] = crypto_view(views)
        info["crypto"] = {"url":CRYPTO_URL,"commit":state["groups"]["crypto"]["commit"],"sha256":sha(data["crypto"])}
        for key,job in jobs.items():
            try:
                fresh, commit = job.result()
                rec = {"url":urls[key],"sha256":sha(fresh)}
                if commit:
                    rec["commit"] = commit
                if key == "voice":
                    prefixes = voice_prefixes(fresh)
                    validate_change(key,voice_prefixes(data[key]),prefixes)
                    if list(meta.overlap(meta.networks(views["cn-ip"]),meta.networks(prefixes))):
                        raise ValueError("voice domestic overlap")
                else:
                    fmt = "text" if key=="media-crunchyroll" else "yaml"
                    old = parse_rows(data[key],fmt,AI_TYPES)
                    new = parse_rows(fresh,fmt,AI_TYPES)
                    validate_change(key,old,new)
                    if key=="ai":
                        approved,pending = choose_ai(info[key]["approved"],new,views)
                        rec.update(approved=approved,pending=pending)
                        if pending:
                            status["ai-review"] = "quarantined:"+str(len(pending))
                if rec["sha256"]==info[key]["sha256"] and rec.get("approved")==info[key].get("approved"):
                    status[key] = "checked"
                    continue
                trial = build({**data,key:fresh},{**info,key:rec},views)
                before = json.loads(build(data,info,views)["v2/data/source-cache.json"])["providers"]
                after = json.loads(trial["v2/data/source-cache.json"])["providers"]
                validate_update(before,after)
                check_contract(after)
                data[key],info[key] = fresh,rec
                status[key] = "updated"
            except Exception as e:
                held(key,e)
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
    if args.fetch:
        raw,info,views,state,status = acquire()
        report(status)
    else:
        raw,info = from_checkout()
        views,state = meta.read_state()
    if raw["crypto"] != crypto_view(views):
        raise ValueError("Unverified crypto view")
    outputs = {**meta.outputs(views,state), **build(raw,info,views)}
    current = json.loads(outputs["v2/data/source-cache.json"])["providers"]
    check_contract(current)
    if args.fetch:
        validate_update(json.loads((ROOT/"v2/data/source-cache.json").read_bytes())["providers"], current)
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
                      "counts": json.loads(outputs["v2/data/source-cache.json"])["counts"]}, ensure_ascii=True))


if __name__ == "__main__":
    main()
