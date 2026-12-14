"""严格规则语法单元测试：no-resolve 精确判定与域名校验。

回归锚点：2026-11-13 外部审计复现的两种绕过写法（#no-resolve、
no-resolve-extra）必须判为无守卫；QX 表的组名第三字段（Apple/China/
Global/WeChat）必须接受，不得误杀。
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from build_common import (apply_patches, atomic_write_text,
                          effective_ruleset_policy, ip_rule_guard_status,
                          rewrite_ruleset_line, validate_domain_value)


class TestIpRuleGuardStatus(unittest.TestCase):
    def assert_status(self, line, expected):
        self.assertEqual(ip_rule_guard_status(line), expected, line)

    def test_audit_bypass_examples_are_unguarded(self):
        # 审计 F-01 的两个复现用例：子串判定会误放行，精确判定必须拦下
        self.assert_status("IP-CIDR,1.2.3.0/24,DIRECT,#no-resolve", False)
        self.assert_status("IP-CIDR,1.2.3.0/24,DIRECT,no-resolve-extra", False)
        self.assert_status("IP-CIDR,1.2.3.0/24,DIRECT,xno-resolve", False)

    def test_guarded_shapes(self):
        self.assert_status("IP-CIDR,1.2.3.0/24,DIRECT,no-resolve", True)
        self.assert_status("IP-CIDR,1.2.3.0/24,no-resolve", True)
        self.assert_status("IP-CIDR,1.2.3.0/24,Global,no-resolve", True)
        self.assert_status("IP-CIDR,1.2.3.0/24,Apple,no-resolve", True)
        self.assert_status("IP-CIDR,1.2.3.0/24,China,no-resolve", True)
        self.assert_status("IP-CIDR,1.2.3.0/24,WeChat,no-resolve", True)
        self.assert_status("IP-ASN,132203,WeChat,no-resolve", True)
        self.assert_status("IP-ASN,32934,no-resolve", True)
        self.assert_status("IP6-CIDR,2001:db8::/32,no-resolve", True)
        self.assert_status("IP-CIDR6,2001:db8::/32,no-resolve", True)
        self.assert_status("GEOIP,CN,DIRECT,no-resolve", True)
        self.assert_status("ip-cidr,1.2.3.0/24,direct,NO-RESOLVE", True)

    def test_unguarded_shapes(self):
        self.assert_status("IP-CIDR,1.2.3.0/24,DIRECT", False)
        self.assert_status("IP-CIDR,1.2.3.0/24,Global", False)
        self.assert_status("GEOIP,CN,DIRECT", False)

    def test_non_ip_lines(self):
        self.assertIsNone(ip_rule_guard_status("DOMAIN-SUFFIX,example.com,DIRECT"))
        self.assertIsNone(ip_rule_guard_status("RULE-SET,https://example.com/x.list,DIRECT"))
        self.assertIsNone(ip_rule_guard_status("# IP-CIDR,1.2.3.0/24,DIRECT"))
        self.assertIsNone(ip_rule_guard_status("// IP-CIDR,1.2.3.0/24,DIRECT"))
        self.assertIsNone(ip_rule_guard_status(""))
        self.assertIsNone(ip_rule_guard_status("USER-AGENT,IP-CIDR,DIRECT"))

    def test_logical_lines(self):
        self.assert_status(
            "AND,(IP-CIDR,1.2.3.0/24,no-resolve),(DOMAIN-SUFFIX,example.com),PROXY",
            True)
        self.assert_status(
            "AND,(IP-CIDR,1.2.3.0/24),(DOMAIN-SUFFIX,example.com),PROXY",
            False)
        # no-resolve 出现在域名值里不算 IP 条件的守卫（同组判定）
        self.assert_status(
            "AND,(DOMAIN,no-resolve.example.com),(IP-CIDR,1.2.3.0/24),PROXY",
            False)
        self.assertIsNone(
            ip_rule_guard_status("AND,(DOMAIN,example.com),(DOMAIN-SUFFIX,foo.com),PROXY"))

    def test_no_resolve_must_be_last(self):
        # 修饰符位置放错（写在策略之前）同样判为未守卫
        self.assert_status("IP-CIDR,1.2.3.0/24,no-resolve,DIRECT", False)
        self.assert_status("GEOIP,CN,no-resolve,DIRECT", False)
        self.assert_status(
            "AND,(IP-CIDR,1.2.3.0/24,no-resolve,DIRECT),(DST-PORT,443),PROXY",
            False)
        # 行尾多一个逗号仍算守卫（与既有 rstrip 容忍一致）
        self.assert_status("IP-CIDR,1.2.3.0/24,DIRECT,no-resolve,", True)

    def test_nested_logical_lines(self):
        # 嵌套组合：每个 IP 条件各自判定，一个未守卫则整行未守卫
        self.assert_status(
            "AND,(OR,(IP-CIDR,1.1.1.0/24,no-resolve),"
            "(IP-CIDR,2.2.2.0/24,no-resolve)),PROXY",
            True)
        self.assert_status(
            "AND,(OR,(IP-CIDR,1.1.1.0/24,no-resolve),"
            "(IP-CIDR,2.2.2.0/24)),PROXY",
            False)
        self.assert_status(
            "OR,(IP-CIDR,1.1.1.0/24,no-resolve),(IP-ASN,12345),PROXY",
            False)
        # 域名值里出现 IP 类型字样（无逗号）不算 IP 条件
        self.assertIsNone(
            ip_rule_guard_status(
                "AND,(DOMAIN,ip-cidr.example.com),(DST-PORT,443),PROXY"))

    def test_malformed_raises(self):
        for bad in [
            "IP-CIDR,999.1.1.0/24,DIRECT,no-resolve",
            "IP-CIDR,1.2.3.0/24,DIRECT,no-resolve,EXTRA",
            "IP-CIDR,1.2.3.0/24,DIRECT,no-resolve,no-resolve",
            "IP-ASN,abc,no-resolve",
            "IP-ASN,0,no-resolve",
            "GEOIP,CHN,DIRECT,no-resolve",
            "GEOIP,cn,DIRECT,no-resolve",
            "IP-CIDR,,DIRECT,no-resolve",
            "IP-CIDR,1.2.3.0/24,DI RECT,no-resolve",
            "AND,(IP-CIDR,1.2.3.0/24,no-resolve",
        ]:
            with self.assertRaises(ValueError, msg=bad):
                ip_rule_guard_status(bad)


class TestValidateDomainValue(unittest.TestCase):
    def test_valid(self):
        for v in ["example.com", "a.b.c.d", "x", "xn--fiqs8s", "a1-b2.example-1.com",
                  "a" * 63 + ".com", "1.2.3.4.example"]:
            self.assertTrue(validate_domain_value(v), v)

    def test_invalid(self):
        for v in ["", "EXAMPLE.COM", "exa_mple.com", "-example.com", "example-.com",
                  "example..com", ".example.com", "example.com.", "exa mple.com",
                  "example/com", "a" * 64 + ".com", "x" * 254,
                  "*.example.com", "example.com:8080"]:
            self.assertFalse(validate_domain_value(v), v)


class TestAtomicWriteText(unittest.TestCase):
    def test_write_and_replace(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "out.txt")
            atomic_write_text(path, "one\n")
            self.assertEqual(open(path, encoding="utf-8").read(), "one\n")
            atomic_write_text(path, "two\n")
            self.assertEqual(open(path, encoding="utf-8").read(), "two\n")
            leftovers = [n for n in os.listdir(d) if n.startswith(".tmp-")]
            self.assertEqual(leftovers, [])


class TestRulesetPolicyOverride(unittest.TestCase):
    UPSTREAM = ("https://raw.githubusercontent.com/SynlenceLab/SynlenceRule/"
                "main/Rules/Shadowrocket/SteamCN/SteamCN.list")
    MIRROR = ("https://raw.githubusercontent.com/johnnyliat/"
              "shadowrocket-lazy-dns-split/main/rules/SteamCN.list")

    def test_steamcn_rewritten_to_direct(self):
        self.assertEqual(
            rewrite_ruleset_line(f"RULE-SET,{self.UPSTREAM},PROXY",
                                 self.UPSTREAM, self.MIRROR),
            f"RULE-SET,{self.MIRROR},DIRECT")
        self.assertEqual(effective_ruleset_policy("rules/SteamCN.list", "PROXY"),
                         "DIRECT")

    def test_other_ruleset_policy_preserved(self):
        upstream = self.UPSTREAM.replace("SteamCN/SteamCN", "Steam/Steam")
        mirror = self.MIRROR.replace("SteamCN", "Steam")
        self.assertEqual(
            rewrite_ruleset_line(f"RULE-SET,{upstream},PROXY",
                                 upstream, mirror),
            f"RULE-SET,{mirror},PROXY")

    def _apply_fixture(self, ruleset_lines):
        mirrors = {self.UPSTREAM: self.MIRROR}
        lines = [
            "[General]",
            "dns-server = system",
            "fallback-dns-server = system",
            "ipv6 = true",
            "# allow-dns-all =",
            "tun-excluded-routes = 10.0.0.0/8",
            "skip-proxy = 10.0.0.0/8",
            "[Rule]",
        ] + ruleset_lines + ["GEOIP,CN,DIRECT", "FINAL,PROXY"]
        return apply_patches(lines, mirrors, "new")

    def test_apply_patches_rewrites_steamcn(self):
        out, _local, _hits = self._apply_fixture(
            [f"RULE-SET,{self.UPSTREAM},PROXY"])
        self.assertIn(f"RULE-SET,{self.MIRROR},DIRECT", out)

    def test_apply_patches_missing_or_duplicate_steamcn_fails(self):
        with self.assertRaises(SystemExit):
            self._apply_fixture([])
        line = f"RULE-SET,{self.UPSTREAM},PROXY"
        with self.assertRaises(SystemExit):
            self._apply_fixture([line, line])

    def test_malformed_ruleset_line_fails(self):
        for line in [f"RULE-SET,{self.UPSTREAM}",
                     f"RULE-SET,{self.UPSTREAM},PROXY,extra",
                     f"RULE-SET,{self.UPSTREAM},REJECT",
                     "RULE-SET,https://example.com/SteamCN.list,PROXY"]:
            with self.assertRaises(SystemExit, msg=line):
                rewrite_ruleset_line(line, self.UPSTREAM, self.MIRROR)


if __name__ == "__main__":
    unittest.main()
