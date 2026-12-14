# 防 DNS 泄露快速操作手册

只按下面步骤操作即可。OpenClash 使用 `.module`，ClashMi 与 Clash Verge 共用 `.js`（Clash Verge 里它只管 DNS，TUN 在界面里开），不要混用。

## 一、OpenClash

### 准备

- OpenClash 使用 Meta/Mihomo 内核。
- 先确认当前配置能够正常联网。

模块地址：

```text
https://raw.githubusercontent.com/ironstraight/fenliuguize/main/OpenClashDnsGuard.module
```

### 添加模块

1. 登录 OpenWrt。
2. 进入 **服务 -> OpenClash -> 运行状态**。
3. 在运行状态页顶部，找到与“启动/停止”“重启”并排的英文按钮 **`Overwrite Module`**。

   **不要进入左侧菜单里的“覆写设置”。那是另一个页面。**

4. 点击 **`Overwrite Module`**，会弹出标题为 **`Overwrite Edit`** 的窗口。
5. 在窗口顶部的模块卡片栏中，点击最左侧的 **`+`**。
6. 弹出 **`Add Overwrite Module`** 后，点击 **`Subscribe Link`** 页签。
7. 按下表填写：

| 页面字段 | 填写内容 |
| --- | --- |
| `File Name` | `OpenClashDnsGuard.module` |
| `Config File` | 选择当前正在运行的配置文件 |
| `Type` | `http` |
| `Subscription URL` | 粘贴上面的模块地址 |
| `Update Time` | 两项都选 `OFF` |
| `Environment variable` | 留空 |

`Config File` 不能留空，否则模块不会生效。首次使用不要选全部配置。

8. 点击窗口右下角 **`Add`**。
9. 回到 **`Overwrite Edit`**，找到新出现的 `OpenClashDnsGuard.module` 卡片，打开卡片上的**启用开关**。
10. 关闭弹窗，回到运行状态页，点击 **重启 OpenClash**。

### 检查是否成功

1. 等 OpenClash 重新显示“运行中”。
2. 手机连接这台路由器的 Wi-Fi，并暂时关闭蜂窝数据、Android“私人 DNS”和浏览器“安全 DNS”。
3. 打开 [BrowserLeaks DNS](https://browserleaks.com/dns) 测试。
4. 结果中不应出现本地运营商 DNS。出现配置使用的 Cloudflare、Google、阿里或 DNSPod 属于正常情况。

### 找不到 `Overwrite Module`

先确认你位于 **服务 -> OpenClash -> 运行状态**，并查找英文 `Overwrite Module`，不是“覆写设置”。

如果运行状态页顶部确实没有这个按钮，说明当前 OpenClash 界面版本不包含官方指南中的新版覆写编辑器。请先升级 OpenClash，再重新按本节操作。

### OpenClash 回退

进入 **运行状态 -> `Overwrite Module`**，关闭 `OpenClashDnsGuard.module` 卡片的启用开关，然后重启 OpenClash。

## 二、ClashMi

脚本地址：

```text
https://raw.githubusercontent.com/ironstraight/fenliuguize/main/ClashMiDnsGuard.js
```

### 添加脚本

1. 先导入正常的 Clash/Mihomo 订阅，并确认它可以联网。
2. 进入 **核心设置 -> 覆写**。
3. 点击右上角 **`+`**，选择 **添加配置链接**。
4. 粘贴上面的脚本地址，类型选择 **`js`**，名称填写 `DNS Guard`，然后保存。
5. 打开刚添加的 `DNS Guard` 进行编辑，将 **追加覆写** 设为 **内置-不覆写**，然后保存。
6. 回到配置列表，点击目标订阅右侧的三点菜单，选择 **编辑**。
7. 在 **核心覆写** 中选择 `DNS Guard`，然后保存。
8. 进入 **核心设置 -> TUN**：

   - **启用**：打开
   - **覆写**：关闭

9. 完全断开 ClashMi，再重新连接。

### 检查是否成功

1. 在 ClashMi 的当前运行配置中搜索 `strict-route`，应为 `true`。
2. `dns-hijack` 中应同时存在 `any:53` 和 `tcp://any:53`。
3. 关闭 Android“私人 DNS”和浏览器“安全 DNS”后，再打开 [BrowserLeaks DNS](https://browserleaks.com/dns) 测试。

如果添加覆写时没有 `js` 类型，当前 ClashMi 版本不能使用此脚本，请先升级 ClashMi。

### ClashMi 回退

断开 ClashMi，编辑目标订阅，将 **核心覆写** 改回 **内置-覆写** 或原来的选项，保存后重新连接。

## 三、Clash Verge

脚本地址（与 ClashMi 共用同一个文件）：

```text
https://raw.githubusercontent.com/ironstraight/fenliuguize/main/ClashMiDnsGuard.js
```

这个脚本在 Clash Verge 里只管 DNS。Clash Verge 会接管 TUN 相关设置，脚本里写的 TUN 开关、堆栈、路由、DNS 劫持、IPv6 不会生效——这是正常的，TUN 必须在界面里开（见下面“开启 TUN”）。

### 添加脚本

1. 先导入正常的 Clash/Mihomo 订阅，并确认它可以联网。
2. 进入 **订阅** 页，点击 **全局扩展脚本**，点 **编辑**。
3. 打开上面的脚本地址，把全部内容复制、粘贴进去，保存。（脚本本身不能联网，Verge 里只能粘贴，不能填链接。）
4. 回到 **订阅** 页，确认当前订阅仍是启用状态。

### 开启 TUN

1. 进入 **设置**，找到 **服务模式**（Windows 上先装服务）：如果显示未安装，点安装并按提示通过管理员确认；装好后启用服务模式。也可以不装服务，直接以管理员身份运行 Clash Verge Rev。
   - macOS / Linux 上没有服务模式这一步，按系统提示授权即可。
2. 在 **设置** 里打开 **虚拟网卡模式（TUN）** 开关，再点开 **TUN 设置**，确认三项：
   - **DNS 劫持** 里有 `any:53` 和 `tcp://any:53`（没有就加上；没有它，写死 DNS 的应用会绕过核心直连）。
   - **严格路由（strict-route）** 打开（防多网卡环境下流量走旁路）。
   - 堆栈（system / gvisor / mixed）保持界面默认值，遇到兼容问题再换。
3. 在 **设置** 里把 **IPv6** 关掉（脚本写了也不生效，Verge 自己管；不关它，IPv6 流量可能绕过隧道直连）。
4. 首次开 TUN 时系统防火墙可能弹窗，放行内核 `verge-mihomo`。
5. 重启一次内核，确认 TUN 开关仍是打开状态。

注意：

- 不要开设置里的 **DNS 覆写**：开了它会替换脚本写好的 DNS（包括 nameserver-policy），防泄露配置就失效了。
- 脚本保存后如果提示 TUN 相关字段被应用接管，那是正常的，说明 TUN 和 IPv6 按上面步骤在界面里开。

### 检查是否成功

1. 关闭系统“私人 DNS”和浏览器“安全 DNS”，打开 [BrowserLeaks DNS](https://browserleaks.com/dns) 测试，结果中不应出现本地运营商 DNS。
2. 在 Clash Verge 的 **连接** 页打开一个境外网站，确认流量走了代理组、不是直连。
3. 如果 BrowserLeaks 仍看到本地运营商 DNS，先确认服务模式已安装并运行、TUN 开关是开的，再确认设置里的 DNS 覆写是关的、TUN 设置里 DNS 劫持已填、IPv6 已关。

### Clash Verge 回退

1. 在 **订阅** 页打开 **全局扩展脚本**，把内容清空保存（或删掉该脚本）。
2. 在 **设置** 里关闭 **虚拟网卡模式（TUN）**。
3. 重启 Clash Verge Rev。

## 四、策略组默认出口与 Windows 补充

### 策略组默认出口

远程配置里各策略组的默认出口（新导入订阅时生效；已保存过选择的客户端不受影响，改选择在客户端里手动切）：

| 策略组 | 默认出口 |
| --- | --- |
| 👽 AI | 美国-故转 |
| 👯‍♂️ TikTok | 日本-故转 |
| 📺 YouTube | 香港-故转 |
| Ⓜ️ Microsoft | 香港-故转 |
| 🌍 国外 | 香港-故转 |
| 🍎 Apple、➡️ 国内 | DIRECT |

默认出口要求订阅里有对应地区的节点（美国/日本/香港），否则该组为空、流量不通。单个服务打不开、其他正常时，先看它所属策略组当前选的是什么、节点是否可用，不要先动 DNS 设置。

### 微软商店打不开（Windows）

微软商店是 UWP 应用，只开系统代理不够，必须满足以下任一条件：

- **TUN 已启用并真正生效**：按第二节第 8 步（ClashMi）或第三节（Clash Verge）开启 TUN 后，重新打开微软商店，能打开即生效。只看运行配置里有 `strict-route`/`dns-hijack` 不等于 TUN 已生效（驱动或服务没起来时参数也在）。
- 或者给商店加回环豁免（管理员 PowerShell）：

```powershell
CheckNetIsolation.exe LoopbackExempt -a -n="Microsoft.WindowsStore_8wekyb3d8bbwe"
```

加完用 `CheckNetIsolation.exe LoopbackExempt -s` 确认已列出，再重开商店。

## 五、最常见的问题

- OpenClash 模块已添加但不生效：检查 `Config File` 是否选中了当前配置、模块卡片开关是否打开，并重启 OpenClash。
- 启用后无法联网：先按对应的“回退”步骤恢复；OpenClash 再到 **运行日志 -> 生成日志** 获取调试日志，不要继续盲目修改其他 DNS 选项。
- Clash Verge 脚本保存后提示 TUN 字段被应用接管：正常，TUN 只能在界面里开，脚本只负责 DNS；按第三节把服务模式和虚拟网卡模式打开。
- Clash Verge 开了 TUN 还是看到本地 DNS：先确认服务模式已安装并运行、TUN 开关是开的，再确认设置里的 DNS 覆写是关的、TUN 设置里 DNS 劫持已填、IPv6 已关。

## 六、Tailscale 试用（ClashMi，2026-12-09）

脚本（`ClashMiDnsGuard.js`）现在还会注入一个 Tailscale 节点和单独的策略组，让一个 VPN 隧道同时走 Clash 分流和 Tailscale 内网。iOS 同一时刻只允许一个 Packet Tunnel，所以试用期间手机上的 Tailscale App 要保持关闭，只开 ClashMi。

- 节点名：`private-network-node`；策略组：`🛜 Private Network`（单独一组，只含这一个节点）。
- 只有 `*.ts.net`、`100.64.0.0/10` 和家里内网 `192.168.0.0/24` 会走这个组，其他流量保持原来的分组不变；不设出口节点，家里网段靠 R3S 发布的子网路由（`accept-routes` 已开，R3S 那边子网路由须已批准）。在外面的 Wi-Fi 上如果那个局域网恰好也是 `192.168.0.x`，访问它本地设备的流量也会先走 Tailscale，这是按家里网段写死带来的取舍。
- 脚本里不放 Auth Key（仓库是公开的）。首次访问内网地址时，到 ClashMi 的日志里找 `login.tailscale.com/a/...` 登录链接，在浏览器里打开授权一次，等约 10 秒再重试；之后身份保存在客户端，不用重复登录。日志级别必须是 `info`，否则看不到这个链接。
- 试用步骤：刷新一次订阅（拿到新脚本）→ 关闭 Tailscale App → 完全断开 ClashMi 再重新连接 → 在策略组里确认出现 `🛜 Private Network` → 访问一个 `100.x` 地址、`192.168.0.x` 地址或 `机器名.<tailnet>.ts.net`，按日志里的链接授权 → 再访问一次，能通即成功；同时到 Tailscale 后台确认多了一个设备。
- 回退（立即生效，不用等仓库）：按第二节“ClashMi 回退”，把目标订阅的 **核心覆写** 改回 **内置-覆写**，断开重连即可；仓库侧回退是直接 revert 这次提交。

## 七、Tailscale 通用覆写（ClashMi 与 iOS 官方 Clash 共用，2026-12-09）

脚本（`TailscaleOverride.js`）只注入 Tailscale 节点、策略组和三条规则，不改 DNS、不改 TUN、不改其他分组。ClashMi 与 iOS 官方 Clash 都认 `function main(config)` 这种 JS 覆写格式，所以同一份文件两边都能用，填一次链接就行，不用再手填节点、组和规则。

脚本地址：

```text
https://raw.githubusercontent.com/ironstraight/fenliuguize/main/TailscaleOverride.js
```

- 节点名：`private-network-node`；策略组：`🛜 Private Network`（单独一组，只含这一个节点）。
- 三条规则插到所有规则最前面：`DOMAIN-SUFFIX,ts.net`、`IP-CIDR,100.64.0.0/10`、家里内网 `IP-CIDR,192.168.0.0/24`。其他流量、其他分组都不动。重复套用不会重复加。
- 脚本里不放 Auth Key。首次访问内网地址时，到客户端的日志里找 `login.tailscale.com/a/...` 登录链接，在浏览器里打开授权一次，等约 10 秒再重试；之后身份保存在客户端，不用重复登录。日志级别必须是 `info`，否则看不到这个链接。想免登录才需要 Auth Key，那只能填在自己手机本地的副本里，别提交到仓库。

### ClashMi 用法

ClashMi 上不需要再加这个：`ClashMiDnsGuard.js` 里已有同一份注入，DNS Guard 一个就够了。两边同时套用也不会重复加，只是不必要。

### iOS 官方 Clash 用法

1. 配置中心 > **覆写库**，添加配置链接，粘贴上面的脚本地址，类型选 `js`，保存。
2. 点目标配置行尾的 ⓘ > **配置覆写 > 覆写脚本**，点一下这个脚本启用。
3. 回到首页，出站模式选 **Rule**，连接；确认策略组里出现 `🛜 Private Network`；访问一次 `100.x` 地址按日志里的链接授权，再访问一次，能通即成功。
4. 订阅更新后覆写会重新套用，节点、组、规则不会被更新冲掉。回退时在覆写脚本里再点一下停用即可。

### 注意：链接方式要求仓库公开

ClashMi 与官方 Clash 都是匿名拉这个链接，仓库设为 private 后链接会返回 404，脚本拉不到。这个脚本本身不含任何密钥，Auth Key 只放手机本地，所以公开仓库并不会泄露密钥。

## 八、桌面端只开 Clash 组网（Windows / Mac，2026-12-14）

电脑上也可以只开 Clash、不用单独开 Tailscale 客户端：Mihomo 内核从 v1.19.25 起内置了 Tailscale 出站节点，第六、七节那份注入（节点 `private-network-node`、策略组 `🛜 Private Network`、三条规则）在桌面端同样生效。登录一次之后身份保存在本地，之后只开 Clash 就能访问家里内网和 tailnet 里的设备，少开一个程序。

前提：

- 客户端先更新到最新版。内核低于 v1.19.25 的没有这个节点类型，注入了也起不来（策略组里看不到 `🛜 Private Network`，先更新客户端）。
- TUN 已开：Windows / Mac 用 Clash Verge 的按第三节（服务模式、虚拟网卡模式、DNS 劫持、严格路由、关 IPv6）；Mac 用 ClashMi 的按第二节。
- 脚本已挂：Verge 是第三节的全局扩展脚本（`ClashMiDnsGuard.js` 全文粘贴，注入已经包含在里面，不用再加 `TailscaleOverride.js`）；Mac ClashMi 是第二节的核心覆写。

步骤（Windows Clash Verge；Mac Verge 相同，少服务模式一步）：

1. 更新 Clash Verge 到最新版，确认第三节的脚本和 TUN 都已就绪。
2. 刷新一次订阅或重启内核，在策略组里确认出现 `🛜 Private Network`。
3. 首次访问一个 `100.x` 地址、`192.168.0.x` 地址或 `机器名.<tailnet>.ts.net`，到 Verge 的日志里找 `login.tailscale.com/a/...` 登录链接，浏览器打开授权一次（日志级别必须是 `info`，否则看不到链接；tailnet 开了设备审批的话，还要到后台批准这个新设备）。
4. 等约 10 秒再访问一次，能通即成功；到 Tailscale 后台确认多了一个设备（设备名默认取电脑主机名）。第一次连接是按需登录，超时一次重试即可，之后不用重复登录。
5. 想免登录的，Auth Key 只能填在自己电脑本地粘贴的那份脚本里，别提交到仓库（和第六、七节同一条规矩）。

Mac 用 ClashMi 的，步骤和第二节、第六节相同：挂 `ClashMiDnsGuard.js` 覆写、刷新订阅、确认 `🛜 Private Network` 出现、首次访问按日志链接授权。

注意（和手机同一条硬边界）：

- **只出站，进不来。** 电脑能主动连其他设备，但其他设备不能通过 Tailscale 连进这台电脑（用它的 tailnet 地址或 MagicDNS 名字连远程桌面、SSH 都不行），也不能广播子网路由或做出口节点。电脑在家时别人连它走 R3S 的子网路由、用局域网地址（`192.168.0.x`），不受影响；电脑带出门还要被连进来，就得开官方 Tailscale 客户端。
- **别和官方客户端同时开。** 内置节点和官方客户端是两个独立的设备身份，同时开同一台电脑会变成两个节点，`100.64.0.0/10` 路由会打架。决定只开 Clash 的，把官方客户端退出或卸载；官方客户端以前登录过，对内置节点没有帮助，它要自己登录一次。
- 回退：Verge 按第三节清空全局扩展脚本（DNS 防护会一起去掉）；只是临时不用组网的话，不访问内网地址即可，节点按需连接，不访问就不登录、不占连接。

参考：[OpenClash 官方用户指南](https://github.com/vernesong/OpenClash/blob/dev/.github/skills/openclash-user-guide/SKILL.md)、[OpenClash 覆写模块操作说明](https://github.com/vernesong/OpenClash/blob/dev/.github/skills/openclash-user-guide/16-overwrite-module-format.md)、[ClashMi 官方 FAQ](https://github.com/KaringX/clashmi-docu/blob/main/guide/faq.md)、[Clash Verge Rev 官方文档](https://clash-verge-rev.github.io/)、[Mihomo Tailscale 出站文档](https://github.com/metacubex/meta-docs/blob/HEAD/docs/config/proxies/tailscale.en.md)。
