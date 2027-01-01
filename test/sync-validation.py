"""Check failure boundaries in the data synchronizer without network access."""
import importlib.util
import json
from collections import Counter
from pathlib import Path
import unittest
from urllib.request import Request

spec = importlib.util.spec_from_file_location("source_sync", Path(__file__).resolve().parent.parent / "tools/sync-rules.py")
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


class SourceValidation(unittest.TestCase):
    def test_authentication_is_not_forwarded_to_another_origin(self):
        request = Request("https://api.github.com/original", headers={"Authorization": "Bearer fixture-value"})
        redirect = sync.SafeRedirect()
        for destination in ["http://api.github.com/other", "https://api.github.com:444/other", "https://example.com/other"]:
            with self.subTest(destination=destination):
                changed = redirect.redirect_request(request, None, 302, "Found", {}, destination)
                self.assertIsNone(changed.get_header("Authorization"))
        same = redirect.redirect_request(request, None, 302, "Found", {}, "https://api.github.com/renamed")
        self.assertEqual(same.get_header("Authorization"), "Bearer fixture-value")

    def test_duplicate_key_cannot_silently_replace_rules(self):
        with self.assertRaises(ValueError):
            sync.parse_rows(b"payload: [DOMAIN,one.example]\npayload: []\n", "yaml", sync.AI_TYPES)

    def test_empty_or_unsupported_upstream_is_rejected(self):
        for data in [b"payload: []\n", b"<html>unavailable</html>", b"payload:\n  - MATCH,DIRECT\n"]:
            with self.subTest(data=data), self.assertRaises(ValueError):
                sync.parse_rows(data, "yaml", sync.AI_TYPES)

    def test_sync_rejects_missing_or_abnormal_sources(self):
        previous = {key: {"payload": ["test"] * 20} for key in ("ai-domain", "ai-voice", "claude-inbound", "crypto", "media-test")}
        sync.validate_update(previous, previous)
        sync.validate_update(previous, {**previous,"media-test":{"payload":["DOMAIN,b%d.example.com"%i for i in range(500)]}})
        for count in (0, 13):
            with self.assertRaises(ValueError):
                sync.validate_update(previous, {**previous, "media-test": {"payload": ["test"] * count}})
        with self.assertRaises(ValueError):
            sync.validate_update(previous, {key: value for key, value in previous.items() if key != "media-test"})

    def test_bad_address_is_rejected(self):
        with self.assertRaises(ValueError):
            sync.parse_rows(b"IP-CIDR,not-an-address/32", "text", sync.NETWORK_TYPES)

    def test_claude_inbound_only(self):
        raw, info = sync.from_checkout()
        rows = sync.valid_inbound(raw["claude"])
        v4 = [r for r in rows if ":" not in r]
        v6 = [r for r in rows if ":" in r]
        fence = chr(96)*3
        body = "## Inbound IP addresses\n" + "".join(
            f"### IPv{family}\n\n{fence}text wrap\n" + "\n".join(group) + f"\n{fence}\n"
            for family, group in [(4,v4),(6,v6)])
        split = list(map(str,sync.meta.NET(v4[0]).subnets()))
        repartitioned = split+v4[1:]+v6
        self.assertEqual(sync.validate_inbound_prefixes(repartitioned),repartitioned)
        sync.meta.validate_delta("claude-ip",rows,repartitioned)
        with self.assertRaisesRegex(ValueError,"Ambiguous"):
            sync.validate_inbound_prefixes(rows+split[:1])
        outside = "## Outbound IP addresses\n" + fence + "\nnot-an-inbound-range\n" + fence + "\n"
        self.assertEqual(sync.claude_prefixes((outside+body+outside).encode()), rows)
        for bad in [outside, body+body, body[:-3], body.replace(v4[0],v6[0]),
                    body.replace(v4[0],v4[0]+"\n"+v4[0]),
                    body.replace(v6[0],"::/0"),body.replace(v4[0],"untrusted")]:
            with self.assertRaises(ValueError):
                sync.claude_prefixes(bad.encode())
        for bad in [raw["claude"]+b"payload: []\n",b"payload: []",b"payload: [bad]"]:
            with self.assertRaises(ValueError):
                sync.valid_inbound(bad)
        views,_=sync.meta.read_state()
        with self.assertRaisesRegex(ValueError,"Conflicting official Claude"):
            sync.build(raw,info,{**views,"cn-ip":views["cn-ip"]+rows})

    def test_voice_keeps_official_prefixes_without_expansion(self):
        official = b'{"prefixes":[{"ipv4Prefix":"9.9.9.9/32"},{"ipv6Prefix":"2606:4700:4700::1111/128"}]}'
        self.assertEqual(sync.voice_prefixes(official), ["9.9.9.9/32", "2606:4700:4700::1111/128"])
        for invalid in [
            b'{"prefixes":[]}',
            b'{"prefixes":[{"ipv6Prefix":"9.9.9.9/32"}]}',
            b'{"prefixes":[{"ipv4Prefix":151587081}]}',
            b'{"prefixes":[{"ipv4Prefix":"192.168.1.0/24"}]}',
            b'{"prefixes":[{"ipv4Prefix":"224.0.0.0/4"}]}',
            b'{"prefixes":[{"ipv4Prefix":"9.9.9.9/32","ipv6Prefix":"2606:4700:4700::1111/128"}]}',
        ]:
            with self.subTest(data=invalid), self.assertRaises(ValueError):
                sync.voice_prefixes(invalid)

    def test_ai_views_preserve_source_and_exclude_shared_services(self):
        raw, metadata = sync.from_checkout()
        generated = sync.build(raw, metadata)
        cache = json.loads(generated['data/sources/source-cache.json'])
        complete = sync.parse_rows(raw['ai'], 'yaml', sync.AI_TYPES)
        rows = [row for name in ['ai-domain','ai-regex','ai-context'] for row in cache['providers'][name]['payload']
                if name!='ai-regex' or row.startswith("DOMAIN-REGEX,")]
        self.assertEqual([row for row in cache["providers"]["ai-regex"]["payload"] if not row.startswith("DOMAIN-REGEX,")],
                         cache["providers"]["ai-stop"]["payload"])
        if sync.EMPTY_REGEX not in complete:
            rows = [r for r in rows if r != sync.EMPTY_REGEX]
        excluded = cache['upstream_ai']['excluded']
        narrowed=metadata["ai"].get("narrowed",[])
        derived=[]
        for r in narrowed:
            kind,h=r.split(",")
            self.assertEqual(kind,"DOMAIN-SUFFIX")
            self.assertIn(h,sync.boundary.private)
            self.assertIn(r,excluded)
            self.assertNotIn(r,rows)
            if "DOMAIN,"+h not in complete:
                derived.append("DOMAIN,"+h)
        self.assertEqual(Counter(rows + excluded), Counter(complete + derived))
        self.assertFalse(set(rows) & set(excluded))
        self.assertEqual(generated['data/sources/ai/upstream-global.yaml'], raw['ai'])
        self.assertTrue(all(not row.startswith(('DOMAIN,','DOMAIN-SUFFIX,','DOMAIN-REGEX,')) for row in cache['providers']['ai-context']['payload']))
        self.assertNotIn('ai', cache['providers'])
        self.assertEqual(cache['providers']['ai-voice']['payload'], sync.voice_prefixes(raw['voice']))

    def test_clients_use_the_reviewed_media_and_crypto_sources(self):
        raw, metadata = sync.from_checkout()
        generated = sync.build(raw, metadata)
        providers = json.loads(generated["data/sources/source-cache.json"])["providers"]
        for key in ("crypto", *(key for key in raw if key.startswith("media-"))):
            with self.subTest(key=key):
                provider = providers[key]
                self.assertTrue(provider["url"].startswith(sync.CDN))
                self.assertNotIn("legacyUrl",provider)
                self.assertEqual(sync.sha(raw[key]),metadata[key]["sha256"])
                served = generated[provider["url"].removeprefix(sync.CDN_ROOT).split("?",1)[0]]
                if key == "media-crunchyroll":
                    self.assertEqual(provider["format"], "yaml")
                    self.assertEqual(sync.parse_rows(served, "yaml", sync.DOMAIN_TYPES), provider["payload"])
                    self.assertEqual(generated["data/sources/media/crunchyroll.txt"], raw[key])
                elif key in {"media-friday", "media-linetv"}:
                    # The upstream archive stays exact. The served view forbids broad shared zones.
                    raw_path = "data/sources/media/" + key.removeprefix("media-") + ".yaml"
                    self.assertEqual(generated[raw_path], raw[key])
                    sent = sync.yaml.safe_load(served)["payload"]
                    self.assertEqual(sent, provider["payload"])
                    denied = {"line-cdn.net", "line-scdn.net"} if key == "media-linetv" else {"fetnet.net"}
                    original = sync.media_rows(raw[key],"yaml",metadata[key])
                    self.assertEqual([r for r in sent if r.startswith("DOMAIN")],
                        [r for r in original if r.startswith("DOMAIN") and r.split(",")[1] not in denied])
                    if key=="media-linetv":
                        process="AND,((PROCESS-NAME,com.linecorp.linetv),(NOT,((DOMAIN-SUFFIX,line-cdn.net))),(NOT,((DOMAIN-SUFFIX,line-scdn.net))))"
                        self.assertEqual(sent.count(process),1)
                        self.assertEqual(providers["media-linetv-domain"]["payload"],[r for r in sent if r!=process])
                else:
                    if metadata[key].get("pending"):
                        self.assertEqual(sync.parse_rows(served,"yaml",sync.AI_TYPES),
                                         sync.media_rows(raw[key],"yaml",metadata[key]))
                    else:self.assertEqual(served,raw[key])
                self.assertFalse(set(provider["payload"]) & set(metadata[key].get("pending",[])))

    def test_shared_domains_and_networks_stay_out_of_ai_routes(self):
        for row in [
            "DOMAIN-SUFFIX,algolia.net", "DOMAIN,clientstream.launchdarkly.com",
            "DOMAIN,cdn.growthbook.io", "DOMAIN,cdn.usefathom.com", "DOMAIN,location.microsoft.com",
            "DOMAIN,ocsp.identrust.com", "DOMAIN,api.segment.io", "DOMAIN,starling.zijieapi.com",
            "GEOSITE,cn", "DOMAIN-SUFFIX,google.com", "DOMAIN-SUFFIX,amazonaws.com",
            "DOMAIN,assets.msn.com", "DOMAIN-SUFFIX,msn.com",
            "DOMAIN,storage.googleapis.com", "DOMAIN,challenges.cloudflare.com",
            "DOMAIN,logs.datadoghq.com", "DOMAIN-KEYWORD,openai", "IP-ASN,14061,no-resolve",
            "DOMAIN,browser-intake-us5-datadoghq.com", "DOMAIN,rum.browser-intake-datadoghq.eu",
            "DOMAIN,odc.officeapps.live.com", "DOMAIN-SUFFIX,byteoversea.com",
            "DOMAIN,in.appcenter.ms", "DOMAIN-SUFFIX,lf3-static.bytednsdoc.com",
            "DOMAIN-SUFFIX,awsapps.com", "DOMAIN,cognito-identity.us-east-1.amazonaws.com",
            "DOMAIN-SUFFIX,auth0.com", "DOMAIN-SUFFIX,stripe.com", "DOMAIN,events.statsigapi.net",
        ]:
            with self.subTest(row=row):
                self.assertFalse(sync.is_ai_routing_rule(row))
        for row in [
            "DOMAIN-SUFFIX,chatgpt.com", "DOMAIN,copilot.microsoft.com",
            "DOMAIN-SUFFIX,ai.cloudflare.com", "IP-ASN,399358,no-resolve", "PROCESS-NAME,Claude.exe",
            "DOMAIN,codewhisperer.us-east-1.amazonaws.com", "DOMAIN,auth0.openai.com",
        ]:
            with self.subTest(row=row):
                self.assertTrue(sync.is_ai_routing_rule(row))


if __name__ == "__main__":
    unittest.main()
