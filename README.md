<h1 align="center">Shadowrocket 懒人配置 · DNS 国内外分流</h1>

<p align="center">
  <a href="https://github.com/johnnyliat/shadowrocket-lazy-dns-split/actions/workflows/sync.yml"><img src="https://github.com/johnnyliat/shadowrocket-lazy-dns-split/actions/workflows/sync.yml/badge.svg?branch=main" alt="每日同步"></a>
  <a href="https://github.com/johnnyliat/shadowrocket-lazy-dns-split/actions/workflows/health.yml"><img src="https://github.com/johnnyliat/shadowrocket-lazy-dns-split/actions/workflows/health.yml/badge.svg?branch=main" alt="每周健康检查"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="原创代码 MIT"></a>
</p>

<p align="center">
  <strong>国内直连、境外代理、DNS 分开走，扫码或贴一个链接就能用。</strong><br>
  基于懒人配置整理的日常分流规则，补全国内外域名，提供基础版和去广告版，每日自动同步。
</p>

<p align="center">
  <a href="#快速开始">快速开始</a> · <a href="#为什么用这个配置">规则对比</a> · <a href="#分流与-dns">分流与 DNS</a> · <a href="#按自己的习惯定制">Fork 定制</a>
</p>

---

## 快速开始

### 选择版本

| 版本 | 内容 |
|---|---|
| 基础版 | 懒人配置 + DNS 分流 + 规则补全 |
| 去广告版 | 基础版 + 内嵌广告拦截规则 |

两个版本采用相同的 DNS 设置和分流基础，去广告版额外增加广告拦截。日常使用可以先从基础版开始。

| 基础版 | 去广告版 |
|:---:|:---:|
| <img src="qrcode-raw.png" width="180" alt="基础版订阅二维码"> | <img src="qrcode-ad-raw.png" width="180" alt="去广告版订阅二维码"> |

**基础版订阅地址：**

```text
https://raw.githubusercontent.com/johnnyliat/shadowrocket-lazy-dns-split/main/lazy-dns.conf
```

**去广告版订阅地址：**

```text
https://raw.githubusercontent.com/johnnyliat/shadowrocket-lazy-dns-split/main/lazy-dns-ad.conf
```

### 导入与启用

需要 Shadowrocket 2.2.92 或更高版本，以及已经可用的代理节点。本仓库只提供配置与规则，不提供节点。

1. 导入：扫码（打开 Shadowrocket，点底部「配置」，点左上角扫码图标，对准二维码）或复制订阅地址，在「配置 → 远程文件」右上角点「+」粘贴。
2. 启用：在「远程文件」里点刚添加的地址，选「使用配置」，再到「本地文件」里点这个配置选中它。
3. 回到首页，选好节点，点「全局路由」选「配置」，打开顶部连接开关（首次会弹出系统 VPN 授权，按提示允许）。

别在「首页」右上角扫码，那是导节点，导不进配置。

> 已有自己的配置时，建议先备份一份，方便随时切回。

## 为什么用这个配置？

我平时一直用 Shadowrocket，喜欢国内网站直接访问、海外服务走代理，不想频繁切换策略，也希望没收录的域名能按 IP 再判断一次。所以在 [上游懒人配置](https://johnshall.github.io/Shadowrocket-ADBlock-Rules-Forever/lazy.conf) 的基础上，保留原有规则表及主要匹配顺序，重新整理了 DNS、规则补全和广告拦截。

| 对比项 | 上游原版（本项目采用的基础懒人配置） | 本仓库 |
| --- | --- | --- |
| **DNS 分流与防泄漏** | 国内 DoH 与明文 IP，备用系统 DNS | 未知域名优先经代理访问境外双 DoH；国内双 DoH 备用，禁用普通系统 DNS 回退 |
| **去广告** | 基础懒人配置无内嵌广告规则，另有去广告配置 | 可选去广告版直接内嵌规则，无需开启 HTTPS 解密或安装证书 |
| **国内域名补全** | 依靠原有规则表，未收录的域名走 GEOIP 兜底 | 保留 34 张规则表，仅补已有判定之外的国内域名 |
| **境外域名** | 代理表显式代理，其余由 FINAL 兜底 | 补全未覆盖的境外域名，减少不必要的预解析 |
| **未知域名** | 国内 DNS 查询 IP，再按 GEOIP 判断 | 优先经代理 DoH 查询 IP，再根据归属直连或代理 |
| **日常体验** | 原有分类和策略 | Steam 中国及国内下载节点直连，按策略保留直连 QUIC |
| **规则维护** | 依赖原规则来源 | 自托管镜像、补集编译、双版本独立回归验证与每日同步 |

去广告版不保证拦截所有广告；DNS 的备用解析和 Apple 系统例外仍然存在，详见下方说明。这里的对比以仓库原先采用的上游基础配置为参照，并非对所有未来上游版本的断言。

## 分流与 DNS

先匹配规则，命中就执行；没有收录的域名才通过预解析进入 GEOIP 判断。日常访问不必手动切换直连和代理。

```mermaid
flowchart LR
    A[域名请求] --> B{按顺序匹配规则}
    B -->|DIRECT| D[国内 DoH · 直连]
    B -->|PROXY| P[代理 · 远端解析]
    B -->|REJECT · 去广告版| X[拦截]
    B -->|未命中| E[优先经代理访问境外 DoH]
    E --> F{GEOIP 判断}
    F -->|中国 IP| G[直连]
    F -->|其余| P
```

### DNS 分开走

| 查询用途 | 使用的 DNS |
| --- | --- |
| 已知直连域名 | 阿里 DoH、腾讯 DoH |
| 节点服务器域名 | 阿里 DoH、腾讯 DoH，便于建立代理连接 |
| 未知域名预解析 | Cloudflare、Google DoH（`#proxy`） |
| 备用解析 | 阿里 DoH、腾讯 DoH，不使用普通系统 DNS 回退 |
| 最终兜底代理 | `FINAL,PROXY,force-remote-dns` 强制远端解析 |

原版的未知域名预解析可能直接使用国内 DNS。本配置将 `dns-server` 改为经代理查询的境外双 DoH，并保留可触发预解析的 `GEOIP,CN,DIRECT`，这样能在代理正常时先在隧道中查询 IP，再决定直连或代理。主查询失败时仍可回落到国内加密 DNS；Apple / iCloud 系统 DNS 例外继续保留。

<details>
<summary><strong>查看完整规则匹配顺序</strong></summary>

### 规则匹配顺序（先命中先执行）

1. 手动增补规则（优先级最高）
2. 广告拦截（仅去广告版）
3. 原版本地规则 + 34 张自托管镜像规则表（保持原版交错顺序）
4. 每日补集：直连补集 → 代理补集
5. `GEOIP,CN,DIRECT`：前面全没命中的未知域名，在这里按 IP 归属判
6. `FINAL,PROXY,force-remote-dns`：兜底走代理

</details>

### DNS 自检

连接后可在 Wi-Fi、移动网络及换节点时分别检查：

| 网站 | 用途 |
| --- | --- |
| [BrowserLeaks](https://browserleaks.com/dns) | 查看 DNS 服务器列表 |
| [ipleak.net](https://ipleak.net) | 检查 DNS 地址与出口 IP |
| [DNS Leak Test](https://www.dnsleaktest.com) | 可使用 Extended test 多次查询 |

代理正常时，未知境外域名的预解析应符合代理 DoH 的预期。发现本地运营商、路由器或国内 DNS 时，应结合命中规则、备用解析和客户端日志排查。已知直连、节点域名及系统例外使用国内或系统 DNS 并不必然异常；检测网站也无法证明所有应用都没有 DNS 泄漏。

## 更新配置

仓库通过 GitHub Actions 每天北京时间 09:07 计划同步上游，自动编译补集、生成两个版本，并进行规则检查。每周巡检线上链接与产物哈希。

手机上进入 **配置 → 远程文件**，点订阅地址并选择 **使用配置**，重新导入后确认本地文件已经选中。仓库自动更新不等于客户端本地配置一定已经更新。

遇到下载失败时可以查看 [每日同步](https://github.com/johnnyliat/shadowrocket-lazy-dns-split/actions/workflows/sync.yml) 状态，先保留原来可用的配置。

## 按自己的习惯定制

这份配置是我按自己的日常需求整理的，普通用户直接使用就可以。如果有不同的分流习惯、广告规则或 DNS 需求，欢迎 Fork 一份自己维护，也可以让 AI 在自己的 Fork 上协助调整。

想指定某个域名固定直连或代理，修改 [`custom-rules.txt`](custom-rules.txt) 即可，不用手动编辑自动生成的 `.conf`。

```text
DOMAIN-SUFFIX,example.com,DIRECT
DOMAIN-SUFFIX,example.org,PROXY
```

上面只是格式示例。同一个目标不要同时指定两种策略；IP 段规则按文件说明加上 `no-resolve`。

Fork 后需将构建脚本、验证脚本、工作流中的自托管地址以及订阅二维码改成自己的仓库，启用 Actions 并重新生成两份配置。不要只替换 README 里的链接，否则成品仍可能引用原仓库的规则表。维护依据见 [设计决定](docs/DECISIONS.md)。

## 使用边界与常见问题

- **扫码导不进配置**：请在「配置」页面扫码，不是首页的节点扫码入口。
- **去广告版个别 App 异常**：先切回基础版对照，或查看日志中的 `REJECT` 记录；域名级拦截无法处理所有应用内广告。
- **冷门国内站速度不理想**：境外 DoH 返回的中国 IP 不一定是当前网络最快的 CDN 节点。
- **节点故障**：未知域名依赖代理预解析，故障时可能回落到国内 DoH，解析结果可能变化。
- **系统与应用例外**：Apple / iCloud 保留系统 DNS 例外，局域网和运营商 NAT 存在旁路，配置默认关闭 IPv6；App 自带 DoH 等行为不一定受客户端控制。

问题反馈欢迎提交 [Issues](https://github.com/johnnyliat/shadowrocket-lazy-dns-split/issues)，附 Shadowrocket 版本、所用配置、问题域名及脱敏日志即可。

<details>
<summary><strong>技术架构、自动化检查与仓库结构</strong></summary>

成品由脚本生成，补集采用差集方式，只补已有规则未覆盖的候选，不直接拼接大表。

```mermaid
flowchart LR
    A[上游配置与规则] --> B[单元测试与同步镜像]
    B --> C[编译直连 · 代理 · 广告补集]
    C --> D[生成基础版与去广告版]
    D --> E[独立规则检查与哈希清单]
    E --> F[检查通过后更新 main]
```

- **补集怎么来**：候选来自 v2fly 国内域名数据、ACL4SSR、DuskWander87 与 GFWList，编译时减去全部已有判定，只留未被覆盖的；代理证据一票否决直连主张。
- **核心门禁**：`check_no_resolve.py` 逐条扫描 IP 规则，除探针用的 `GEOIP,CN` 外全部带 `no-resolve`；`compile_supplement.py` 的波动守卫查实质不只查数量；`verify_routing.py` 对分流做独立回归验证。
- **每周巡检**（[`health.yml`](.github/workflows/health.yml)）：检查全部上游与自托管链接可达性，并核对 `manifest.json` 里的 SHA256。

### 仓库结构速览

| 路径 | 说明 |
|---|---|
| `lazy-dns.conf` / `lazy-dns-ad.conf` | 自动生成的两份最终订阅配置（勿手动编辑） |
| `rules/` | 34 张自托管镜像规则表 + 直连 / 代理 / 去广告三张补集 |
| `custom-rules.txt` | 手动增补规则的唯一源头，改完自动重编 |
| `mirrors.txt` | 34 张上游规则表的镜像源清单 |
| `patch.py`、`patch_ad.py`、`patch_lists.py`、`compile_supplement.py`、`build_common.py` | 镜像抓取、补集编译与配置生成脚本 |
| `check_no_resolve.py`、`verify_routing.py`、`tests/` | `no-resolve` 守卫、回归验证与单元测试 |
| `build_manifest.py` / `manifest.json` | 产物哈希记录与清单 |

</details>

## 相关项目与致谢

电脑上使用 v2rayN 的朋友，可以看看配套的 [v2rayN 增强规则 · 国内外分流](https://github.com/johnnyliat/v2ray-rules-dat-enhanced)，也是按我的日常使用习惯整理的分流规则。

<details>
<summary>上游来源与许可证</summary>

感谢以下社区项目的配置与规则数据（完整镜像地址见 [`mirrors.txt`](mirrors.txt)）：

- [Johnshall / Shadowrocket-ADBlock-Rules-Forever](https://github.com/Johnshall/Shadowrocket-ADBlock-Rules-Forever)：懒人配置与去广告规则
- [LOWERTOP / Shadowrocket](https://github.com/LOWERTOP/Shadowrocket)：原始懒人配置来源
- [SynlenceLab / SynlenceRule](https://github.com/SynlenceLab/SynlenceRule)：分流规则表
- [v2fly / domain-list-community](https://github.com/v2fly/domain-list-community)、[ACL4SSR / ACL4SSR](https://github.com/ACL4SSR/ACL4SSR)、[gfwlist / gfwlist](https://github.com/gfwlist/gfwlist)：直连与代理补集数据
- [DuskWander87 / shadowrocket-config](https://github.com/DuskWander87/shadowrocket-config)：DNS 分流思路及部分规则数据参考

**许可范围**：本仓库原创的构建、校验脚本与文档采用 [MIT License](LICENSE) 开源；上游规则与衍生/镜像内容仍遵循各自原项目许可证，使用或二次分发时请保留必要署名并自行核对上游要求。

</details>

本项目链接认可 [LINUX DO](https://linux.do)、[NodeSeek](https://www.nodeseek.com/)、[NodeLoc](https://www.nodeloc.com/)、[SB](https://sb.sb/) 社区，并在社区分享与交流。

相关项目：[VPS搭子](https://github.com/johnnyliat/vpsdazi) · [v2rayN 增强规则 · 国内外分流](https://github.com/johnnyliat/v2ray-rules-dat-enhanced) · [v2rayN-DNS-Fix](https://github.com/johnnyliat/v2rayN-DNS-Fix)
