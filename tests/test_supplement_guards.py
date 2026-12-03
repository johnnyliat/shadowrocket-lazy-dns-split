"""补集守卫单元测试：单标签策略、父子重叠报告、覆盖判定边界。

单标签策略冻结：已审核清单内保留、通用顶级域失败、清单外丢弃。
覆盖判定边界冻结（审计 F-02 的如实记录）：父规则覆盖子候选，子规则
不否决父候选——后者是已知算法边界，由成品顺序保护（代理表在补集前），
测试将其冻结为文档化行为，防止未来"修复"时误改语义。
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import compile_supplement as cs


class TestClassifySingleLabel(unittest.TestCase):
    def test_allowed_kept(self):
        for v in ["alibaba", "tmall", "icbc", "yun", "xn--fiqs8s"]:
            self.assertEqual(cs.classify_single_label(v), "keep", v)

    def test_danger_fails(self):
        for v in ["com", "net", "org", "edu", "gov", "arpa", "biz", "info"]:
            self.assertEqual(cs.classify_single_label(v), "fail", v)

    def test_unknown_dropped(self):
        for v in ["example", "newbrand", "xn--newtld123"]:
            self.assertEqual(cs.classify_single_label(v), "drop", v)

    def test_allowlist_size(self):
        # 清单规模冻结：增减须经人工审核（改动此处即改动策略）
        self.assertEqual(len(cs.ALLOWED_SINGLE_LABELS), 44)


class TestDescendantReport(unittest.TestCase):
    def test_reports_proxy_children_under_direct_parent(self):
        entries = [("suffix", "example.com"), ("suffix", "other.org"),
                   ("exact", "solo.net")]
        hits = cs.descendant_report(entries, {"sub.example.com", "deep.sub.example.com"},
                                    {"api.example.com"})
        self.assertEqual(set(hits), {"example.com"})
        self.assertEqual(sorted(hits["example.com"]),
                         ["api.example.com", "deep.sub.example.com", "sub.example.com"])

    def test_parent_and_equal_do_not_report(self):
        entries = [("suffix", "sub.example.com")]
        hits = cs.descendant_report(entries, {"example.com"}, {"sub.example.com"})
        self.assertEqual(hits, {})

    def test_exact_entries_never_parents(self):
        entries = [("exact", "example.com")]
        hits = cs.descendant_report(entries, {"sub.example.com"}, set())
        self.assertEqual(hits, {})


class TestCoversCandidateBoundary(unittest.TestCase):
    def test_parent_suffix_covers_child(self):
        cov = cs.Coverage()
        cov.suffixes.add("example.com")
        self.assertTrue(cov.covers_candidate("suffix", "sub.example.com"))
        self.assertTrue(cov.covers_candidate("exact", "sub.example.com"))

    def test_child_does_not_block_parent(self):
        # 已知边界（F-02）：代理子域不否决父域直连候选；顺序保护兜底。
        cov = cs.Coverage()
        cov.suffixes.add("sub.example.com")
        cov.exacts.add("api.example.com")
        self.assertFalse(cov.covers_candidate("suffix", "example.com"))

    def test_keyword_covers(self):
        cov = cs.Coverage()
        cov.keywords.add("example")
        self.assertTrue(cov.covers_candidate("suffix", "myexample.com"))

    def test_exact_does_not_cover_suffix(self):
        cov = cs.Coverage()
        cov.exacts.add("example.com")
        self.assertFalse(cov.covers_candidate("suffix", "example.com"))


class TestReadPreviousEntries(unittest.TestCase):
    def test_missing_returns_none(self):
        self.assertIsNone(cs.read_previous_entries("/nonexistent/SupplementA.list"))


class TestCollapse(unittest.TestCase):
    def test_child_suffix_removed(self):
        entries = [("suffix", "example.com"), ("suffix", "sub.example.com")]
        self.assertEqual(cs.collapse(entries), [("suffix", "example.com")])

    def test_exact_covered_by_suffix_removed(self):
        entries = [("suffix", "example.com"), ("exact", "a.example.com")]
        self.assertEqual(cs.collapse(entries), [("suffix", "example.com")])

    def test_exact_same_value_as_suffix_removed(self):
        entries = [("suffix", "example.com"), ("exact", "example.com")]
        self.assertEqual(cs.collapse(entries), [("suffix", "example.com")])

    def test_siblings_and_reverse_kept(self):
        entries = [("suffix", "a.com"), ("suffix", "b.com"),
                   ("exact", "example.com"), ("suffix", "sub.example.com")]
        self.assertEqual(cs.collapse(entries), sorted(set(entries)))

    def test_duplicates_and_empty(self):
        self.assertEqual(cs.collapse([("suffix", "a.com"), ("suffix", "a.com")]),
                         [("suffix", "a.com")])
        self.assertEqual(cs.collapse([]), [])

    def test_multi_level_and_idempotent(self):
        entries = [("suffix", "x.y.example.com"), ("suffix", "y.example.com"),
                   ("suffix", "example.com"), ("exact", "z.example.com")]
        once = cs.collapse(entries)
        self.assertEqual(once, [("suffix", "example.com")])
        self.assertEqual(cs.collapse(once), once)


class TestContradictionReport(unittest.TestCase):
    def _cov(self, suffixes=(), exacts=()):
        cov = cs.Coverage()
        cov.suffixes.update(suffixes)
        cov.exacts.update(exacts)
        return cov

    def test_full_contradiction(self):
        direct = self._cov(["example.com"])
        full, partial = cs.contradiction_report(
            [("suffix", "example.com", "GFWList")], direct,
            self._cov(), self._cov())
        self.assertEqual(full, [("suffix", "example.com", "GFWList", "example.com")])
        self.assertEqual(partial, [])

    def test_child_of_direct_parent_reported_with_parent(self):
        direct = self._cov(["example.com"])
        full, _ = cs.contradiction_report(
            [("suffix", "sub.example.com", "ACL4SSR")], direct,
            self._cov(), self._cov())
        self.assertEqual(full, [("suffix", "sub.example.com", "ACL4SSR", "example.com")])

    def test_proxy_or_manual_coverage_excluded(self):
        direct = self._cov(["example.com"])
        proxy_side = self._cov(["example.com"])
        full, partial = cs.contradiction_report(
            [("suffix", "example.com", "GFWList")], direct,
            proxy_side, self._cov())
        self.assertEqual((full, partial), ([], []))
        manual = self._cov(["example.com"])
        full, partial = cs.contradiction_report(
            [("suffix", "example.com", "GFWList")], direct,
            self._cov(), manual)
        self.assertEqual((full, partial), ([], []))

    def test_partial_when_proxy_child_exists(self):
        direct = self._cov(["example.com"])
        proxy_side = self._cov(["sub.example.com"])
        full, partial = cs.contradiction_report(
            [("suffix", "example.com", "GFWList")], direct,
            proxy_side, self._cov())
        self.assertEqual(full, [])
        self.assertEqual(partial, [("suffix", "example.com", "GFWList", "example.com")])

    def test_bare_tld_skipped_and_duplicates_merged(self):
        direct = self._cov(["example.com"])
        full, partial = cs.contradiction_report(
            [("suffix", "hk", "GFWList"),
             ("suffix", "example.com", "ACL4SSR"),
             ("suffix", "example.com", "GFWList")],
            direct, self._cov(), self._cov())
        self.assertEqual(full, [("suffix", "example.com", "ACL4SSR", "example.com")])
        self.assertEqual(partial, [])

    def test_exact_entry_covered_by_direct_suffix(self):
        direct = self._cov(["example.com"])
        full, _ = cs.contradiction_report(
            [("exact", "a.example.com", "ACL4SSR")], direct,
            self._cov(), self._cov())
        self.assertEqual(full, [("exact", "a.example.com", "ACL4SSR", "example.com")])


class TestParseSupplementLine(unittest.TestCase):
    def test_suffix_and_exact(self):
        self.assertEqual(cs.parse_supplement_line("DOMAIN-SUFFIX,example.com"),
                         ("suffix", "example.com"))
        self.assertEqual(cs.parse_supplement_line("DOMAIN,example.com"),
                         ("exact", "example.com"))

    def test_case_and_whitespace(self):
        self.assertEqual(cs.parse_supplement_line("domain-suffix, Example.COM "),
                         ("suffix", "example.com"))

    def test_unparseable(self):
        self.assertEqual(cs.parse_supplement_line("IP-CIDR,1.2.3.0/24"), (None, None))
        self.assertEqual(cs.parse_supplement_line("DOMAIN-SUFFIX,"), (None, None))
        self.assertEqual(cs.parse_supplement_line("garbage"), (None, None))


class TestUncoveredRemovals(unittest.TestCase):
    def _cov(self, suffixes=(), exacts=(), keywords=()):
        cov = cs.Coverage()
        cov.suffixes.update(suffixes)
        cov.exacts.update(exacts)
        cov.keywords.update(keywords)
        return cov

    def test_removed_covered_by_parent_suffix_is_kept(self):
        # 换源场景的缩影：旧补集条目被新版 China 表的父后缀承接。
        prev = {"DOMAIN-SUFFIX,sub.example.com", "DOMAIN-SUFFIX,other.org"}
        new = {"DOMAIN-SUFFIX,other.org"}
        direct = self._cov(["example.com"])
        self.assertEqual(cs.uncovered_removals(prev, new, [direct]), [])

    def test_removed_covered_by_exact_or_keyword_is_kept(self):
        prev = {"DOMAIN,a.example.com", "DOMAIN,myexample.net"}
        new = set()
        direct = self._cov(exacts=["a.example.com"], keywords=["example"])
        self.assertEqual(cs.uncovered_removals(prev, new, [direct]), [])

    def test_removed_covered_by_second_coverage_is_kept(self):
        prev = {"DOMAIN-SUFFIX,bank.example"}
        new = set()
        direct = self._cov()
        manual = self._cov(["bank.example"])
        self.assertEqual(cs.uncovered_removals(prev, new, [direct, manual]), [])

    def test_truly_lost_entry_reported(self):
        prev = {"DOMAIN-SUFFIX,gone.example", "DOMAIN-SUFFIX,kept.example"}
        new = {"DOMAIN-SUFFIX,kept.example"}
        direct = self._cov(["kept.example"])
        self.assertEqual(cs.uncovered_removals(prev, new, [direct]),
                         [("suffix", "gone.example")])

    def test_no_removals_is_empty(self):
        prev = {"DOMAIN-SUFFIX,a.com"}
        new = {"DOMAIN-SUFFIX,a.com", "DOMAIN-SUFFIX,b.com"}
        self.assertEqual(cs.uncovered_removals(prev, new, [self._cov()]), [])

    def test_unparseable_old_line_counts_as_lost(self):
        prev = {"DOMAIN-SUFFIX,a.com", "IP-CIDR,1.2.3.0/24"}
        new = {"DOMAIN-SUFFIX,a.com"}
        lost = cs.uncovered_removals(prev, new, [self._cov(["a.com"])])
        self.assertEqual(len(lost), 1)
        self.assertEqual(lost[0][0], None)


if __name__ == "__main__":
    unittest.main()
