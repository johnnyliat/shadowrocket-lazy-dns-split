"""补集变化报告单元测试：手动规则重叠检查与报告文本生成。

手动规则重叠检查的结论口径冻结（与 v2rayN 交叉验证同义）：
冗余（上游已给相同判定）/ 与上游相反（手动规则特意翻转）/
上游无收录（只有手动规则在管）。覆盖判定只看有没有收录，不看规
则表顺序——同一域名同时被直连表与代理表收录时结论记为"上游两边
都收录"，上游实际判定由成品顺序决定，测试将其冻结为文档化行为。
报告文本必须确定：同一输入两次生成逐字节相同，不含时间戳。
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import compile_supplement as cs


def _cov(suffixes=(), exacts=(), keywords=()):
    cov = cs.Coverage()
    cov.suffixes.update(suffixes)
    cov.exacts.update(exacts)
    cov.keywords.update(keywords)
    return cov


def _covs(direct=None, proxy=None, ad=None, local=None,
          local_direct=None, local_proxy=None):
    return {"direct": direct or _cov(), "proxy": proxy or _cov(),
            "ad": ad or _cov(), "local": local or _cov(),
            "local_direct": local_direct or _cov(),
            "local_proxy": local_proxy or _cov()}


def _write_custom(text):
    fd, path = tempfile.mkstemp(suffix=".txt")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    return path


class TestRenderRuleLine(unittest.TestCase):
    def test_suffix_and_exact(self):
        self.assertEqual(cs.render_rule_line("suffix", "example.com"),
                         "DOMAIN-SUFFIX,example.com")
        self.assertEqual(cs.render_rule_line("exact", "a.example.com"),
                         "DOMAIN,a.example.com")

    def test_none_renders_raw(self):
        self.assertEqual(cs.render_rule_line(None, "IP-CIDR,1.2.3.0/24"),
                         "IP-CIDR,1.2.3.0/24")


class TestManualOverlapCheck(unittest.TestCase):
    def _check(self, custom_text, cov):
        path = _write_custom(custom_text)
        try:
            return cs.manual_overlap_check(path, cov)
        finally:
            os.unlink(path)

    def test_redundant_direct(self):
        rows = self._check("DOMAIN-SUFFIX,example.com,DIRECT\n",
                           _covs(direct=_cov(["example.com"])))
        self.assertEqual(rows, [("DOMAIN-SUFFIX,example.com,DIRECT", "后缀",
                                 "冗余", "上游直连已覆盖")])

    def test_redundant_proxy(self):
        rows = self._check("DOMAIN-SUFFIX,example.com,PROXY\n",
                           _covs(proxy=_cov(["example.com"])))
        self.assertEqual(rows, [("DOMAIN-SUFFIX,example.com,PROXY", "后缀",
                                 "冗余", "上游代理已覆盖")])

    def test_ip_cn_flip(self):
        # ip.cn 的真实情形：上游直连（.cn 兜底）覆盖，手动翻为代理。
        rows = self._check("DOMAIN-SUFFIX,ip.cn,PROXY\n",
                           _covs(direct=_cov(["cn"])))
        self.assertEqual(rows, [("DOMAIN-SUFFIX,ip.cn,PROXY", "后缀",
                                 "与上游相反", "上游走直连，手动翻为PROXY")])

    def test_flip_direct_over_proxy(self):
        rows = self._check("DOMAIN-SUFFIX,example.com,DIRECT\n",
                           _covs(proxy=_cov(["example.com"])))
        self.assertEqual(rows[0][2], "与上游相反")
        self.assertEqual(rows[0][3], "上游走代理，手动翻为DIRECT")

    def test_unrecorded(self):
        rows = self._check("DOMAIN-SUFFIX,hsbc.com,DIRECT\n", _covs())
        self.assertEqual(rows, [("DOMAIN-SUFFIX,hsbc.com,DIRECT", "后缀",
                                 "上游无收录", "只有手动规则在管")])

    def test_both_sides_recorded(self):
        rows = self._check("DOMAIN-SUFFIX,example.com,DIRECT\n",
                           _covs(direct=_cov(["example.com"]),
                                 proxy=_cov(["example.com"])))
        self.assertEqual(rows[0][2], "上游两边都收录")

    def test_ad_only(self):
        rows = self._check("DOMAIN-SUFFIX,ads.example,DIRECT\n",
                           _covs(ad=_cov(["ads.example"])))
        self.assertEqual(rows[0][2], "仅去广告覆盖")

    def test_local_only(self):
        rows = self._check("DOMAIN-SUFFIX,example.com,DIRECT\n",
                           _covs(local=_cov(["example.com"])))
        self.assertEqual(rows[0][2], "上游本地规则已覆盖")

    def test_local_direct_counts_as_direct(self):
        rows = self._check("DOMAIN-SUFFIX,example.com,DIRECT\n",
                           _covs(local_direct=_cov(["example.com"])))
        self.assertEqual(rows[0][2], "冗余")

    def test_keyword_in_direct_keywords(self):
        rows = self._check("DOMAIN-KEYWORD,example,DIRECT\n",
                           _covs(direct=_cov(keywords=["example"])))
        self.assertEqual(rows[0][1], "关键字")
        self.assertEqual(rows[0][2], "冗余")

    def test_keyword_suffix_does_not_cover(self):
        # 关键字不参与后缀覆盖比对：直连表有 example.com 后缀，
        # 不等于关键字 example 被覆盖。
        rows = self._check("DOMAIN-KEYWORD,example,DIRECT\n",
                           _covs(direct=_cov(["example.com"])))
        self.assertEqual(rows[0][2], "上游无收录")

    def test_ip_rule_out_of_scope(self):
        rows = self._check("IP-CIDR,1.2.3.0/24,DIRECT,no-resolve\n", _covs())
        self.assertEqual(rows, [("IP-CIDR,1.2.3.0/24,DIRECT,no-resolve", "IP",
                                 "不在检查内", "IP 规则不在域名覆盖检查内")])

    def test_exact_type_label(self):
        rows = self._check("DOMAIN,www.example.com,DIRECT\n", _covs())
        self.assertEqual(rows[0][1], "精确")

    def test_sorted_by_rule_text(self):
        rows = self._check(
            "DOMAIN-SUFFIX,zeta.example,DIRECT\n"
            "DOMAIN-SUFFIX,alpha.example,PROXY\n",
            _covs())
        self.assertEqual([r[0] for r in rows],
                         ["DOMAIN-SUFFIX,alpha.example,PROXY",
                          "DOMAIN-SUFFIX,zeta.example,DIRECT"])

    def test_missing_file_returns_empty(self):
        self.assertEqual(cs.manual_overlap_check("/nonexistent/custom.txt",
                                                 _covs()), [])

    def test_comments_and_blank_lines_skipped(self):
        rows = self._check("# 注释\n\nDOMAIN-SUFFIX,example.com,DIRECT\n",
                           _covs())
        self.assertEqual(len(rows), 1)


class TestBuildSupplementReport(unittest.TestCase):
    def _report(self, **kw):
        args = {"layer_a": [("suffix", "a.com")],
                "layer_p": [("suffix", "p.com")],
                "layer_ad": [("suffix", "ad.com")],
                "prev_a": {"DOMAIN-SUFFIX,a.com"},
                "prev_p": {"DOMAIN-SUFFIX,p.com"},
                "prev_ad": {"DOMAIN-SUFFIX,ad.com"},
                "lost": [],
                "manual_rows": []}
        args.update(kw)
        return cs.build_supplement_report(**args)

    def test_counts_and_no_change(self):
        text = self._report()
        self.assertIn("| SupplementA（直连补集） | 1 |", text)
        self.assertIn("| SupplementP（代理补集） | 1 |", text)
        self.assertIn("| SupplementAd（去广告补充） | 1 |", text)
        self.assertEqual(text.count("无变化。"), 3)
        self.assertIn("## 实质丢失（A 层被减条目中失去直连覆盖的）\n\n无。", text)
        self.assertIn("无手动规则。", text)

    def test_diff_lists_added_and_removed(self):
        text = self._report(
            layer_a=[("suffix", "a.com"), ("suffix", "new.com")],
            prev_a={"DOMAIN-SUFFIX,a.com", "DOMAIN-SUFFIX,old.com"})
        self.assertIn("变化：+1 / -1", text)
        self.assertIn("- DOMAIN-SUFFIX,new.com", text)
        self.assertIn("- DOMAIN-SUFFIX,old.com", text)

    def test_first_run_no_previous(self):
        text = self._report(prev_a=None, prev_p=None, prev_ad=None)
        self.assertEqual(text.count("上一版不存在（首轮），无对比。"), 3)

    def test_lost_entries_listed(self):
        text = self._report(
            layer_a=[],
            prev_a={"DOMAIN-SUFFIX,gone.com"},
            lost=[("suffix", "gone.com")])
        self.assertIn("- DOMAIN-SUFFIX,gone.com", text)
        self.assertNotIn("无。", text.split("## 实质丢失")[1].split("## 手动")[0])

    def test_unparseable_lost_line_rendered_raw(self):
        text = self._report(lost=[(None, "IP-CIDR,1.2.3.0/24")])
        self.assertIn("- IP-CIDR,1.2.3.0/24", text)

    def test_manual_rows_table_and_summary(self):
        rows = [("DOMAIN-SUFFIX,ip.cn,PROXY", "后缀", "与上游相反",
                 "上游走直连，手动翻为PROXY"),
                ("DOMAIN-SUFFIX,hsbc.com,DIRECT", "后缀", "上游无收录",
                 "只有手动规则在管")]
        text = self._report(manual_rows=rows)
        self.assertIn("合计 2 条：与上游相反 1 条、上游无收录 1 条。", text)
        self.assertIn("| `DOMAIN-SUFFIX,ip.cn,PROXY` | 后缀 | 与上游相反 |", text)

    def test_deterministic(self):
        kwargs = {"layer_a": [("suffix", "b.com"), ("suffix", "a.com")],
                  "prev_a": {"DOMAIN-SUFFIX,a.com", "DOMAIN-SUFFIX,c.com"},
                  "lost": [("suffix", "c.com")],
                  "manual_rows": [("DOMAIN-SUFFIX,x.com,DIRECT", "后缀",
                                   "上游无收录", "只有手动规则在管")]}
        self.assertEqual(self._report(**kwargs), self._report(**kwargs))

    def test_no_timestamp(self):
        text = self._report()
        for token in ["2026", "UTC", "北京时间"]:
            self.assertNotIn(token, text)


if __name__ == "__main__":
    unittest.main()
