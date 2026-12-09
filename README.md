<h1 align="center">Shadowrocket 懒人配置增强版 · DNS 防泄漏与智能分流</h1>

<p align="center">
  <a href="https://github.com/johnnyliat/shadowrocket-lazy-dns-split/actions/workflows/sync.yml"><img alt="每日同步" src="https://github.com/johnnyliat/shadowrocket-lazy-dns-split/actions/workflows/sync.yml/badge.svg"></a>
  <a href="https://github.com/johnnyliat/shadowrocket-lazy-dns-split/actions/workflows/health.yml"><img alt="每周健康检查" src="https://github.com/johnnyliat/shadowrocket-lazy-dns-split/actions/workflows/health.yml/badge.svg"></a>
</p>

<p align="center">
  基于经典「懒人配置（lazy.conf）」深度优化的防泄漏分流方案，扫码或贴链接直接用。<br/>
  国内加密 DoH 直连、境外交给代理远端解析，未知域名经代理 DoH 探明 IP 后再判直连或代理；全规则自托管镜像 + 每日自动构建校验。
</p>

---

## 为什么用这个版本？

原版懒人配置胜在省心，但在 DNS 防泄漏和规则完整性上还有几个常见痛点：部分 IP 规则缺少 `no-resolve` 会顺带触发本地解析、未知域名容易走本地 DNS 导致查询暴露、直连/代理冷门域名有遗漏，且外部规则表直接外链第三方源。

本仓库在**保留原版懒人配置结构与使用习惯**的前提下，做了以下升级：

- **未知域名防泄漏**：默认 `dns-server` 走带 `#proxy` 的 Cloudflare / Google DoH，未知域名先经代理隧道查出 IP 再交给 `GEOIP,CN` 判断，本地运营商看不到查询。
- **国内全加密 DNS**：直连解析（`direct-dns-server`）使用阿里与腾讯 DoH，关闭系统 DNS 回退（`dns-direct-system = false`、`dns-fallback-system = false`）。
- **全量 `no-resolve` 守卫**：34 张上游规则表全部自托管镜像到本仓库 `rules/`，构建时逐行校验并补齐 `no-resolve`，杜绝 IP 规则顺带触发多余 DNS 请求。
- **智能补全不乱覆盖**：每天从 `v2fly`、`ACL4SSR`、`GFWList` 等上游编译直连/代理/广告三张补集，只补原版没覆盖的域名，不推翻原版判定。
- **开箱即用双版本**：提供「基础版」与「去广告版」（内嵌广告拦截，无需开启 HTTPS 解密）。

---

## 快速上手（1 分钟导入）

> **系统要求**：**Shadowrocket `2.2.92` 或更新版本**（旧版本不支持 `direct-dns-server` 字段）。

### 1. 选版本并导入

| 版本 | 说明 | 订阅地址 |
|---|---|---|
| **基础版** | 原版懒人配置 + DNS 防泄漏补丁 + 直连/代理补集 | [`lazy-dns.conf`](https://raw.githubusercontent.com/johnnyliat/shadowrocket-lazy-dns-split/main/lazy-dns.conf) |
| **去广告版** | 基础版 + 内嵌广告 `REJECT`（免 HTTPS 解密） | [`lazy-dns-ad.conf`](https://raw.githubusercontent.com/johnnyliat/shadowrocket-lazy-dns-split/main/lazy-dns-ad.conf) |

| 基础版 | 去广告版 |
|:---:|:---:|
| <img src="qrcode-raw.png" width="185" alt="基础版订阅二维码"> | <img src="qrcode-ad-raw.png" width="185" alt="去广告版订阅二维码"> |

**基础版地址：**
```text
https://raw.githubusercontent.com/johnnyliat/shadowrocket-lazy-dns-split/main/lazy-dns.conf
```

**去广告版地址：**
```text
https://raw.githubusercontent.com/johnnyliat/shadowrocket-lazy-dns-split/main/lazy-dns-ad.conf
```

### 2. 导入与启用步骤

1. **导入（二选一）**：
   - **扫码**：打开 Shadowrocket「首页」→ 右上角扫码图标 → 扫上方二维码添加。
   - **贴链接**：底部「配置」→ 右上角「+」→ 粘贴上方地址确认，配置会出现在「远程文件」里。
2. **启用**：在「远程文件」点刚添加的配置 →「使用配置」→ 再去上方「本地文件」点选它（行尾出现 `✓`）。
3. **设路由**：回到「首页」→「全局路由」→ 选 **「配置」** → 打开顶部连接开关（首次会提示授权系统 VPN，点允许）。

> **如何更新**：平时想拉取最新规则时，进入「配置」→「远程文件」→ 点订阅地址 →「使用配置」覆盖更新即可。

---

## 分流原理与 DNS 设计

```mermaid
flowchart TD
    A["应用请求域名"] --> B{"命中已有规则？"}
    B -->|"REJECT（仅去广告版）"| I["直接拦截"]
    B -->|"DIRECT"| C["国内 DoH 解析 → 直连"]
    B -->|"PROXY"| D["走代理，由远端链路解析"]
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

### 核心 DNS 参数（已自动写入配置）

```ini
dns-server = https://cloudflare-dns.com/dns-query#proxy,https://dns.google/dns-query#proxy
direct-dns-server = https://dns.alidns.com/dns-query,https://doh.pub/dns-query
proxy-dns-server = https://dns.alidns.com/dns-query,https://doh.pub/dns-query
fallback-dns-server = https://dns.alidns.com/dns-query,https://doh.pub/dns-query
dns-fallback-system = false
dns-direct-system = false
dns-direct-fallback-proxy = true
allow-dns-all = false
ipv6 = false
private-ip-answer = true

GEOIP,CN,DIRECT
FINAL,PROXY,force-remote-dns
```

- **未知域名探针（`dns-server`）**：挂 `#proxy` 强制经代理查询 Cloudflare / Google DoH，拿回 IP 给 `GEOIP,CN` 裁决。
- **直连与节点解析**：`direct-dns-server` 和 `proxy-dns-server`（仅在需要本地解析代理节点域名时用）走阿里和腾讯加密 DoH，不走本地明文系统 DNS。
- **兜底强制远端解析**：未命中的境外 IP 落入 `FINAL,PROXY,force-remote-dns`；同时关闭 `ipv6` 与非常规 DNS 查询转发（`allow-dns-all = false`），减少旁路泄露面。

### 规则匹配优先级（先命中先执行）

1. **`custom-rules.txt`**：仓库自定义 `DIRECT` / `PROXY`（最高优先级）
2. **广告拦截**：内嵌 `REJECT` 规则与 `SupplementAd.list`（仅去广告版）
3. **上游本地规则**：沿用懒人配置原有本地规则
4. **34 张自托管镜像规则表**：保持原版顺序（代理与直连表交错排列，含 `Lan`、`China` 等）
5. **三张每日编译补集**：`SupplementA.list`（补充直连）→ `SupplementP.list`（补充代理）
6. **IP 兜底判断**：`GEOIP,CN,DIRECT`（未知域名走到这里才触发解析）
7. **最终兜底**：`FINAL,PROXY,force-remote-dns`

---

## DNS 泄漏自检与常见疑问

连上代理后，建议用下面三个网站测试（Wi-Fi、流量或切换节点后可各测一次）：

- **BrowserLeaks**：https://browserleaks.com/dns
- **ipleak.net**：https://ipleak.net
- **DNS Leak Test**：https://www.dnsleaktest.com （选 Extended test）

**怎么算通过？**
结果里只出现 **Cloudflare 或 Google** 的 DNS 服务器，**不出现你本地的宽带运营商、路由器地址或阿里/腾讯 DNS** 即为正常。看到的 DNS 服务器分属多个国家是正常的（Anycast 任播会由离你 VPS 最近的节点响应），只要不是你本机所在的国内节点就没泄露。

<details>
<summary>常见问题与使用边界（点击展开）</summary>

- **为什么偶尔有国内小站走了代理？** 可能未收录进直连表，且境外 DoH 给它返回了海外 CDN IP；可在 Shadowrocket 日志里看具体命中的规则，确认后可反馈到 `custom-rules.txt`。
- **未知国内域名用境外 DoH 解析会不会变慢？** 有可能。境外 DoH 返回的国内 IP 未必是你当前宽带最快的 CDN 节点，这是“既要防泄露又要未知域名按 IP 分流”的正常权衡。
- **代理挂了会怎样？** 已命中直连规则的国内网站照常访问；未知域名因为代理 DoH 连不上可能会打不开。
- **去广告版导致某些 App 异常/无法登录？** 切回「基础版」对比一下，若基础版正常，查看去广告版的 `REJECT` 日志即可定位误杀域名。
- **Apple / iCloud 的例外说明**：配置保留了 `*.apple.com` / `*.icloud.com` 的 `server:system` 以及私有网段旁路（并补上了运营商 NAT 网段 `100.64.0.0/10`），以保证系统服务和推送正常；此外，部分 App 自带内置 DoH 或 iCloud Private Relay 会绕过客户端 DNS 规则，属于系统/应用层限制。

</details>

---

## 技术架构与自动化构建（给折腾党看）

这个仓库的成品全部由 Python 脚本和 GitHub Actions 自动生成并校验，不人工手改成品文件：

```mermaid
flowchart LR
    A["上游 lazy.conf / sr_ad_only.conf<br/>& 34 张规则表"] --> B["单元测试"]
    B --> C["patch_lists.py<br/>同步镜像并补齐 no-resolve"]
    C --> D["compile_supplement.py<br/>编译 A / P / Ad 补集"]
    D --> E["patch.py / patch_ad.py<br/>生成两版成品配置"]
    E --> F["no-resolve 守卫 &<br/>verify_routing.py 回归验证"]
    F --> G["记录 manifest.json<br/>校验全通过才提交发布"]
```

- **每日自动同步（[`sync.yml`](.github/workflows/sync.yml)）**：每天 **09:07（北京时间）** 定时运行，任一校验失败直接中止，仓库保留上一版可用配置。
- **多层防翻车校验**：
  - `check_no_resolve.py`：逐条扫描成品里的 IP 规则，确保除用于探针的 `GEOIP,CN` 外全部带 `no-resolve`。
  - `compile_supplement.py`：编译补集时双向比对相反策略证据，排除已被覆盖的条目，并检查规模突变与顶级域名保护。
  - `verify_routing.py` & `tests/`：对固定域名/规则进行回归测试，防止更新后分流逻辑意外退化。
- **每周健康检查（[`health.yml`](.github/workflows/health.yml)）**：每周巡检所有上游与自托管链接可达性，并核对 `manifest.json` 中的 SHA256 完整性。

### 仓库文件速览

| 路径 | 说明 |
|---|---|
| `lazy-dns.conf` / `lazy-dns-ad.conf` | 自动生成的两份最终订阅配置（勿手动编辑） |
| `rules/` | 34 张自托管镜像规则表，以及 `SupplementA` / `P` / `Ad` 补集 |
| `custom-rules.txt` | 手动置顶 `DIRECT` / `PROXY` 规则的唯一源头 |
| `mirrors.txt` | 34 张上游规则表的镜像地址清单 |
| `patch.py`、`patch_ad.py`、`patch_lists.py`、`compile_supplement.py` | 镜像抓取、补集编译与配置生成脚本 |
| `check_no_resolve.py`、`verify_routing.py`、`tests/` | `no-resolve` 守卫、分流回归验证与单元测试 |
| `build_manifest.py` / `manifest.json` | 构建哈希记录与产物完整性清单 |

<details>
<summary>上游来源与许可证</summary>

感谢以下社区开源项目的配置与规则数据（具体镜像地址见 [`mirrors.txt`](mirrors.txt)）：

- [Johnshall / Shadowrocket-ADBlock-Rules-Forever](https://github.com/Johnshall/Shadowrocket-ADBlock-Rules-Forever)：懒人配置与去广告规则
- [LOWERTOP / Shadowrocket](https://github.com/LOWERTOP/Shadowrocket)：原始懒人配置来源
- [SynlenceLab / SynlenceRule](https://github.com/SynlenceLab/SynlenceRule)：分流规则表
- [v2fly / domain-list-community](https://github.com/v2fly/domain-list-community)、[ACL4SSR / ACL4SSR](https://github.com/ACL4SSR/ACL4SSR)、[gfwlist / gfwlist](https://github.com/gfwlist/gfwlist)：直连与代理补集数据
- [DuskWander87 / shadowrocket-config](https://github.com/DuskWander87/shadowrocket-config)：DNS 分流思路及部分规则数据参考

**许可范围**：本仓库作者原创的构建、校验脚本与文档采用 [MIT License](LICENSE) 开源；上游规则与衍生/镜像内容仍遵循各自原项目许可证，使用或二次分发时请保留必要署名并自行核对上游要求。

</details>
