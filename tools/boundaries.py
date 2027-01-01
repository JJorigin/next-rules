"""Domain and shared hosting boundaries. This module never executes remote expressions."""
import datetime
import hashlib
from http.client import HTTPException
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
FILE = "data/meta/suffixes.json"
URL = "https://publicsuffix.org/list/public_suffix_list.dat"
NOTICE = "Public Suffix List, Mozilla Public License 2.0 https://mozilla.org/MPL/2.0/"
RESERVED = {"example","test","localdomain","invalid","localhost","internal","local","lan","home","arpa","onion"}
SHARED = {"example.org","example.net","example.com","amazonaws.com","cloudfront.net","azurewebsites.net","azureedge.net","akamaized.net",
          "akamaihd.net","cloudflare.com","appspot.com","vercel.app","pages.dev",
          "github.io","workers.dev","myqcloud.com","volces.com","aliyuncs.com",
          "googleusercontent.com","googleapis.com","run.app","azure.com","windows.net",
          "fastly.net","fastly-edge.com","azurefd.net","netlify.app","herokuapp.com"}
LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")

def parse(data):
    text = data.decode("utf-8-sig")
    if not (text.startswith("//") and "Mozilla Public" in text and
            text.strip().endswith("// ===END PRIVATE DOMAINS===") and
            "// ===BEGIN ICANN DOMAINS===" in text):
        raise ValueError("Missing PSL sections")
    rules, private_names = set(), set()
    is_private = False
    for line in text.splitlines():
        line = line.strip()
        if line == "// ===BEGIN PRIVATE DOMAINS===":
            is_private = True
        if not line or line.startswith(("//", "!")):
            # A wildcard exception must never be used to expand an automated authorization.
            continue
        wildcard = line.startswith("*.")
        name = line.removeprefix("*.").encode("idna").decode().lower()
        if not all(LABEL.fullmatch(x) for x in name.split(".")):
            raise ValueError("Invalid public suffix")
        rules.add(("*." if wildcard else "") + name)
        if is_private:
            private_names.add(name)
    check(rules)
    return {"rules": sorted(rules), "private": sorted(private_names)}

def check(rules):
    if not (8000 < len(rules) < 40000 and
            {"cn","com","co.uk","com.cn","com.au","github.io","appspot.com","*.ck"} <= set(rules)):
        raise ValueError("Invalid public suffix list")

def snapshot(data, now):
    return {"source": URL, "license": NOTICE, "sampled": now.isoformat(),
            "sha256": hashlib.sha256(data).hexdigest(), **parse(data)}

def read():
    return validate(json.loads((ROOT / FILE).read_bytes()))


def validate(record):
    check(record["rules"])
    if (not re.fullmatch("[a-f0-9]{64}",record["sha256"]) or
            not {"github.io","appspot.com","pages.dev"} <= set(record["private"]) or
            not set(record["private"]) <= {s.removeprefix("*.") for s in record["rules"]} or
            record["rules"] != sorted(set(record["rules"])) or
            record["private"] != sorted(set(record["private"])) or
            record["source"] != URL or record["license"] != NOTICE):
        raise ValueError("Unexpected suffix source")
    return record

def install(record):
    global exact, wild, private, tlds
    tlds = frozenset(s.rsplit(".",1)[-1] for s in record["rules"])
    private = frozenset(record["private"])
    exact = frozenset(s for s in record["rules"] if not s.startswith("*."))
    wild = frozenset(s[2:] for s in record["rules"] if s.startswith("*."))

def refresh(fetch, status, now=None):
    old = read()
    install(old)
    now = now or datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    status["suffixes"] = "checked"
    if now - datetime.datetime.fromisoformat(old["sampled"]) < datetime.timedelta(days=1):
        return old
    try:
        new = validate(snapshot(fetch(URL), now))
        before, after = set(old["rules"]), set(new["rules"])
        if len(new["private"]) < .95*len(old["private"]) or len(after-before) > len(before)//20 or len(before-after) > len(before)//50:
            raise ValueError("Unusual suffix change")
        install(new)
        if before != after or old["private"] != new["private"]:
            status["suffixes"] = "updated"
        return new
    except (OSError,ValueError,HTTPException,EOFError) as exc:
        status["suffixes"] = "held:"+type(exc).__name__
        return old

def is_suffix(name):
    return "." not in name or name in exact or name.partition(".")[2] in wild

def shared(name):
    parts = name.split(".")
    # Reject new tenants of private hosting zones, even if their hostname looks like a brand.
    return (parts[-1] not in tlds or parts[-1] in RESERVED or any(".".join(parts[i:]) in SHARED or
           ".".join(parts[i:]) in private for i in range(len(parts))))

def eligible(name):
    return (not is_suffix(name) and not shared(name) and
            all(LABEL.fullmatch(label) for label in name.split(".")))


install(read())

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

def shared_ai(host):
    return (host in SHARED_AI_HOSTS or DATADOG_BROWSER.search(host) is not None or
            any(host == s or host.endswith("."+s) for s in SHARED_AI_SUFFIXES))
