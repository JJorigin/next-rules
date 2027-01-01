"""Candidate checks using real builders with synthetic, network-free input."""
from copy import deepcopy
from datetime import datetime, timezone
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
import yaml

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))


def module(file):
    spec=spec_from_file_location(file,ROOT/"tools"/(file+".py"))
    result=module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


s=module("sync-rules")
m=s.meta
c=module("check-layout")
u=module("update-patch")


class Review(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.views,cls.state=m.read_state()
        cls.raw,cls.info=s.from_checkout()
        cls.files=dict.fromkeys(m.source_paths(m.schema()),b"paired-input")

    def test_paths(self):
        cfg=yaml.safe_load((ROOT/"next-rules.yaml").read_bytes())["rule-providers"]
        contract=c.load("config/provider-contract.json")
        files=c.load("rules/manifest.json")["files"]
        c.validate(cfg,files,contract)
        for what in ("url","format","path","behavior","interval","extra"):
            broken=deepcopy(cfg)
            p=broken["next-rules-ai-domain"]
            if what=="url":
                other=broken["next-rules-ai-stop"]
                p[what],other[what]=other[what],p[what]
            elif what=="extra":p["payload"]=[]
            elif what=="path":p[what]=p[what].replace(".yaml",".txt")
            else:p[what]="invalid"
            with self.assertRaises(ValueError):
                c.validate(broken,files,contract)
        self.assertEqual(len(u.approved),82)
        for name in ("next-rules.js","docs/MEDIA.md","old/3.0/rules/manifest.json",
                     "../data/state/history.json","data/new.json","tools/sync-rules.py","test/layout.py",
                     "rules/sets/meta/../meta/cn.txt","data/state/PENDING.json",".github/workflows/sync-rules.yml"):
            self.assertIsNone(u.allowed.fullmatch(name))

    def candidate(self,extra,proof=(),frozen=()):
        def fixture(k,*args):
            return sorted(self.views[k]+extra[k]) if k in extra else self.views[k]
        status={}
        with patch.object(m,"project",side_effect=fixture):
            result,state=m.candidate(self.views,self.state,"a"*40,self.files,b"",status,
                                     frozen=frozen,domestic_proof=proof)
        return result,state,status

    def test_bulk_production_generator(self):
        for count in (5,141,300,466,500):
            with self.subTest(count=count):
                safe=["+.unit"+str(i)+".probe.audit.iana.org" for i in range(count)]
                risky="+.baidu.com"
                result,state,status=self.candidate({"telegram":safe+[risky]})
                self.assertIn("quarantined",status["meta-telegram"])
                updated=m.outputs(result,state)
                payload=set(updated[m.LOCATIONS["telegram"]].decode().splitlines())
                self.assertTrue(set(safe)<=payload)
                self.assertNotIn(risky,payload)
                rendered=s.build(self.raw,self.info,result,state["patterns"])
                manifest=json.loads(rendered["rules/manifest.json"])["files"]["meta-telegram"]
                self.assertEqual(manifest["sha256"],s.sha(updated[manifest["path"]]))
                self.assertEqual(manifest["count"],len(payload))
                raw=m.lines(safe)
                m.check_member("fixture",raw,before=m.lines(safe[:3]))
                with self.assertRaises(ValueError):m.check_member("fixture",raw+raw)
        new=["DOMAIN,service"+str(i)+".model.audit.iana.org" for i in range(500)]
        ok,bad=s.choose_ai([],new+["DOMAIN-SUFFIX,com.cn"],self.views)
        self.assertEqual(ok,new)
        self.assertEqual(bad,["DOMAIN-SUFFIX,com.cn"])

    def test_domestic_pair_and_recovery(self):
        row="+.new-product.audit.iana.org"
        extra={"cn":[row],"ai-native":[row]}
        for proof,expected in (([],False),([row],True)):
            result,_,_=self.candidate(extra,proof)
            self.assertNotIn(row,result["ai-native"])
            self.assertEqual(row in result["cn"],expected)
        result,_,_=self.candidate(extra,[row],{"geo/geosite/cn.list"})
        self.assertNotIn(row,result["ai-native"])
        probe="DOMAIN-SUFFIX,"+row[2:]
        current={**self.views,"cn":[*self.views["cn"],row]}
        self.assertEqual(s.choose_ai([probe],[probe],current),([],[probe]))
        self.assertEqual(s.choose_ai([], [probe],self.views,False),([],[probe]))
        self.assertEqual(s.choose_ai([], [probe],self.views,True),([probe],[]))
        self.assertEqual(s.choose_ai(["DOMAIN,"+row[2:]],[probe],self.views),([],[probe]))
        self.assertEqual(s.choose_ai([],[],current),([],[]))

    def test_withdrawal_and_private_apex(self):
        row="DOMAIN-SUFFIX,tenant-platform.audit.iana.org"
        host=row.split(",")[1]
        old={"approved":[row]}
        b=s.boundary
        with patch.object(b,"private",b.private|{host}),patch.object(b,"exact",b.exact|{host}):
            self.assertEqual(s.retained_apex(old,[row],[row],self.views,[]),[row])
            self.assertEqual(s.retained_apex({},[row],[row],self.views,[]),[])
            self.assertEqual(s.retained_apex(old,[],[],self.views,[]),[])
            self.assertEqual(s.retained_apex(old,[row],[row],self.views,[host]),[])
        s.validate_change("ai",["DOMAIN,a.org","DOMAIN,b.org"],["DOMAIN,b.org","DOMAIN,a.org"])
        for data in ([],["DOMAIN,a.org"],["DOMAIN,a.org"]*3):
            with self.assertRaises(ValueError):
                s.validate_change("ai",["DOMAIN,a.org","DOMAIN,b.org"],data)
        m.validate_delta("telegram-ip",["91.108.4.0/22"],["91.108.4.0/23","91.108.6.0/23"])
        with self.assertRaises(ValueError):
            m.validate_delta("telegram-ip",["91.108.4.0/22"],["91.108.4.0/20"])

    def test_throttling_not_authorization(self):
        url="https://api.github.com/repos/test/test"
        for code,headers,paused in [(403,{},False),(404,{},False),(429,{"Retry-After":"180"},True),
                      (403,{"X-RateLimit-Remaining":"0","X-RateLimit-Reset":"9999999999"},True)]:
            error=HTTPError(url,code,"fixture",headers,BytesIO(b"no access"))
            with patch.object(s,"_pause",{}),patch.object(s,"fetch_once",side_effect=error) as download:
                with self.assertRaises(HTTPError):s.fetch(url)
                self.assertEqual(bool(s._pause),paused)
                self.assertEqual(download.call_count,1)
        with patch.object(s,"_deadline",0),patch.object(s,"fetch_once") as download:
            with self.assertRaises(TimeoutError):s.fetch(url)
            self.assertFalse(download.called)

    def test_corrupt_archive_retries_same_commit(self):
        rev="a"*40
        target="geo/geosite/telegram.list"
        def request(url,*args):
            self.assertIn(rev,url)
            if "codeload." in url:return b"<html>error</html>"
            self.assertTrue(url.endswith("/"+target))
            return b"+.telegram.org\n"
        with patch.object(s,"fetch",side_effect=request):
            self.assertEqual(s.metadata_files(rev,{target}),{target:b"+.telegram.org\n"})
        for path in ("../../rules.yaml","geo/geosite/../foo.list"):
            with self.assertRaises(ValueError):s.metadata_files(rev,{path})
        with self.assertRaises(ValueError):s.metadata_files("main",{target})
        for body in (b"<html>error</html>",b"changed: []\n",b"payload: []\n"):
            with self.assertRaises(ValueError):s.parse_rows(body,"yaml",s.AI_TYPES)

    def test_panel_members_and_default_choice(self):
        spec=yaml.safe_load((ROOT/"next-rules.yaml").read_bytes())
        before={"proxies":[{"name":"n1","type":"vless"},{"name":"n2","type":"vless"}]}
        after={**deepcopy(before),**deepcopy(spec)}
        check=c.distribution.check_groups
        check(spec,after)
        for key,value in [("type","fallback"),("proxies",["DIRECT"]),("filter","^absent$"),
                          ("include-all",False),("default-selected","DIRECT")]:
            bad=deepcopy(after)
            bad["proxy-groups"][1][key]=value
            with self.assertRaises(ValueError,msg=key):check(spec,bad)
        altered=deepcopy(after)
        altered["proxy-providers"]={"extra":{"type":"file","path":"unknown.yaml"}}
        with self.assertRaises(ValueError):c.distribution.compare_merge(before,altered)
        for script in (True,False):
            explicit=deepcopy(after)
            for group in explicit["proxy-groups"]:
                if not group.pop("include-all",False):continue
                if not script:
                    del group["exclude-type"],group["exclude-filter"]
                prefix=[v for v in group.get("proxies",[]) if not script or v!="REJECT"]
                group["proxies"]=prefix+["n1","n2"]
            check(spec,explicit)
            for i in (0,1,3,11):
                bad=deepcopy(explicit)
                bad["proxy-groups"][i]["proxies"].pop()
                with self.assertRaises(ValueError):check(spec,bad)
        for proxies in ([],[{"name":"剩余流量：1","type":"vless"}],[{"name":"local","type":"direct"}]):
            with self.assertRaises(ValueError):check(spec,{**after,"proxies":proxies})

    def test_dns_dependency_cannot_be_rebound(self):
        name="next-rules-ai-domain"
        data={"name":"local","type":"socks5","server":"127.0.0.1","port":1}
        before={"dns":{"nameserver-policy":{"rule-set:"+name+",original":["system"]}},
                "rule-providers":{name:{"type":"file","path":"./owned.yaml"},"original":{"type":"inline"}},
                "proxies":[data]}
        c.distribution.compare_merge(before,deepcopy(before))
        for case in ("rebind","lost","cache","dns","nodes"):
            after=deepcopy(before)
            providers=after["rule-providers"]
            if case=="rebind":providers[name]={"type":"inline"}
            if case=="lost":del providers[name]
            if case=="cache":providers["collision"]={"path":"OWNED.yaml"}
            if case=="dns":del after["dns"]
            if case=="nodes":del after["proxies"]
            with self.assertRaises(ValueError):
                c.distribution.compare_merge(before,after)

    def test_nested_dns_route(self):
        before={"dns":{"nameserver":["https://example.org/dns-query#dns%20group"]},
                "proxies":[{"name":"node"}],
                "proxy-groups":[{"name":"dns group","proxies":["exit"]},{"name":"exit","proxies":["node"]}]}
        c.distribution.compare_merge(before,deepcopy(before))
        for wrong in ("missing","reassigned","duplicate"):
            after=deepcopy(before)
            groups=after["proxy-groups"]
            if wrong=="missing":groups.pop()
            if wrong=="reassigned":groups[1]["proxies"]=["DIRECT"]
            if wrong=="duplicate":groups.append(groups[-1])
            with self.assertRaises(ValueError):c.distribution.compare_merge(before,after)

    def test_mixed_supplement_does_not_poison_the_batch(self):
        key="media-itv"
        old=s.media_rows(self.raw[key],"yaml",self.info[key])
        good=["DOMAIN,app"+str(i)+".itv.com" for i in range(500)]
        bad=["DOMAIN,pay.qq.com","DOMAIN,blocked.itv.com"]
        rows=old+good+bad
        unsafe=s.review_media(key,old,rows,m.DomainIndex(["+.qq.com","blocked.itv.com"]))
        self.assertEqual(unsafe,sorted(bad))
        raw=s.render_yaml(rows,"ITV","audit")
        info={**self.info,key:{**self.info[key],"pending":unsafe,"sha256":s.sha(raw)}}
        built=s.build({**self.raw,key:raw},info)
        item=json.loads(built["rules/manifest.json"])["files"][key]
        self.assertEqual(s.parse_rows(built[item["path"]],"yaml",s.AI_TYPES),old+good)
        self.assertEqual(built["data/sources/media/itv.yaml"],raw)
        self.assertEqual(s.review_media(key,old+good,rows,m.DomainIndex([])),bad[:1])
        for changes in [rows+bad,rows+["PROCESS-NAME,invalid"],good]:
            with self.assertRaises(ValueError):s.review_media(key,old,changes,m.DomainIndex([]))

    def test_status_cannot_be_forged_by_absence(self):
        today=datetime.now(timezone.utc)
        with self.assertRaises(ValueError):u.verification({}, {}, today)
        with self.assertRaises(ValueError):
            u.verification({},dict.fromkeys(u.expected_status(),"skipped"),today)
        output=u.verification({},dict.fromkeys(u.expected_status(),"checked"),today)
        self.assertEqual(len(output["artifacts"]),54)
        self.assertEqual(len(output["inputs"]),83)


if __name__=="__main__":
    unittest.main()
