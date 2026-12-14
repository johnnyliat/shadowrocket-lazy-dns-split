#!/usr/bin/env python3
"""compile_supplement.py — 编译三张补集：直连补集（SupplementA.list）、
代理补集（SupplementP.list）、去广告补充（SupplementAd.list）。把多家上游的
"国内直连" / "国外代理" / "广告追踪"判断融合成自托管规则表，供成品引用。

为什么需要补集:
  懒人配置的直连名单（SynlenceLab 服务表）覆盖有限，
  大量常见国内服务不在名单里，只能走 FINAL,PROXY 绕一圈，费流量、速度慢。
  但直接照搬别家的大表会误伤（把外国域名判直连 = 打不开 + DNS 泄露），
  所以本脚本不做"搬运"，做"编译 + 双边校验"。

输入源（全部每天现取）:
  直连补集（A 层）:
  - v2fly/domain-list-community 的 data/cn（递归展开 include:，
    即 tld-cn + geolocation-cn 下全部 *-cn 分类）
  - ACL4SSR 的 AccelerateDirectSites / GoogleCN / ChinaOneKeyLogin /
    ChinaDNS / ChinaNet 五张精选表
  - DuskWander87/shadowrocket-config 的 rules/ChinaDirect.list
    （手工维护的国内厂商域名补充）
  代理补集（P 层）:
  - ACL4SSR 的 ProxyGFWlist / ProxyLite / ProxyMedia 三张代理表
  - gfwlist/gfwlist 的 gfwlist.txt（Base64 解码后取域名，@@ 白名单行丢弃）
  去广告补充:
  - DuskWander87/shadowrocket-config 的 rules/Reject.list
    （手工维护的广告聚合 / 追踪 SDK 域名补充）

双边校验（不误伤的核心）:
  一条候选域名判直连，当且仅当——国内源主张它，并且没有任何一方反对它。
  反对证据 = 它已被直连表覆盖（重复）、被去广告表覆盖（广告域）、
  被手动规则或上游本地规则覆盖（已有明确判定），或被任何代理表覆盖
  （有国外证据的，一律判回代理）。代理证据一票否决，没有例外：
  已有代理判定不被补集翻转——某服务的部分端点直连、其余走代理，会让
  该服务同时看到真实 IP 与代理出口 IP，起不到隔离作用。故本脚本不设
  任何凌驾于代理表之上的直连层。算法保证的边界如实记录：覆盖判定只认
  祖先/相等规则，代理子域存在时父域直连候选仍会入选——这不导致误分流
  （代理表排在补集之前，子域规则先命中），但"同一服务不拆分"的说法
  强于算法保证，故本文件不再如此宣称；每次构建打印父子部分重叠报告
  （仅报告、不拦截），供复核。
  另：带 @ads 标记的条目（社区标注的广告/追踪域）不要。
  P 层镜像同一原则、方向相反：一条候选判代理，当且仅当代理源主张它，
  并且它未被任何已有判定覆盖（直连/代理/去广告/手动/本地任一覆盖都
  算重复，一律不补）。P 层排在全部直连判定之后、GEOIP 之前：它只替
  GEOIP 拿主意（外国服务即使解析出国内 IP 也走代理），永远翻不了已有
  的直连判定；代理方向失败也安全（走代理一定通），故不设"直连证据
  否决"——与 A 层的代理否决不对称，是有意的（直连判错会泄露、会打不
  开，代理判错只慢一点）。
  去广告补充：候选被已有去广告覆盖（重复）或被手动规则覆盖（明确意
  图优先）的一律不补；直连/代理覆盖不拦（去广告组排在分流组之前，
  是既定顺序）。
  单标签条目（无点号的顶级域级后缀）：只接受已审核清单内的品牌/中文
  顶级域（ALLOWED_SINGLE_LABELS）；通用顶级域候选（com/net/org 等）直
  接构建失败；清单外的新单标签丢弃并记入日志（安全方向：落回 GEOIP
  预解析，判定正确性不受影响），待人工审核后加入清单。P 层丢弃全部
  单标签条目（见 P 层小节）。
  差异日志：每次构建打印三张补集相对上一版的增减条目，供构建日志追溯。
  变化报告：每次构建顺带写 supplement-report.md（仓库根目录）：三张补集
  的条数、相对上一版的增减、实质丢失清单、手动规则重叠检查；输出确定
  （全部列表排序，不含时间戳），输入不变则逐字节不变，不会无故触发提交。

丢弃（计数并报告，不静默）:
  - regexp: 条目：Shadowrocket 规则表表达不了正则；
  - keyword: 条目与各源的关键字规则：子串匹配最容易误伤；
  - IP 类条目：IP 判定需要先解析，那是泄露的源头，补集只含域名规则。

出厂守卫（任一不符 exit 1，整轮构建失败、线上保持上一版）:
  - 输出行只允许 DOMAIN-SUFFIX / DOMAIN 两种，且域名合法；
  - 与"已有判定"覆盖零重叠（减法算完再断言一遍）；
  - A 层数量下限/上限 + 与上一版相比波动超过 40% 即失败（防上游异常删减）；
  - P 层与去广告补充只设上限（500 / 200）：数量跌落是安全方向（落回
    FINAL 代理 / 少拦几条），且下载与解析失败本身就会让构建失败，
    故不设下限与波动检查，上限只防格式剧变导致的条目爆炸。

用法（在仓库根目录运行；CI 里 patch_lists.py 之后、patch.py 之前）:
  python3 compile_supplement.py --v2fly-dir <domain-list-community/data>
      --lazy <上游 lazy.conf> --ad <上游 sr_ad_only.conf>
  v2fly 数据由工作流用 git clone --depth 1 现取（约 7MB），ACL4SSR 表、
  DuskWander87 两表与 GFWList 由本脚本联网拉取（3 次重试）。输出写
  rules/SupplementA.list、rules/SupplementP.list 与 rules/SupplementAd.list
  （与成品引用的自托管镜像同目录）。
"""
import argparse
import ipaddress
import os
import re
import sys
import time
import urllib.request

from build_common import (RULESET_POLICY_OVERRIDES, atomic_write_text,
                          effective_ruleset_policy, validate_domain_value)

BASE = os.path.dirname(os.path.abspath(__file__))

ACL4SSR_BASE = "https://raw.githubusercontent.com/ACL4SSR/ACL4SSR/master/Clash/"
# 五张精选表都在 Ruleset/ 子目录（GoogleCN 另有一份旧版在 Clash/ 直属，
# 内容是 Ruleset/ 版的子集，取 Ruleset/ 版）。
ACL4SSR_LISTS = ["Ruleset/AccelerateDirectSites.list", "Ruleset/GoogleCN.list",
                 "Ruleset/ChinaOneKeyLogin.list", "Ruleset/ChinaDNS.list",
                 "Ruleset/ChinaNet.list"]
# 代理补集的三张 ACL4SSR 表在 Clash/ 直属目录（与直连五张表的 Ruleset/ 不同）。
ACL4SSR_PROXY_LISTS = ["ProxyGFWlist.list", "ProxyLite.list", "ProxyMedia.list"]

DUSK_BASE = "https://raw.githubusercontent.com/DuskWander87/shadowrocket-config/main/rules/"
DUSK_DIRECT_LIST = "ChinaDirect.list"
DUSK_REJECT_LIST = "Reject.list"

GFWLIST_URL = "https://raw.githubusercontent.com/gfwlist/gfwlist/master/gfwlist.txt"

# 数量守卫：防的是上游断供/格式剧变，不是卡精确值；波动阈值取 40%（与 NZNL31 同口径）。
# A 层数量下限 10、上限 6000：下限只拦"编译结果基本为空"（上游拉取或
# 解析整体失效）。2026-12-03 上游换到 SynlenceLab 后，China 表从 3,766
# 行扩到 110,627 行，A 层正确规模从 3,195 条缩到 70 条（实测），旧下
# 限 800 已不符合现实，故随换源下调；上限 6000 不变，仍拦覆盖失效
# 导致的补集暴涨。
MIN_A, MAX_A = 10, 6000
MAX_DRIFT = 0.40
# 波动守卫的绝对变化下限：A 层基数变小后（70 条），单日相对波动
# 40% 只对应约 28 条，属于上游 China 表日常吸收的正常范围，不应
# 报警；只有相对波动超 40% 且绝对变化超 200 条时才进入实质核查。
# 实质核查分方向：收缩时逐条确认被减旧条目仍由新版直连覆盖承接
# （上游表扩容导致的合理收缩放行，实质丢失才失败）；扩张时无法用
# 新版覆盖解释（上游丢覆盖才会让补集暴涨），保持 fail-closed。
# 收缩核查的容忍量：单日正常流失为 0-1 条（2026-12-03 换源过渡
# 仅丢 1 条：capcutcdn-us.com 被新版 TikTok 代理表收编，属上游对
# 字节美国 CDN 的合理改判）；真正的覆盖失效一次丢数百条。容忍量
# 取 10 条，量级上远高于日常流失、远低于真实故障；超量仍失败，
# 且丢失的域名全数打印在日志里供核查，不静默放过。
MAX_LOST_DIRECT = 10
MIN_DRIFT_ABS = 200
# P 层与去广告补充只设上限（见文档守卫节）：实测 P 层约 80 条、
# 去广告补充约 15 条，上限留足余量。
MAX_P, MAX_AD_SUPP = 500, 200

# 单标签条目（无点号的顶级域级后缀）策略：一条单标签后缀规则会覆盖该
# 顶级域下的全部域名，威力极大，故只接受已审核清单。清单为 2026-11-13
# 实测入选的 44 条（品牌顶级域与中文顶级域的 punycode 形式），均来自
# v2fly data/cn；新增单标签须经人工审核加入清单，未入清单的一律丢弃
# 并记入日志（安全方向：落回 GEOIP 预解析）。通用顶级域绝不接受为直连
# 单标签，出现即构建失败（源数据异常）。
ALLOWED_SINGLE_LABELS = frozenset([
    "alibaba", "anquan", "citic", "icbc", "shouji", "sina", "sohu",
    "tmall", "unicom", "xihuan", "yun",
    "xn--1qqw23a", "xn--3bst00m", "xn--3ds443g", "xn--55qw42g",
    "xn--55qx5d", "xn--5tzm5g", "xn--6frz82g", "xn--6qq986b3xl",
    "xn--8y0a063a", "xn--9et52u", "xn--9krt00a", "xn--czr694b",
    "xn--czrs0t", "xn--czru2d", "xn--fiq228c5hs", "xn--fiq64b",
    "xn--fiqs8s", "xn--fiqz9s", "xn--fjq720a", "xn--g2xx48c",
    "xn--hxt814e", "xn--imr513n", "xn--io0a7i", "xn--kput3i",
    "xn--nyqy26a", "xn--otu796d", "xn--rhqv96g", "xn--ses554g",
    "xn--unup4y", "xn--vhquv", "xn--vuq861b", "xn--xhq521b",
    "xn--zfr164b",
])
DANGER_SINGLE_LABELS = frozenset([
    "com", "net", "org", "edu", "gov", "mil", "int", "arpa",
    "biz", "info", "name", "pro", "aero", "coop", "museum", "mobi",
    "travel", "jobs", "tel", "cat", "post", "xxx",
])


def classify_single_label(value):
    """单标签候选裁决：返回 "keep"（已审核清单内）/ "drop"（清单外新
    单标签，丢弃并记日志）/ "fail"（通用顶级域，构建失败）。"""
    if value in DANGER_SINGLE_LABELS:
        return "fail"
    if value in ALLOWED_SINGLE_LABELS:
        return "keep"
    return "drop"


def descendant_report(entries, opposing_suffixes, opposing_exacts):
    """父子部分重叠报告：补集父域下仍有对方覆盖的子域。返回
    {父域: [子域...]}（仅报告用，不拦截——顺序保护下子域规则先命中）。"""
    cand = {v for k, v in entries if k == "suffix"}
    hits = {}
    for v in sorted(opposing_suffixes | opposing_exacts):
        parts = v.split(".")
        for i in range(1, len(parts)):
            anc = ".".join(parts[i:])
            if anc in cand:
                hits.setdefault(anc, []).append(v)
    return hits


def read_previous_entries(path):
    """读上一版已提交的补集表，返回非注释行集合（文件不存在 -> None）。"""
    if not os.path.exists(path):
        return None
    out = set()
    for raw in open(path, encoding="utf-8"):
        s = raw.strip()
        if s and not s.startswith("#"):
            out.add(s)
    return out


def parse_supplement_line(line):
    """解析一条补集规则行，返回 (kind, value)；kind 为 suffix/exact。
    无法解析返回 (None, None)。"""
    typ, _, value = line.partition(",")
    typ = typ.strip().upper()
    value = value.strip().lower()
    if typ == "DOMAIN-SUFFIX" and value:
        return ("suffix", value)
    if typ == "DOMAIN" and value:
        return ("exact", value)
    return (None, None)


def uncovered_removals(prev_entries, new_entries, coverages):
    """上一版补集里被本版减掉的条目中，未被新版直连覆盖承接的那些。
    返回失去直连覆盖的 (kind, value) 列表（无法解析的旧行也计入）；
    为空表示收缩全部有出处——条目只是换了出处，判定未丢失。"""
    lost = []
    for line in sorted(prev_entries - new_entries):
        kind, value = parse_supplement_line(line)
        if kind is None:
            lost.append((None, line.strip()))
            continue
        if not any(c.covers_candidate(kind, value) for c in coverages):
            lost.append((kind, value))
    return lost


RULESET_RE = re.compile(r"^RULE-SET,(https://[^,]+),([^,]+)")


def fail(msg):
    print(f"SUPPLEMENT FAILED: {msg}", file=sys.stderr)
    sys.exit(1)


def fetch(url):
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compile_supplement)"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception as e:
            last = e
            if attempt < 2:
                time.sleep(2 ** (attempt + 1))
    fail(f"下载失败 {url}: {last}")


class Coverage:
    """一类规则的域名覆盖：后缀集 + 精确集 + 关键字集。"""

    def __init__(self):
        self.suffixes, self.exacts, self.keywords = set(), set(), set()

    def add_line(self, line):
        s = line.strip()
        if not s or s.startswith("#") or s.startswith("//"):
            return
        # findall 不锚定行首：AND/OR 组合里的嵌套域名条件同样算作覆盖
        #（多算只会让候选判回代理，方向安全；少算则可能漏减）。
        for typ, val in re.findall(r"(DOMAIN-SUFFIX|HOST-SUFFIX|DOMAIN|HOST|DOMAIN-KEYWORD|HOST-KEYWORD),([A-Za-z0-9._-]+)", s, re.I):
            v = val.lower()
            t = typ.upper()
            if t in ("DOMAIN-SUFFIX", "HOST-SUFFIX"):
                self.suffixes.add(v)
            elif t in ("DOMAIN", "HOST"):
                self.exacts.add(v)
            else:
                self.keywords.add(v)

    def add_bare_domain(self, value):
        """无格式的裸域名行（个别 .txt 表）：按后缀计。"""
        v = value.strip().lower()
        if v and validate_domain_value(v):
            self.suffixes.add(v)

    def merge(self, other):
        self.suffixes |= other.suffixes
        self.exacts |= other.exacts
        self.keywords |= other.keywords

    def covers_candidate(self, kind, value):
        """候选（suffix=后缀规则，exact=精确规则）是否已被本覆盖完全包含。
        后缀候选只看父后缀与关键字（精确规则只管一个域名，盖不住一个后缀）；
        精确候选三者都看。"""
        v = value.lower()
        if any(k in v for k in self.keywords):
            return True
        parts = v.split(".")
        if kind == "suffix":
            return any(".".join(parts[i:]) in self.suffixes for i in range(len(parts)))
        if v in self.exacts:
            return True
        return any(".".join(parts[i:]) in self.suffixes for i in range(len(parts)))


def parse_rule_file(text, coverage):
    """解析一张规则表（QX/SR/Clash 格式均可），把域名条件并入 coverage。
    IP 类规则、注释、空行、段头一律跳过（补集只关心域名覆盖）。"""
    for raw in text.splitlines():
        s = raw.strip()
        if not s or s.startswith("#") or s.startswith("//") or s.startswith("["):
            continue
        before = (len(coverage.suffixes), len(coverage.exacts), len(coverage.keywords))
        coverage.add_line(s)
        after = (len(coverage.suffixes), len(coverage.exacts), len(coverage.keywords))
        if before == after and "," not in s and validate_domain_value(s.lower()):
            coverage.add_bare_domain(s)


def load_mirrors(manifest_path):
    m = {}
    for raw in open(manifest_path, encoding="utf-8"):
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split()
        if len(parts) != 2:
            fail(f"mirrors.txt 行格式不对: {s!r}")
        m[parts[0]] = parts[1]
    if not m:
        fail("mirrors.txt 是空的")
    return m


def load_earlier_coverage(lazy_path, ad_path, custom_path, manifest_path, rules_dir):
    """重建成品中"补集之前"全部规则的域名覆盖：镜像表（按成品实际策略分
    DIRECT/PROXY，含 build_common 的策略覆盖）+ 上游本地规则 + 手动规则
    + 去广告表。补集的减法对着
    这份覆盖算，算的是"成品实际已有判定"，不是某个源的理论覆盖。"""
    mirrors = load_mirrors(manifest_path)
    direct, proxy, manual, local, ad = Coverage(), Coverage(), Coverage(), Coverage(), Coverage()
    local_direct, local_proxy = Coverage(), Coverage()
    policies = {}
    section = None
    for raw in open(lazy_path, encoding="utf-8"):
        s = raw.strip()
        if s.startswith("[") and s.endswith("]"):
            section = s
            continue
        if section != "[Rule]" or not s or s.startswith("#"):
            continue
        m = RULESET_RE.match(s)
        if m:
            if m.group(1) in policies:
                fail(f"上游 RULE-SET 重复出现: {m.group(1)}")
            policies[m.group(1)] = m.group(2).strip().upper()
        elif not s.startswith(("GEOIP,", "FINAL,")):
            local.add_line(s)
            # 域名型本地规则按策略分桶，供手动规则重叠检查用；非域名型
            # （USER-AGENT / URL-REGEX / AND / OR 等）只进通用 local 桶。
            head, _, tail = s.rpartition(",")
            if tail.strip().upper() in ("DIRECT", "PROXY"):
                typ = head.split(",", 1)[0].strip().upper()
                if typ in ("DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD",
                           "DOMAIN-WILDCARD", "HOST", "HOST-SUFFIX", "HOST-KEYWORD"):
                    (local_direct if tail.strip().upper() == "DIRECT"
                     else local_proxy).add_line(s)
    if len(policies) != len(mirrors):
        fail(f"上游 RULE-SET 数 {len(policies)} 与 mirrors.txt 清单 {len(mirrors)} 不一致")
    mirrored_names = [os.path.basename(path) for path in mirrors.values()]
    for name in RULESET_POLICY_OVERRIDES:
        if mirrored_names.count(name) != 1:
            fail(f"策略覆盖表 {name} 在镜像清单中不是恰好一张")
    for url, policy in policies.items():
        if url not in mirrors:
            fail(f"上游规则表不在 mirrors.txt 清单内: {url}")
        if policy not in ("DIRECT", "PROXY"):
            fail(f"上游规则表策略不是 DIRECT/PROXY，需人工确认覆盖归属: {url} -> {policy}")
        path = os.path.join(rules_dir, os.path.basename(mirrors[url]))
        if not os.path.exists(path):
            fail(f"镜像文件不存在（patch_lists.py 须先运行）: {path}")
        cov = Coverage()
        parse_rule_file(open(path, encoding="utf-8").read(), cov)
        policy = effective_ruleset_policy(mirrors[url], policy)
        (direct if policy == "DIRECT" else proxy).merge(cov)
    if os.path.exists(custom_path):
        for lineno, raw in enumerate(open(custom_path, encoding="utf-8"), 1):
            s = raw.strip()
            if not s or s.startswith("#"):
                continue
            parts = [x.strip() for x in s.split(",")]
            typ = parts[0].upper()
            if typ in ("DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD"):
                if len(parts) != 3 or parts[2].upper() not in ("DIRECT", "PROXY"):
                    fail(f"custom-rules.txt 第 {lineno} 行格式不对: {s!r}")
                manual.add_line(s)
            elif typ in ("IP-CIDR", "IP-CIDR6", "IP6-CIDR"):
                continue  # IP 手动规则不影响域名覆盖
            else:
                fail(f"custom-rules.txt 第 {lineno} 行类型不支持: {s!r}")
    parse_rule_file(open(ad_path, encoding="utf-8").read(), ad)
    if "cn" not in direct.suffixes:
        fail("直连覆盖里没有 .cn 兜底（China 表结构可能已变化）")
    if not direct.suffixes or not proxy.suffixes:
        fail("直连/代理覆盖为空，镜像解析可能已失效")
    return {"direct": direct, "proxy": proxy, "manual": manual,
            "local": local, "ad": ad,
            "local_direct": local_direct, "local_proxy": local_proxy}


# ---------------- v2fly domain-list-community 解析 ----------------

def parse_v2fly_line(line, fname):
    """解析一行 v2fly 数据，返回 (kind, value, attrs) 或 None（注释/空行）。
    kind: suffix / exact / regexp / keyword / include。属性 @- 表示"清除继承
    属性"，单独处理。行尾可能带 " # 中文注释"，先截断再解析。
    未知语法即 fail（fail-closed，等人工确认）。"""
    s = line.strip()
    if not s or s.startswith("#"):
        return None
    s = re.split(r"\s+#", s, maxsplit=1)[0].strip()
    if not s:
        return None
    tokens = s.split()
    first, attrs = tokens[0], tokens[1:]
    for a in attrs:
        if not a.startswith("@"):
            fail(f"v2fly {fname} 行无法解析: {line!r}")
    if first.startswith("include:"):
        name = first[len("include:"):]
        if not name or "/" in name or "\\" in name:
            fail(f"v2fly {fname} 的 include 目标非法: {line!r}")
        return ("include", name, frozenset(attrs))
    if first.startswith("full:"):
        value = first[len("full:"):].lower()
        kind = "exact"
    elif first.startswith("domain:"):
        value = first[len("domain:"):].lower()
        kind = "suffix"
    elif first.startswith("regexp:"):
        return ("regexp", first[len("regexp:"):], frozenset(attrs))
    elif first.startswith("keyword:"):
        return ("keyword", first[len("keyword:"):].lower(), frozenset(attrs))
    elif ":" in first:
        fail(f"v2fly {fname} 出现未知前缀: {line!r}")
    else:
        value, kind = first.lower(), "suffix"
    if not validate_domain_value(value):
        fail(f"v2fly {fname} 域名不合法: {line!r}")
    if kind == "exact" and "." not in value:
        fail(f"v2fly {fname} 精确域名缺少点号: {line!r}")
    return (kind, value, frozenset(attrs))


def read_v2fly_file(data_dir, fname):
    path = os.path.join(data_dir, fname)
    if not os.path.exists(path):
        fail(f"v2fly 数据文件缺失: {fname}")
    entries = []
    for raw in open(path, encoding="utf-8"):
        parsed = parse_v2fly_line(raw, fname)
        if parsed:
            entries.append(parsed)
    return entries


def effective_attrs(own, inherited):
    """合并自有属性与继承属性。@- 清除全部继承属性；@-cn / @-ads 移除
    对应单个继承属性；@-!cn 这类其他否定标记与本脚本关心的属性无关，忽略。"""
    if "@-" in own:
        inherited = frozenset()
    eff = set(inherited) | set(own)
    if "@-cn" in own:
        eff.discard("@cn")
    if "@-ads" in own:
        eff.discard("@ads")
    eff -= {"@-", "@-cn", "@-ads"}
    return frozenset(eff)


def expand_cn_tree(data_dir):
    """从 data/cn 出发递归展开 include:，属性沿包含链继承（@- 清除继承）。
    返回 {(kind, value): attrs}，同一条目多条路径到达时属性取并集。"""
    collected = {}
    stack = [("cn", frozenset())]
    seen = set()
    while stack:
        fname, inherited = stack.pop()
        key = (fname, inherited)
        if key in seen:
            continue
        seen.add(key)
        for kind, value, attrs in read_v2fly_file(data_dir, fname):
            effective = effective_attrs(attrs, inherited)
            if kind == "include":
                stack.append((value, effective))
            else:
                k = (kind, value)
                collected[k] = collected.get(k, frozenset()) | effective
    return collected


def load_rule_list(url, label):
    """拉取一张规则表，返回 (entries, dropped_ip, dropped_kw, dropped_other)，
    entries 为 [(kind, value)]，只留域名规则。IP、关键字与 PROCESS-NAME /
    URL-REGEX 等非域名规则计数丢弃：它们不影响域名判定，丢弃不改变分流
    语义；域名行无法解析或整表无域名规则则失败（格式剧变时拦下）。"""
    entries, dropped_ip, dropped_kw, dropped_other = [], 0, 0, 0
    text = fetch(url)
    if text.lstrip().startswith("<"):
        fail(f"{label} 返回的像是 HTML 错误页")
    n = 0
    for raw in text.splitlines():
        s = raw.strip()
        if not s or s.startswith("#") or s.startswith("//"):
            continue
        parts = [x.strip() for x in s.split(",")]
        typ = parts[0].upper()
        if typ in ("DOMAIN-SUFFIX", "DOMAIN"):
            if len(parts) < 2 or not validate_domain_value(parts[1].lower()):
                fail(f"{label} 行无法解析: {s!r}")
            entries.append(("suffix" if typ == "DOMAIN-SUFFIX" else "exact",
                            parts[1].lower()))
            n += 1
        elif typ.startswith("IP-"):
            dropped_ip += 1
        elif typ == "DOMAIN-KEYWORD":
            dropped_kw += 1
        else:
            dropped_other += 1
    if n < 1:
        fail(f"{label} 没有解析出任何域名规则")
    return entries, dropped_ip, dropped_kw, dropped_other


def load_acl4ssr():
    """拉取 ACL4SSR 五张精选直连表，返回 [(kind, value)] 与丢弃计数。"""
    entries, dip, dkw, doth = [], 0, 0, 0
    for name in ACL4SSR_LISTS:
        e, a, b, c = load_rule_list(ACL4SSR_BASE + name, f"ACL4SSR {name}")
        entries.extend(e)
        dip, dkw, doth = dip + a, dkw + b, doth + c
    return entries, dip, dkw, doth


def load_gfwlist():
    """拉取并解析 GFWList：文件整体 Base64 编码，解码后按 AutoProxy 语法
    取域名。@@ 白名单行是"不代理"的意思，丢弃（不是代理证据）；含通配、
    路径、端口、IP 字面量的行只取干净的域名部分，取不出则丢弃计数。"""
    import base64
    text = fetch(GFWLIST_URL)
    try:
        decoded = base64.b64decode("".join(text.split())).decode("utf-8", errors="replace")
    except Exception as e:
        fail(f"GFWList Base64 解码失败: {e}")
    entries, dropped = set(), 0
    for raw in decoded.splitlines():
        s = raw.strip()
        if not s or s.startswith("!") or s.startswith("[") or s.startswith("@@"):
            continue
        s = re.sub(r"^https?://", "", s)
        s = re.sub(r"^\|+", "", s)
        s = s.split("/")[0].split("^")[0].split("$")[0].split("*")[0].strip(".").lower()
        s = s.split(":")[0]
        if (not s or "." not in s or " " in s or "%" in s or "_" in s
                or not validate_domain_value(s)):
            dropped += 1
            continue
        try:
            ipaddress.ip_address(s)
            dropped += 1
            continue
        except ValueError:
            pass
        entries.add(("suffix", s))
    if not entries:
        fail("GFWList 没有解析出任何域名")
    return sorted(entries), dropped


def collapse(entries):
    """折叠：同一层内，被另一条目覆盖的条目去掉（子后缀服从父后缀，
    精确服从覆盖它的后缀；同值去重）。返回排序后的 [(kind, value)]。"""
    cov = Coverage()
    for kind, value in entries:
        if kind == "suffix":
            cov.suffixes.add(value)
        else:
            cov.exacts.add(value)
    keep = []
    for kind, value in sorted(set(entries)):
        others = Coverage()
        others.suffixes = {s for s in cov.suffixes if s != value}
        others.exacts = {e for e in cov.exacts if e != value}
        # 同层内另有条目覆盖它（且不是它自己）-> 去掉
        if kind == "suffix" and others.covers_candidate("suffix", value):
            continue
        if kind == "exact" and others.covers_candidate("exact", value):
            continue
        keep.append((kind, value))
    # 再处理"精确与后缀同值"：后缀已含精确，去掉精确
    suffix_set = {v for k, v in keep if k == "suffix"}
    keep = [(k, v) for k, v in keep if not (k == "exact" and v in suffix_set)]
    return sorted(keep)


def covering_parent(cov, value):
    """返回覆盖 value 的最长父后缀（或其自身），无则 None。"""
    parts = value.split(".")
    for i in range(len(parts)):
        cand = ".".join(parts[i:])
        if cand in cov.suffixes:
            return cand
    return None


def contradiction_report(proxy_tagged, direct_cov, proxy_side_cov, manual_cov):
    """跨源矛盾：代理源主张的条目被上游直连覆盖、且代理侧（上游代理表
    + 上游本地规则）未在父级或同级覆盖它——成品顺序下判直连，与代理源
    主张矛盾。手动规则覆盖的是有意例外，不计。返回 (full, partial)：
    full 为整域被直连覆盖；partial 为代理子域存在（子域靠顺序优先）。
    每项为 (kind, value, source, covering_parent)。仅供报告，不拦截。"""
    contradicted = {}
    for kind, value, source in proxy_tagged:
        key = (kind, value)
        if key in contradicted or "." not in value:
            continue
        if not direct_cov.covers_candidate(kind, value):
            continue
        if manual_cov.covers_candidate(kind, value):
            continue
        if proxy_side_cov.covers_candidate(kind, value):
            continue
        contradicted[key] = (kind, value, source,
                             covering_parent(direct_cov, value))
    cand_values = {v for _k, v, _s, _p in contradicted.values()}
    child_values = set()
    for s in list(proxy_side_cov.suffixes) + list(proxy_side_cov.exacts):
        parts = s.split(".")
        for i in range(1, len(parts)):
            anc = ".".join(parts[i:])
            if anc in cand_values:
                child_values.add(anc)
    full, partial = [], []
    for item in contradicted.values():
        (partial if item[1] in child_values else full).append(item)
    return sorted(full), sorted(partial)


def render_rule_line(kind, value):
    """把 (kind, value) 渲染回补集规则行；kind 为 None 时 value 已是原文
    （uncovered_removals 里无法解析的旧行）。"""
    if kind is None:
        return value
    return f"{'DOMAIN-SUFFIX' if kind == 'suffix' else 'DOMAIN'},{value}"


def manual_overlap_check(custom_path, cov):
    """逐条检查 custom-rules.txt 的手动规则是否已被上游覆盖。
    只对照上游判定（直连表 / 代理表 / 去广告表 / 上游本地规则），不含
    手动规则自身。返回 [(规则原文, 类型, 结论, 说明)]，按规则原文排序。
    结论：冗余（上游已给相同判定）/ 与上游相反（上游给了相反判定，手
    动规则特意翻转）/ 上游无收录（只有手动规则在管）/ 仅去广告覆盖 /
    上游本地规则已覆盖 / 上游两边都收录 / 不在检查内（IP 规则）。
    覆盖判定只看有没有收录，不看规则表顺序：同一域名同时被直连表与
    代理表收录时，上游实际判定由成品顺序决定，本检查只报告收录情况，
    结论记为"上游两边都收录"。关键字规则不参与后缀覆盖比对（与 v2rayN
    交叉验证同口径），只看上游关键字集合里有没有同一个关键字。"""
    rows = []
    if not os.path.exists(custom_path):
        return rows
    for raw in open(custom_path, encoding="utf-8"):
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        parts = [x.strip() for x in s.split(",")]
        typ = parts[0].upper()
        if typ in ("IP-CIDR", "IP-CIDR6", "IP6-CIDR"):
            rows.append((s, "IP", "不在检查内", "IP 规则不在域名覆盖检查内"))
            continue
        if typ not in ("DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD") or len(parts) != 3:
            # load_earlier_coverage 已校验过格式，这里只做防御：格式不对
            # 的行不进报告、不拦截（构建失败由 load_earlier_coverage 负责）。
            continue
        value = parts[1].lower()
        policy = parts[2].upper()
        if typ == "DOMAIN-SUFFIX":
            kind, label = "suffix", "后缀"
        elif typ == "DOMAIN":
            kind, label = "exact", "精确"
        else:
            kind, label = "keyword", "关键字"
        if kind == "keyword":
            in_direct = (value in cov["direct"].keywords
                         or value in cov["local_direct"].keywords)
            in_proxy = (value in cov["proxy"].keywords
                        or value in cov["local_proxy"].keywords)
            in_ad = value in cov["ad"].keywords
            in_local = value in cov["local"].keywords
        else:
            in_direct = (cov["direct"].covers_candidate(kind, value)
                         or cov["local_direct"].covers_candidate(kind, value))
            in_proxy = (cov["proxy"].covers_candidate(kind, value)
                        or cov["local_proxy"].covers_candidate(kind, value))
            in_ad = cov["ad"].covers_candidate(kind, value)
            in_local = cov["local"].covers_candidate(kind, value)
        same = in_direct if policy == "DIRECT" else in_proxy
        opposite = in_proxy if policy == "DIRECT" else in_direct
        other = "代理" if policy == "DIRECT" else "直连"
        if same and opposite:
            verdict, note = "上游两边都收录", "直连与代理表都收录了它，上游实际判定由成品顺序决定"
        elif same:
            verdict, note = "冗余", f"上游{'直连' if policy == 'DIRECT' else '代理'}已覆盖"
        elif opposite:
            verdict, note = "与上游相反", f"上游走{other}，手动翻为{policy}"
        elif in_ad:
            verdict, note = "仅去广告覆盖", "上游去广告表已收录；手动规则排在去广告组之前，仍生效"
        elif in_local:
            verdict, note = "上游本地规则已覆盖", "上游本地规则已覆盖（非域名型规则，策略未细分）"
        else:
            verdict, note = "上游无收录", "只有手动规则在管"
        rows.append((s, label, verdict, note))
    rows.sort(key=lambda r: r[0])
    return rows


def build_supplement_report(layer_a, layer_p, layer_ad,
                            prev_a, prev_p, prev_ad, lost, manual_rows):
    """生成 supplement-report.md 文本。
    prev_* 为上一版条目集合或 None（文件不存在即首轮）；lost 为
    uncovered_removals() 的结果（A 层被减条目中失去直连覆盖的）；
    manual_rows 为 manual_overlap_check() 的结果。
    输出确定：全部列表排序，不含时间戳与机器相关信息；输入不变则
    输出逐字节不变。"""
    from collections import Counter

    def diff_section(title, entries, prev):
        lines = [f"### {title}"]
        if prev is None:
            lines.append("上一版不存在（首轮），无对比。")
            return lines
        new = {render_rule_line(k, v) for k, v in entries}
        added, removed = sorted(new - prev), sorted(prev - new)
        lines.append(f"变化：+{len(added)} / -{len(removed)}")
        if added:
            lines.append("新增：")
            lines.extend(f"- {x}" for x in added)
        if removed:
            lines.append("删掉：")
            lines.extend(f"- {x}" for x in removed)
        if not added and not removed:
            lines.append("无变化。")
        return lines

    out = [
        "# 补集变化报告",
        "",
        "由 compile_supplement.py 每日编译生成，请勿手动编辑。",
        "内容为本次构建的事实记录：条数、相对上一版的增减、实质丢失、手动规则重叠检查。",
        "上一版指构建前 rules/ 下已提交的补集文件。",
        "",
        "## 条数",
        "",
        "| 补集 | 条数 |",
        "|---|---:|",
        f"| SupplementA（直连补集） | {len(layer_a)} |",
        f"| SupplementP（代理补集） | {len(layer_p)} |",
        f"| SupplementAd（去广告补充） | {len(layer_ad)} |",
        "",
        "## 相对上一版",
        "",
    ]
    out.extend(diff_section("SupplementA", layer_a, prev_a))
    out.append("")
    out.extend(diff_section("SupplementP", layer_p, prev_p))
    out.append("")
    out.extend(diff_section("SupplementAd", layer_ad, prev_ad))
    out.append("")
    out.append("## 实质丢失（A 层被减条目中失去直连覆盖的）")
    out.append("")
    if lost:
        out.extend(f"- {render_rule_line(k, v)}" for k, v in lost)
    else:
        out.append("无。")
    out.append("")
    out.append("## 手动规则重叠检查")
    out.append("")
    out.append("逐条对照上游判定（直连表 / 代理表 / 去广告表 / 上游本地规则），不含手动规则自身。")
    out.append("")
    if not manual_rows:
        out.append("无手动规则。")
    else:
        counts = Counter(v for _, _, v, _ in manual_rows)
        order = ["冗余", "与上游相反", "上游无收录", "仅去广告覆盖",
                 "上游本地规则已覆盖", "上游两边都收录", "不在检查内"]
        summary = "、".join(f"{v} {counts[v]} 条" for v in order if counts.get(v))
        out.append(f"合计 {len(manual_rows)} 条：{summary}。")
        out.append("")
        out.append("| 手动规则 | 类型 | 结论 | 说明 |")
        out.append("|---|---|---|---|")
        for rule, label, verdict, note in manual_rows:
            escaped_rule = rule.replace('|', '\\\\|')
            out.append(f"| `{escaped_rule}` | {label} | {verdict} | {note} |")
    return "\n".join(out) + "\n"


def read_previous(path):
    """读上一版已提交的补集表，返回条数（文件不存在 -> None，首轮跳过波动检查）。"""
    if not os.path.exists(path):
        return None
    n = 0
    for raw in open(path, encoding="utf-8"):
        s = raw.strip()
        if s and not s.startswith("#"):
            n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--v2fly-dir", required=True)
    ap.add_argument("--lazy", required=True)
    ap.add_argument("--ad", required=True)
    ap.add_argument("--rules-dir", default=os.path.join(BASE, "rules"))
    ap.add_argument("--custom", default=os.path.join(BASE, "custom-rules.txt"))
    ap.add_argument("--manifest", default=os.path.join(BASE, "mirrors.txt"))
    ap.add_argument("--report-path",
                    default=os.path.join(BASE, "supplement-report.md"))
    args = ap.parse_args()

    cov = load_earlier_coverage(args.lazy, args.ad, args.custom,
                                args.manifest, args.rules_dir)
    print(f"已有判定覆盖: 直连后缀 {len(cov['direct'].suffixes)} / 代理后缀 "
          f"{len(cov['proxy'].suffixes)} / 去广告后缀 {len(cov['ad'].suffixes)}")

    # ---- 候选：v2fly cn 树 + ACL4SSR + Dusk + GFWList ----
    cn_tree = expand_cn_tree(args.v2fly_dir)
    acl, acl_ip, acl_kw, acl_oth = load_acl4ssr()
    dusk_direct, _, _, _ = load_rule_list(DUSK_BASE + DUSK_DIRECT_LIST, "Dusk ChinaDirect")
    dusk_reject, _, _, _ = load_rule_list(DUSK_BASE + DUSK_REJECT_LIST, "Dusk Reject")
    acl_proxy = []
    px_ip = px_kw = px_oth = 0
    for name in ACL4SSR_PROXY_LISTS:
        e, a, b, c = load_rule_list(ACL4SSR_BASE + name, f"ACL4SSR {name}")
        acl_proxy.extend(e)
        px_ip, px_kw, px_oth = px_ip + a, px_kw + b, px_oth + c
    gfw_entries, gfw_dropped = load_gfwlist()
    proxy_entries = acl_proxy + gfw_entries
    proxy_tagged = ([(k, v, "ACL4SSR") for k, v in acl_proxy]
                    + [(k, v, "GFWList") for k, v in gfw_entries])
    print(f"v2fly cn 树: {len(cn_tree)} 条目；ACL4SSR 直连: {len(acl)} 条"
          f"（丢弃 IP {acl_ip} / 关键字 {acl_kw} / 其他 {acl_oth}）；"
          f"Dusk 直连 {len(dusk_direct)} / 去广告 {len(dusk_reject)}；"
          f"代理源 {len(proxy_entries)} 条（ACL4SSR 代理表丢弃 IP {px_ip} / "
          f"关键字 {px_kw} / 其他 {px_oth}；GFWList {len(gfw_entries)} 条、丢弃 {gfw_dropped}）")

    dropped_re, dropped_kw, dropped_ads = 0, 0, 0

    def usable(entries):
        """筛掉 regexp/keyword/@ads，返回 [(kind, value)]。"""
        nonlocal dropped_re, dropped_kw, dropped_ads
        out = []
        for (kind, value), attrs in entries.items():
            if kind == "regexp":
                dropped_re += 1
                continue
            if kind == "keyword":
                dropped_kw += 1
                continue
            if "@ads" in attrs:
                dropped_ads += 1
                continue
            out.append((kind, value))
        return out

    def blocked_by(covsets, kind, value):
        return any(c.covers_candidate(kind, value) for c in covsets)

    dropped_singles_a, dropped_singles_ad = [], []

    def single_label_ok(kind, value, dropped_list):
        """单标签策略：无点号候选只接受已审核清单；通用顶级域构建失败；
        清单外新单标签丢弃并记录（安全方向：落回 GEOIP 预解析）。多标签
        候选不受影响。返回 True=可入选。"""
        if "." in value:
            return True
        verdict = classify_single_label(value)
        if verdict == "fail":
            fail(f"通用顶级域单标签候选（源数据异常，拒绝入选）: {value}")
        if verdict == "drop":
            dropped_list.append(value)
            return False
        return True

    # 补集：cn 树 + ACL4SSR，减去全部已有判定（含代理覆盖——代理证据一票否决）
    a_raw = usable(cn_tree)
    a_blocked_proxy_only = a_blocked_other_only = a_blocked_both = 0
    layer_a = []
    for kind, value in a_raw:
        by_proxy = blocked_by([cov["proxy"]], kind, value)
        by_other = blocked_by([cov["direct"], cov["ad"], cov["manual"],
                               cov["local"]], kind, value)
        if by_proxy and by_other:
            a_blocked_both += 1
        elif by_proxy:
            a_blocked_proxy_only += 1
        elif by_other:
            a_blocked_other_only += 1
        elif single_label_ok(kind, value, dropped_singles_a):
            layer_a.append((kind, value))
    acl_proxy_dropped, acl_blocked = 0, 0
    for kind, value in acl:
        if blocked_by([cov["direct"], cov["ad"], cov["manual"], cov["local"]],
                      kind, value):
            acl_blocked += 1
            continue
        if blocked_by([cov["proxy"]], kind, value):
            # 有代理证据：判回代理，不补（已有代理判定不被翻转，无例外层）
            acl_proxy_dropped += 1
            continue
        if single_label_ok(kind, value, dropped_singles_a):
            layer_a.append((kind, value))
    dusk_proxy_dropped, dusk_blocked = 0, 0
    for kind, value in dusk_direct:
        if blocked_by([cov["direct"], cov["ad"], cov["manual"], cov["local"]],
                      kind, value):
            dusk_blocked += 1
            continue
        if blocked_by([cov["proxy"]], kind, value):
            dusk_proxy_dropped += 1
            continue
        if single_label_ok(kind, value, dropped_singles_a):
            layer_a.append((kind, value))
    print(f"丢弃: 正则 {dropped_re} / 关键字 {dropped_kw} / @ads {dropped_ads}；"
          f"cn 树拦下：仅代理证据 {a_blocked_proxy_only}、仅其他已有判定 "
          f"{a_blocked_other_only}、两者都有 {a_blocked_both}；ACL4SSR 被已有判定拦下 "
          f"{acl_blocked}、被代理证据拦下 {acl_proxy_dropped}；Dusk 直连被已有判定拦下 "
          f"{dusk_blocked}、被代理证据拦下 {dusk_proxy_dropped}")

    layer_a = collapse(layer_a)
    print(f"补集规模: A 层 {len(layer_a)} 条")

    # ---- P 层：代理补集（ACL4SSR 代理表 + GFWList，减去全部已有判定）----
    # 单标签条目（裸 TLD，如 ca / tw / hk）不收：它会把该 TLD 下全部未
    # 覆盖域名改判代理，过于粗糙；未覆盖域仍有 GEOIP + FINAL 兜底（国外
    # 归属照样走代理），不收 TLD 只损失一点速度，不损失正确性。
    layer_p = []
    p_blocked = p_tld = 0
    p_tld_values = []
    for kind, value in proxy_entries:
        if "." not in value:
            p_tld += 1
            p_tld_values.append(value)
            continue
        if blocked_by([cov["direct"], cov["proxy"], cov["ad"], cov["manual"],
                       cov["local"]], kind, value):
            p_blocked += 1
            continue
        layer_p.append((kind, value))
    layer_p = collapse(layer_p)
    print(f"补集规模: P 层 {len(layer_p)} 条（被已有判定拦下 {p_blocked} / "
          f"裸 TLD 丢弃 {p_tld}：{sorted(set(p_tld_values))}）")

    # ---- 去广告补充（Dusk Reject.list，减去已有去广告与手动覆盖）----
    layer_ad = []
    ad_dup = ad_manual = 0
    for kind, value in dusk_reject:
        if blocked_by([cov["ad"]], kind, value):
            ad_dup += 1
            continue
        if blocked_by([cov["manual"]], kind, value):
            ad_manual += 1
            continue
        if single_label_ok(kind, value, dropped_singles_ad):
            layer_ad.append((kind, value))
    layer_ad = collapse(layer_ad)
    print(f"补集规模: 去广告补充 {len(layer_ad)} 条（与已有去广告重复 {ad_dup} / "
          f"被手动规则拦下 {ad_manual}）")

    # ---- 单标签与父子重叠报告（仅报告，不拦截）----
    a_singles = sorted(v for k, v in layer_a if "." not in v)
    print(f"单标签条目: A 层保留 {len(a_singles)} 条（已审核清单内）；"
          f"丢弃 {len(dropped_singles_a)} 条：{sorted(set(dropped_singles_a))}；"
          f"去广告补充丢弃 {len(dropped_singles_ad)} 条：{sorted(set(dropped_singles_ad))}")

    def print_conflict_report(title, hits):
        total = sum(len(v) for v in hits.values())
        print(f"部分重叠报告（{title}）：{len(hits)} 个父域下有 {total} 条对方子域"
              f"（顺序保护、子域优先，仅报告）")
        for anc in sorted(hits)[:20]:
            subs = sorted(hits[anc])
            print(f"  {anc}: {', '.join(subs[:8])}" + ("，…" if len(subs) > 8 else ""))

    print_conflict_report("A 层父域 vs 代理子域",
                          descendant_report(layer_a, cov["proxy"].suffixes, cov["proxy"].exacts))
    print_conflict_report("P 层父域 vs 直连子域",
                          descendant_report(layer_p, cov["direct"].suffixes, cov["direct"].exacts))

    # ---- 跨源矛盾报告（仅报告，不拦截）----
    proxy_side = Coverage()
    proxy_side.merge(cov["proxy"])
    proxy_side.merge(cov["local"])
    full, partial = contradiction_report(proxy_tagged, cov["direct"],
                                         proxy_side, cov["manual"])
    print(f"跨源矛盾报告（上游直连 vs 代理源主张，仅报告）: 整域矛盾 {len(full)} 条 / "
          f"部分矛盾 {len(partial)} 条（被上游直连覆盖、代理源另有主张，运行时判直连）")
    for kind, value, source, parent in full[:20]:
        print(f"  {kind},{value} <- 直连覆盖 {parent or '非后缀规则'}（代理源: {source}）")
    for kind, value, source, parent in partial[:10]:
        print(f"  部分 {kind},{value} <- 直连覆盖 {parent or '非后缀规则'}"
              f"（代理源: {source}，存在代理子域）")

    # ---- 出厂守卫 ----
    for kind, value in layer_a:
        if kind not in ("suffix", "exact") or not validate_domain_value(value):
            fail(f"补集出现非法条目: {kind},{value}")
    for kind, value in layer_a:
        if blocked_by([cov["direct"], cov["proxy"], cov["ad"], cov["manual"],
                       cov["local"]], kind, value):
            fail(f"A 层与已有判定重叠: {kind},{value}")
    if not (MIN_A <= len(layer_a) <= MAX_A):
        fail(f"A 层数量 {len(layer_a)} 超出 [{MIN_A},{MAX_A}]")
    out_a = os.path.join(args.rules_dir, "SupplementA.list")
    prev = read_previous(out_a)
    if prev:
        drift = abs(len(layer_a) - prev) / prev
        print(f"A 层波动: 上一版 {prev} -> 本版 {len(layer_a)}（{drift:.0%}）")
        if drift > MAX_DRIFT and abs(len(layer_a) - prev) > MIN_DRIFT_ABS:
            if len(layer_a) < prev:
                # 收缩方向：数量骤变时核查实质——被减掉的旧条目是否仍由新版
                # 直连覆盖承接。上游直连表扩容（如 2026-12-03 换源后 China 表
                # 3,766 -> 110,627 行）会让补集合理收缩：条目只是换了出处，
                # 判定未变；只有实质丢失才算异常。
                # 手动规则里 ip.cn 一条是 PROXY，但旧补集建表时已排除与手动
                # 规则重叠的候选，故旧条目不可能落在 ip.cn 之下，此处可与
                # 直连表一起作为"仍直连"的承接方。
                new_entries = {f"{'DOMAIN-SUFFIX' if k == 'suffix' else 'DOMAIN'},{v}"
                               for k, v in layer_a}
                prev_entries = read_previous_entries(out_a)
                lost = uncovered_removals(prev_entries, new_entries,
                                          [cov["direct"], cov["manual"]])
                if len(lost) > MAX_LOST_DIRECT:
                    sample = ", ".join(f"{k},{v}" for k, v in lost[:10])
                    fail(f"A 层波动 {drift:.0%}（绝对变化 {abs(len(layer_a) - prev)} 条）"
                         f"超过 {MAX_DRIFT:.0%} 且超 {MIN_DRIFT_ABS} 条，"
                         f"且 {len(lost)} 条旧直连域失去直连覆盖（如 {sample}），疑似上游异常")
                lost_list = ", ".join(f"{k},{v}" for k, v in lost) or "无"
                print(f"A 层波动虽超阈值，但被减的 {len(prev_entries - new_entries)} 条"
                      f"旧条目中仅 {len(lost)} 条失去直连覆盖（{lost_list}），"
                      f"在容忍量 {MAX_LOST_DIRECT} 条内，其余全部仍由新版直连覆盖承接，通过")
            else:
                # 扩张方向无法用新版覆盖解释（上游丢覆盖才会让补集暴涨），
                # 保持 fail-closed，等人工确认。
                fail(f"A 层波动 {drift:.0%}（绝对变化 {abs(len(layer_a) - prev)} 条）"
                     f"超过 {MAX_DRIFT:.0%} 且超 {MIN_DRIFT_ABS} 条，疑似上游异常")
    for kind, value in layer_p:
        if kind not in ("suffix", "exact") or not validate_domain_value(value):
            fail(f"P 层补集出现非法条目: {kind},{value}")
    for kind, value in layer_p:
        if blocked_by([cov["direct"], cov["proxy"], cov["ad"], cov["manual"],
                       cov["local"]], kind, value):
            fail(f"P 层与已有判定重叠: {kind},{value}")
    if len(layer_p) > MAX_P:
        fail(f"P 层数量 {len(layer_p)} 超过上限 {MAX_P}")
    for kind, value in layer_ad:
        if kind not in ("suffix", "exact") or not validate_domain_value(value):
            fail(f"去广告补充出现非法条目: {kind},{value}")
    for kind, value in layer_ad:
        if blocked_by([cov["ad"], cov["manual"]], kind, value):
            fail(f"去广告补充与已有去广告/手动规则重叠: {kind},{value}")
    if len(layer_ad) > MAX_AD_SUPP:
        fail(f"去广告补充数量 {len(layer_ad)} 超过上限 {MAX_AD_SUPP}")

    # ---- 补集变化报告（只记录事实；构建失败时不写）----
    # 上一版文件必须在写出前读（写出后就被新版覆盖了）；实质丢失每次都算，
    # 不只在波动超阈值时算——报告要的是事实，不是只在报警时才有的附带品。
    out_a = os.path.join(args.rules_dir, "SupplementA.list")
    out_p = os.path.join(args.rules_dir, "SupplementP.list")
    out_ad = os.path.join(args.rules_dir, "SupplementAd.list")
    prev_a = read_previous_entries(out_a)
    prev_p = read_previous_entries(out_p)
    prev_ad = read_previous_entries(out_ad)
    new_a = {render_rule_line(k, v) for k, v in layer_a}
    lost_all = (uncovered_removals(prev_a, new_a, [cov["direct"], cov["manual"]])
                if prev_a is not None else [])
    manual_rows = manual_overlap_check(args.custom, cov)
    report_text = build_supplement_report(layer_a, layer_p, layer_ad,
                                          prev_a, prev_p, prev_ad,
                                          lost_all, manual_rows)

    # ---- 写出（全部校验通过后才写，原子替换）----
    def render(entries, title, kind_label, sources):
        lines = [
            f"# {title}：{kind_label}，由 compile_supplement.py 每日编译生成，请勿手动编辑。",
            f"# 来源：{sources}；双边校验后仅含未被已有判定覆盖的域名规则。",
            "# 格式：Shadowrocket RULE-SET（DOMAIN-SUFFIX / DOMAIN，无策略，策略由成品 RULE-SET 行指定）。",
            f"# 条数：{len(entries)}",
        ]
        for kind, value in entries:
            lines.append(f"{'DOMAIN-SUFFIX' if kind == 'suffix' else 'DOMAIN'},{value}")
        return "\n".join(lines) + "\n"

    def print_layer_diff(title, path, entries):
        prev = read_previous_entries(path)
        new = {f"{'DOMAIN-SUFFIX' if k == 'suffix' else 'DOMAIN'},{v}"
               for k, v in entries}
        if prev is None:
            print(f"{title} 差异: 上一版不存在（首轮），跳过")
            return
        added, removed = sorted(new - prev), sorted(prev - new)
        print(f"{title} 差异 vs 上一版: +{len(added)}/-{len(removed)}")
        for tag, sample in (("+", added), ("-", removed)):
            for line in sample[:100]:
                print(f"  {tag} {line}")
            if len(sample) > 100:
                print(f"  {tag} ... 及另外 {len(sample) - 100} 条")

    os.makedirs(args.rules_dir, exist_ok=True)
    print_layer_diff("SupplementA", out_a, layer_a)
    atomic_write_text(out_a, render(layer_a, "SupplementA（常用直连补集）", "直连补集",
                                    "v2fly/domain-list-community data/cn + ACL4SSR 精选表 + DuskWander87 ChinaDirect"))
    print(f"OK: SupplementA {len(layer_a)} -> {args.rules_dir}")
    print_layer_diff("SupplementP", out_p, layer_p)
    atomic_write_text(out_p, render(layer_p, "SupplementP（代理补集）", "代理补集",
                                    "ACL4SSR ProxyGFWlist/ProxyLite/ProxyMedia + GFWList"))
    print(f"OK: SupplementP {len(layer_p)} -> {args.rules_dir}")
    print_layer_diff("SupplementAd", out_ad, layer_ad)
    atomic_write_text(out_ad, render(layer_ad, "SupplementAd（去广告补充）", "去广告补充",
                                     "DuskWander87 Reject.list"))
    print(f"OK: SupplementAd {len(layer_ad)} -> {args.rules_dir}")
    atomic_write_text(args.report_path, report_text)
    print(f"OK: supplement-report.md -> {args.report_path}")


if __name__ == "__main__":
    main()
