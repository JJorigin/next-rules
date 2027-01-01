"""Failure injection for distribution, reader, patch path boundaries and stale schedules."""
from datetime import datetime, timedelta, timezone
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
import distribution as d
import health as h
spec=importlib.util.spec_from_file_location("updater",ROOT/"tools/update-patch.py")
u=importlib.util.module_from_spec(spec)
spec.loader.exec_module(u)


class Lifecycle(unittest.TestCase):
    def setUp(self):
        h.WARN.clear()
        h.ERROR.clear()
        self.files=d.catalog()
        # The monitor takes its clock sample at import. Use the same instant
        # when creating synthetic receipts, even across a second boundary.
        self.now=h.NOW
        self.clean=dict.fromkeys(u.expected_status(),"checked")
        self.old=u.verification({},self.clean,self.now)

    def test_heartbeat_and_pending(self):
        self.assertEqual(len(self.clean),37)
        with self.assertRaises(ValueError):
            u.verification(self.old,{**self.clean,"unknown":"checked"},self.now)
        bad=self.clean.copy()
        del bad["meta-cn"]
        with self.assertRaises(ValueError):
            u.verification(self.old,bad,self.now)
        advance=lambda days:self.now+timedelta(days=days)
        self.assertEqual(u.verification(self.old,self.clean,advance(13)),self.old)
        pending={**self.clean,"ai":"quarantined:1"}
        record=u.verification(self.old,pending,advance(1))
        for day in [14,19,33,47,60,*range(74,731,14)]:
            record=u.verification(record,pending,advance(day))
            with patch.object(h,"NOW",advance(day)):
                h.check_evidence(record)
                self.assertFalse(h.ERROR)
                self.assertTrue(h.WARN)
            self.assertEqual(record["checked_at"],self.old["checked_at"])
            self.assertEqual(record["sources"]["ai"]["since"],advance(1).replace(microsecond=0).isoformat())
        self.assertEqual(record["artifacts"],self.old["artifacts"])
        resumed=u.verification(record,self.clean,advance(731))
        self.assertNotEqual(resumed["checked_at"],self.old["checked_at"])

    def test_outage_and_recovery(self):
        offline={k:("held:TimeoutError" if k.startswith("meta-") else v) for k,v in self.clean.items()}
        stamp=u.verification(self.old,offline,self.now+timedelta(days=1))
        now=self.now+timedelta(days=19)
        stamp=u.verification(stamp,offline,now)
        with patch.object(h,"NOW",now):
            h.check_evidence(stamp)
            self.assertEqual(len(h.ERROR),len([k for k in offline if k.startswith("meta-")]))
            h.ERROR.clear()
            h.check_evidence(u.verification(stamp,self.clean,now))
            self.assertEqual(h.ERROR,[])

    def test_managed_files_only(self):
        for f in self.files.values():
            for k in ("path",):
                self.assertTrue(u.allowed.fullmatch(f[k]),f[k])
        for folder in ("", "v2/", "rules/"):
            for ext in ("js","yaml"):
                self.assertFalse(u.allowed.fullmatch(folder+"next-rules."+ext))
        self.assertTrue(u.allowed.fullmatch("rules/manifest.json"))
        for filename in ["tools/update-patch.py","rules/sets/views.py","rules/sets/../next-rules.js",".github/workflows/sync-rules.yml"]:
            self.assertFalse(u.allowed.fullmatch(filename))

    def test_bootstrap_and_corruption(self):
        with tempfile.TemporaryDirectory() as temp:
            # The Windows runner can expose TEMP as an 8.3 alias. Normalize
            # only this new test directory, never an incoming bundle path.
            base=Path(temp).resolve(strict=True)/"staged"
            d.stage(self.files,base)
            folder=base/"providers/next-rules"
            with self.assertRaises(FileExistsError):
                d.stage(self.files,base)
            self.assertEqual(len(d.collect(self.files,"cache",folder)),52)
            key="ai-domain"
            file=folder/d.filename(key,self.files[key])
            file.write_bytes(b"payload:\n  - DOMAIN,one.example\n")
            with self.assertRaisesRegex(ValueError,key):
                d.collect(self.files,"cache",folder)
            file.unlink()
            with self.assertRaisesRegex(ValueError,key):
                d.collect(self.files,"cache",folder)

    def test_readback_retry_budget(self):
        def response(code,headers):
            return h.urllib.error.HTTPError("https://example.org",code,"",headers,None)
        for exc,attempts in [(response(403,{}),1),(response(429,{"Retry-After":"120"}),1),
                             (response(403,{"Retry-After":"2"}),3),(response(429,{}),3),
                             (h.http.client.IncompleteRead(b""),3)]:
            with patch.object(h.urllib.request,"urlopen",side_effect=exc) as request,patch.object(h.time,"sleep"):
                with self.assertRaises(type(exc)):h.load("https://example.org")
                self.assertEqual(request.call_count,attempts)

    def test_external_incident_unknown_dedup_recovery(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/"receipt"
            events=[]
            h.report_status(target,events.append)
            h.report_status(target,events.append)
            h.ERROR.append("failure")
            prior=target.read_bytes()
            with self.assertRaises(OSError):
                h.report_status(target,lambda _:(_ for _ in ()).throw(OSError("offline")))
            self.assertEqual(target.read_bytes(),prior)
            h.report_status(target,events.append)
            h.report_status(target,events.append)
            h.report_status(target,events.append,True)
            h.ERROR.clear()
            h.WARN.append("pending")
            h.report_status(target,events.append)
            h.report_status(target,events.append)
            self.assertEqual([r["level"] for r in events],["ok","error","unknown","warning"])
            self.assertTrue(events[-1]["recovery"])
            with patch.object(h,"main",side_effect=ValueError("secret")),patch.object(h,"post_status",side_effect=events.append):
                with self.assertRaises(SystemExit):h.external(target)
            self.assertEqual(events[-1]["level"],"unknown")
            self.assertNotIn("secret",str(events[-1]))
            with patch.dict(h.os.environ,{"NEXT_RULES_ALERT_URL":"http://localhost/"}):
                with self.assertRaises(ValueError):h.post_status({})

    def test_managed_activation_keeps_previous(self):
        import yaml
        from copy import deepcopy
        fragment=yaml.safe_load((ROOT/"next-rules.yaml").read_bytes())
        live={"/providers/rules":{"providers":{"next-rules-"+key:{"ruleCount":item["count"]}
                                                for key,item in self.files.items()}},
              "/configs":{"mode":"rule"},"/rules":{"rules":[]},
              "/proxies":{"proxies":{"sample":{"type":"Vless"}}}}
        for g in fragment["proxy-groups"]:
            kind="URLTest" if g["type"]=="url-test" else "Selector"
            if kind=="URLTest":auto=g["name"]
            live["/proxies"]["proxies"][g["name"]]={"type":kind,"all":g.get("proxies",[])+["sample"],"now":"sample"}
        default=fragment["proxy-groups"][0]["name"]
        ai=fragment["proxy-groups"][1]["name"]
        for idx,line in enumerate(fragment["rules"]):
            parts=line.split(",")
            if parts[-1]=="no-resolve":parts.pop()
            target=parts.pop()
            kind={"RULE-SET":"RuleSet","AND":"AND","MATCH":"Match"}[parts.pop(0)]
            value=",".join(parts).replace(",no-resolve)",")")
            value=value.replace("(RULE-SET,","(RuleSet,").replace("(NETWORK,UDP)","(Network,udp)").replace("),(",") && (")
            live["/rules"]["rules"].append(dict(index=idx,type=kind,payload=value,proxy=target))
        with tempfile.TemporaryDirectory() as tmp:
            sandbox=Path(tmp).resolve(strict=True)
            stage,store=sandbox/"work",sandbox/"store"
            store.mkdir()
            d.stage(self.files,stage)
            d.activate(self.files,stage,store,live.__getitem__)
            approved=d.check_active(self.files,store)
            pointer=store/d.POINTER
            prior=pointer.read_bytes()
            self.assertFalse((approved/"config.yaml").exists())
            for failed in ("disabled","no node","no data","wrong group","wrong mode","self loop",
                           "manual lost","fallback","auto indirect","wrong default"):
                broken=deepcopy(live)
                groups=broken["/proxies"]["proxies"]
                if failed=="disabled":broken["/rules"]["rules"][0]["extra"]={"disabled":True}
                if failed=="manual lost":groups[ai].update(now=auto,all=[auto,"DIRECT"])
                if failed=="fallback":groups[auto]["all"].append("DIRECT")
                if failed=="auto indirect":groups[auto]["all"].append(ai)
                if failed=="wrong default":groups[default]["all"].append("DIRECT")
                if failed=="no node":del groups["sample"]
                if failed=="no data":broken["/providers/rules"]["providers"]["next-rules-meta-cn"]["ruleCount"]=0
                if failed=="wrong group":broken["/rules"]["rules"][0]["proxy"]="REJECT"
                if failed=="wrong mode":broken["/configs"]["mode"]="global"
                if failed=="self loop":groups["sample"].update(now="sample",all=["sample"])
                with self.assertRaises(ValueError,msg=failed):
                    d.activate(self.files,stage,store,broken.__getitem__)
                self.assertEqual(pointer.read_bytes(),prior)
            with patch.object(d.os,"replace",side_effect=OSError("locked")),self.assertRaises(OSError):
                d.activate(self.files,stage,store,live.__getitem__)
            self.assertEqual(pointer.read_bytes(),prior)
            for key in ["meta-cn","ai-domain","ai-stop","ai-check","priority-guard","crypto-priority",
                        "meta-apac-priority","meta-ai","extra-ai-native","meta-ai-native"]:
                (stage/"providers/next-rules"/d.filename(key,self.files[key])).unlink()
                with self.assertRaises(ValueError):
                    d.activate(self.files,stage,store,live.__getitem__)
            self.assertEqual(pointer.read_bytes(),prior)
            self.assertEqual(d.check_active(self.files,store),approved)
            (approved/"next-rules.js").write_bytes(b"corrupt")
            with self.assertRaises(ValueError):d.check_active(self.files,store)

    def test_cdn_grace_survives_two_updates_but_never_restarts(self):
        delta=timedelta(hours=6)
        a,b,c,e=[str(i)*64 for i in range(4)]
        r=u.revision({},a,self.now)
        r=u.revision(r,b,self.now+delta)
        r=u.revision(r,c,self.now+2*delta)
        self.assertEqual(r["previous"],b)
        self.assertEqual(r["history"],{a:(self.now+delta).replace(microsecond=0).isoformat()})
        self.assertEqual(u.revision(r,c,self.now+3*delta),r)
        r=u.revision(r,e,self.now+4*delta)
        self.assertNotIn(a,r["history"])
        self.assertIn(b,r["history"])
        self.assertEqual(r["previous"],c)

    def test_distribution_coverage_and_grace(self):
        commit="a"*40
        changed=self.files["ai-domain"]
        path=changed["path"]
        fake=b"previously verified payload"
        templates={k:(ROOT/k).read_bytes() for k in ["next-rules.yaml","next-rules.js"]}
        requests=h.probes(self.files,templates,self.old)
        self.assertEqual(len({r[0] for r in requests}),108)
        self.assertEqual({r[3] for r in requests},set(self.old["artifacts"]))
        def request(url):
            if url==h.RAW+commit+"/data/state/verified.json":
                return json.dumps(self.old).encode()
            if url==changed["url"]:
                return fake
            for prefix in [h.RAW+commit+"/",h.RAW+"main/",h.CDN]:
                if url.startswith(prefix):
                    return (ROOT/url.removeprefix(prefix)).read_bytes()
            self.fail("wrong origin")
        with patch.object(h,"load",side_effect=request):
            h.check_branch(commit)
            self.assertEqual((len(h.ERROR),len(h.WARN)),(1,0))
            h.ERROR.clear()
            self.old["artifacts"][path]["previous"]=h.sha(fake)
            h.check_branch(commit)
            self.assertEqual((len(h.ERROR),len(h.WARN)),(0,1))
            record=self.old["artifacts"][path]
            record.update(previous="e"*64,history={h.sha(fake):record["changed_at"]})
            h.WARN.clear()
            with patch.object(h,"NOW",self.now+timedelta(hours=12)):
                h.check_branch(commit)
                self.assertEqual((len(h.ERROR),len(h.WARN)),(0,1))
            # A later timestamp is outside the known propagation window.
            with patch.object(h,"NOW",self.now-timedelta(seconds=2)):
                h.check_branch(commit)
                self.assertEqual(len(h.ERROR),1)
            h.ERROR.clear()
            with patch.object(h,"NOW",self.now+timedelta(hours=16)):
                h.check_branch(commit)
                self.assertEqual(len(h.ERROR),1)
            h.ERROR.clear()
            h.check_branch(commit,strict=True)
            self.assertEqual(len(h.ERROR),1)
            with self.assertRaisesRegex(ValueError,"ai-domain"):
                d.collect(self.files,"cdn")

    def test_independent_monitor_heartbeat(self):
        def check(active, age_hours, recent_hours, conclusion, expected):
            h.ERROR.clear()
            h.WARN.clear()
            stamp=lambda age:(self.now-timedelta(hours=age)).isoformat()
            def response(repo,path):
                if path.endswith("health.yml"):
                    return {"state":active,"created_at":stamp(age_hours)}
                for key in ("event=schedule","status=completed","branch=main"):
                    self.assertIn(key,path)
                runs=[] if recent_hours is None else [{"created_at":stamp(recent_hours),"conclusion":conclusion}]
                return {"workflow_runs":runs}
            with patch.object(h,"NOW",self.now),patch.object(h,"api",side_effect=response):
                h.watch_health()
            self.assertEqual((len(h.ERROR),len(h.WARN)),expected)
        check("disabled_inactivity",60,None,None,(1,0))
        check("active",21,None,None,(0,1))
        check("active",60,None,None,(1,0))
        check("active",300,53,"success",(1,0))
        check("active",300,3,"failure",(0,1))
        check("active",300,3,"success",(0,0))

    def test_skipped_checks_and_recovery(self):
        repo={"archived":False,"full_name":h.REPO,"default_branch":"main"}
        recent={"id":1,"status":"completed","created_at":(self.now-timedelta(hours=19)).isoformat(),
                "conclusion":"success","head_branch":"main","event":"schedule","workflow_id":10,
                "path":".github/workflows/sync-rules.yml","head_repository":{"full_name":h.REPO},
                "head_sha":"a"*40,"run_attempt":1}
        runs=[recent]
        step={"name":"Record verified sync outcome","conclusion":"skipped"}
        def request(repo_name,path):
            if not path:return repo
            if "/jobs?" in path:return {"jobs":[{"conclusion":"success","steps":[step],"run_id":1,"run_attempt":1,"head_sha":"a"*40}]}
            if "/runs?" in path:return {"workflow_runs":runs}
            return {"id":10,"path":".github/workflows/sync-rules.yml","state":"active"}
        with patch.object(h,"api",side_effect=request):
            self.assertFalse(h.should_recover())
            step["conclusion"]="success"
            self.assertTrue(h.should_recover())
            for k,v in [("event","pull_request"),("head_repository",{"full_name":"someone/other"}),
                        ("head_sha","b"*40),("run_attempt",2),("path",".github/workflows/old.yml")]:
                with patch.dict(recent,{k:v}):
                    self.assertFalse(h.should_recover())
            runs.insert(0,{**recent,"status":"queued"})
            self.assertFalse(h.should_recover())
            runs[0].update(status="completed",event="workflow_dispatch")
            self.assertFalse(h.should_recover())
            runs.insert(0,{**recent,"id":2,"conclusion":"failure"})
            self.assertTrue(h.should_recover())
            runs[1]["conclusion"]="failure"
            self.assertFalse(h.should_recover())
            repo["archived"]=True
            with self.assertRaises(ValueError):h.should_recover()

    def test_scheduled_runs_and_versions(self):
        def resp(repo,path):
            if "/runs?" in path:
                self.assertIn("event=schedule",path)
                return {"workflow_runs":[{"created_at":(self.now-timedelta(days=7)).isoformat(),"conclusion":"success"}]}
            return {"sha":"b"*40,"tag_name":"v999"}
        with patch.object(h,"api",side_effect=resp):
            h.schedule_health()
            self.assertEqual(len(h.ERROR),2)
            h.releases()
            self.assertEqual(len(h.ERROR),2)
            self.assertEqual(len(h.WARN),5)


if __name__=="__main__":
    unittest.main()
