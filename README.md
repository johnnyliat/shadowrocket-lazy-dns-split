<h1 align="center">Shadowrocket 懒人配置增强版 · DNS 防泄漏与智能分流</h1>

<p align="center">
  <a href="https://github.com/johnnyliat/shadowrocket-lazy-dns-split/actions/workflows/sync.yml"><img alt="每日同步" src="https://github.com/johnnyliat/shadowrocket-lazy-dns-split/actions/workflows/sync.yml/badge.svg"></a>
  <a href="https://github.com/johnnyliat/shadowrocket-lazy-dns-split/actions/workflows/health.yml"><img alt="每周健康检查" src="https://github.com/johnnyliat/shadowrocket-lazy-dns-split/actions/workflows/health.yml/badge.svg"></a>
</p>

<p align="center">
  扫码或贴一个链接，直接接管 Shadowrocket 的分流与 DNS。<br/>
  国内加密 DoH 直连，境外代理远端解析，未知域名走代理 DoH 探明 IP 后再判直连或代理；全规则自托管镜像，每天自动校验更新。
</p>

---

## 为什么用这个版本？

原版「懒人配置（lazy.conf）」虽然省心，但日常用有几个硬伤：部分 IP 规则缺 `no-resolve` 会顺带触发本地 DNS 泄露、未知域名容易走本地运营商解析、直连/代理冷门域名有遗漏，且规则列表直接外链第三方源。

这个仓库在**不改变懒人配置原有使用习惯**的前提下，把这些坑全补上了：

| 对比项 | 原版懒人配置 | 本仓库增强版 |
|---|---|---|
| **未知域名解析** | 容易走本地 DNS，导致查询泄露给运营商 | 强制走带 `#proxy` 的**境外 DoH** 查出 IP，再由 `GEOIP,CN` 判直连或代理 |
| **国内 DNS** | 依赖系统默认或明文 DNS | 直连与节点解析全切阿里/腾讯**加密 DoH**，关闭系统 DNS 回退 |
| **IP 规则防泄露** | 部分外链规则缺 `no-resolve`，易触发多余解析 | 构建时逐行校验并补齐 `no-resolve`（只留 `GEOIP,CN` 做探针） |
| **规则完整性** | 原版覆盖有限，冷门国内站易误走代理 | 每日从 `v2fly`、`ACL4SSR`、`GFWList` 编译补集，只补漏不覆盖原版 |
| **规则托管** | 外链第三方仓库，上游变动不可控 | 34 张规则表全部自托管在本仓库 `rules/`，校验通过才更新 |
| **去广告** | 需另外拼规则 | 直接提供**基础版**和**去广告版**（内嵌广告拦截，免 HTTPS 解密） |

---

## 快速上手（1 分钟搞定）

> **前提**：需要 **Shadowrocket `2.2.92` 或更新版本**（旧版不支持直连加密 DNS 参数）。

### 1. 选一个版本导入

| 版本 | 包含内容 | 订阅地址（点击复制） |
|---|---|---|
| **基础版** | 懒人配置 + DNS 防泄漏补丁 + 直连/代理补集 | `https://raw.githubusercontent.com/johnnyliat/shadowrocket-lazy-dns-split/main/lazy-dns.conf` |
| **去广告版** | 基础版 + 内嵌广告 `REJECT`（免开 HTTPS 解密） | `https://raw.githubusercontent.com/johnnyliat/shadowrocket-lazy-dns-split/main/lazy-dns-ad.conf` |

| 基础版（扫码直接添） | 去广告版（扫码直接添） |
|:---:|:---:|
| <img src="qrcode-raw.png" width="180" alt="基础版订阅二维码"> | <img src="qrcode-ad-raw.png" width="180" alt="去广告版订阅二维码"> |

### 2. 启用只需 3 步

1. **导入**：首页右上角**扫码**添加，或在「配置 → 远程文件 → `+`」里粘贴上方链接。
2. **使用**：在「远程文件」里点刚导入的链接 →「使用配置」，再去上方「本地文件」点选它（出现 `✓`）。
3. **开启**：回到「首页」→ 把「全局路由」设为 **「配置」** → 打开连接开关即可。

> **日后更新**：想拉取最新规则时，进「配置 → 远程文件」再点一次「使用配置」覆盖就行。

---

## 分流原理与测漏

```mermaid
flowchart TD
    A["应用请求域名"] --> B{"命中已有规则？"}
    B -->|"REJECT（仅去广告版）"| I["直接拦截"]
    B -->|"DIRECT"| C["国内加密 DoH → 直连"]
    B -->|"PROXY"| D["走代理，远端链路解析"]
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
1. **自定义置顶**：`custom-rules.txt`（手动指定的直连/代理，优先级最高）
2. **广告拦截**：内嵌 `REJECT` 与 `SupplementAd.list`（仅去广告版）
3. **懒人配置原版规则**：本地规则 + 34 张自托管镜像规则表（保持原版交错顺序）
4. **每日补集**：`SupplementA.list`（补充直连）→ `SupplementP.list`（补充代理）
5. **IP 兜底探测**：`GEOIP,CN,DIRECT`（只有前面全没命中的未知域名，走到这里才会经代理 DoH 解析并按 IP 判断）
6. **最终兜底**：`FINAL,PROXY,force-remote-dns`

### DNS 泄漏自检
连上代理后，用 [BrowserLeaks](https://browserleaks.com/dns)、[ipleak.net](https://ipleak.net) 或 [DNS Leak Test](https://www.dnsleaktest.com) 测一下（Wi-Fi、流量和换节点后建议各测一次）：
- **合格标准**：结果里只出现 **Cloudflare 或 Google**（分属不同国家是正常的任播就近响应），**不出现你本地的宽带运营商、路由器或阿里/腾讯 DNS**，就说明测试链路没泄露。

---

## 使用边界（实话实说）

- **未知国内站 CDN 偏差**：冷门国内域名通过境外 DoH 拿到中国 IP 后走直连，但境外 DoH 返回的 IP 未必是你当前宽带最快的国内 CDN 节点。
- **代理断线时**：已命中直连规则的网站照常打开；未知域名因为代理 DoH 连不上可能会打不开。
- **App 异常或误杀**：如果去广告版导致个别 App 无法登录，切回「基础版」对照或在日志里排查 `REJECT` 记录即可。
- **系统例外**：保留了 Apple / iCloud 的 `server:system` 以及局域网、运营商 NAT（`100.64.0.0/10`）旁路以保证系统服务正常；部分 App 自带内置 DoH 会绕过客户端接管，属于应用自身行为。

---

## 技术架构与自动化构建（给折腾党看）

本仓库所有 `.conf` 成品和 `rules/*.list` 均由脚本自动生成并通过 CI 校验，不人工手改成品：

```mermaid
flowchart LR
    A["上游 lazy.conf / sr_ad_only.conf<br/>& 34 张规则表"] --> B["单元测试"]
    B --> C["patch_lists.py<br/>同步镜像并补齐 no-resolve"]
    C --> D["compile_supplement.py<br/>编译 A / P / Ad 补集"]
    D --> E["patch.py / patch_ad.py<br/>生成基础版与去广告版"]
    E --> F["no-resolve 守卫 &<br/>verify_routing.py 回归验证"]
    F --> G["更新 manifest.json<br/>全部通过才提交发布"]
```

- **每日构建（[`sync.yml`](.github/workflows/sync.yml)）**：每天 **09:07（北京时间）** 自动跑一次。拉取上游后先跑单元测试，再同步 34 张规则表镜像并编译三张补集，最后生成两份 `.conf`；任一门禁失败直接中止，仓库保留上一版可用配置。
- **核心门禁**：
  - `check_no_resolve.py`：逐条扫描成品里的 IP 规则，确保除用于探针的 `GEOIP,CN` 外全部带 `no-resolve`。
  - `compile_supplement.py`：编译补集时双向比对相反策略证据，排除已被覆盖的条目，并检查规模突变与顶级域名保护。
  - `verify_routing.py`：对固定域名与分流优先级做独立回归验证。
- **每周巡检（[`health.yml`](.github/workflows/health.yml)）**：每周检查全部上游与自托管链接可达性，并核对 `manifest.json` 中的 SHA256 完整性。

### 仓库结构速览

| 路径 | 说明 |
|---|---|
| `lazy-dns.conf` / `lazy-dns-ad.conf` | 自动生成的两份最终订阅配置（勿手动编辑） |
| `rules/` | 34 张自托管镜像规则表 + `SupplementA` / `P` / `Ad` 三张补集 |
| `custom-rules.txt` | 手动置顶 `DIRECT` / `PROXY` 规则的唯一源头 |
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
