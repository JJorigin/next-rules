"""Offline failure injection for unattended updates. All input data is synthetic or checked in."""
import importlib.util
import json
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

    def test_isolation_on_timeout(self):
        approved = self.info["ai"]["approved"]
        safe = "DOMAIN,release.chatgpt.com"
        risky = "DOMAIN-SUFFIX,unknown-review.invalid"
        ai=s.render_yaml(s.parse_rows(self.raw["ai"],"yaml",s.AI_TYPES)+[safe,risky],"synthetic","test")
        def fetch(url,*args):
            if url.endswith("/rules/clash/global.yaml"):
                return ai
            raise TimeoutError()
        with patch.object(s,"revision",return_value="a"*40),patch.object(s,"fetch",side_effect=fetch):
            data,info,views,state,status=s.acquire()
        self.assertEqual(status["ai"],"updated")
        self.assertTrue(status["voice"].startswith("held"))
        self.assertTrue(status["meta"].startswith("held"))
        self.assertEqual(self.views,views)
        self.assertEqual(self.state,state)
        self.assertEqual(data["voice"],self.raw["voice"])
        self.assertEqual(set(info["ai"]["approved"]),set(approved)|{safe})
        self.assertIn(risky,info["ai"]["pending"])
        output=s.build(data,info,views)
        self.assertNotIn(risky.encode(),output["rules/ai/domains-exact.yaml"])

    def test_renew_removal_and_quarantine(self):
        old=["DOMAIN-SUFFIX,chatgpt.com","DOMAIN,withdrawn.example"]
        rows=old[:1]+["DOMAIN,api.chatgpt.com","DOMAIN-SUFFIX,ai-new.example",
                "DOMAIN-SUFFIX,baidu.com","DOMAIN-SUFFIX,azure.com","PROCESS-NAME,unsafe.exe"]
        views={**self.views,"ai":self.views["ai"]+["+.ai-new.example"]}
        ok,held=s.choose_ai(old,rows,views)
        self.assertEqual(ok,rows[:3])
        self.assertNotIn(old[-1],ok)
        self.assertIn(rows[-1],held)
        self.assertNotIn(rows[3],ok)

    def test_new_native_category_does_not_remove_a_startup_seed(self):
        name="cold-ai.example"
        views={**self.views,"ai-native":self.views["ai-native"]+["+."+name]}
        self.assertNotIn("DOMAIN-SUFFIX,"+name,m.seeds(views,["DOMAIN-SUFFIX,"+name]))

    def test_overbroad_updates(self):
        for r in ["+.com","+.co.jp","+.cloudfront.net","+.googleapis.com","+.openai.com","+.qq.com"]:
            with self.assertRaises(ValueError):
                m.validate_delta("crypto",self.views["crypto"],self.views["crypto"]+[r])
        before=[f"+.a{i}.example" for i in range(80)]
        for rows in [[],before[:47],before+before,before[21:]+[f"+.b{i}.example" for i in range(21)]]:
            with self.assertRaises(ValueError):
                m.validate_delta("crypto",before,rows)
        for bad in ["DOMAIN-SUFFIX,+.example.com","DOMAIN,ok.example,REJECT","DOMAIN,example.com\n","DOMAIN,com"]:
            with self.assertRaises(ValueError):
                s.parse_rows(s.render_yaml([bad],"test","test"),"yaml",s.AI_TYPES)

    def test_domestic_boundary(self):
        for key,entry in [("cn","+.api.openai.com"),("cn","+.shadow-ai.example"),
                          ("ai-native","+.pay.qq.com"),("crypto","+.login.taobao.com"),
                          ("ads","+.accounts.google.com")]:
            with self.assertRaises(ValueError):
                m.guard_cross(key,self.views,self.views[key]+[entry],["+.shadow-ai.example"])
        m.guard_cross("crypto",self.views,self.views["crypto"]+["+.exchange.example"],[])
        with self.assertRaises(ValueError):
            m.validate_delta("cn-ip",self.views["cn-ip"],self.views["cn-ip"]+["0.0.0.0/0"])

    def test_partial_metadata_archive(self):
        wanted=m.source_paths({"telegram":["telegram"]}).pop()
        body=m.lines(sorted(self.views["telegram"]+["+.new.telegram.example"]))
        views,state,status=self.views,self.state,{}
        result,manifest=m.candidate(views,state,"a"*40,{wanted:body},b"",status)
        self.assertEqual(status["meta-telegram"],"updated")
        self.assertTrue(status["meta-telegram-ip"].startswith("held"))
        self.assertEqual(views["telegram-ip"],result["telegram-ip"])
        self.assertEqual(state["groups"]["cn"],manifest["groups"]["cn"])
        self.assertIn("+.new.telegram.example",result["telegram"])

    def test_legacy_templates_can_still_load_shared_data(self):
        import yaml
        current=yaml.safe_load((root/"next-rules.yaml").read_bytes())
        old=yaml.safe_load((root/"old/2.7/next-rules.yaml").read_bytes())
        for key in ("dns","tun","ipv6","hosts","proxies"):
            for template in (old,current):
                self.assertNotIn(key,template)
        for key,item in old["rule-providers"].items():
            if not item.get("url","").startswith(s.OWN_RAW):
                continue
            path=item["url"][len(s.OWN_RAW):].split("?")[0]
            nxt=current["rule-providers"][key]
            self.assertEqual((nxt["format"],nxt["behavior"]),(item["format"],item["behavior"]))
            self.assertEqual(nxt["url"].split("?")[0],item["url"].split("?")[0])
            self.assertTrue(yaml.safe_load((root/path).read_bytes())["payload"])
            if nxt["url"]!=item["url"]:
                self.assertNotEqual(item["path"],nxt["path"])


if __name__=="__main__":
    unittest.main()
