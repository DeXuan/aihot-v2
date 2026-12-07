# -*- coding: utf-8 -*-
"""build_v2/render.py 纯函数单元测试（标准库 unittest，无 pytest 依赖）。

只覆盖无副作用函数，不建站点、不读写 /var/www、不联网：
  R. _rich_desc：markdown/HTML 粗体还原 <strong>、特殊字符转义、空值安全
  D. derive_day：从 URL 派生 YYYY-MM-DD，非法或缺失返回空串
  S. classify_source_type：来源名 → 来源类型，未知兜底 other

预期值均按 build_v2/render.py 现有实现（esc 先转义，再做粗体还原）；
若行为变化，应先确认是源码有意改动，再调整本文件。
"""
import os
import sys
import unittest

# 允许从 tests/ 目录被直接发现时仍能 import 仓库根目录下的 build_v2。
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import build_v2.render as render  # noqa: E402


class RichDescTests(unittest.TestCase):
    """R. _rich_desc：安全转义 + 粗体还原。"""

    def test_markdown_bold_becomes_strong(self):
        """R1：`**粗体**` 还原成 <strong>。"""
        self.assertEqual(render._rich_desc("**重点**"), "<strong>重点</strong>")
        self.assertEqual(
            render._rich_desc("前缀 **中间** 后缀"),
            "前缀 <strong>中间</strong> 后缀",
        )

    def test_html_bold_tag_becomes_strong(self):
        """R2：源码里的 `<b>粗体</b>`（转义后）也还原成 <strong>。"""
        self.assertEqual(render._rich_desc("<b>重点</b>"), "<strong>重点</strong>")

    def test_plain_text_untouched(self):
        """R3：无标记的纯文本原样返回。"""
        self.assertEqual(render._rich_desc("普通文本 123"), "普通文本 123")

    def test_special_chars_escaped(self):
        """R4：`& < > " '` 全部转义（esc 用 quote=True）。"""
        out = render._rich_desc('<a href="x">a & b</a>')
        self.assertNotIn("<a ", out)
        self.assertNotIn("</a>", out)
        self.assertIn("&lt;a href=&quot;x&quot;&gt;", out)
        self.assertIn("&amp;", out)

    def test_single_quote_escaped(self):
        """R5：单引号转义为 &#x27;（html.escape(quote=True) 的行为）。"""
        self.assertIn("&#x27;", render._rich_desc("it's"))

    def test_script_tag_never_emitted(self):
        """R6：即使写成 `**<script>**`，输出里也不得出现可执行的 <script>。"""
        out = render._rich_desc("**<script>alert(1)</script>**")
        self.assertNotIn("<script>", out)
        self.assertIn("&lt;script&gt;", out)

    def test_empty_and_none_are_safe(self):
        """R7：空串 / None 返回空串，不抛异常。"""
        self.assertEqual(render._rich_desc(""), "")
        self.assertEqual(render._rich_desc(None), "")

    def test_unclosed_or_multiline_bold_left_as_is(self):
        """R8：未闭合、跨行的 `**` 不匹配，保持字面量（仅转义）。"""
        self.assertEqual(render._rich_desc("**未闭合"), "**未闭合")
        self.assertEqual(render._rich_desc("**跨\n行**"), "**跨\n行**")


class DeriveDayTests(unittest.TestCase):
    """D. derive_day：URL → YYYY-MM-DD。"""

    def test_daily_page_file_url(self):
        """D1：日更文件名形态 /web/ai-news-daily-YYYYMMDD.html。"""
        self.assertEqual(
            render.derive_day("/web/ai-news-daily-20261129.html"), "2026-11-29"
        )

    def test_directory_url_with_date_prefix(self):
        """D2：目录形态 /web/YYYYMMDD-slug/。"""
        self.assertEqual(render.derive_day("/web/20260101-special/"), "2026-01-01")

    def test_absolute_url(self):
        """D3：绝对 URL 同样可派生（取第一段 8 位数字）。"""
        self.assertEqual(
            render.derive_day("https://example.com/web/x-20260228.html"),
            "2026-02-28",
        )

    def test_no_date_returns_empty(self):
        """D4：无日期 URL 返回空串。"""
        self.assertEqual(render.derive_day("/web/plain-page.html"), "")
        self.assertEqual(render.derive_day("/web/agora/"), "")

    def test_none_or_empty_returns_empty(self):
        """D5：None / 空串安全返回空串。"""
        self.assertEqual(render.derive_day(None), "")
        self.assertEqual(render.derive_day(""), "")

    def test_invalid_calendar_date_returns_empty(self):
        """D6：数字形态合法但日历非法（13 月、2 月 30 日、月日越界）返回空串。"""
        self.assertEqual(render.derive_day("/web/x-20261399.html"), "")
        self.assertEqual(render.derive_day("/web/x-20260230.html"), "")
        self.assertEqual(render.derive_day("/web/x-12345678.html"), "")


class ClassifySourceTypeTests(unittest.TestCase):
    """S. classify_source_type：来源名 → 类型。"""

    def test_wechat(self):
        """S1：公众号前缀 → wechat。"""
        self.assertEqual(render.classify_source_type("公众号：机器之心"), "wechat")
        self.assertEqual(render.classify_source_type("公众号XXX"), "wechat")

    def test_x_variants(self):
        """S2：`X：` / `x:` / 含 @ → x。"""
        self.assertEqual(render.classify_source_type("X：@karpathy"), "x")
        self.assertEqual(render.classify_source_type("x:@foo"), "x")
        self.assertEqual(render.classify_source_type("@someone"), "x")

    def test_rss_family(self):
        """S3：rss / 博客 / newsroom / 官网 → rss。"""
        for name in ("RSS 日报", "某某博客", "OpenAI Newsroom", "某某官网"):
            with self.subTest(name=name):
                self.assertEqual(render.classify_source_type(name), "rss")

    def test_forum_family(self):
        """S4：Hacker News / 论坛 / buzzing → forum。"""
        for name in ("Hacker News", "V2EX 论坛", "Buzzing"):
            with self.subTest(name=name):
                self.assertEqual(render.classify_source_type(name), "forum")

    def test_unknown_falls_back_to_other(self):
        """S5：未知来源、空串、None 统一兜底 other。"""
        self.assertEqual(render.classify_source_type("arXiv"), "other")
        self.assertEqual(render.classify_source_type(""), "other")
        self.assertEqual(render.classify_source_type(None), "other")


if __name__ == "__main__":
    unittest.main()