"""Offline failure injection for unattended updates. All input data is synthetic or checked in."""
import importlib.util
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("sync",root/"tools/sync-rules.py")
s = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)
m = s.meta


class AutoUpdate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.views,cls.state=m.read_state()
        cls.raw,cls.info=s.from_checkout()

    def child_probe(self, label):
        domestic=m.DomainIndex(self.views["cn"])
        claimed=set().union(*s.supplemental_owners(self.raw).values())
        other=m.DomainIndex(claimed | set(self.views["ads"]))
        active=set(self.info["ai"]["approved"])
        for rule in self.info["ai"]["approved"]:
            if rule.startswith("DOMAIN-SUFFIX,"):
                host=rule.split(",")[1]
                child="DOMAIN,"+label+"."+host
                if (s.boundary.eligible(host) and not domestic.hits("+."+host)
                        and not other.hits("+."+host) and child not in active):
                    return child
        self.fail("No independent AI service available for child-domain test")

    def test_isolation_on_timeout(self):
        approved = self.info["ai"]["approved"]
        safe = self.child_probe("release")
        risky = "DOMAIN-SUFFIX,unknown-review.invalid"
        ai=s.render_yaml(s.parse_rows(self.raw["ai"],"yaml",s.AI_TYPES)+[safe,risky],"synthetic","test")
        def fetch(url,*args):
            if url.endswith("/rules/clash/cn.yaml"):
                return (root/m.CONTROL["cn_evidence_path"]).read_bytes()
            if url.endswith("/rules/clash/global.yaml"):
                return ai
            raise TimeoutError()
        with patch.object(s,"revision",return_value="a"*40),patch.object(s,"fetch",side_effect=fetch):
            data,info,views,state,status=s.acquire()
        self.assertEqual(status["ai"],"quarantined:"+str(len(info["ai"]["pending"])))
        self.assertTrue(status["voice"].startswith("held"))
        self.assertTrue(all(status["meta-"+k].startswith("held") for k in m.schema()))
        self.assertEqual(len(status),37)
        self.assertEqual(self.views,views)
        self.assertEqual(self.state,state)
        self.assertEqual(data["voice"],self.raw["voice"])
        self.assertEqual(set(info["ai"]["approved"]),set(approved)|{safe})
        self.assertIn(risky,info["ai"]["pending"])
        output=s.build(data,info,views)
        self.assertNotIn(risky.encode(),output["rules/sets/ai/domains-exact.yaml"])

    def test_remote_policy_only(self):
        config=s.yaml.safe_load((root/"next-rules.yaml").read_bytes())
        self.assertTrue(all("payload" not in v and v["type"]=="http" for v in config["rule-providers"].values()))
        for row in config["rules"]:
            self.assertNotRegex(row,r"(?:^|\()(?:DOMAIN[\w-]*|GEOSITE|GEOIP|IP-[\w-]+|PROCESS-[\w-]+|DST-PORT),")
        self.assertEqual(config["rules"][-1],"MATCH,REJECT")
        for key,group in m.schema().items():
            self.assertEqual(set(self.state["groups"][key]["inputs"]),m.source_paths({key:group}))
        old=s.build(self.raw,self.info,self.views)
        for key in ("ai","ai-native","telegram","cn","microsoft","google","youtube","software",
                    "media-global","media-apac","apac-priority","cn-priority","ads","crypto","apple","stun"):
            entry="+.fresh."+key+".audit.iana.org"
            fresh=s.build(self.raw,self.info,{**self.views,key:self.views[key]+[entry]})
            if key=="crypto":
                self.assertIn(entry[2:].encode(),s.crypto_view({**self.views,key:self.views[key]+[entry]}))
                continue
            path="rules/sets/meta/"+key+".txt"
            self.assertIn(entry.encode(),fresh[path])
            self.assertNotIn(entry.encode(),old[path])
            self.assertNotIn("next-rules.yaml",fresh)
            self.assertNotIn("next-rules.js",fresh)
        for block in ("cn-priority","apac-priority"):
            self.assertTrue(set(self.views[block]).issubset(self.views[m.owner(block)]))
        self.assertIn("openai",m.schema()["ai-native"])
        self.assertIn("mytvsuper",m.schema()["media-apac"])

    def test_positive_guards(self):
        cache=json.loads(s.build(self.raw,self.info,self.views)["data/sources/source-cache.json"])["providers"]
        primary=set(cache["ai-domain"]["payload"])
        expected={("DOMAIN-SUFFIX,"+r[2:] if r.startswith("+.") else "DOMAIN,"+r)
                  for r in self.views["ai-native"]}
        domestic=m.DomainIndex(self.views["cn"])
        expected.update(("DOMAIN-SUFFIX,"+r[2:] if r.startswith("+.") else "DOMAIN,"+r)
                        for r in self.views["ai"] if not domestic.hits(r))
        self.assertEqual(set(cache["ai-stop"]["payload"]),primary | expected)
        self.assertEqual(set(cache["ai-check"]["payload"]),primary)
        for key in ("ai-stop","ai-check"):
            self.assertFalse(any(x.startswith("NOT,") for x in cache[key]["payload"]))
        self.assertEqual(cache["default-traffic"]["payload"],["NETWORK,TCP","NETWORK,UDP"])

    def test_patterns_added_removed_and_held(self):
        approved=json.loads((root/"config/approved-patterns.json").read_bytes())
        stub={}
        for tag in set(t for name in m.PATTERN_GROUPS for t in m.schema()[name]):
            stub["geo/geosite/"+tag+".list"]=b"+.example.org"
            stub["geo/geosite/classical/"+tag+".list"]=m.lines(["DOMAIN-SUFFIX,example.org",*approved.get(tag,[])])
        status={}
        old=m.current_patterns(stub,{}, {})
        got=m.current_patterns(stub,old,status)
        self.assertEqual(status["patterns"],"checked")
        path="geo/geosite/classical/google.list"
        if got["google"]:
            stable=dict(stub)
            stable[path]=b"DOMAIN-SUFFIX,example.org\nDOMAIN-REGEX,.*\n"
            removed=m.current_patterns(stable,got,status)
            self.assertEqual(removed["google"],[])
            self.assertEqual(status["patterns"],"quarantined:1")
            self.assertEqual(m.current_patterns(stub,removed,status),got)
        with self.assertRaises(ValueError):
            m.current_patterns({**stub,path:b""},got,{})
        with self.assertRaises(ValueError):
            m.current_patterns({**stub,path:b"DOMAIN-SUFFIX,changed.audit.iana.org"},got,{})
        with self.assertRaises(ValueError):
            m.validate_patterns({"commit":"a"*40,"rows":{**old,"cn":["DOMAIN-REGEX,.*"]}})

    def test_renew_removal_and_quarantine(self):
        old=["DOMAIN-SUFFIX,chatgpt.com","DOMAIN,withdrawn.audit.iana.org"]
        rows=old[:1]+["DOMAIN,api.chatgpt.com","DOMAIN-SUFFIX,ai-new.audit.iana.org",
                "DOMAIN-SUFFIX,baidu.com","DOMAIN-SUFFIX,azure.com","PROCESS-NAME,unsafe.exe"]
        views={**self.views,"ai":self.views["ai"]+["+.ai-new.audit.iana.org"]}
        ok,held=s.choose_ai(old,rows,views)
        self.assertEqual(ok,rows[:3])
        self.assertNotIn(old[-1],ok)
        self.assertIn(rows[-1],held)
        self.assertNotIn(rows[3],ok)

    def test_empty_regex_does_not_block_domain_updates(self):
        raw,info=self.raw,self.info
        rows=s.parse_rows(raw["ai"],"yaml",s.AI_TYPES)
        safe=self.child_probe("service-test")
        synthetic=[r for r in rows if not r.startswith("DOMAIN-REGEX,")]
        if safe not in synthetic:
            synthetic.append(safe)
        fresh=s.render_yaml(synthetic,"synthetic","test")
        def fetch(url,*args):
            if url.endswith("/rules/clash/cn.yaml"):
                return (root/m.CONTROL["cn_evidence_path"]).read_bytes()
            if url.endswith("/rules/clash/global.yaml"):
                return fresh
            raise TimeoutError()
        with patch.object(s,"revision",return_value="a"*40), patch.object(s,"fetch",side_effect=fetch):
            data,updated,views,_,status=s.acquire()
        self.assertFalse(status["ai"].startswith("held"))
        generated=s.build(data,updated,views)
        self.assertIn(safe.encode(),generated["rules/sets/ai/domains-exact.yaml"])
        patterns=s.yaml.safe_load(generated["rules/sets/ai/domains-regex.yaml"])["payload"]
        self.assertEqual([r for r in patterns if r.startswith("DOMAIN-REGEX,")],[s.EMPTY_REGEX])
        self.assertEqual(patterns[1:],json.loads(generated["data/sources/source-cache.json"])["providers"]["ai-stop"]["payload"])
        reviewed=[r for r in rows if r.startswith("DOMAIN-REGEX,") and s.sha(r.encode())==s.REVIEWED_REGEX_SHA256]
        if reviewed:
            self.assertEqual(s.choose_ai([],reviewed,views)[0],reviewed)
        self.assertEqual(s.choose_ai([],["DOMAIN-REGEX,.*"],views)[0],[])

    def test_no_embedded_ai_or_plaintext_aliases(self):
        cfg=s.yaml.safe_load((root/"next-rules.yaml").read_bytes())
        files=json.loads((root/"rules/manifest.json").read_bytes())["files"]
        self.assertEqual(len(files),52)
        for name,provider in cfg["rule-providers"].items():
            if provider["type"]!="http":continue
            item=files[name.removeprefix("next-rules-")]
            self.assertEqual(provider["url"],s.CDN_ROOT+item["path"])
            self.assertEqual(provider["path"],"./providers/next-rules/"+name.removeprefix("next-rules-")+Path(item["path"]).suffix)
            self.assertEqual(provider["interval"],86400)
            self.assertEqual(provider["proxy"],cfg["proxy-groups"][0]["name"])
            self.assertTrue(provider["url"].startswith(s.CDN))
            self.assertNotIn("?",provider["url"])
            self.assertEqual(s.sha((root/item["path"]).read_bytes()),item["sha256"])
            self.assertNotIn("payload",provider)
        for rule in cfg["rules"]:
            if "🤖" in rule:
                self.assertNotIn("DOMAIN-SUFFIX,",rule)

    def test_overbroad_updates(self):
        for r in ["+.com","+.co.jp","+.cloudfront.net","+.googleapis.com","+.openai.com","+.qq.com"]:
            with self.assertRaises(ValueError):
                m.validate_delta("crypto",self.views["crypto"],self.views["crypto"]+[r])
        before=[f"+.a{i}.audit.iana.org" for i in range(80)]
        for rows in [[],before[:47],before+before,before[21:]+[f"+.b{i}.audit.iana.org" for i in range(21)]]:
            with self.assertRaises(ValueError):
                m.validate_delta("crypto",before,rows)
        for bad in ["DOMAIN-SUFFIX,+.example.com","DOMAIN,ok.audit.iana.org,REJECT","DOMAIN,example.com\n","DOMAIN,com"]:
            with self.assertRaises(ValueError):
                s.parse_rows(s.render_yaml([bad],"test","test"),"yaml",s.AI_TYPES)

    def test_domestic_boundary(self):
        for key,entry in [("cn","+.api.openai.com"),("cn","+.shadow-ai.audit.iana.org"),
                          ("ai-native","+.pay.qq.com"),("crypto","+.login.taobao.com"),
                          ("ads","+.accounts.google.com")]:
            with self.assertRaises(ValueError):
                m.guard_cross(key,self.views,self.views[key]+[entry],["+.shadow-ai.audit.iana.org"])
        m.guard_cross("crypto",self.views,self.views["crypto"]+["+.exchange.audit.iana.org"],[])
        with self.assertRaises(ValueError):
            m.validate_delta("cn-ip",self.views["cn-ip"],self.views["cn-ip"]+["0.0.0.0/0"])

    def test_priority_does_not_outrun_parent(self):
        added = "api.synthetic.audit.iana.org"
        def fixture(key,*args):
            return sorted(self.views[key]+[added]) if key=="apac-priority" else self.views[key]
        status={}
        with patch.object(m,"project",side_effect=fixture):
            new,state=m.candidate(self.views,self.state,"a"*40,
                                  dict.fromkeys(m.source_paths(m.schema()),b"test"),b"",status)
        self.assertEqual(new,self.views)
        self.assertEqual(state,self.state)
        self.assertEqual(status["meta-apac-priority"],"held:PriorityMismatch")
        self.assertEqual(status["meta-media-apac"],"held:PriorityMismatch")

    def test_partial_metadata_archive(self):
        wanted=m.source_paths({"telegram":["telegram"]}).pop()
        body=m.lines(sorted(self.views["telegram"]+["+.new.telegram.audit.iana.org"]))
        views,state,status=self.views,self.state,{}
        result,manifest=m.candidate(views,state,"a"*40,{wanted:body},b"",status)
        self.assertEqual(status["meta-telegram"],"updated")
        self.assertTrue(status["meta-telegram-ip"].startswith("held"))
        self.assertEqual(views["telegram-ip"],result["telegram-ip"])
        self.assertEqual(state["groups"]["cn"],manifest["groups"]["cn"])
        self.assertIn("+.new.telegram.audit.iana.org",result["telegram"])

    def test_simultaneous_additions_and_recovery(self):
        old = self.views
        conflict = "+.new-conflict.audit.iana.org"
        safe = "+.new-exchange.audit.iana.org"
        child = "api.new-conflict.audit.iana.org"
        fresh = "+.new-ai.audit.iana.org"
        partial = {k:old[k]+extra for k,extra in {"cn":[conflict,fresh],"crypto":[child,safe],"ai-native":[fresh]}.items()}
        def fixture(k,*args):
            return sorted(partial[k]) if k in partial else old[k]
        status={}
        with patch.object(m,"project",side_effect=fixture):
            new,manifest=m.candidate(old,self.state,"a"*40,dict.fromkeys(m.source_paths(m.schema()),b"test"),b"",status)
            self.assertIn(safe,new["crypto"])
            self.assertNotIn(child,new["crypto"])
            self.assertEqual(old["ai-native"],new["ai-native"])
            self.assertEqual(old["cn"],new["cn"])
            self.assertEqual(status["meta-cn"],"quarantined:2")
            partial.pop("cn")
            later,_=m.candidate(new,manifest,"b"*40,dict.fromkeys(m.source_paths(m.schema()),b"test"),b"",{})
            self.assertIn(child,later["crypto"])
            self.assertIn(fresh,later["ai-native"])

    def test_disputed_withdrawal_is_not_a_transfer(self):
        old={**self.views,"crypto":sorted(self.views["crypto"]+["+.transfer.audit.iana.org","+.remove.invalid"])}
        fresh={**old,"crypto":self.views["crypto"],"cn":sorted(self.views["cn"]+["api.transfer.audit.iana.org"])}
        def fixture(k,*args):
            return fresh[k]
        status={}
        with patch.object(m,"project",side_effect=fixture):
            new,state=m.candidate(old,self.state,"a"*40,dict.fromkeys(m.source_paths(m.schema()),b"test"),b"",status)
            self.assertIn("+.transfer.audit.iana.org",new["crypto"])
            self.assertNotIn("+.remove.invalid",new["crypto"])
            self.assertNotIn("api.transfer.audit.iana.org",new["cn"])
            self.assertEqual(status["meta-crypto"],"quarantined:1")
            later,_=m.candidate(new,state,"a"*40,dict.fromkeys(m.source_paths(m.schema()),b"test"),b"",{})
            self.assertEqual(later,new)

    def test_reverse_and_address_conflicts(self):
        old={"cn":["app.special.audit.iana.org"],"crypto":["+.exchange.audit.iana.org"],"cn-ip":["10.1.0.0/24"],
             "telegram-ip":["10.2.0.0/24"],"google-ip":["10.4.0.0/24"]}
        proposed={**old,"cn":["+.exchange.audit.iana.org"],"crypto":["+.special.audit.iana.org"],
                  "cn-ip":old["cn-ip"]+["10.3.0.0/24","10.4.0.0/25"],
                  "telegram-ip":old["telegram-ip"]+["10.3.0.0/25"]}
        blocked=m.conflicts(old,proposed)
        self.assertEqual(set(blocked),{"cn","crypto","cn-ip","telegram-ip"})
        self.assertEqual(len(blocked["cn-ip"]),2)
        self.assertEqual(blocked,m.conflicts(old,dict(reversed(list(proposed.items())))))

    def test_reconfirm_without_raw_change(self):
        new="DOMAIN-SUFFIX,service.audit.iana.org"
        self.assertEqual(s.choose_ai([], [new],self.views),([new],[]))
        views={**self.views,"ai":self.views["ai"]+["+.service.audit.iana.org"]}
        self.assertEqual(s.choose_ai([], [new],views),([new],[]))
        self.assertEqual(s.choose_ai([], [new],views,False),([],[new]))
        views["cn"]=self.views["cn"]+["login.service.audit.iana.org"]
        self.assertEqual(s.choose_ai([], [new],views),([],[new]))
        self.assertEqual(s.choose_ai(["DOMAIN-SUFFIX,base.invalid"],["DOMAIN,api.base.invalid"],self.views)[0],[])

    def test_independent_ai_growth_while_a_different_name_is_disputed(self):
        old=self.views
        clean="+.reviewed-brand.audit.iana.org"
        ambiguous="+.disputed-brand.audit.iana.org"
        current={**old,"ai":sorted(old["ai"]+[clean,ambiguous]),
                 "cn":sorted(old["cn"]+["login.disputed-brand.audit.iana.org"])}
        status,blocked={},set()
        with patch.object(m,"project",side_effect=lambda k,*args:current[k]):
            views,manifest=m.candidate(old,self.state,"a"*40,
                dict.fromkeys(m.source_paths(m.schema()),b"test"),b"",status,disputed_rows=blocked)
        status["suffixes"]="checked"
        self.assertTrue(s.confirmed_views(status))
        self.assertEqual(status["meta-ai"],"quarantined:1")
        self.assertIn(ambiguous,blocked)
        rows=["DOMAIN-SUFFIX,"+r[2:] for r in [clean,ambiguous]]
        self.assertEqual(s.choose_ai([],rows,views,s.confirmed_views(status),blocked),(rows[:1],rows[1:]))
        # Even if another view still covers a retained name, a pending conflict wins.
        self.assertEqual(s.choose_ai([],rows,current,True,{clean} | blocked),([],rows))
        self.assertTrue(s.confirmed_views({**status,"meta-ai":"held:TimeoutError"}))
        self.assertFalse(s.confirmed_views({**status,"meta-cn":"held:TimeoutError"}))
        current["cn"]=old["cn"]
        recovered,disputed={},set()
        with patch.object(m,"project",side_effect=lambda k,*args:current[k]):
            later,_=m.candidate(views,manifest,"b"*40,dict.fromkeys(m.source_paths(m.schema()),b"test"),
                                b"",recovered,disputed_rows=disputed)
        recovered["suffixes"]="checked"
        self.assertEqual(s.choose_ai(rows[:1],rows,later,s.confirmed_views(recovered),disputed),(rows,[]))

    def test_build_has_no_dependency_on_mutable_data(self):
        with tempfile.TemporaryDirectory() as temp:
            sandbox=Path(temp)
            for name in ("tools/build.cjs","tools/policy.cjs","tools/runtime.js",
                         "config/provider-contract.json","config/media-platforms.json"):
                (sandbox/name).parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(root/name,sandbox/name)
            (sandbox/"docs").mkdir()
            subprocess.run(["node","tools/build.cjs"],cwd=sandbox,check=True)
            for folder in ("",):
                for ext in ("js","yaml"):
                    target=folder+"next-rules."+ext
                    self.assertEqual((root/target).read_bytes(),(sandbox/target).read_bytes(),target)

    def test_only_content_may_change(self):
        providers=json.loads(s.build(self.raw,self.info,self.views)["data/sources/source-cache.json"])["providers"]
        providers["software"]["payload"].append("PROCESS-NAME,MockClient.exe")
        s.check_contract(providers)
        for key,val in [("format","text"),("url",s.CDN+"different.yaml"),("behavior","domain"),("payload",[])]:
            with self.assertRaises(ValueError):
                s.check_contract({**providers,"software":{**providers["software"],key:val}})
        with self.assertRaises(ValueError):
            s.check_contract({k:v for k,v in providers.items() if k!="software"})

    def test_software_scope(self):
        self.assertTrue(m.software_service("discord","+.discord.dev"))
        for host in ("+.discord.cn","+.static.shared.invalid","+.discord.tools.invalid","+.other.audit.iana.org"):
            self.assertFalse(m.software_service("discord",host))

    def test_panel_network_contract(self):
        current=s.yaml.safe_load((root/"next-rules.yaml").read_bytes())
        self.assertEqual(set(current),{"proxy-groups","rule-providers","rules"})
        self.assertEqual(len(current["proxy-groups"]),13)
        for k,row in current["rule-providers"].items():
            self.assertTrue(k.startswith("next-rules-"))
            self.assertTrue(row["url"].startswith(s.CDN))
            self.assertNotIn("payload",row)


if __name__=="__main__":
    unittest.main()
