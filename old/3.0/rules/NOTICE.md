# 规则数据来源

本目录保留各上游来源的许可和署名。转换脚本、来源摘要和测试样本均随仓库公开。AI 分流视图从原始名单按匹配类型和服务归属生成。

| 数据 | 来源 | 许可 / 说明 |
| --- | --- | --- |
| AI 完整来源与域名视图 | [VPSDance/ai-proxy-rules](https://github.com/VPSDance/ai-proxy-rules) | [MIT](licenses/ai-proxy-rules-LICENSE.txt)，保留原作者版权声明 |
| 部分流媒体完整来源与域名视图 | [blackmatrix7/ios_rule_script](https://github.com/blackmatrix7/ios_rule_script) | [GPL-2.0](licenses/ios_rule_script-LICENSE.txt)，完整来源存于 [media/upstream](media/upstream/) |
| Crunchyroll 域名数据 | [liandu2024/clash](https://github.com/liandu2024/clash/blob/main/list/Crunchyroll.list) | 保留来源；上游未单列许可 |
| 国内域名与地址、服务分类、广告、币圈及软件 | [MetaCubeX/meta-rules-dat](https://github.com/MetaCubeX/meta-rules-dat) | [GPL-3.0](licenses/MetaCubeX-LICENSE.txt)。按分类合并、筛选、转换后保存为 [文本规则](meta/)，由 [转换脚本](../tools/meta_sync.py) 生成。另有少量项目补充条件 |
| Telegram 地址 | [Telegram 官方清单](https://core.telegram.org/resources/cidr.txt) | 同步前核对 MetaCubeX 的 Telegram 分类，合并相邻网段 |
| ChatGPT 语音地址 | [OpenAI 公开地址清单](https://openai.com/chatgpt-voice.json) | 同步时校验并转换为远程 IP 规则集 |

详细来源见 [服务清单与摘要](sources.json) 和 [MetaCubeX 分类清单与摘要](meta/manifest.json)。仓库中的上游快照用于同步校验和离线验收。
