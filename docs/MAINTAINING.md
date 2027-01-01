# 维护与验收

[安装和升级](UPGRADE.md) · [来源和许可](NOTICE.md) · [流媒体清单](MEDIA.md)

## 日常更新

- 主线保留 `next-rules.yaml` 与 `next-rules.js`。两者受 `tools/build.cjs` 管理。日常同步只改 `config/layout.json` 列出的 82 个数据文件，不改模板、代码、审核策略或历史归档。
- `sync-rules.yml` 每 6 小时检查上游。按提交取样，保留原始数据和核验记录。新增域名先查国内归属、其他服务、共享托管和匹配范围。单一授权来源可独立提供新增域名，数量不作为拒绝理由。IP、程序名和通配符另行检查。已验证版本与本轮冲突时，保留能确认安全的部分，待证据恢复后再检查。
- 查看 `data/state/pending.json` 了解未通过的条目和首次出现时间。来源失效、归属不明、上游改变文件结构或长期没有可靠证据时，更新会部分暂停。脚本不会自动信任陌生来源或添加全新的策略组。
- `verify.yml` 每日核验固定环境及最新地理数据库。独立的 `health.yml` 检查发布文件、调度、数据和版本。超过 18 小时且有可信运行记录时可限次补跑。验证回执超过 72 小时会拦下写入。已知旧缓存可短暂等待，未知内容立即报错。
- GitHub 定时运行可能延迟或停用。仓库内的任务无法发现所有任务一起停摆。仓库外建议每小时执行 `python tools/health.py`，给独立存活监控发送成功信号，按故障与恢复合并通知。未配置外部服务时没有独立告警保证。[GitHub 定时事件说明](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)

## 测试

在独立的 Windows 副本运行，安装 Python、Node、Go 和 7-Zip。固定资源信息见 [测试来源](../test/NOTICE.md)。联网核验可通过进程变量 `NEXT_RULES_GITHUB_TOKEN` 提供只读令牌。不要将令牌、真实节点或订阅写入测试文件。

```powershell
python -m pip install --only-binary=:all: --require-hashes -r tools/requirements-sync.txt
python tools/sync-rules.py
node tools/build.cjs --check
python tools/check-layout.py
python test/verify.py --live
```

去掉 `--live` 可只跑固定回归。测试在回环地址模拟出站。实际主控合并、客户端覆写、系统 TUN、DNS 出口和远端服务仍需单独核对。面板替换 `rule-providers` 时，原订阅自定义 DNS 可能引用失效。下发之前要比对引用指向的实际名单。

## 切换与恢复

1. 隔离试用完整模板和已核验缓存。验证各组出口、节点、重复导入、故障降级和恢复，确认主控下发与两款客户端结果一致。未满足条件时保持线上版本。
2. 停止旧同步和补跑，等全部写入完成。锁定主线提交，在独立副本运行 `python tools/archive-old.py 完整提交号 --write`。归档取自 Git 对象，保留旧版历史。检查索引和完整文件差异。
3. 用一个以该提交为唯一父提交的新提交切换主线，禁止强制推送。旧路径不再提供。只读验证时不要启用写入。运行 `python tools/health.py --files-only --strict` 和 `python tools/distribution.py --check-cdn`，核对真实模板、正式地址和客户端缓存。主线发生变化必须重验。
4. 确认验证通过后，在同一提交创建受控版本标签，由 `release.yml` 打包、发布并回读附件。核对新流程才设置仓库变量 `NEXT_RULES_WRITER` 为 `3.1` 并启用新版同步。旧流程禁止恢复写入。检查真实同步、定时验证、巡检、CDN 和样机更新记录。
5. 发现内容错误时先停写，核对当前主线与出错版本，再通过新的普通提交完整恢复上次验证通过的树。重新验证模板、数据、校验记录、缓存及同步任务。回读未确认时勿重复推送，单纯缓存延迟不反复回滚。

## 独立巡检

在 GitHub 以外的可信机器上每小时运行一次 `python tools/health.py --external-status 状态文件`，避免重叠运行。状态文件放在私有可写目录。用进程变量 `NEXT_RULES_ALERT_URL` 指定能接收 JSON 的 HTTPS 通知地址。首次执行、故障变化和恢复时发送通知，相同状态不重复发送。未获成功响应会以非零状态退出，下次重新尝试。另行监视该命令是否按时完成。上线前实际核对一次故障和恢复。项目不会自动创建外部服务。

国内补充规则取自已确认的国内分类。MetaCubeX 的跨地区分类与两份国内 AI 清单只提供复核线索。共享云主机仅按已确认的具体名称匹配，不能凭跨地区标签扩大直连范围。
