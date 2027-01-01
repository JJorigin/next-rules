// Next-Rules 3.0 · Clash Verge Rev 订阅扩展脚本
// 右键节点订阅，打开「扩展脚本」，粘贴完整脚本并保存。刷新订阅后使用「规则」模式。
// 3X-UI 和妙妙屋 X 共用 next-rules.yaml。若主控已下发 Next-Rules，请跳过本地脚本。
// 脚本会替换原订阅的分流规则。远程名单可自动更新，升级脚本需重新粘贴。
// DNS、TUN 和 IPv6 沿用订阅与客户端设置。
// 由 JJorigin 维护 · https://github.com/JJorigin/next-rules

const POLICY = {
  "version": "3.0",
  // 策略组 · 在客户端选择线路。DIRECT 表示直连，REJECT 表示拒绝连接。
  "group": {
    // 按连通性和延迟自动选节点。测速间隔为 5 分钟，组闲置时可暂停测速。
    "auto": "♻️ 自动选择 [系统]",
    // 未匹配其他规则的连接走这里。下载远程规则集也使用这个组。
    "default": "🚀 默认代理 [自选]",
    // ChatGPT、Claude、Gemini、Cursor 等。需要固定出口时，手动选一个节点。
    "ai": "🤖 AI服务 [自选]",
    // Google 搜索、Gmail 和 Google 账号登录。YouTube 调用的 Google 登录页也走这个组。
    "google": "🔍 谷歌服务 [自选]",
    // 视频、缩略图和 YouTube Music 默认跟随谷歌服务，也可单独选节点。
    "youtube": "📺 YouTube [自选]",
    // Netflix、Disney+、HBO Max、Prime Video、Apple TV+、Spotify、Twitch 等共用所选线路。
    "media": "🎬 全球流媒体 [自选]",
    // 香港的 Viu、台湾的动画疯、日本的 ABEMA 等共用所选线路。观看地区限定内容时，请选当地节点。
    "mediaAsia": "🌏 亚太流媒体 [自选]",
    // Telegram 客户端、网页版、t.me 链接和已收录的服务地址。
    "telegram": "💬 电报专用 [自选]",
    // Microsoft 365、Outlook、OneDrive 等。已识别的国内服务直连，Copilot 等走 AI 组。
    "microsoft": "Ⓜ️ 微软服务 [自选]",
    // iCloud 等苹果服务。已识别的中国区服务直连，Apple TV+ 走全球流媒体组。
    "apple": "🍎 苹果服务 [自选]",
    // 已收录的交易所和行情服务，如 Binance、OKX、Bybit、Coinbase、Gate 和 AiCoin。
    "crypto": "💰 币圈专用 [自选]",
    // 按常用域名和进程识别 Steam、Discord、Epic Games 和 WhatsApp。已按网站或地址分流的连接不受影响。
    "software": "🖥️ 软件分流 [自选]",
    // 默认用 REJECT 拦截广告。选 DIRECT 会放行并直连已收录的广告请求。
    "ads": "🛑 广告拦截 [系统]"
  },
  // 规则集 · 客户端通过默认代理检查远程名单更新，间隔为 24 小时（86400 秒）。内置备用名单只覆盖部分服务。
  "providers": {
    // 按应用进程和网络地址补充识别 AI 服务。已命中国内直连规则的连接会跳过这一步。
    "next-rules-v2-ai-context": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/ai/context.yaml?v=3.0",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]",
      "legacyUrl": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/ai/context.yaml"
    },
    // AI 网站和接口的域名。下方 payload 是启动时的备用名单，完整名单由客户端下载。
    "next-rules-v2-ai-domain": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/ai/domains-exact.yaml?v=3.0",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]",
      "legacyUrl": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/ai/domains-exact.yaml",
      "payload": [
        "DOMAIN-SUFFIX,302.ai",
        "DOMAIN-SUFFIX,agentclientprotocol.com",
        "DOMAIN-SUFFIX,firefly.adobe.com",
        "DOMAIN-SUFFIX,firefly.adobe.io",
        "DOMAIN,api.inferera.com",
        "DOMAIN-SUFFIX,aihubmix.com",
        "DOMAIN-SUFFIX,aiva.ai",
        "DOMAIN,aws-language-servers.us-east-1.amazonaws.com",
        "DOMAIN,aws-toolkit-language-servers.amazonaws.com",
        "DOMAIN,codewhisperer.us-east-1.amazonaws.com",
        "DOMAIN,idetoolkits-hostedfiles.amazonaws.com",
        "DOMAIN,idetoolkits.amazonwebservices.com",
        "DOMAIN,q-developer-integration.us-east-1.api.aws",
        "DOMAIN-SUFFIX,q.eu-central-1.amazonaws.com",
        "DOMAIN-SUFFIX,q.us-east-1.amazonaws.com",
        "DOMAIN-SUFFIX,anthropic.com.cn",
        "DOMAIN-SUFFIX,modelcontextprotocol.com",
        "DOMAIN-SUFFIX,modelcontextprotocol.io",
        "DOMAIN-SUFFIX,modelcontextprotocol.net",
        "DOMAIN-SUFFIX,modelcontextprotocol.org",
        "DOMAIN,anthropic-com.ghost.io",
        "DOMAIN,anthropic.auth0.com",
        "DOMAIN,anthropic.com.cdn.cloudflare.net",
        "DOMAIN-SUFFIX,interface.feedback",
        "DOMAIN-SUFFIX,lcicat.org",
        "DOMAIN-SUFFIX,lcicollections.org",
        "DOMAIN-SUFFIX,mcpservertest.online",
        "DOMAIN-SUFFIX,muthos.com",
        "DOMAIN-SUFFIX,sillylittleguy.org",
        "DOMAIN-SUFFIX,anythingllm.com",
        "DOMAIN-SUFFIX,artificialanalysis.ai",
        "DOMAIN-SUFFIX,augmentcode.com",
        "DOMAIN,speech.azure.us",
        "DOMAIN,speech.microsoft.com",
        "DOMAIN-SUFFIX,customvoice.api.speech.microsoft.com",
        "DOMAIN-SUFFIX,tts.speech.azure.us",
        "DOMAIN-SUFFIX,tts.speech.microsoft.com",
        "DOMAIN-SUFFIX,voice.speech.microsoft.com",
        "DOMAIN-SUFFIX,beatoven.ai",
        "DOMAIN,prompt-to-audio.lovable.app",
        "DOMAIN-SUFFIX,bfl.ai",
        "DOMAIN-SUFFIX,bolt.new",
        "DOMAIN-SUFFIX,bytegate-sg.byteintlapi.com",
        "DOMAIN-SUFFIX,cici.com",
        "DOMAIN-SUFFIX,ciciai.com",
        "DOMAIN-SUFFIX,ciciaicdn.com",
        "DOMAIN-SUFFIX,coze.com",
        "DOMAIN-SUFFIX,dola.com",
        "DOMAIN-SUFFIX,marscode.com",
        "DOMAIN-SUFFIX,trae-api-sg.mchost.guru",
        "DOMAIN-SUFFIX,trae.ai",
        "DOMAIN-SUFFIX,tron-sg.bytelemon.com",
        "DOMAIN,ark.ap-southeast.bytepluses.com",
        "DOMAIN-SUFFIX,cartesia.ai",
        "DOMAIN-SUFFIX,cerebras.ai",
        "DOMAIN-SUFFIX,character.ai",
        "DOMAIN-SUFFIX,chutes.ai",
        "DOMAIN-SUFFIX,civitai.com",
        "DOMAIN-SUFFIX,cline.bot",
        "DOMAIN-SUFFIX,clipdrop.co",
        "DOMAIN-SUFFIX,ai.cloudflare.com",
        "DOMAIN-SUFFIX,coderabbit.ai",
        "DOMAIN-SUFFIX,cohere.ai",
        "DOMAIN-SUFFIX,cohere.com",
        "DOMAIN-SUFFIX,comfy.org",
        "DOMAIN-SUFFIX,comfyci.org",
        "DOMAIN-SUFFIX,comfyregistry.org",
        "DOMAIN-SUFFIX,oystermercury.top",
        "DOMAIN-SUFFIX,commandcode.ai",
        "DOMAIN-SUFFIX,context7.com",
        "DOMAIN-SUFFIX,continue.dev",
        "DOMAIN,copilot-reports.github.com",
        "DOMAIN,sydney.bing.com",
        "DOMAIN-SUFFIX,copilot.cloud.microsoft",
        "DOMAIN-SUFFIX,copilot.com",
        "DOMAIN-SUFFIX,copilot.microsoft.com",
        "DOMAIN,production-copilot-host-austriaeast.webpubsub.azure.com",
        "DOMAIN,production-copilot-host-centralus-02.webpubsub.azure.com",
        "DOMAIN,production-copilot-host-centralus.webpubsub.azure.com",
        "DOMAIN,production-copilot-host-eastasia.webpubsub.azure.com",
        "DOMAIN,production-copilot-host-westus3.webpubsub.azure.com",
        "DOMAIN,production-copilot-host.webpubsub.azure.com",
        "DOMAIN,default.exp-tas.com",
        "DOMAIN,edgeservices.bing.com",
        "DOMAIN,gateway.bingviz.microsoft.net",
        "DOMAIN,gateway.bingviz.microsoftapp.net",
        "DOMAIN,origin-tracker.githubusercontent.com",
        "DOMAIN-SUFFIX,copilot-stg.com",
        "DOMAIN-SUFFIX,crewai.com",
        "DOMAIN-SUFFIX,deepgram.com",
        "DOMAIN-SUFFIX,deepinfra.com",
        "DOMAIN-SUFFIX,descript.com",
        "DOMAIN-SUFFIX,deepwiki.com",
        "DOMAIN-SUFFIX,devin.ai",
        "DOMAIN-SUFFIX,deepwiki.org",
        "DOMAIN-SUFFIX,diabrowser.com",
        "DOMAIN-SUFFIX,diabrowser.engineering",
        "DOMAIN-SUFFIX,dify.ai",
        "DOMAIN-SUFFIX,domoai.app",
        "DOMAIN-SUFFIX,domoai.com",
        "DOMAIN-SUFFIX,dreamina.capcut.com",
        "DOMAIN,p16-dreamina-sign-sg.ibyteimg.com",
        "DOMAIN-SUFFIX,dubverse.ai",
        "DOMAIN-SUFFIX,duck.ai",
        "DOMAIN-SUFFIX,dupdub.com",
        "DOMAIN-SUFFIX,eigent.ai",
        "DOMAIN-SUFFIX,elevenmusic.io",
        "DOMAIN-SUFFIX,factory.ai",
        "DOMAIN-SUFFIX,fal.ai",
        "DOMAIN-SUFFIX,fal.media",
        "DOMAIN-SUFFIX,fal.run",
        "DOMAIN-SUFFIX,falrun.com",
        "DOMAIN-SUFFIX,fireworks.ai",
        "DOMAIN-SUFFIX,fish.audio",
        "DOMAIN-SUFFIX,flova.ai",
        "DOMAIN-SUFFIX,gamma.app",
        "DOMAIN-SUFFIX,genspark.ai",
        "DOMAIN,aisandbox-pa-webchannel.clients6.google.com",
        "DOMAIN,antigravity-cli-auto-updater-974169037036.us-central1.run.app",
        "DOMAIN,jetski-webchannel.googleapis.com",
        "DOMAIN-SUFFIX,generativelanguage.googleapis.com",
        "DOMAIN-SUFFIX,google.ai",
        "DOMAIN-SUFFIX,aisandbox-pa.googleapis.com",
        "DOMAIN-SUFFIX,flowmusic.app",
        "DOMAIN-SUFFIX,producer.ai",
        "DOMAIN-SUFFIX,riffusion.com",
        "DOMAIN,asia-northeast1-texttospeech.googleapis.com",
        "DOMAIN,asia-southeast1-texttospeech.googleapis.com",
        "DOMAIN,content-texttospeech.googleapis.com",
        "DOMAIN,content-texttospeech.mtls.googleapis.com",
        "DOMAIN,eu-texttospeech.googleapis.com",
        "DOMAIN,europe-west2-texttospeech.googleapis.com",
        "DOMAIN,northamerica-northeast1-texttospeech.googleapis.com",
        "DOMAIN,texttospeech.googleapis.com",
        "DOMAIN,texttospeech.mtls.googleapis.com",
        "DOMAIN,us-central1-texttospeech.googleapis.com",
        "DOMAIN,us-texttospeech.googleapis.com",
        "DOMAIN-SUFFIX,grammarly.com",
        "DOMAIN-SUFFIX,groq.com",
        "DOMAIN-SUFFIX,h2o.ai",
        "DOMAIN-SUFFIX,hailuoai.video",
        "DOMAIN-SUFFIX,happyhorse.com",
        "DOMAIN-SUFFIX,happywan.com",
        "DOMAIN-SUFFIX,hermes-agent.nousresearch.com",
        "DOMAIN-SUFFIX,heygen.ai",
        "DOMAIN-SUFFIX,heygen.com",
        "DOMAIN,images.higgs.ai",
        "DOMAIN-SUFFIX,higgsfield.ai",
        "DOMAIN-SUFFIX,hf.co",
        "DOMAIN-SUFFIX,hf.space",
        "DOMAIN-SUFFIX,huggingface.co",
        "DOMAIN-SUFFIX,ideogram.ai",
        "DOMAIN-SUFFIX,inflection.ai",
        "DOMAIN-SUFFIX,pi.ai",
        "DOMAIN-SUFFIX,invideo.io",
        "DOMAIN-SUFFIX,jasper.ai",
        "DOMAIN-SUFFIX,grazie.ai",
        "DOMAIN-SUFFIX,grazie.aws.intellij.net",
        "DOMAIN-SUFFIX,jetbrains.ai",
        "DOMAIN-SUFFIX,kie.ai",
        "DOMAIN,kieai.redpandaai.co",
        "DOMAIN,static.aiquickdraw.com",
        "DOMAIN,tempfile.aiquickdraw.com",
        "DOMAIN,tempfile.redpandaai.co",
        "DOMAIN-SUFFIX,kilo.ai",
        "DOMAIN-SUFFIX,kilo.codes",
        "DOMAIN-SUFFIX,kiro.dev",
        "DOMAIN-SUFFIX,krea.ai",
        "DOMAIN-SUFFIX,langchain.com",
        "DOMAIN-SUFFIX,leonardo.ai",
        "DOMAIN-SUFFIX,arena.ai",
        "DOMAIN-SUFFIX,lmarena.ai",
        "DOMAIN-SUFFIX,lmstudio.ai",
        "DOMAIN-SUFFIX,loudly.com",
        "DOMAIN-SUFFIX,loudme.ai",
        "DOMAIN-SUFFIX,lovable.dev",
        "DOMAIN-SUFFIX,lovart.ai",
        "DOMAIN-SUFFIX,ltx.io",
        "DOMAIN-SUFFIX,ltx.studio",
        "DOMAIN-SUFFIX,cdn-luma.com",
        "DOMAIN-SUFFIX,lumalabs.ai",
        "DOMAIN-SUFFIX,magnific.ai",
        "DOMAIN-SUFFIX,magnific.com",
        "DOMAIN-SUFFIX,manus.im",
        "DOMAIN-SUFFIX,manuscdn.com",
        "DOMAIN,ai.developer.meta.com",
        "DOMAIN,llama.developer.meta.com",
        "DOMAIN-SUFFIX,ai.meta.com",
        "DOMAIN-SUFFIX,aidemos.meta.com",
        "DOMAIN-SUFFIX,atmeta.com",
        "DOMAIN-SUFFIX,llama.com",
        "DOMAIN-SUFFIX,llamameta.net",
        "DOMAIN-SUFFIX,meta.ai",
        "DOMAIN-SUFFIX,metaaiusercontent.com",
        "DOMAIN-SUFFIX,metaaivm.com",
        "DOMAIN-SUFFIX,muse.ai",
        "DOMAIN-SUFFIX,vibes.ai",
        "DOMAIN-SUFFIX,midjourney.com",
        "DOMAIN-SUFFIX,mistral.ai",
        "DOMAIN-SUFFIX,mureka.ai",
        "DOMAIN-SUFFIX,murf.ai",
        "DOMAIN-SUFFIX,musicgpt.com",
        "DOMAIN-SUFFIX,noiz.ai",
        "DOMAIN-SUFFIX,notegpt.io",
        "DOMAIN-SUFFIX,notegpt.jp",
        "DOMAIN-SUFFIX,novelai.net",
        "DOMAIN-SUFFIX,novita.ai",
        "DOMAIN,build.nvidia.com",
        "DOMAIN,integrate.api.nvidia.com",
        "DOMAIN-SUFFIX,oiioii.ai",
        "DOMAIN-SUFFIX,oiioii.art",
        "DOMAIN-SUFFIX,oiioii.tv",
        "DOMAIN-SUFFIX,ollama.com",
        "DOMAIN-SUFFIX,ai.com",
        "DOMAIN-SUFFIX,openaiapi-site.azureedge.net",
        "DOMAIN-SUFFIX,openaicom.imgix.net",
        "DOMAIN,cdn.workos.com",
        "DOMAIN,client-api.arkoselabs.com",
        "DOMAIN,forwarder.workos.com",
        "DOMAIN,frontend-apps-multi-region.workos.com",
        "DOMAIN,images.workoscdn.com",
        "DOMAIN,openai-api.arkoselabs.com",
        "DOMAIN,setup.workos.com",
        "DOMAIN,workos.imgix.net",
        "DOMAIN-SUFFIX,openart.ai",
        "DOMAIN,clawhub.com",
        "DOMAIN,www.clawhub.com",
        "DOMAIN-SUFFIX,clawhub.ai",
        "DOMAIN-SUFFIX,openclaw.ai",
        "DOMAIN-SUFFIX,opencode.ai",
        "DOMAIN-SUFFIX,openrouter.ai",
        "DOMAIN-SUFFIX,openspec.dev",
        "DOMAIN-SUFFIX,otter.ai",
        "DOMAIN-SUFFIX,phind.com",
        "DOMAIN-SUFFIX,pika.art",
        "DOMAIN-SUFFIX,pixverse.ai",
        "DOMAIN-SUFFIX,plannotator.ai",
        "DOMAIN-SUFFIX,qoder.com",
        "DOMAIN-SUFFIX,rask.ai",
        "DOMAIN-SUFFIX,recraft.ai",
        "DOMAIN-SUFFIX,replicate.com",
        "DOMAIN-SUFFIX,replicate.delivery",
        "DOMAIN-SUFFIX,replicateassets.com",
        "DOMAIN-SUFFIX,repl.co",
        "DOMAIN-SUFFIX,repl.it",
        "DOMAIN-SUFFIX,replit.app",
        "DOMAIN-SUFFIX,replit.com",
        "DOMAIN-SUFFIX,replit.dev",
        "DOMAIN-SUFFIX,runway.com",
        "DOMAIN-SUFFIX,runwayml.com",
        "DOMAIN,runway-static-assets.s3.amazonaws.com",
        "DOMAIN-SUFFIX,seaart.ai",
        "DOMAIN-SUFFIX,seaart.me",
        "DOMAIN-SUFFIX,sider.ai",
        "DOMAIN-SUFFIX,skyreels.ai",
        "DOMAIN-SUFFIX,soundraw.io",
        "DOMAIN-SUFFIX,ampcode.com",
        "DOMAIN-SUFFIX,ampworkers.com",
        "DOMAIN-SUFFIX,cody.dev",
        "DOMAIN-SUFFIX,sourcegraph.com",
        "DOMAIN-SUFFIX,speechify.ai",
        "DOMAIN-SUFFIX,speechify.com",
        "DOMAIN,us-central1-speechifymobile.cloudfunctions.net",
        "DOMAIN-SUFFIX,stability.ai",
        "DOMAIN-SUFFIX,stableaudio.com",
        "DOMAIN-SUFFIX,suno.ai",
        "DOMAIN-SUFFIX,suno.com",
        "DOMAIN-SUFFIX,synthesia.io",
        "DOMAIN-SUFFIX,syntx.ai",
        "DOMAIN-SUFFIX,tabnine.com",
        "DOMAIN-SUFFIX,tapnow.ai",
        "DOMAIN-SUFFIX,tapnow.plus",
        "DOMAIN-SUFFIX,together.ai",
        "DOMAIN-SUFFIX,together.xyz",
        "DOMAIN-SUFFIX,topview.ai",
        "DOMAIN-SUFFIX,topviewai.app",
        "DOMAIN-SUFFIX,sonauto.ai",
        "DOMAIN-SUFFIX,treblo.com",
        "DOMAIN-SUFFIX,tripo3d.ai",
        "DOMAIN-SUFFIX,tunee.ai",
        "DOMAIN-SUFFIX,tunee.net",
        "DOMAIN-SUFFIX,typecast.ai",
        "DOMAIN-SUFFIX,typesafe.ai",
        "DOMAIN-SUFFIX,udio.com",
        "DOMAIN-SUFFIX,v0.app",
        "DOMAIN-SUFFIX,v0.dev",
        "DOMAIN,ai-gateway.vercel.sh",
        "DOMAIN-SUFFIX,vidnoz.com",
        "DOMAIN-SUFFIX,vidu.com",
        "DOMAIN-SUFFIX,vidu.studio",
        "DOMAIN-SUFFIX,viggle.ai",
        "DOMAIN-SUFFIX,voyageai.com",
        "DOMAIN,cdn.wanxai.com",
        "DOMAIN-SUFFIX,wan.video",
        "DOMAIN-SUFFIX,wavespeed.ai",
        "DOMAIN-SUFFIX,grok.com",
        "DOMAIN-SUFFIX,grok.x.com",
        "DOMAIN-SUFFIX,grokbot.com",
        "DOMAIN-SUFFIX,grokipedia.com",
        "DOMAIN-SUFFIX,grokusercontent.com",
        "DOMAIN-SUFFIX,spacexsi.com",
        "DOMAIN-SUFFIX,x.ai",
        "DOMAIN-SUFFIX,you.com",
        "DOMAIN-SUFFIX,youmind.ai",
        "DOMAIN-SUFFIX,youmind.com",
        "DOMAIN-SUFFIX,youmind.site",
        "DOMAIN-SUFFIX,zed.dev",
        "DOMAIN-SUFFIX,dreamgen.com",
        "DOMAIN-SUFFIX,mozilla.ai",
        "DOMAIN-SUFFIX,spicywriter.com",
        "DOMAIN-SUFFIX,talkai.info",
        "DOMAIN-SUFFIX,undetectable.ai"
      ]
    },
    // 根据域名的命名规律补充识别 AI 服务，已直连的国内域名不受影响。
    "next-rules-v2-ai-regex": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/ai/domains-regex.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]",
      "payload": [
        "DOMAIN-REGEX,^chatgpt-async-webps-prod-\\S+-\\d+\\.webpubsub\\.azure\\.com$"
      ]
    },
    // ChatGPT 语音。只匹配发往名单内地址、目标端口为 3478 的 UDP 请求。
    "next-rules-v2-ai-voice": {
      "type": "http",
      "behavior": "ipcidr",
      "format": "yaml",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/ai/voice-ip.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 补充币圈服务的域名，与客户端的币圈分类一起使用。
    "next-rules-v2-crypto": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/crypto.yaml?v=3.0",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]",
      "legacyUrl": "https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo/geosite/category-cryptocurrency.list"
    },
    // Channel 4 的播放和服务域名。
    "next-rules-v2-media-channel4": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/media/upstream/channel4.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]",
      "legacyUrl": "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Clash/All4/All4.yaml",
      "payload": [
        "DOMAIN-SUFFIX,c4assets.com",
        "DOMAIN-SUFFIX,channel4.com"
      ]
    },
    // ITVX / ITV 的播放和服务域名。
    "next-rules-v2-media-itv": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/media/upstream/itv.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]",
      "legacyUrl": "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Clash/ITV/ITV.yaml",
      "payload": [
        "DOMAIN,itvpnpmobile-a.akamaihd.net",
        "DOMAIN-SUFFIX,itv.com",
        "DOMAIN-SUFFIX,itvstatic.com"
      ]
    },
    // Fubo 的播放和服务域名。
    "next-rules-v2-media-fubo": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/media/upstream/fubo.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]",
      "legacyUrl": "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Clash/FuboTV/FuboTV.yaml",
      "payload": [
        "DOMAIN-SUFFIX,fubo.tv",
        "DOMAIN-SUFFIX,fubotv.com"
      ]
    },
    // Crunchyroll 的播放和服务域名。
    "next-rules-v2-media-crunchyroll": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/media/crunchyroll-domains.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]",
      "legacyUrl": "https://raw.githubusercontent.com/liandu2024/clash/main/list/Crunchyroll.list",
      "payload": [
        "DOMAIN-SUFFIX,crunchyroll.com",
        "DOMAIN-SUFFIX,crunchyrollcdn.com",
        "DOMAIN-SUFFIX,crunchyrollsvc.com"
      ]
    },
    // LINE TV 的补充规则，可按应用进程识别。
    "next-rules-v2-media-linetv": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/media/upstream/linetv.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]",
      "legacyUrl": "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Clash/LineTV/LineTV.yaml"
    },
    // LINE TV 的域名，优先于进程匹配。
    "next-rules-v2-media-linetv-domain": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/media/linetv-domains.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]",
      "payload": [
        "DOMAIN,d17lx9ucc6k9fc.cloudfront.net",
        "DOMAIN,d3pgb93pk7bvxj.cloudfront.net",
        "DOMAIN,d3vm9lcxb6xcm4.cloudfront.net",
        "DOMAIN-SUFFIX,chocotv.com.tw",
        "DOMAIN-SUFFIX,d3c7rimkq79yfu.cloudfront.net",
        "DOMAIN-SUFFIX,line-cdn.net",
        "DOMAIN-SUFFIX,line-scdn.net",
        "DOMAIN-SUFFIX,linetv.tw"
      ]
    },
    // friDay 影音的播放和服务域名。
    "next-rules-v2-media-friday": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/media/upstream/friday.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]",
      "legacyUrl": "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Clash/friDay/friDay.yaml",
      "payload": [
        "DOMAIN-SUFFIX,fetnet.net",
        "DOMAIN-SUFFIX,friday.tw"
      ]
    },
    // Hulu 日本站的播放和服务域名。
    "next-rules-v2-media-hulujp": {
      "type": "http",
      "behavior": "classical",
      "format": "yaml",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/media/upstream/hulujp.yaml",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]",
      "legacyUrl": "https://raw.githubusercontent.com/blackmatrix7/ios_rule_script/master/rule/Clash/HuluJP/HuluJP.yaml",
      "payload": [
        "DOMAIN-SUFFIX,happyon.jp",
        "DOMAIN-SUFFIX,hjholdings.jp",
        "DOMAIN-SUFFIX,hulu.jp",
        "DOMAIN-SUFFIX,streaks.jp",
        "DOMAIN-SUFFIX,yb.uncn.jp"
      ]
    },
    // 国内网站和已识别的中国区服务直连。
    "next-rules-v2-meta-cn": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/meta/cn.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 广告域名。是否拦截由广告拦截组决定。
    "next-rules-v2-meta-ads": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/meta/ads.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 视频和缩略图。优先于通用 Google 域名。
    "next-rules-v2-meta-youtube": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/meta/youtube.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // Google 搜索、登录和其他服务。
    "next-rules-v2-meta-google": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/meta/google.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 微软服务。AI 服务和已识别的中国区服务优先。
    "next-rules-v2-meta-microsoft": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/meta/microsoft.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 苹果服务。Apple TV+ 在流媒体组中单独识别。
    "next-rules-v2-meta-apple": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/meta/apple.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // Telegram 网站、短链接和服务域名。
    "next-rules-v2-meta-telegram": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/meta/telegram.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 全球流媒体服务域名，包含 Apple TV+。
    "next-rules-v2-meta-media-global": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/meta/media-global.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 亚太流媒体服务域名，同组内共用线路。
    "next-rules-v2-meta-media-apac": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/meta/media-apac.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // Steam、Discord、Epic Games 和 WhatsApp 的常用服务域名。
    "next-rules-v2-meta-software": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/meta/software.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 其他海外 AI 服务。已匹配的国内服务仍直连。
    "next-rules-v2-meta-ai": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/meta/ai.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 补充识别常用海外 AI 产品和接口。
    "next-rules-v2-meta-ai-native": {
      "type": "http",
      "behavior": "domain",
      "format": "text",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/meta/ai-native.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 域名未匹配、目标地址已知时，国内地址优先直连。
    "next-rules-v2-meta-cn-ip": {
      "type": "http",
      "behavior": "ipcidr",
      "format": "text",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/meta/cn-ip.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 无法按域名识别时，补充匹配 Google 地址。
    "next-rules-v2-meta-google-ip": {
      "type": "http",
      "behavior": "ipcidr",
      "format": "text",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/meta/google-ip.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 无法按域名识别时，补充匹配 Netflix 地址。
    "next-rules-v2-meta-netflix-ip": {
      "type": "http",
      "behavior": "ipcidr",
      "format": "text",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/meta/netflix-ip.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // Telegram 官方公布并经 MetaCubeX 核对的服务地址。
    "next-rules-v2-telegram-ip": {
      "type": "http",
      "behavior": "ipcidr",
      "format": "text",
      "url": "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/meta/telegram-ip.txt",
      "interval": 86400,
      "proxy": "🚀 默认代理 [自选]"
    },
    // 应用名称写在本文件中，随主配置更新。使用 FlClash Windows 时请开启「查找进程」。
    "next-rules-v2-software": {
      "type": "inline",
      "behavior": "classical",
      "payload": [
        "PROCESS-NAME-WILDCARD,*Discord*",
        "PROCESS-NAME-WILDCARD,*Steam*",
        "PROCESS-NAME-WILDCARD,*EpicGames*",
        "PROCESS-NAME-WILDCARD,*WhatsApp*"
      ]
    }
  },
  // 分流顺序 · 从上往下匹配。先命中的规则决定出口，策略组在界面上的排列顺序不影响分流。
  // 每条规则依次写匹配条件和处理方式。末尾有 true 时，若节点不支持 UDP，就拒绝该 UDP 请求，避免改走其他线路。
  "routes": [
    // 局域网设备使用的私有地址直接连接。
    [
      "GEOIP,private,no-resolve",
      "DIRECT"
    ],
    // 把部分国内 STUN 请求交给默认代理，减少网页通话通过 WebRTC 暴露本地出口的风险。
    [
      [
        "NETWORK,UDP",
        "GEOSITE,CN",
        "OR,((GEOSITE,category-stun),(DOMAIN-REGEX,(?i)^(?:[a-z0-9-]+\\.)*stun[0-9]*\\.))"
      ],
      "🚀 默认代理 [自选]",
      true
    ],
    // 远程国内名单也使用这项 STUN 保护。
    [
      [
        "NETWORK,UDP",
        "RULE-SET,next-rules-v2-meta-cn,no-resolve",
        "OR,((GEOSITE,category-stun),(DOMAIN-REGEX,(?i)^(?:[a-z0-9-]+\\.)*stun[0-9]*\\.))"
      ],
      "🚀 默认代理 [自选]",
      true
    ],
    // 局域网域名直连，广告请求交给广告拦截组。
    [
      "GEOSITE,private",
      "DIRECT"
    ],
    [
      "GEOSITE,category-ads-all",
      "🛑 广告拦截 [系统]"
    ],
    [
      "RULE-SET,next-rules-v2-meta-ads,no-resolve",
      "🛑 广告拦截 [系统]"
    ],
    // 先匹配 AI 名单和常用 AI 服务的域名，再判断国内通用域名。
    [
      "RULE-SET,next-rules-v2-ai-domain,no-resolve",
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "DOMAIN-SUFFIX,grokusercontent.com",
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "DOMAIN-SUFFIX,spacexsi.com",
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "GEOSITE,openai",
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "GEOSITE,anthropic",
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "GEOSITE,google-gemini",
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "GEOSITE,cursor",
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "GEOSITE,github-copilot",
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "GEOSITE,perplexity",
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "GEOSITE,poe",
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "GEOSITE,windsurf",
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "GEOSITE,elevenlabs",
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-meta-ai-native,no-resolve",
      "🤖 AI服务 [自选]",
      true
    ],
    // 先识别 niconico、哔哩哔哩国际版和爱奇艺国际版，交给亚太流媒体组。
    [
      "GEOSITE,niconico",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,bilibili@!cn",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,iqiyi@!cn",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    // 苹果、微软和 Steam 已收录的中国区服务直连。
    [
      "GEOSITE,apple-cn",
      "DIRECT"
    ],
    [
      "GEOSITE,microsoft@cn",
      "DIRECT"
    ],
    [
      "GEOSITE,steam@cn",
      "DIRECT"
    ],
    // 优先把这个域名及其子域名交给币圈组，避免命中后面的国内直连规则。
    [
      "DOMAIN-SUFFIX,aicoinstorge.com",
      "💰 币圈专用 [自选]",
      true
    ],
    // 前面没有匹配的域名，如果在国内名单中就直连。
    [
      "GEOSITE,CN",
      "DIRECT"
    ],
    [
      "RULE-SET,next-rules-v2-meta-cn,no-resolve",
      "DIRECT"
    ],
    [
      "DOMAIN-SUFFIX,ku6.com",
      "DIRECT"
    ],
    [
      "RULE-SET,next-rules-v2-ai-regex,no-resolve",
      "🤖 AI服务 [自选]",
      true
    ],
    // 先匹配 YouTube，再匹配 Google。这样视频可以单独选线，Google 账号登录仍走谷歌服务组。
    [
      "GEOSITE,youtube",
      "📺 YouTube [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-meta-youtube,no-resolve",
      "📺 YouTube [自选]",
      true
    ],
    [
      "GEOSITE,google",
      "🔍 谷歌服务 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-meta-google,no-resolve",
      "🔍 谷歌服务 [自选]",
      true
    ],
    // 先检查单独列出的币圈网站，再检查补充名单和客户端的币圈分类。
    [
      "DOMAIN-SUFFIX,solscan.io",
      "💰 币圈专用 [自选]",
      true
    ],
    [
      "DOMAIN-SUFFIX,dydx.trade",
      "💰 币圈专用 [自选]",
      true
    ],
    [
      "DOMAIN-SUFFIX,aicoin.com",
      "💰 币圈专用 [自选]",
      true
    ],
    [
      "DOMAIN-SUFFIX,bitmart.com",
      "💰 币圈专用 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-crypto,no-resolve",
      "💰 币圈专用 [自选]",
      true
    ],
    [
      "GEOSITE,category-cryptocurrency",
      "💰 币圈专用 [自选]",
      true
    ],
    // 先识别亚太平台，避免地区版和全球版混用线路。
    [
      "GEOSITE,mytvsuper",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,now",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,viu",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,rthk",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,bahamut",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,litv",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,hamivideo",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,catchplay",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,kkbox",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      [
        "RULE-SET,next-rules-v2-media-linetv-domain,no-resolve",
        "NOT,((DOMAIN-SUFFIX,line-cdn.net))",
        "NOT,((DOMAIN-SUFFIX,line-scdn.net))"
      ],
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      [
        "RULE-SET,next-rules-v2-media-friday,no-resolve",
        "NOT,((DOMAIN-SUFFIX,fetnet.net))"
      ],
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,abema",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,tver",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,unext",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,nhk",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,radiko",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-media-hulujp,no-resolve",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,hotstar",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-meta-media-apac,no-resolve",
      "🌏 亚太流媒体 [自选]",
      true
    ],
    // 全球流媒体。Apple TV+ 在这里匹配，优先于后面的苹果服务。
    [
      "GEOSITE,netflix",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,disney",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,hbo",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,primevideo",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,apple-tvplus",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,spotify",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,twitch",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,cbs",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,nbcuniversal",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,discoveryplus",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,bbc",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,amc",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,pbs",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,formula1",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,dazn",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,mubi",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,vimeo",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,dailymotion",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,plutotv",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,tubi",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,plex",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,sling",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,roku",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,deezer",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,soundcloud",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOSITE,tidal",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-media-channel4,no-resolve",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-media-itv,no-resolve",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-media-fubo,no-resolve",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-media-crunchyroll,no-resolve",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-meta-media-global,no-resolve",
      "🎬 全球流媒体 [自选]",
      true
    ],
    // 其他苹果服务和 Telegram 域名各走自己的组。
    [
      "GEOSITE,apple",
      "🍎 苹果服务 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-meta-apple,no-resolve",
      "🍎 苹果服务 [自选]",
      true
    ],
    [
      "GEOSITE,telegram",
      "💬 电报专用 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-meta-telegram,no-resolve",
      "💬 电报专用 [自选]",
      true
    ],
    // 同时属于微软和海外 AI 的域名优先走 AI 组，其他微软域名走微软服务组。
    [
      [
        "GEOSITE,category-ai-!cn",
        "GEOSITE,microsoft"
      ],
      "🤖 AI服务 [自选]",
      true
    ],
    [
      [
        "RULE-SET,next-rules-v2-meta-ai,no-resolve",
        "GEOSITE,microsoft"
      ],
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "GEOSITE,microsoft",
      "Ⓜ️ 微软服务 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-meta-microsoft,no-resolve",
      "Ⓜ️ 微软服务 [自选]",
      true
    ],
    // 补充识别海外 AI 域名，排除 Envato 素材平台和 LivePerson 客服平台。
    [
      [
        "GEOSITE,category-ai-!cn",
        "NOT,((GEOSITE,envato))",
        "NOT,((GEOSITE,liveperson))"
      ],
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-meta-ai,no-resolve",
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "IP-CIDR,103.104.155.0/24,no-resolve",
      "DIRECT"
    ],
    [
      "RULE-SET,next-rules-v2-meta-cn-ip,no-resolve",
      "DIRECT"
    ],
    // 如果前面的规则都没匹配，且已知目标 IP 属于中国大陆，就直接连接。
    [
      "GEOIP,CN,no-resolve",
      "DIRECT"
    ],
    // 按已有目标 IP 匹配 ChatGPT 语音、Telegram、Netflix 和 Google。no-resolve 表示匹配时不额外查询 DNS。
    [
      [
        "NETWORK,UDP",
        "DST-PORT,3478",
        "RULE-SET,next-rules-v2-ai-voice,no-resolve"
      ],
      "🤖 AI服务 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-telegram-ip,no-resolve",
      "💬 电报专用 [自选]",
      true
    ],
    [
      "GEOIP,telegram,no-resolve",
      "💬 电报专用 [自选]",
      true
    ],
    [
      "GEOIP,netflix,no-resolve",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-meta-netflix-ip,no-resolve",
      "🎬 全球流媒体 [自选]",
      true
    ],
    [
      "GEOIP,google,no-resolve",
      "🔍 谷歌服务 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-meta-google-ip,no-resolve",
      "🔍 谷歌服务 [自选]",
      true
    ],
    [
      "DOMAIN,api.gateio.ws",
      "💰 币圈专用 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-meta-software,no-resolve",
      "🖥️ 软件分流 [自选]",
      true
    ],
    // 最后按补充名单和应用进程分流，避免软件进程抢先匹配国内请求。
    [
      "RULE-SET,next-rules-v2-ai-context,no-resolve",
      "🤖 AI服务 [自选]",
      true
    ],
    [
      [
        "RULE-SET,next-rules-v2-media-linetv,no-resolve",
        "NOT,((DOMAIN-SUFFIX,line-cdn.net))",
        "NOT,((DOMAIN-SUFFIX,line-scdn.net))"
      ],
      "🌏 亚太流媒体 [自选]",
      true
    ],
    [
      "RULE-SET,next-rules-v2-software,no-resolve",
      "🖥️ 软件分流 [自选]",
      true
    ],
    // 其余连接走默认代理。若所选节点不支持 UDP，拒绝该 UDP 请求。
    [
      "NETWORK,UDP",
      "🚀 默认代理 [自选]"
    ],
    [
      "NETWORK,UDP",
      "REJECT"
    ],
    [
      "MATCH",
      "🚀 默认代理 [自选]"
    ]
  ]
};
const OWNED_GROUPS = new Set(Object.values(POLICY.group));
const AI_DOMAIN_PROVIDER = "next-rules-v2-ai-domain";
const AI_CONTEXT_PROVIDER = "next-rules-v2-ai-context";
const unique = (items) => [...new Set(items.filter(Boolean))];
const asRecord = (value) => value && typeof value === "object" && !Array.isArray(value) ? value : {};
// 排除拒绝连接等特殊选项，避免把它们当作代理节点。
const BLOCKED_TYPES = "Pass|Compatible|Dns|Reject|RejectDrop";
const BLOCKED_NODE_TYPES = new Set(BLOCKED_TYPES.toLowerCase().split("|"));

// 有些订阅把剩余流量、到期日期等提示放在节点列表里。选线路时跳过这些提示。
const METADATA_FILTER = "(?i)(?:^|[|｜]|\\[海外\\])[^A-Za-z0-9㐀-鿿]*(?:官网(?:地址|网址)?|官方(?:网站|网址|频道|群组|交流群)|流量(?:剩余|已用|总量|重置)?|剩余(?:流量)?|可用流量|已用流量|总流量|到期(?:时间|日期)?|过期(?:时间|日期)?|有效期|套餐(?:信息|名称|到期)?|订阅(?:信息|地址|链接|更新)?|(?:下次)?重置(?:时间|日期)?|traffic|remaining(?:[ _-]+traffic)?|expire[sd]?|expiry|quota|bandwidth|subscription|reset|official[ _-]+(?:website|site|channel)|website)(?:$|[\\s:：=|｜0-9-])";
const METADATA_RE = new RegExp(METADATA_FILTER.replace(/^\(\?i\)/, ""), "i");

// 这些是旧版组名。升级时只保留其他配置仍在使用的旧组。
const LEGACY_GROUPS = new Set([
  "🔍 谷歌服务(含油管) [自选]",
  "🎬 流媒体 [自选]",
  "直连(DIRECT)",
  "禁止广告(REJECT)",
  "🌐 全部节点 [系统]",
  "🌍 其他地区 [系统]",
  "🇺🇸 美国节点 [系统]",
  "🇲🇾 马来西亚节点 [系统]",
  "🇭🇰 香港节点 [系统]",
  "🇯🇵 日本节点 [系统]",
  "🇸🇬 新加坡节点 [系统]",
  "🇩🇪 德国节点 [系统]",
  "🛡️ 故障转移 [系统]",
  "⚖️ 负载均衡 [系统]",
  "🛰️ next-rules 规则下载 [系统]"
]);

function ownedGroupBase(name) {
  if (typeof name !== "string") return null;
  for (const base of [...OWNED_GROUPS, ...LEGACY_GROUPS]) {
    const alias = base + " · Next-Rules";
    if (name === base || name === alias) return base;
    if (name.startsWith(alias + " ") && /^(?:[2-9]|[1-9][0-9]+)$/.test(name.slice(alias.length + 1))) return base;
  }
  return null;
}

const managedGroupName = (name) => ownedGroupBase(name) !== null || LEGACY_GROUPS.has(name);

function retainSubscriptionGroups(config, providers) {
  const existing = Array.isArray(config["proxy-groups"]) ? config["proxy-groups"] : [];
  const managed = new Map(existing
    .filter((group) => group && managedGroupName(group.name))
    .map((group) => [group.name, group]));
  const managedNames = [...managed.keys()].sort((a, b) => b.length - a.length);
  const required = new Set();
  const visited = new WeakSet();

  // 检查原订阅的链式代理、DNS 和其他策略组还用到了哪些组。
  const inspect = (value) => {
    if (typeof value === "string") {
      let decoded = value;
      try { decoded = decodeURIComponent(value); } catch (_) { /* 非 URL 编码字符串按原文检查。 */ }
      for (const text of [value, decoded]) {
        let remaining = text;
        // 先找长名称，避免同名组的编号被忽略。
        for (const name of managedNames) {
          if (remaining.includes(name)) {
            required.add(name);
            remaining = remaining.split(name).join("\0");
          }
        }
      }
    } else if (value && typeof value === "object" && !visited.has(value)) {
      visited.add(value);
      for (const child of Object.values(value)) inspect(child);
    }
  };

  inspect(existing.filter((group) => group && !managedGroupName(group.name)));
  for (const [key, value] of Object.entries(config)) {
    if (!["proxy-groups", "rules", "rule-providers"].includes(key)) inspect(value);
  }
  inspect(Object.fromEntries(Object.entries(providers).filter(([name, definition]) => !isOwnedProvider(name, definition))));
  // 如果保留的组还引用了其他组，也要把它们一起保留下来。
  for (const name of required) inspect(managed.get(name));

  return existing.filter((group) => (
    group && (!managedGroupName(group.name) || required.has(group.name))
  ));
}

function allocateGroupNames(config, retainedGroups) {
  const rawNodes = Array.isArray(config.proxies) ? config.proxies : [];
  const occupied = new Set([
    ...rawNodes.filter(Boolean).map((proxy) => proxy.name),
    ...Object.keys(asRecord(config["proxy-providers"])),
    ...retainedGroups.map((group) => group.name)
  ]);
  const names = new Map();
  // 遇到重名，只给新增的策略组加上 Next-Rules 后缀。
  for (const base of OWNED_GROUPS) {
    let name = base;
    let suffix = 1;
    while (occupied.has(name)) {
      name = base + " · Next-Rules" + (suffix === 1 ? "" : " " + suffix);
      suffix += 1;
    }
    occupied.add(name);
    names.set(base, name);
  }
  return names;
}

// 统一路径写法，避免两个规则集误用同一个缓存文件。
function cachePathKey(path) {
  if (typeof path !== "string") return "";
  const parts = [];
  for (const part of path.replace(/\\/g, "/").toLowerCase().split("/")) {
    if (!part || part === ".") continue;
    if (part === ".." && parts.length && parts[parts.length - 1] !== "..") parts.pop();
    else parts.push(part === ".." ? part : part.replace(/[. ]+$/, ""));
  }
  return parts.join("/");
}

function sameProvider(existing, expected) {
  if (!existing) return false;
  // 比较远程规则集时忽略内置备用名单，这份名单会随脚本升级而变化。
  const keys = (item) => Object.keys(item).filter((key) => !(item.type === "http" && key === "payload"));
  return keys(existing).length === keys(expected).length &&
    keys(expected).every((key) => {
      const value = expected[key];
      if (key === "proxy" && ownedGroupBase(value) && ownedGroupBase(existing[key])) {
        return ownedGroupBase(value) === ownedGroupBase(existing[key]);
      }
      if (!Array.isArray(value)) return existing[key] === value;
      const actual = existing[key];
      return Array.isArray(actual) && actual.length === value.length &&
        value.every((item, index) => item === actual[index]);
    });
}

function isOwnedProvider(name, definition) {
  return Object.entries(POLICY.providers).some(([base, source]) =>
    (name === base || (name.startsWith(base + "-") && /^(?:[2-9]|[1-9][0-9]+)$/.test(name.slice(base.length + 1)))) &&
    sameProvider(definition, providerDefinition(name, source))
  );
}

const providerBase = (name) => name.replace(/-(?:[2-9]|[1-9][0-9]+)$/, "");

// 下列旧网址只用来识别旧版规则集。
function isRetiredProvider(name, definition) {
  const base = providerBase(name);
  const current = POLICY.providers[base];
  if (base === "next-rules-v2-telegram-ip" && definition?.type === "http" && definition.format === "mrs") {
    return sameProvider(definition, {type:"http",behavior:"ipcidr",format:"mrs",interval:86400,
      proxy: POLICY.group.default, url:"https://raw.githubusercontent.com/MetaCubeX/meta-rules-dat/meta/geo/geoip/telegram.mrs",
      "path-in-bundle":"geo/geoip/telegram.mrs",path:"./providers/"+name+".mrs"});
  }
  const previous = current?.legacyUrl ? {format: current.format, url: current.legacyUrl} : {
    "next-rules-v2-ai": { format: "yaml", url: "https://raw.githubusercontent.com/VPSDance/ai-proxy-rules/main/rules/clash/global.yaml" },
    "next-rules-v2-ai-ip": { format: "text", url: "https://ruleset.skk.moe/Clash/ip/ai.txt" }
  }[base];
  if (!previous || !definition || definition.type !== "http" || definition.behavior !== "classical" ||
      definition.interval !== 86400 ||
      ownedGroupBase(definition.proxy) !== POLICY.group.default ||
      !Object.keys(definition).every(key => ["type", "behavior", "format", "interval", "url", "path", "proxy", "payload"].includes(key))) {
    return false;
  }
  if (base === "next-rules-v2-media-crunchyroll" && definition.format === "text") {
    return (definition.path === "./providers/verified/" + name + ".text" &&
      definition.url === "https://raw.githubusercontent.com/JJorigin/next-rules/main/rules/media/upstream/crunchyroll.txt") ||
      (definition.path === "./providers/" + name + ".text" && definition.url === previous.url);
  }
  if (definition.format !== previous.format) return false;
  const filename = name + "." + previous.format;
  if (definition.url === previous.url && definition.path === "./providers/" + filename) return true;
  if (base === AI_CONTEXT_PROVIDER && definition.url === previous.url + "?v=2.4" &&
      definition.path === "./providers/ai/" + filename) return true;
  if (base === "next-rules-v2-crypto" && definition.url === current.url.split("?")[0] &&
      definition.path === "./providers/verified/" + filename) return true;
  if (base === AI_DOMAIN_PROVIDER && definition.url === previous.url + "?v=2.7" &&
      definition.path === "./providers/ai-v2.7/" + filename) return true;
  if (base === AI_DOMAIN_PROVIDER && definition.url === previous.url + "?v=2.5" &&
      definition.path === "./providers/ai-v2.5/" + filename) return true;
  return base === AI_DOMAIN_PROVIDER && definition.url === previous.url + "?v=2.4" &&
    definition.path === "./providers/ai/" + filename;
}

function dropUnusedRetiredProviders(config) {
  const providers = asRecord(config["rule-providers"]);
  const names = Object.keys(providers).filter(name => isRetiredProvider(name, providers[name]));
  if (!names.length) return;
  const used = new Set(), visited = new WeakSet();
  const inspect = value => {
    if (typeof value === "string") {
      let decoded = value;
      try { decoded = decodeURIComponent(value); } catch (_) { /* 保留原文。 */ }
      for (const name of names) {
        const matcher = new RegExp("RULE-SET\\s*,\\s*" + name + "(?=\\s*[,)]|\\s*$)|rule-set:\\s*" + name + "(?=[,\\s#]|$)", "i");
        if ([value, decoded].some(text => matcher.test(text))) used.add(name);
      }
    } else if (value && typeof value === "object" && !visited.has(value)) {
      visited.add(value);
      for (const [key, child] of Object.entries(value)) { inspect(key); inspect(child); }
    }
  };
  for (const [key, value] of Object.entries(config)) {
    if (!["rules", "proxy-groups", "rule-providers"].includes(key)) inspect(value);
  }
  for (const [name, definition] of Object.entries(providers)) if (!names.includes(name)) inspect(definition);
  // 只移除原订阅已不再使用的旧规则集。
  config["rule-providers"] = Object.fromEntries(Object.entries(providers).filter(([name]) => !names.includes(name) || used.has(name)));
}

function ruleProviderRegistry(config, groupNames) {
  const providers = { ...(asRecord(config["rule-providers"])) };
  const occupiedNames = new Map(Object.keys(providers).map((name) => [name.toLowerCase(), name]));
  const paths = [
    ...Object.entries(providers).map(([name, provider]) => [name, cachePathKey(provider && provider.path)]),
    ...Object.values(asRecord(config["proxy-providers"])).map((provider) => [null, cachePathKey(provider && provider.path)])
  ];
  const names = new Map();

  // 若原订阅已占用名称或缓存路径，给新规则集另取名称，避免影响原有 DNS 和子规则。
  const add = (base, definition) => {
    for (let suffix = 1; ; suffix += 1) {
      const name = suffix === 1 ? base : base + "-" + suffix;
      const desired = providerDefinition(name, definition, groupNames);
      const occupied = occupiedNames.get(name);
      if (occupied && (occupied !== name || !sameProvider(providers[occupied], desired))) continue;
      const cachePath = cachePathKey(desired.path);
      // 无法确定工作目录时，完整路径和相对路径结尾相同也视为冲突。
      if (cachePath && paths.some(([owner, used]) =>
        owner !== name && (used === cachePath || used.endsWith("/" + cachePath))
      )) continue;
      if (!occupied) {
        occupiedNames.set(name, name);
        if (cachePath) paths.push([name, cachePath]);
      }
      providers[name] = desired;
      names.set(base, name);
      return name;
    }
  };
  return { providers, names, add };
}

function providerDefinition(name, definition, groupNames = new Map()) {
  if (definition.type === "http") {
    // 部分规则集已更换来源或缩小范围。分开存放缓存，避免启动时读回旧名单。
    const {legacyUrl, ...provider} = definition;
    const base = providerBase(name);
    const directory = base === AI_DOMAIN_PROVIDER ? "./providers/ai-v3.0/"
      : base === AI_CONTEXT_PROVIDER || base === "next-rules-v2-crypto" ? "./providers/verified-v3.0/"
      : legacyUrl ? "./providers/verified/" : "./providers/";
    return { ...provider, proxy: groupNames.get(provider.proxy) || provider.proxy, path: directory + name + "." + provider.format };
  }
  return { ...definition, payload: [...definition.payload] };
}

function buildGroups(groupNames, inlineNodes, providerNames = []) {
  const g = POLICY.group;
  const nameOf = (name) => groupNames.get(name) || name;
  const auto = nameOf(g.auto);
  const source = {
    "exclude-filter": METADATA_FILTER
  };
  // 远程模板使用主控下发的节点。本地脚本读取订阅内的节点和外部节点列表。
  if (inlineNodes === undefined) source["include-all"] = true;
  if (providerNames.length) source.use = providerNames;

  function selector(base, manualDirect, preferred = auto) {
    return {
      name: nameOf(base),
      type: "select",
      "default-selected": preferred,
      "empty-fallback": "REJECT",
      ...source,
      "exclude-type": manualDirect ? BLOCKED_TYPES : "Direct|" + BLOCKED_TYPES,
      // 妙妙屋 X 可能移除没有节点的自动选择组。把 REJECT 排在 DIRECT 前，
      // 避免空组默认直连。手动选择的 DIRECT 仍可使用。
      proxies: unique([preferred, auto, ...(inlineNodes === undefined ? ["REJECT"] : []), ...(manualDirect ? ["DIRECT"] : []), ...(inlineNodes || [])])
    };
  }

  const autoGroup = {
    name: auto,
    type: "url-test",
    "empty-fallback": "REJECT",
    ...source,
    "exclude-type": "Direct|" + BLOCKED_TYPES,
    url: "https://cp.cloudflare.com/generate_204",
    interval: 300,
    tolerance: 50,
    lazy: true
  };
  if (inlineNodes !== undefined && (inlineNodes.length || !providerNames.length)) {
    autoGroup.proxies = inlineNodes.length ? inlineNodes : ["REJECT"];
  }

  return [
    selector(g.default, false),
    ...[g.ai, g.google, g.youtube, g.media, g.mediaAsia, g.telegram, g.microsoft, g.apple, g.crypto, g.software]
      .map((base) => selector(base, true, base === g.youtube ? nameOf(g.google) : auto)),
    autoGroup,
    { name: nameOf(g.ads), type: "select", proxies: ["REJECT", "DIRECT"] }
  ];
}

function ruleTokens(condition, providerNames) {
  const fields = condition.split(",");
  if (fields[0] === "RULE-SET") fields[1] = providerNames.get(fields[1]) || fields[1];
  return fields;
}

function matcher(conditions, providerNames) {
  return "AND,(" + conditions.map(condition => "(" + ruleTokens(condition, providerNames).join(",") + ")").join(",") + ")";
}

function renderRules(providerNames, groupNames) {
  const result = [];
  for (const [condition, base, guard] of POLICY.routes) {
    const target = groupNames.get(base) || base;
    if (Array.isArray(condition)) {
      result.push(matcher(condition, providerNames) + "," + target);
    } else {
      const fields = ruleTokens(condition, providerNames);
      fields.splice(Math.min(fields.length, 2), 0, target);
      result.push(fields.join(","));
    }
    // 规则末尾的 true 表示要补一条 UDP 拒绝规则。
    // 如果节点不支持 UDP，就拒绝这类请求，避免它改走后面的线路。
    if (guard) result.push(matcher(unique(["NETWORK,UDP", ...[].concat(condition)]), providerNames) + ",REJECT");
  }
  return result;
}

// 生成主控使用的 YAML 时，只输出规则集、策略组和分流规则。
function remoteFragment() {
  const groupNames = new Map();
  const registry = ruleProviderRegistry({}, groupNames);
  for (const [name, definition] of Object.entries(POLICY.providers)) registry.add(name, definition);
  return {
    "rule-providers": registry.providers,
    "proxy-groups": buildGroups(groupNames),
    rules: renderRules(new Map(), groupNames)
  };
}

// Clash Verge Rev 从这里应用本地脚本，保留节点和网络设置，替换分流规则。
function main(config) {
  if (!config || typeof config !== "object" || Array.isArray(config)) return config;
  dropUnusedRetiredProviders(config);
  const inlineNodes = Array.isArray(config.proxies)
    ? config.proxies.filter((node) => (
      node && typeof node.name === "string" &&
      !METADATA_RE.test(node.name) &&
      !BLOCKED_NODE_TYPES.has(String(node.type || "").toLowerCase())
    )).map((node) => node.name)
    : [];
  const providerNames = Object.keys(asRecord(config["proxy-providers"]));
  const retained = retainSubscriptionGroups(config, asRecord(config["rule-providers"]));
  const groupNames = allocateGroupNames(config, retained);
  const registry = ruleProviderRegistry(config, groupNames);
  for (const [name, definition] of Object.entries(POLICY.providers)) registry.add(name, definition);

  config["proxy-groups"] = [...buildGroups(groupNames, inlineNodes, providerNames), ...retained];
  config["rule-providers"] = registry.providers;
  config.rules = renderRules(registry.names, groupNames);
  return config;
}
