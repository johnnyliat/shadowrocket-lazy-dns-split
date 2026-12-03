#!/usr/bin/env python3
"""patch_lists.py — 把成品引用的全部规则表同步成本仓库的自托管镜像。

背景（为什么需要这个脚本）:
  全部 34 张上游规则表均为 Shadowrocket 格式，IP 类规则出厂即带
  no-resolve（2026-12-03 起上游来源为 SynlenceLab/SynlenceRule，此前
  是 blackmatrix7/ios_rule_script；旧的 QuantumultX 四张表也随来源
  切换一并改为 Shadowrocket 格式）。镜像时逐行照搬（断言保证零改动），
  意义是让客户端取到的每一张表都等于构建时被 check_no_resolve.py
  检查过的那一份，上游实时内容的变化不会绕过出厂检查直达客户端。
  仍保留给缺失的 IP 规则补 ,no-resolve 的逻辑作兜底：若某张表上游
  改版后出现不带 no-resolve 的 IP 规则，镜像时照样补齐，构建不因此失败。

用法: python3 patch_lists.py（无参数，在仓库根目录运行，清单读 mirrors.txt）

断言（任一不符 exit 1，整轮构建失败）:
  - 每张表下载成功且不像 HTML 错误页，行数不低于 3；
  - 输出与输入逐行对应：除给缺失的 IP 规则补 ,no-resolve 后缀与首行镜像
    说明外，不得有任何其他差异；
  - 补后全表行首 IP 类规则 100% 带精确的独立 no-resolve 修饰符（语法判定，
    不再用子串包含判断；带行内注释或语法畸形的无守卫 IP 行无法安全补丁，
    直接失败等人工确认）；
  - 四张结构表（Apple / China / Global / WeChat）的 IP 规则总数不低于
    下限（上游整段删减 IP 规则即报警；下限约为 2026-12-03 实测总数的
    八成，允许上游小幅删减：Apple 14、China 15、Global 119、WeChat 77）。
  - 每张表打印与上一版的差异计数（+N/-M），供构建日志追溯上游变化。
"""
import os
import re
import sys
import time
import urllib.request

import build_common
from build_common import atomic_write_text, fail, ip_rule_guard_status

build_common.set_fail_prefix("PATCH-LISTS FAILED")

BASE = os.path.dirname(os.path.abspath(__file__))
IP_LINE = re.compile(r"^(IP-CIDR|IP-CIDR6|IP6-CIDR|IP-ASN|GEOIP),", re.I)
# 四张结构表 IP 规则总数的下限：上游整段删减 IP 规则即报警。
# 旧含义是"补上的条数"（QX 表 IP 规则不带 no-resolve 时）；2026-12-03
# 上游换到 SynlenceLab 后全部 IP 规则出厂即带 no-resolve，补上数为 0，
# 改为按下限查总数。下限约为换源当日实测总数的八成。
MIN_IP_RULES = {"Apple": 11, "China": 12, "Global": 95, "WeChat": 61}


def fetch(url):
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (patch_lists)"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception as e:
            last = e
            if attempt < 2:
                time.sleep(2 ** (attempt + 1))
    fail(f"下载失败 {url}: {last}")


def load_manifest():
    path = os.path.join(BASE, "mirrors.txt")
    if not os.path.exists(path):
        fail("缺少 mirrors.txt")
    entries = []
    for raw in open(path, encoding="utf-8"):
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split()
        if len(parts) != 2:
            fail(f"mirrors.txt 行格式不对: {s!r}")
        entries.append((parts[0], parts[1]))
    if not entries:
        fail("mirrors.txt 是空的")
    if len({u for u, _ in entries}) != len(entries):
        fail("mirrors.txt 上游地址有重复")
    if len({p for _, p in entries}) != len(entries):
        fail("mirrors.txt 本地路径有重复")
    return entries


def build(url, local):
    body = fetch(url)
    if body.lstrip().startswith("<"):
        fail(f"{url} 返回的像是 HTML 错误页")
    lines = body.splitlines()
    if len(lines) < 3:
        fail(f"{url} 行数异常: {len(lines)}")
    out, patched, ip_total = [], 0, 0
    for raw in lines:
        s = raw.strip()
        if IP_LINE.match(s.lstrip("\ufeff")):
            ip_total += 1
            try:
                status = ip_rule_guard_status(s)
            except ValueError as e:
                fail(f"{url} 的 IP 规则语法异常: {e}")
            if status is False:
                if "#" in s:
                    fail(f"{url} 的 IP 规则无 no-resolve 且带行内注释，无法安全补丁: {s!r}")
                out.append(raw.rstrip() + ",no-resolve")
                patched += 1
            else:
                out.append(raw)
        else:
            out.append(raw)
    name = os.path.basename(local)
    stem = name[:-5] if name.endswith(".list") else name
    if stem in MIN_IP_RULES and ip_total < MIN_IP_RULES[stem]:
        fail(f"{name}: IP 规则只剩 {ip_total} 条（下限 {MIN_IP_RULES[stem]}），上游格式可能已变化")
    if len(out) != len(lines):
        fail(f"{name}: 行数变化 {len(lines)} -> {len(out)}")
    for a, b in zip(lines, out):
        if b != a and b != a.rstrip() + ",no-resolve":
            fail(f"{name}: 出现非预期改动: {a!r} -> {b!r}")
    for l in out:
        s = l.strip()
        if not s or s.startswith("#") or s.startswith("//"):
            continue
        try:
            status = ip_rule_guard_status(s)
        except ValueError as e:
            fail(f"{name}: 补后仍有语法异常的 IP 规则: {e}")
        if status is False:
            fail(f"{name}: 仍有 IP 规则无 no-resolve: {s!r}")
    path_desc = url[len("https://raw.githubusercontent.com/"):] if url.startswith("https://raw.githubusercontent.com/") else url
    header = (f"# Mirror of {path_desc}, content identical to upstream except ',no-resolve' "
              f"appended to IP rule lines lacking it (prevents local DNS resolution in "
              f"Shadowrocket). Auto-synced daily. Source: {url}")
    content = header + "\n" + "\n".join(out) + "\n"
    out_path = os.path.join(BASE, local)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    diff_note = ""
    if os.path.exists(out_path):
        prev = set(open(out_path, encoding="utf-8").read().splitlines())
        new = set(content.splitlines())
        added, removed = sorted(new - prev), sorted(prev - new)
        diff_note = f", diff +{len(added)}/-{len(removed)}"
        for tag, sample in (("+", added), ("-", removed)):
            for line in sample[:5]:
                diff_note += f"\n    {tag} {line[:120]}"
            if len(sample) > 5:
                diff_note += f"\n    {tag} ... 及另外 {len(sample) - 5} 条"
    atomic_write_text(out_path, content)
    print(f"OK: {name} {len(lines)} lines, patched {patched} -> {local}{diff_note}")


def main():
    for url, local in load_manifest():
        build(url, local)


if __name__ == "__main__":
    main()
