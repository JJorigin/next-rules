"""Use synthetic feeds, production builders and the installed contract. No live network."""
import importlib.util
import ipaddress
import json
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
import unittest

root=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("sync", root/"tools/sync-rules.py")
s=importlib.util.module_from_spec(spec)
spec.loader.exec_module(s)
m=s.meta
b=s.boundary


class Independent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.views, cls.state=m.read_state()
        cls.raw, cls.info=s.from_checkout()
        cls.member=m.read_members()

    def test_recent_cn_additions_survive_delayed_or_unavailable_primary(self):
        arrivals={"+.new.cn","api.verified.cn","+.mixed.cn","+.held.cn","+.tenant.myqcloud.com"}
        first=s.recent_domestic([],["+.old.cn"],{"+.old.cn"}|arrivals)
        self.assertEqual(set(first),arrivals)
        self.assertEqual(first,s.recent_domestic(first,arrivals,arrivals))
        views={"cn":arrivals,"ads":["+.held.cn"],"google":[]}
        extra=s.screened_arrivals(views,first,["login.mixed.cn"])
        result=s.service_companions(views,extra,[])
        self.assertEqual(set(result),{"DOMAIN-SUFFIX,new.cn","DOMAIN,api.verified.cn"})
        views["google"]=["+.verified.cn"]
        self.assertNotIn("api.verified.cn",s.screened_arrivals(views,first,[]))
        self.assertEqual(s.recent_domestic(first,arrivals,set()),[])
        self.assertEqual(s.recent_domestic([],set(),{"+.new.cn"}),["+.new.cn"])
        self.assertFalse(s.service_companions({"cn":[]},extra,[]))
        self.assertFalse(s.service_companions({"cn":{"api.new.cn"}},{"+.new.cn"},[]))

    def test_recent_cn_capacity_and_idempotence(self):
        burst={f"+.brand{i}.com" for i in range(3500)}
        keep=s.recent_domestic([],set(),burst)
        self.assertEqual(len(keep),2048)
        self.assertEqual(keep,s.recent_domestic(keep,burst,burst))
        single="www.more.cn"
        more=s.recent_domestic(keep,burst,burst|{single})
        self.assertEqual(more,keep[1:]+[single])
        long_rows={f"host{i}."+("z"*60)+".cn" for i in range(1800)}
        limited=s.recent_domestic([],set(),long_rows)
        self.assertTrue(limited)
        self.assertLessEqual(sum(len(k.encode())+24 for k in limited),96*1024)
        self.assertEqual(limited,s.recent_domestic(limited,long_rows,long_rows))

    def test_service_supplement_requires_current_cn_and_matching_scope(self):
        tag={"+.baidu.com","www.qq.com","+.qq.com","+.line.me","+.github.io",
             "+.myqcloud.com","+.cloudfront.net","+.amazonaws.com"}
        cn=(tag-{"+.line.me","+.qq.com"})|{"qq.com"}
        match=s.service_companions
        self.assertEqual(set(match({"cn":cn},tag,[])),{"DOMAIN-SUFFIX,baidu.com","DOMAIN,www.qq.com"})
        self.assertEqual(match({"cn":cn},tag,["DOMAIN-SUFFIX,baidu.com","DOMAIN,www.qq.com"]),[])
        self.assertFalse(match({"cn":[]},tag,[]))
        self.assertFalse(match({"cn":cn},set(),[]))
        self.assertIn("DOMAIN,www.qq.com",match({"cn":cn},tag,[]))

    def test_service_supplement_isolates_damaged_and_oversize_members(self):
        first,second=sorted(m.CN_SERVICES)[:2]
        supplied=dict(self.member)
        supplied[first]=b"<html>broken</html>"
        result,frozen=m.checked_members(supplied,self.member)
        self.assertEqual(frozen,{first})
        self.assertEqual(result[first],self.member[first])
        result[first]=b"z"*196609
        result[second]+=b"new.example.org\n"
        self.assertEqual(m.bound_service_growth(self.member,result),{first})
        self.assertEqual(result[first],self.member[first])
        self.assertNotEqual(result[second],self.member[second])
        self.assertFalse(m.bound_service_growth(self.member,dict(self.member)))
        status={}
        m.degrade_members(frozen,status)
        self.assertEqual(status["meta-cn-overlap"],"held:PartialSource")

    def test_vps_only_through_build_then_withdrawal(self):
        previous=self.info["ai"]["approved"]
        additions=["DOMAIN-SUFFIX,independent-model.audit.iana.org","DOMAIN,api.second.audit.iana.org"]
        blocked=["DOMAIN-SUFFIX,qq.com","DOMAIN-SUFFIX,host.example.cn",
                 "DOMAIN-SUFFIX,guest.github.io","DOMAIN-SUFFIX,com.br",
                 "DOMAIN-SUFFIX,amazonaws.com","DOMAIN-SUFFIX,example.vercel.app",
                 "DOMAIN,api.paypal.com","DOMAIN-SUFFIX,youtube.com",
                 "PROCESS-NAME-WILDCARD,*","DOMAIN-REGEX,.*"]
        source=s.parse_rows(self.raw["ai"],"yaml",s.AI_TYPES)
        trial=s.render_yaml(source+additions+blocked,"synthetic","test")
        def fetch(url,*args):
            if url.endswith("/rules/clash/cn.yaml"):
                return (root/m.CONTROL["cn_evidence_path"]).read_bytes()
            if url.endswith("/rules/clash/global.yaml"):
                return trial
            if "codeload." in url:
                return b"stub"
            raise TimeoutError()
        def synthetic(views,state,rev,lists,tg,status,*args):
            status.update({"meta-"+name:"checked" for name in views})
            status["meta-ai"]="held:TimeoutError"
            status["meta-ai-native"]="held:TimeoutError"
            return views,state
        def suffixes(fetch,status):
            status["suffixes"]="checked"
            return b.read()
        with patch.object(b,"refresh",side_effect=suffixes), patch.object(m,"candidate",side_effect=synthetic), \
                patch.object(s,"revision",return_value="e"*40), patch.object(s,"fetch",side_effect=fetch), \
                patch.object(m,"extract",return_value=self.member):
            raw,info,views,state,status=s.acquire()
        self.assertEqual(set(info["ai"]["approved"]),set(previous)|set(additions))
        self.assertTrue(status["ai"].startswith("quarantined"))
        after=s.build(raw,info,views,state["patterns"])
        cfg=json.loads(after["data/sources/source-cache.json"])["providers"]
        s.check_contract(cfg)
        for key in ("ai-domain","ai-check","ai-stop"):
            self.assertTrue(set(additions)<=set(cfg[key]["payload"]))
            self.assertFalse(set(blocked)&set(cfg[key]["payload"]))
        a,p=s.choose_ai(info["ai"]["approved"],source,views)
        self.assertEqual(set(a),set(previous))
        self.assertTrue(set(additions).isdisjoint(a+p))
        self.assertFalse(any(x.endswith(("/next-rules.js","/next-rules.yaml")) for x in after))

    def test_fresh_domestic_boundary_and_reverse_overlap(self):
        independent="DOMAIN-SUFFIX,review.audit.iana.org"
        views={**self.views,"cn":self.views["cn"]+["www.review.audit.iana.org"]}
        self.assertEqual(s.choose_ai([], [independent],views),([],[independent]))
        self.assertEqual(s.choose_ai([], [independent],self.views,False),([],[independent]))
        self.assertEqual(s.choose_ai([], [independent],self.views),([independent],[]))
        self.assertFalse(s.confirmed_views({"meta-ads":"checked","meta-cn":"checked","suffixes":"held:TimeoutError"}))

    def test_stale_or_truncated_public_suffix_table(self):
        baseline=b.read()
        for name in ["co.za","github.io","me.uk","com.br","foo.ck","cn"]:
            self.assertTrue(b.is_suffix(name))
        for name in ["tenant.azurewebsites.net","example.github.io","io","service.local","else.cloudfront.net"]:
            self.assertFalse(b.eligible(name))
        self.assertTrue(b.eligible("new-model.audit.iana.org"))
        self.assertFalse(b.eligible("new-model.example"))
        status={}
        now=datetime.fromisoformat(baseline["sampled"])+timedelta(days=2)
        self.assertEqual(b.refresh(lambda url:b"unusable",status,now),baseline)
        self.assertTrue(status["suffixes"].startswith("held"))
        self.assertTrue(b.is_suffix("co.za"))

    def test_unknown_suffix_and_damaged_private_section(self):
        old=b.read()
        names=["private.corp","host.unassigned-public-xyz","docs.example.org"]
        for h in names:
            self.assertFalse(b.eligible(h))
        incoming=["DOMAIN-SUFFIX,"+h for h in names]
        self.assertEqual(s.choose_ai([],incoming,self.views),([],incoming))
        bad={**old,"private":[x for x in old["private"] if x!="pages.dev"]}
        status={}
        now=datetime.fromisoformat(old["sampled"])+timedelta(days=2)
        with patch.object(b,"snapshot",return_value=bad):
            self.assertEqual(b.refresh(lambda url:b"data",status,now),old)
        self.assertTrue(status["suffixes"].startswith("held"))
        self.assertFalse(b.eligible("site.pages.dev"))

    def test_secondary_direct_routes_cannot_broaden_country_scope(self):
        cn=set(self.views["cn"])
        for root_name in m.CN_ROOTS:
            with self.assertRaises(ValueError):
                m.validate_delta("cn",cn,cn-{root_name})
        cfg={**self.views, "cn":list(cn)+["exact.audit.iana.org"],
             "telegram":self.views["telegram"]+["+.exact.audit.iana.org","+.other.audit.iana.org"]}
        set_for_check=set(cfg["cn"])
        rows=s.domestic_companions(cfg)
        self.assertIn("DOMAIN-SUFFIX,cn",rows)
        self.assertNotIn("DOMAIN-SUFFIX,exact.audit.iana.org",rows)
        self.assertNotIn("DOMAIN-SUFFIX,other.audit.iana.org",rows)
        for row in rows:
            kind,host=row.split(",")
            self.assertTrue(m.covered(host,set_for_check,kind=="DOMAIN-SUFFIX"))

    def test_confirmed_single_vendor_service_is_protected_across_categories(self):
        entry="+.standalone-model.audit.iana.org"
        old=self.views
        for key in ("youtube","google","telegram","microsoft","apple","media-global","media-apac",
                    "ads","stun","cn","crypto","software"):
            new={**old,key:old[key]+[entry]}
            self.assertIn(entry,m.conflicts(old,new,[entry],ai_confirmed=[entry])[key],key)

    def test_cross_checks_include_published_media_and_crypto_exceptions(self):
        supplements=s.supplemental_owners(self.raw)
        targets=["crunchyroll.com","linetv.tw","aicoin.com","api.gateio.ws","itv.com"]
        incoming=["DOMAIN-SUFFIX,"+host for host in targets]
        self.assertEqual(s.choose_ai([],incoming,self.views),([],incoming))
        revised={**self.views,"telegram":self.views["telegram"]+["+.api."+h for h in targets[:3]]}
        self.assertEqual(m.conflicts(self.views,revised,supplements=supplements)["telegram"],
                         {"+.api."+h for h in targets[:3]})
        for service in ("media-apac","media-global"):
            blocked=s.media_boundary(service,self.views,supplements,self.info["ai"]["approved"],set())
            for name in ("api.chatgpt.com","watch.aicoin.com","foo.qq.com","watch.apple.com",
                         "cdn.google.com","auth.youtube.com","video.telegram.org"):
                self.assertTrue(blocked.hits(name),name)
        self.assertFalse(s.media_boundary("media-global",self.views,supplements,[],set()).hits("www.crunchyroll.com"))

    def test_single_batch_withdrawal_cannot_conceal_a_move_from_domestic(self):
        destination="cached-cn.audit.iana.org"
        old={**self.views,"cn":self.views["cn"]+["+."+destination]}
        guard=s.transition_domains(old,self.views)
        incoming=["DOMAIN,video."+destination]
        self.assertEqual(s.choose_ai([],incoming,guard),([],incoming))
        self.assertTrue(s.media_boundary("media-global",guard,{},[],set()).hits("video."+destination))
        self.assertEqual(s.choose_ai([],incoming,self.views),(incoming,[]))

    def test_registered_media_zones_and_shared_tenants(self):
        for host in ("chocotv.com.tw","station.co.jp","show.co.uk","station.com.hk","station.com.au"):
            old=["DOMAIN-SUFFIX,"+host]
            s.validate_change("media-test",old,old+["DOMAIN,new."+host])
            for target in [host.split(".",1)[1],"other."+host.split(".",1)[1]]:
                with self.assertRaises(ValueError):
                    s.validate_change("media-test",old,old+["DOMAIN-SUFFIX,"+target])
        for host in ("com.tw","co.jp","co.uk","tenant.cloudfront.net","tenant.vercel.app",
                     "chocotv.com.cn","a.gov.cn","x.com.unregistered-tld"):
            old=["DOMAIN-SUFFIX,"+host]
            with self.assertRaises(ValueError):
                s.validate_change("media-test",old,old+["DOMAIN,new."+host])

    def test_all_external_media_files_through_real_update_path(self):
        urls={}
        additions={}
        catalog=json.loads((root/"config/media-platforms.json").read_bytes())
        for section,items in catalog.items():
            for item in items:
                if "url" not in item:
                    continue
                name="media-"+item["id"]
                fmt=item.get("format","yaml")
                rules=s.parse_rows(self.raw[name],fmt,s.AI_TYPES)
                guard=s.media_boundary("media-"+section,self.views,s.supplemental_owners(self.raw),
                                       self.info["ai"]["approved"],set())
                zone=next(r.split(",")[1] for r in rules if r.startswith("DOMAIN-SUFFIX,")
                          and r.split(",")[1] not in item.get("excludeSuffixes",[])
                          and b.eligible(r.split(",")[1]) and not guard.hits("+."+r.split(",")[1]))
                row="DOMAIN,audit-updated."+zone
                additions[name]=row
                data=m.lines(rules+[row]) if fmt=="text" else s.render_yaml(rules+[row],"test","audit")
                urls[item["url"].split("/",6)[-1]]=data
        def request(url,*args):
            if "codeload." in url:
                return b"fixture"
            for path,body in urls.items():
                if url.endswith("/"+path):
                    return body
            raise TimeoutError()
        def candidates(views,state,rev,lists,official,status,*args):
            status.update({"meta-"+k:"checked" for k in views})
            return views,state
        def suffixes(fetch,status):
            status["suffixes"]="checked"
            return b.read()
        with patch.object(s,"fetch",side_effect=request),patch.object(m,"candidate",side_effect=candidates), \
                patch.object(s,"revision",return_value="a"*40),patch.object(m,"extract",return_value=self.member), \
                patch.object(b,"refresh",side_effect=suffixes):
            data,info,views,state,status=s.acquire()
        self.assertEqual(len(additions),7)
        current=json.loads(s.build(data,info,views,state["patterns"])["data/sources/source-cache.json"])["providers"]
        for key,row in additions.items():
            self.assertEqual(status[key],"updated",key)
            self.assertIn(row,current[key]["payload"],key)

    def test_hotstar_disney_priority_requires_current_brand_evidence(self):
        old=self.views
        pairs=("media-global","media-apac")
        fresh="+.fresh-hotstar.audit.iana.org"
        new={**old,**{k:old[k]+[fresh] for k in pairs}}
        tags={"geo/geosite/"+k+".list":m.lines([fresh]) for k in ("hotstar","disney")}
        self.assertFalse(any(m.conflicts(old,new,tags=tags).values()))
        one=tags.copy()
        del one["geo/geosite/hotstar.list"]
        self.assertIn(fresh,m.conflicts(old,new,tags=one)["media-apac"])
        existing={**old,"media-global":new["media-global"]}
        self.assertIn(fresh,m.conflicts(existing,new,tags=tags)["media-apac"])

    def test_withdrawal_can_use_verified_alternative_but_not_a_stop_alone(self):
        target="DOMAIN-SUFFIX,gemini.google.com"
        real=s.parse_rows(self.raw["ai"],"yaml",s.AI_TYPES)
        raw={**self.raw,"ai":s.render_yaml([row for row in real if row!=target],"fixture","test")}
        data=json.loads(s.build(raw,self.info,self.views)["data/sources/source-cache.json"])["providers"]
        self.assertNotIn(target,data["ai-domain"]["payload"])
        self.assertIn(target,data["ai-stop"]["payload"])
        s.check_contract(data)
        lost={**self.views,**{k:[r for r in self.views[k] if r!="+.gemini.google.com"]
                              for k in ("ai","ai-native")}}
        without=json.loads(s.build(raw,self.info,lost)["data/sources/source-cache.json"])["providers"]
        with self.assertRaises(ValueError):
            s.check_contract(without)

    def test_independent_categories_and_conflicts(self):
        old=self.views
        new={name:list(rows) for name,rows in old.items()}
        # One independent domain in every operational category. Priority subsets share a parent.
        fresh={}
        for key in list(old):
            if key.endswith("-ip") or key in ("cn-priority","apac-priority"):
                continue
            row=("+."+key+".audit.audit.iana.org" if key!="stun" else "stun99.audit.audit.iana.org")
            if key=="software":row="manual-fresh.discord.com"
            fresh[key]=row
            new[key]=sorted(old[key]+[row])
        new["crypto"].extend(["+.co.za","+.taobao.com","+.tenant.azurewebsites.net"])
        new["cn"].append("+.googleapis.com")
        status={}
        with patch.object(m,"project",side_effect=lambda k,*args:new[k]):
            result,_=m.candidate(old,self.state,"1"*40,dict.fromkeys(m.source_paths(m.schema()),b"test"),b"",status)
        for key,row in fresh.items():
            self.assertTrue(row in result[key],key)
        self.assertEqual(set(result["crypto"])-set(old["crypto"]),{fresh["crypto"]})
        self.assertEqual(set(result["cn"])-set(old["cn"]),{fresh["cn"]})

    def test_domestic_overlap_does_not_grant_new_access(self):
        tenant="one.cos.accelerate.myqcloud.com"
        cn={"+.myqcloud.com","+.iqiyi.com","+.qq.com","exact.qq.com"}
        witnesses={"+."+tenant,"+.myqcloud.com","+.iq.com","exact.qq.com","+.www.qq.com"}
        rows=set(s.domestic_companions({"cn":cn},witnesses))
        self.assertIn("DOMAIN,"+tenant,rows)
        self.assertIn("DOMAIN,www.qq.com",rows)
        self.assertNotIn("DOMAIN-SUFFIX,myqcloud.com",rows)
        self.assertNotIn("DOMAIN-SUFFIX,"+tenant,rows)
        self.assertNotIn("DOMAIN-SUFFIX,www.qq.com",rows)
        self.assertFalse(any("iq.com" in row for row in rows))
        self.assertNotIn("DOMAIN,"+tenant,s.domestic_companions({"cn":{"exact.qq.com"}},witnesses))
        ready,frozen=m.checked_members({k:v for k,v in self.member.items() if k!=m.CN_OVERLAP},self.member)
        self.assertEqual(frozen,{m.CN_OVERLAP})
        self.assertEqual(ready[m.CN_OVERLAP],self.member[m.CN_OVERLAP])

    def test_single_media_outage_recovery(self):
        old=self.member
        hbo="geo/geosite/hbo.list"
        nflx="geo/geosite/netflix.list"
        new=dict(old)
        del new[hbo]
        new[nflx]=new[nflx].rstrip()+b"\n+.healthy-netflix.audit.iana.org\n"
        companion=nflx.replace("/geosite/","/geosite/classical/")
        new[companion]=new[companion].rstrip()+b"\nDOMAIN-SUFFIX,healthy-netflix.audit.iana.org\n"
        ready,frozen=m.checked_members(new,old)
        self.assertEqual(ready[hbo],old[hbo])
        self.assertIn(hbo,frozen)
        status={}
        groups=m.schema()
        before=m.project("media-global",groups["media-global"],old,b"")
        current=m.project("media-global",groups["media-global"],ready,b"")
        self.assertEqual(set(current)-set(before),{"+.healthy-netflix.audit.iana.org"})
        self.assertTrue(set(before)<=set(current))
        m.degrade_members(frozen,status)
        self.assertEqual(status["meta-media-global"],"held:PartialSource")
        self.assertNotIn("meta-media-apac",status)
        self.assertEqual(m.checked_members(old,old)[1],set())
        unwanted={**old,hbo:b"+.tiny.example\n"}
        self.assertIn(hbo,m.checked_members(unwanted,old)[1])

    def test_distinct_media_revisions(self):
        sample="+.unique-transfer.audit.iana.org"
        old={**self.views,"media-global":sorted(self.views["media-global"]+[sample])}
        moved={**self.views,"media-apac":sorted(self.views["media-apac"]+[sample])}
        def step(view,state,rev):
            with patch.object(m,"project",side_effect=lambda k,*_:list(moved[k])):
                files=dict.fromkeys(m.source_paths(m.schema()),b"test")
                files["geo/geosite/viu.list"]=(sample+"\n"+("media.example" if rev=="c" else "first.example")+"\n").encode()
                return m.candidate(view,state,rev*40,files,b"",{})
        view,st=step(old,self.state,"a")
        self.assertIn(sample,view["media-global"])
        self.assertNotIn(sample,view["media-apac"])
        view,st=step(view,st,"a")
        self.assertIn(sample,view["media-global"])
        view,st=step(view,st,"b")
        self.assertIn(sample,view["media-global"],"unrelated commit must not advance a transfer")
        view,st=step(view,st,"c")
        self.assertNotIn(sample,view["media-global"])
        self.assertIn(sample,view["media-apac"])
        self.assertNotIn("transfers",st)

    def test_product_parent_is_not_an_ownership_dispute(self):
        old=self.views
        yt="+.fresh-youtube.audit.iana.org"
        apple="+.fresh-tv.audit.iana.org"
        domestic="+.fresh-cn.audit.iana.org"
        login="accounts.google.com"
        collision="+.exchange-dispute.audit.iana.org"
        additions={"youtube":[yt,login],"google":[yt,login],"apple":[apple,domestic],
                   "media-global":[apple],"cn":[domestic,collision],
                   "cn-priority":[domestic],"crypto":[collision]}
        revised={**old,**{k:old[k]+extra for k,extra in additions.items()}}
        tags={"geo/geosite/apple-tvplus.list":m.lines([apple]),"geo/geosite/apple-cn.list":m.lines([domestic])}
        bad=m.conflicts(old,revised,tags=tags)
        self.assertNotIn(yt,bad.get("youtube",set()))
        self.assertNotIn(yt,bad.get("google",set()))
        self.assertNotIn(apple,bad.get("media-global",set()))
        self.assertNotIn(domestic,bad.get("cn-priority",set()))
        self.assertNotIn(domestic,bad.get("cn",set()))
        self.assertIn(collision,bad["crypto"])
        self.assertIn(collision,bad["cn"])
        self.assertIn(login,bad["youtube"])
        self.assertIn(apple,m.conflicts(old,revised)["media-global"])

    def test_network_and_process_renewals_do_not_widen_scope(self):
        kind,network=next((k,ipaddress.ip_network(prefix)) for k,prefix in sorted(s.DEDICATED_AI_NETWORKS)
                          if k=="IP-CIDR")
        new=kind+","+str(next(network.subnets()))+",no-resolve"
        wider=kind+","+str(network.supernet())+",no-resolve"
        self.assertEqual(s.choose_ai([], [new,wider],self.views)[0],[new])
        self.assertEqual(s.choose_ai([], [new],{**self.views,"cn-ip":[str(network)]})[0],[])
        self.assertFalse(s.is_ai_routing_rule("IP-CIDR6,"+str(network)))
        old=["PROCESS-NAME,ExampleClient.exe"]
        candidates=["PROCESS-NAME,exampleclient","PROCESS-NAME,ExampleClientHelper.exe",
                    "PROCESS-NAME-WILDCARD,*ExampleClient*","PROCESS-NAME,ExampleClient.exe.backup"]
        self.assertEqual(s.choose_ai(old,candidates,self.views)[0],candidates[:1])

    def test_network_ads_and_country_are_independent(self):
        # A rejected CN overlap must not freeze other valid updates from that group.
        first=self.views["google-ip"][0]
        cidr=ipaddress.ip_network(first)
        holder=next(x for x in self.views["cn-ip"] if ipaddress.ip_network(x).version==cidr.version)
        old={"google-ip":[first],"cn-ip":[holder]}
        proposed={**old,"google-ip":[first,holder]}
        self.assertIn(holder,m.conflicts(old,proposed)["google-ip"])

    def test_domestic_input_missing_does_not_expand_early_overrides(self):
        old=self.views
        fresh="+.unclassified.audit.iana.org"
        affected={"ads","ai","ai-native","apac-priority","stun"}
        def change(k,*args):
            if k=="cn":
                raise ValueError("CN unavailable")
            if k in affected:
                row=fresh.replace("unclassified",k)
                return sorted(old[k]+[row if k!="stun" else row[2:]])
            return old[k]
        with patch.object(m,"project",side_effect=change):
            status={}
            result,_=m.candidate(old,self.state,"1"*40,dict.fromkeys(m.source_paths(m.schema()),b"test"),b"",status)
            for k in affected:
                self.assertEqual(status["meta-"+k],"held:MissingBoundary")
                self.assertEqual(result[k],old[k])
        status={"suffixes":"held:TimeoutError"}
        def extension(k,*args):
            return sorted(old[k]+[fresh]) if k=="crypto" else old[k]
        with patch.object(m,"project",side_effect=extension):
            result,_=m.candidate(old,self.state,"2"*40,dict.fromkeys(m.source_paths(m.schema()),b"test"),b"",status)
        self.assertEqual(result["crypto"],old["crypto"])
        self.assertEqual(status["meta-crypto"],"held:MissingBoundary")

    def test_same_size_takeover_rejected_even_when_record_counts_match(self):
        for version,width in ((4,24),(6,48)):
            # Two disjoint, global example slices from different stored service views.
            rows=[]
            for key in ("google-ip","netflix-ip"):
                side=next(n for n in m.networks(self.views[key]) if n.version==version and n.prefixlen<width)
                rows.append(next(side.subnets(new_prefix=width)))
            a,b=rows
            self.assertFalse(a.overlaps(b))
            for service in ("cn-ip","google-ip","netflix-ip","telegram-service-ip","claude-ip","voice-ip"):
                with self.assertRaisesRegex(ValueError,"coverage shifted"):
                    m.validate_delta(service,[str(a)],[str(b)])
                m.validate_delta(service,[str(a)],list(map(str,a.subnets())))
        kind,net=next((k,m.NET(addr)) for k,addr in s.DEDICATED_AI_NETWORKS if k=="IP-CIDR")
        fresh=kind+","+str(next(net.subnets()))+",no-resolve"
        self.assertEqual(s.choose_ai([], [fresh], self.views, fresh_networks=False),([],[fresh]))

    def test_no_permanent_global_halt_by_one_disputed_prefix(self):
        source=self.views["google-ip"]
        other=self.views["cn-ip"]
        old=[source[0]]
        before=[other[0]]
        change=old+before+[source[-1]]
        self.assertEqual(set(m.safe_network_change(old,change,set(before))),{source[0],source[-1]})
        n=ipaddress.ip_network(source[0])
        if n.prefixlen>9:
            wider=str(n.supernet())
            self.assertEqual(m.safe_network_change(old,[wider],{wider}),old)
        for service in ["google-ip","netflix-ip","telegram-ip","telegram-service-ip"]:
            with self.assertRaises(ValueError):
                m.validate_delta(service,self.views[service],self.views[service]+["0.0.0.0/0"])
        self.assertFalse(s.is_ai_routing_rule("IP-CIDR,0.0.0.0/0,no-resolve"))

if __name__=="__main__":
    unittest.main()
