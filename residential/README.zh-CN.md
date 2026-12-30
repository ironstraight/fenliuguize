# 住宅 IP 池（VPN Gate）运行与接手说明

最后更新：2026-12-31。本目录是住宅池的全部代码与治理说明，任何设备 pull 本仓库后，读本文件即可接手运行，不依赖原维护者的记忆或聊天记录。

## 这是什么

从 VPN Gate 公共 API 抓取志愿者家宽 OpenVPN 节点，生成仓库根目录的 `residential.yaml`（mihomo proxy-provider 载荷），供 Win11 / 手机 / R3S OpenClash 经订阅汇聚使用。六个指定国家 US/JP/KR/HK/SG/TW 各有独立池组与应用组直选；非六国节点以「国旗 住宅其他-CC-nn」补充进 🌐 住宅其他 组，不进六国指定池。

客户端结构（在 `OpenClashBase.yaml` 与 `GoodrulesWithFallback.ini`，改动须遵守仓库治理）：

- 每国一个 provider（residential-us/jp/kr/hk/sg/tw + residential-other），同 URL 每 4 小时刷新，按节点名过滤，`override.dialer-proxy` 挂对应国家故转组（其他池挂 🧩 其他-故转），provider health-check 关闭。
- 每国两层 fallback：外层「🇯🇵 住宅JP」=[住宅JP池， 日本-故转] 120 秒检测、超时 8 秒；内层池组 60 秒检测、超时 8 秒（2026-12-31 放宽：志愿者链式拨号慢，3 秒超时误杀可用节点，放宽以留多一点货在池子；代价是死节点切换变慢）。单节点死自动切同国下一个，全池死切故转保连通，恢复自动切回。台湾节点与组用 🇨🇳 国旗（所有者 2026-12-18 定）。
- 五个应用组（AI/TikTok/YouTube/Microsoft/国外）统一直接选六国住宅组 + 🌐 住宅其他；Apple 与国内不加住宅。

## 文件

| 文件 | 作用 |
| --- | --- |
| `daemon.py` | 代码守护进程：每 30 分钟采样，每天 03:01/11:01/19:01（Asia/Shanghai）生成+推送+读回核对；写 `heartbeat.json`、`last_refresh.json`、`daemon.log` |
| `sample_pool.py` | 采样器：多 UA 拉 API，放宽入池（TCP + ca/cert/key 齐全，不卡速度/会话），库存 `pool_inventory.json` |
| `gen_residential.py` | 生成器：API 6 拉合并 + 库存合并去重（live 行优先），六国选择/优质常驻/其他池补充，写 `residential.yaml`，历史 `state.json` |

运行时文件（不进仓库，换设备自动重建）：`state.json`（优质历史；丢失后由上一版 `residential.yaml` 种子重建，seen 至少记 2）、`pool_inventory.json`（采样库存，含志愿者配置，绝不推送/打印；丢失后采样自动重积）、`heartbeat.json`、`last_refresh.json`、`daemon.log`。

## 关键规则（所有者亲定，不得擅自改）

- 池上限 US16/JP24/KR24/HK12/SG12/TW12；其他池每国 ≤4、总 ≤24、国家保底优先。
- 优质常驻：出现 ≥3 轮 + 平均有效速度达标（JP/KR ≥80Mbps，其它 ≥30Mbps）+ TCP，保证池位美日韩各 ≤8、其它各 ≤6，连续 15 次不见退出。美国例外：名额 8、出现 ≥2 轮 + 连续不见 ≤10 轮（2026-12-22 定，不见上限经 2026-12-23/28/29 三次放宽到 10）。
- 人海战术（2026-12-30 定）：采样每 30 分钟、多 UA 拉取；库存留存 HK/SG/TW 30 天（上限 32）、US 14 天（24）、其它 7 天（16）；库存节点按年龄衰减排名，靠客户端健康检查自动选活，全池死兜底故转。稀有国家上游志愿者本身稀有，池空属正常，不保证常驻。
- 4 小时内重跑不重复计出现/不见；API 抓取不健康不计 miss；guard：JP/KR 为空或总数 <10 不写文件。
- 推送预授权范围：只自动推 `residential.yaml` 一个文件（每 8 小时刷新）；其它文件改动走 diff + 所有者批准。推送走专用 helper（白名单写死），每日自动快照 `backup/*` 分支保留最新 5 个，备份失败不推。
- 凭据不进仓库：推送 PAT 为 fine-grained、只授权本仓库 Contents 读写 + Metadata 只读，存维护者自己的安全存储；helper 路径用环境变量 `FENLIUGUIZE_HELPER` 指定（Muse 环境默认 `~/workspace/custom-connectors/custom.github-ironstraight/bin/fenliuguize.py`）。换设备时自建同等权限 PAT 并实现同接口 helper（get / put-residential），或改 daemon 走 git push。
- 不要 Usque；不要把付费代理账号密码写进本仓库（公开仓）。

## 运行与接手

```bash
# 1. pull 本仓库，读 AGENTS.md、REPOSITORY_MAP.md、PROJECT_PROGRESS.md 与本文件
# 2. 准备 helper（见上），设置环境变量
export FENLIUGUIZE_HELPER=/path/to/fenliuguize.py
# 3. 单次验证：采样一次 + 生成一次（不推送看输出）
python3 residential/sample_pool.py
python3 residential/gen_residential.py /tmp/residential.yaml
# 4. 启动守护进程（需能访问 vpngate.net 与 api.github.com 的网络出口）
cd residential && setsid nohup python3 daemon.py >> daemon.out 2>&1 < /dev/null &
# 5. 验证：heartbeat.json 心跳 1 分钟内更新；last_refresh.json ok=true；
#    远端 residential.yaml 文件头 Picked 行计数与生成输出一致
```

看门狗：维护者侧每 8 小时检查心跳与 `last_refresh.json` 并汇报六国/优质/其他池计数；心跳超 15 分钟重启守护进程（重启前先从仓库同步本目录代码到运行目录）。守护进程依赖启动时继承的网络出口环境，不要把代理凭据写进 unit/env 文件。

## 验收标准

换一台设备、换一个 AI，只看本仓库：能说清六国/其他池结构与全部亲定规则，能跑通采样+生成，能启动守护进程并验证心跳与推送读回，且不违反推送预授权范围与凭据规则。
