<h1 align="center">Shadowrocket 懒人配置 · DNS 国内外分流</h1>

<p align="center">
  <a href="https://github.com/johnnyliat/shadowrocket-lazy-dns-split/actions/workflows/sync.yml"><img alt="每日同步" src="https://github.com/johnnyliat/shadowrocket-lazy-dns-split/actions/workflows/sync.yml/badge.svg"></a>
  <a href="https://github.com/johnnyliat/shadowrocket-lazy-dns-split/actions/workflows/health.yml"><img alt="每周健康检查" src="https://github.com/johnnyliat/shadowrocket-lazy-dns-split/actions/workflows/health.yml/badge.svg"></a>
</p>

<p align="center">
  扫码或贴一个链接就能用，更精准、更好用的分流配置。<br/>
  国内直连、境外代理、广告拦截，未知域名走代理 DoH 解析后按 IP 二次分流；每天自动同步更新。
</p>

---

## 为什么用这个配置？

基于 [上游懒人配置](https://johnshall.github.io/Shadowrocket-ADBlock-Rules-Forever/lazy.conf) 修改，保留原有规则表及顺序，并针对 DNS 解析、规则覆盖和广告拦截进行优化，使其更适合个人长期日常使用。

国内域名使用国内 DoH 解析，境外域名经代理处理，未知域名先通过代理 DoH 查询 IP，再根据 GEOIP 判断直连或代理。每日自动同步更新。

| 对比项 | 上游原版 | 本仓库 |
|---|---|---|
| **DNS 防泄露** | 国内 DoH 与明文 IP，回落系统 DNS | 国外 DoH 经代理预解析，国内双 DoH 回落，不回落系统 DNS |
| **去广告** | 无去广告规则，去广告在另一个文件里 | 去广告版直接内嵌，不用开 HTTPS 解密，挡掉常见广告、不影响正常使用 |
| **国内域名补全** | 34 张规则表，表里没有的走 GEOIP 兜底 | 在原版表的基础上再补更多精准的国内域名，分流更精准 |
| **境外域名** | 代理表显式代理，其余走 FINAL 全部代理 | 在原版表的基础上再补更多精准的国外域名，分流更精准 |
| **未知域名** | 国内 DNS 查 IP，GEOIP 再判 | 先在代理里查出 IP，再按 IP 归属判，分流更精准、更省流量 |

## 选择版本

| 版本 | 内容 |
|---|---|
| 基础版 | 懒人配置 + DNS 分流 + 规则补全 |
| 去广告版 | 基础版 + 内嵌广告拦截规则 |

两个版本的 DNS 和分流逻辑一致，仅广告拦截规则不同。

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

## 使用方法

需要 Shadowrocket 2.2.92 或更高版本。

1. 导入：扫码（打开 Shadowrocket，点底部「配置」，点左上角扫码图标，对准二维码）或复制订阅地址，在「配置 → 远程文件」右上角点「+」粘贴。
2. 启用：在「远程文件」里点刚添加的地址，选「使用配置」，再到「本地文件」里点这个配置选中它。
3. 回到首页，点「全局路由」选「配置」，打开顶部连接开关（首次会弹出系统 VPN 授权，按提示允许）。

别在「首页」右上角扫码，那是导节点，导不进配置。

更新：「配置 → 远程文件」里点订阅地址，选「使用配置」，重新导入的就是最新版。

## 分流与 DNS 说明

```mermaid
flowchart LR
    A["应用请求域名"] --> B{"命中已有规则？"}
    B -->|"REJECT（仅去广告版）"| I["直接拦截"]
    B -->|"DIRECT"| C["国内加密 DoH → 直连"]
    B -->|"PROXY"| D["走代理，远端解析"]
    B -->|"未命中（未知域名）"| E["经代理访问境外 DoH<br/>获取 IP 用于 GEOIP 判断"]
    E --> F{"GEOIP 判断"}
    F -->|"中国 IP"| G["DIRECT"]
    F -->|"非中国 IP"| H["FINAL / PROXY<br/>(force-remote-dns)"]
    classDef direct fill:#e6f3ed,stroke:#4b9674,color:#173b2c
    classDef proxy fill:#e9eff9,stroke:#6487b6,color:#1d3656
    classDef reject fill:#f8eaea,stroke:#bb7777,color:#662b2b
    class C,G direct
    class D,H proxy
    class I reject
```

### 规则匹配顺序（先命中先执行）

1. 手动增补规则（优先级最高）
2. 广告拦截（仅去广告版）
3. 原版本地规则 + 34 张自托管镜像规则表（保持原版交错顺序）
4. 每日补集：直连补集 → 代理补集
5. `GEOIP,CN,DIRECT`：前面全没命中的未知域名，在这里按 IP 归属判
6. `FINAL,PROXY,force-remote-dns`：兜底走代理

**DNS 处理逻辑：**

- 国内直连域名：使用阿里、腾讯双 DoH。
- 未知域名：通过代理连接 Cloudflare、Google DoH 查询 IP，再根据 GEOIP 判断直连或代理。
- 备用解析：使用国内双 DoH，不回落系统 DNS。
- 境外代理流量：通过代理处理，最终兜底规则强制远端 DNS 解析。

### 为什么改 DNS

原版 `dns-server` 是国内 DoH 加明文 IP，不走代理，`fallback-dns-server` 还是 `system`：未知域名查 IP 直接走国内解析，测漏站会看到阿里、腾讯。

这个版本改成：`dns-server` 只负责预解析，用国外双 DoH 加 `#proxy`，查询全程在隧道里；直连、代理、备用 DNS 全是国内双 DoH；`GEOIP` 去掉 `no-resolve`，和 `#proxy` 配对才安全；兜底 `FINAL` 强制远端解析。

### DNS 泄漏自检

连上代理后，三个站都测一遍，结果一致才算没泄露（Wi-Fi、流量、换节点后各测一次）：

| 网站 | 网址 | 说明 |
|---|---|---|
| [BrowserLeaks](https://browserleaks.com/dns) | browserleaks.com/dns | 看 DNS 服务器列表 |
| [ipleak.net](https://ipleak.net) | ipleak.net | 看 DNS 地址 |
| [DNS Leak Test](https://www.dnsleaktest.com) | dnsleaktest.com | 点 Extended test |

合格标准：不出现本地宽带运营商、路由器地址、阿里、腾讯；服务器分属多国是正常的（任播就近）；不出现自己所在国家。

## 使用边界（实话实说）

- **冷门国内站的 CDN 可能不是最优**：境外 DoH 返回的中国 IP 未必是你当前宽带最快的国内 CDN 节点。
- **去广告版个别 App 异常**：切回基础版对照，或在日志里排查 `REJECT` 记录。
- **系统例外**：Apple / iCloud 保留 `server:system`，局域网和运营商 NAT（`100.64.0.0/10`）走旁路；部分 App 自带内置 DoH，会绕过客户端接管。

## 自动更新

通过 GitHub Actions 每日同步上游配置和规则源，自动编译补集、生成两个版本，并执行规则及 DNS 相关检查。每天 09:07（北京时间）自动跑一次。

## 技术架构与自动化构建（给折腾党看）

成品和规则表全部由脚本自动生成，不人工手改成品：

```mermaid
flowchart LR
    A["上游 lazy.conf / sr_ad_only.conf<br/>& 34 张规则表"] --> B["单元测试"]
    B --> C["patch_lists.py<br/>同步镜像并补齐 no-resolve"]
    C --> D["compile_supplement.py<br/>编译 A / P / Ad 补集"]
    D --> E["patch.py / patch_ad.py<br/>生成基础版与去广告版"]
    E --> F["no-resolve 守卫 &<br/>verify_routing.py 回归验证"]
    F --> G["更新 manifest.json<br/>全部通过才提交发布"]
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
| `patch.py`、`patch_ad.py`、`patch_lists.py`、`compile_supplement.py` | 镜像抓取、补集编译与配置生成脚本 |
| `check_no_resolve.py`、`verify_routing.py`、`tests/` | `no-resolve` 守卫、回归验证与单元测试 |
| `build_manifest.py` / `manifest.json` | 产物哈希记录与清单 |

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
