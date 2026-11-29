# -*- coding: utf-8 -*-
"""build_v2/ai_apps.py 的单元测试（标准库 unittest，无 pytest 依赖）。

覆盖四组不变量：
  A. 状态机 _compute_new_urls（播种 / 幂等 / 自动登记 / 过期摘牌 / 损坏与不可写降级）
  B. 分类数据完整性（检索键、短名、出处、条目形状、类内 URL 唯一）
  C. _live 站内路径解析
  D. write_json 导出结构
  E. render_page 关键交互元素与 HTML 转义

隔离方式：每个用例用 tempfile.mkdtemp() 建独立目录，并临时代替模块级
WEB_ROOT / _STATE_DIR / _SEEN_PATH，绝不读写 /var/www/aihot-v2 或 /var/lib/aihot-v2。
"""
import datetime
import json
import os
import re
import shutil
import sys
import tempfile
import unittest

# 允许从 tests/ 目录被直接发现时仍能 import 仓库根目录下的 build_v2。
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import build_v2.ai_apps as ai_apps  # noqa: E402


class _TempEnvTestCase(unittest.TestCase):
    """为每个用例建立独立的 WEB_ROOT 与状态目录，结束后恢复模块常量。"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="aihot-ai-apps-test-")
        self.web_root = os.path.join(self.tmpdir, "webroot")
        os.makedirs(self.web_root)
        self.state_dir = os.path.join(self.tmpdir, "state")
        self.seen_path = os.path.join(self.state_dir, "ai-apps-seen.json")
        self._orig = (ai_apps.WEB_ROOT, ai_apps._STATE_DIR, ai_apps._SEEN_PATH)
        ai_apps.WEB_ROOT = self.web_root
        ai_apps._STATE_DIR = self.state_dir
        ai_apps._SEEN_PATH = self.seen_path

    def tearDown(self):
        ai_apps.WEB_ROOT, ai_apps._STATE_DIR, ai_apps._SEEN_PATH = self._orig
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _cats(self, urls):
        """构造只含 URL 的最小 cats 结构，供状态机测试使用。"""
        return [{
            "name": "测试分类",
            "basis": "",
            "note": "",
            "apps": [("应用%d" % i, u, "") for i, u in enumerate(urls)],
        }]

    def _write_state(self, mapping):
        os.makedirs(self.state_dir, exist_ok=True)
        with open(self.seen_path, "w", encoding="utf-8") as f:
            json.dump(mapping, f, ensure_ascii=False)

    def _write_raw_state(self, text):
        os.makedirs(self.state_dir, exist_ok=True)
        with open(self.seen_path, "w", encoding="utf-8") as f:
            f.write(text)


class ComputeNewUrlsTests(_TempEnvTestCase):
    """A. 状态机 _compute_new_urls。"""

    def test_first_seed_only_recent_urls_are_new(self):
        """A1：状态文件不存在时，_SEED_RECENT 的 URL 标新，普通存量 URL 不标新。"""
        recent = sorted(ai_apps._SEED_RECENT)
        ordinary = "/web/ordinary.html"
        result = ai_apps._compute_new_urls(self._cats(recent + [ordinary]))
        for url in recent:
            with self.subTest(url=url):
                self.assertIn(url, result)
        self.assertNotIn(ordinary, result)
        with open(self.seen_path, encoding="utf-8") as f:
            state = json.load(f)
        self.assertEqual(state[ordinary], ai_apps._SEED_OLD)

    def test_idempotent_two_calls(self):
        """A2：对同一批 cats 连续调用两次，返回字典完全一致。"""
        cats = self._cats(["/web/a.html", "/web/b.html"])
        first = ai_apps._compute_new_urls(cats)
        second = ai_apps._compute_new_urls(cats)
        self.assertEqual(first, second)

    def test_new_url_is_auto_registered(self):
        """A3：状态文件已存在后新增的 URL，下次调用自动入册并进入新集合。"""
        cats = self._cats(["/web/a.html"])
        ai_apps._compute_new_urls(cats)  # 第一次把 /web/a.html 作为存量播种
        cats[0]["apps"].append(("新应用", "/web/b.html", ""))
        result = ai_apps._compute_new_urls(cats)
        self.assertIn("/web/b.html", result)
        self.assertEqual(result["/web/b.html"], datetime.date.today().isoformat())
        self.assertNotIn("/web/a.html", result)

    def test_expired_url_is_delisted(self):
        """A4：首见日期为 100 天前的 URL 超过 NEW_DAYS，不再进入新集合。"""
        old = (datetime.date.today() - datetime.timedelta(days=100)).isoformat()
        recent = datetime.date.today().isoformat()
        self._write_state({"/web/old.html": old, "/web/recent.html": recent})
        result = ai_apps._compute_new_urls(self._cats(["/web/old.html"]))
        self.assertNotIn("/web/old.html", result)
        self.assertIn("/web/recent.html", result)

    def test_state_with_null_date_does_not_crash(self):
        """A7：合法 JSON 但日期值为 null 时不得 TypeError（schema 降级）。

        回归：2026-11-18 审核发现 {"url": null} 会让
        `d >= cutoff` 抛 TypeError，整轮构建失败。
        """
        import build_v2.ai_apps as m
        os.makedirs(os.path.dirname(self.seen_path), exist_ok=True)
        with open(self.seen_path, "w", encoding="utf-8") as f:
            json.dump({"/web/broken.html": None}, f)
        result = m._compute_new_urls(self._cats(["/web/broken.html"]))
        # 非法条目被过滤 → 视为首次见到，按播种规则记 _SEED_OLD，不标「新」
        self.assertNotIn("/web/broken.html", result)

    def test_corrupt_state_falls_back_to_first_run(self):
        """A5：状态文件为非法 JSON 时不抛异常，按首次播种处理并重建状态文件。"""
        self._write_raw_state("{not valid json")
        recent = sorted(ai_apps._SEED_RECENT)[0]
        ordinary = "/web/ordinary.html"
        result = ai_apps._compute_new_urls(self._cats([recent, ordinary]))
        self.assertIn(recent, result)
        self.assertNotIn(ordinary, result)
        with open(self.seen_path, encoding="utf-8") as f:
            state = json.load(f)  # 损坏文件应已被重建为合法 JSON
        self.assertEqual(state[ordinary], ai_apps._SEED_OLD)

    def test_unwritable_state_dir_does_not_raise(self):
        """A6：状态目录不可写时不抛异常，仍返回合理的新集合（内存态降级）。"""
        blocker = os.path.join(self.tmpdir, "state-is-a-file")
        with open(blocker, "w", encoding="utf-8") as f:
            f.write("not a directory")
        ai_apps._STATE_DIR = blocker
        ai_apps._SEEN_PATH = os.path.join(blocker, "ai-apps-seen.json")
        recent = sorted(ai_apps._SEED_RECENT)[0]
        result = ai_apps._compute_new_urls(
            self._cats([recent, "/web/ordinary.html"]))
        self.assertIn(recent, result)
        self.assertNotIn("/web/ordinary.html", result)
        self.assertTrue(os.path.isfile(blocker))


class DataIntegrityTests(unittest.TestCase):
    """B. 分类数据完整性。"""

    def test_cat_en_and_cat_py_cover_all_category_names(self):
        """B7：CAT_EN 与 CAT_PY 的键集合都等于 CATS 的分类名集合。"""
        names = {c["name"] for c in ai_apps.CATS}
        self.assertEqual(set(ai_apps.CAT_EN), names)
        self.assertEqual(set(ai_apps.CAT_PY), names)

    def test_cat_short_covers_all_category_names(self):
        """B8：CAT_SHORT 覆盖全部 CATS 分类名，导航短名不缺项。"""
        names = {c["name"] for c in ai_apps.CATS}
        missing = names - set(ai_apps.CAT_SHORT)
        self.assertEqual(missing, set())

    def test_cat_src_urls_are_site_absolute(self):
        """B9：CAT_SRC 里每个出处 URL 都以 /web/ 开头，避免站外或相对路径。"""
        for name, (url, _title) in ai_apps.CAT_SRC.items():
            with self.subTest(cat=name):
                self.assertTrue(url.startswith("/web/"), url)

    def test_every_category_has_well_formed_apps(self):
        """B10：每个分类 apps 非空，条目为 3 元组且第三项只能是 ""/"不足"/"存疑"。"""
        for cat in ai_apps.CATS:
            with self.subTest(cat=cat["name"]):
                self.assertTrue(cat["apps"])
                for app in cat["apps"]:
                    self.assertEqual(len(app), 3)
                    self.assertIn(app[2], ("", "不足", "存疑"))

    def test_urls_unique_within_each_category(self):
        """B11：同一 URL 不在同一分类内重复出现。"""
        for cat in ai_apps.CATS:
            urls = [u for (_n, u, _f) in cat["apps"] if u]
            with self.subTest(cat=cat["name"]):
                self.assertEqual(len(urls), len(set(urls)))


class LivePathTests(_TempEnvTestCase):
    """C. _live 站内路径解析。"""

    def test_directory_url_resolves_to_index_html(self):
        """C12：/web/x/ 解析为 <WEB_ROOT>/x/index.html。"""
        os.makedirs(os.path.join(self.web_root, "x"))
        with open(os.path.join(self.web_root, "x", "index.html"),
                  "w", encoding="utf-8") as f:
            f.write("ok")
        self.assertTrue(ai_apps._live("/web/x/"))

    def test_file_url_resolves_directly(self):
        """C13：/web/x.html 解析为 <WEB_ROOT>/x.html。"""
        with open(os.path.join(self.web_root, "x.html"),
                  "w", encoding="utf-8") as f:
            f.write("ok")
        self.assertTrue(ai_apps._live("/web/x.html"))

    def test_missing_paths_are_not_live(self):
        """C14：不存在的路径返回 False（含目录缺 index.html 与空 URL）。"""
        os.makedirs(os.path.join(self.web_root, "empty"))
        self.assertFalse(ai_apps._live("/web/empty/"))
        self.assertFalse(ai_apps._live("/web/nope/"))
        self.assertFalse(ai_apps._live("/web/nope.html"))
        self.assertFalse(ai_apps._live(""))
        self.assertFalse(ai_apps._live(None))


class WriteJsonTests(_TempEnvTestCase):
    """D. write_json 导出结构。"""

    def test_required_top_level_structure(self):
        """D15：write_json 产物可被 json 解析，且含约定的顶层字段。"""
        out = os.path.join(self.tmpdir, "out")
        path, count, size = ai_apps.write_json(
            out, cats=ai_apps.CATS, new_map={})
        self.assertEqual(path, os.path.join(out, "data", "ai-apps.json"))
        self.assertTrue(os.path.isfile(path))
        self.assertGreater(size, 0)
        self.assertEqual(count, len(ai_apps.CATS))
        with open(path, encoding="utf-8") as f:
            payload = json.load(f)
        for key in ("categories", "shells", "aliases", "disambiguation_same",
                    "conflicts", "new_window_days"):
            self.assertIn(key, payload)
        self.assertEqual(payload["new_window_days"], ai_apps.NEW_DAYS)

    def test_category_and_app_counts_match(self):
        """D16：categories 长度等于 CATS 长度，每类 apps 数量与源数据一致。"""
        out = os.path.join(self.tmpdir, "out")
        ai_apps.write_json(out, cats=ai_apps.CATS, new_map={})
        with open(os.path.join(out, "data", "ai-apps.json"),
                  encoding="utf-8") as f:
            payload = json.load(f)
        self.assertEqual(len(payload["categories"]), len(ai_apps.CATS))
        for source, exported in zip(ai_apps.CATS, payload["categories"]):
            with self.subTest(cat=source["name"]):
                self.assertEqual(exported["name"], source["name"])
                self.assertEqual(len(exported["apps"]), len(source["apps"]))

    def test_app_fields_live_and_new(self):
        """D17：每个 app 的 live 为 bool，new 与 new_map 一致，first_seen 同步。"""
        with open(os.path.join(self.web_root, "a.html"),
                  "w", encoding="utf-8") as f:
            f.write("ok")
        cats = [{
            "name": "测试分类",
            "basis": "测试依据",
            "note": "测试说明",
            "apps": [("可直达", "/web/a.html", ""), ("仅提及", None, "不足")],
        }]
        new_map = {"/web/a.html": "2026-11-18"}
        out = os.path.join(self.tmpdir, "out")
        ai_apps.write_json(out, cats=cats, new_map=new_map)
        with open(os.path.join(out, "data", "ai-apps.json"),
                  encoding="utf-8") as f:
            payload = json.load(f)
        live_app, plain_app = payload["categories"][0]["apps"]
        for app in (live_app, plain_app):
            self.assertIsInstance(app["live"], bool)
            self.assertIsInstance(app["new"], bool)
        self.assertTrue(live_app["live"])
        self.assertTrue(live_app["new"])
        self.assertEqual(live_app["first_seen"], new_map["/web/a.html"])
        self.assertFalse(plain_app["live"])
        self.assertFalse(plain_app["new"])
        self.assertIsNone(plain_app["first_seen"])
        self.assertEqual(plain_app["flag"], "不足")


class RenderPageTests(_TempEnvTestCase):
    """E. render_page 渲染结果。"""

    def test_key_interactive_elements_present(self):
        """E18：页面含 <main、跳转链接、搜索框与「只看新增」开关等关键交互元素。"""
        html = ai_apps.render_page()
        self.assertIn("<main", html)
        self.assertIn('<a class="skip"', html)
        self.assertIn('id="find"', html)
        self.assertIn('id="qnew"', html)

    def test_no_unescaped_ampersand_in_markup(self):
        """E19：HTML 文本中无裸 &；先移除 script/style，避免把 JS 的 && 误判为 HTML。"""
        html = ai_apps.render_page()
        markup = re.sub(r"<script\b[^>]*>.*?</script>", "", html,
                        flags=re.S | re.I)
        markup = re.sub(r"<style\b[^>]*>.*?</style>", "", markup,
                        flags=re.S | re.I)
        self.assertNotIn("& ", markup)
        self.assertNotIn("&=", markup)
        leftover = re.findall(
            r"&(?!(?:amp|lt|gt|quot|apos|nbsp|#\d+|#x[0-9a-fA-F]+);)", markup)
        self.assertEqual(leftover, [], "存在未转义的 & 字符")

    def test_main_element_is_closed(self):
        """E20：<main> 必须闭合（回归：2026-11-18 审核发现只有开标签）。

        未闭合时浏览器容错自动收尾，但页脚与脚本会落进 main 内，
        跳转链接目标与页面语义都会错位。
        """
        html = ai_apps.render_page()
        self.assertEqual(html.count("<main"), 1, "<main> 应恰好 1 个")
        self.assertIn("</main>", html, "<main> 缺少闭合标签")
        # 闭合必须在页面脚本之前（FIND_JS 位于 </div> 之后，若 main 未闭合，
        # 脚本会落进 main 内）
        self.assertLess(html.index("</main>"), html.index("ai-apps-find"))


if __name__ == "__main__":
    unittest.main()
