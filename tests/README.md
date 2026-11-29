# `build_v2/ai_apps.py` 与 `build_v2/render.py` 单元测试

标准库 `unittest`，无第三方依赖（生产环境未装 pytest）。

## 运行

在仓库根目录执行：

```bash
python3 -m unittest discover -s tests -v
```

当前共 40 个用例（`test_ai_apps.py` 21 个 + `test_render.py` 19 个），全部通过。

## `test_render.py`（纯函数，无副作用）

| 用例组 | 覆盖 |
| --- | --- |
| `RichDescTests` | `_rich_desc`：`**粗体**` / `<b>` → `<strong>`、HTML 特殊字符转义、空值安全 |
| `DeriveDayTests` | `derive_day`：文件/目录/绝对 URL 两种以上形态、无日期与非法日历日期返回空串 |
| `ClassifySourceTypeTests` | `classify_source_type`：公众号/X/RSS/论坛已知来源 + 未知兜底 `other` |

预期值以 `build_v2/render.py` 现有实现为准；若函数行为改变，先确认源码意图再改测试。

## 隔离方式

- 每个用例在 `tempfile.mkdtemp()` 下建立独立的 `webroot/` 与 `state/`。
- `setUp` 临时替换模块常量 `ai_apps.WEB_ROOT`、`ai_apps._STATE_DIR`、`ai_apps._SEEN_PATH`，`tearDown` 恢复并删除临时目录。
- 不依赖 `/var/www/aihot-v2` 或 `/var/lib/aihot-v2` 真实存在，也不会向仓库外写盘（仅 tempfile 目录）。
- `_compute_new_urls` 的状态文件只落在临时 `state/` 内。

## 用例与不变量对照

| 用例 | 不变量 |
| --- | --- |
| `ComputeNewUrlsTests.test_first_seed_only_recent_urls_are_new` | A1 首次播种：仅 `_SEED_RECENT` 中的 URL 标新，存量不标新 |
| `ComputeNewUrlsTests.test_idempotent_two_calls` | A2 连续两次调用返回一致 |
| `ComputeNewUrlsTests.test_new_url_is_auto_registered` | A3 新增 URL 下次调用自动登记并标新 |
| `ComputeNewUrlsTests.test_expired_url_is_delisted` | A4 首见超过 `NEW_DAYS` 的 URL 自动摘牌 |
| `ComputeNewUrlsTests.test_corrupt_state_falls_back_to_first_run` | A5 状态文件非法 JSON 时降级为首次播种且不抛异常 |
| `ComputeNewUrlsTests.test_unwritable_state_dir_does_not_raise` | A6 状态目录不可写时不抛异常，仍返回合理结果 |
| `DataIntegrityTests.test_cat_en_and_cat_py_cover_all_category_names` | B7 `CAT_EN` / `CAT_PY` 键集合等于 `CATS` 名称集合 |
| `DataIntegrityTests.test_cat_short_covers_all_category_names` | B8 `CAT_SHORT` 覆盖全部 `CATS` 名称 |
| `DataIntegrityTests.test_cat_src_urls_are_site_absolute` | B9 `CAT_SRC` 的 URL 均以 `/web/` 开头 |
| `DataIntegrityTests.test_every_category_has_well_formed_apps` | B10 分类非空，条目为 3 元组且标记仅 `""` / `"不足"` / `"存疑"` |
| `DataIntegrityTests.test_urls_unique_within_each_category` | B11 同一分类内 URL 不重复 |
| `LivePathTests.test_directory_url_resolves_to_index_html` | C12 `/web/x/` → `<WEB_ROOT>/x/index.html` |
| `LivePathTests.test_file_url_resolves_directly` | C13 `/web/x.html` → `<WEB_ROOT>/x.html` |
| `LivePathTests.test_missing_paths_are_not_live` | C14 不存在路径（含空 URL）返回 `False` |
| `WriteJsonTests.test_required_top_level_structure` | D15 产物可解析且含约定顶层字段 |
| `WriteJsonTests.test_category_and_app_counts_match` | D16 `categories` 数量等于 `CATS`，逐类 apps 数量一致 |
| `WriteJsonTests.test_app_fields_live_and_new` | D17 每个 app 的 `live` 为 bool，`new` / `first_seen` 与 `new_map` 一致 |
| `RenderPageTests.test_key_interactive_elements_present` | E18 含 `<main`、`a.skip`、`id="find"`、`id="qnew"` |
| `RenderPageTests.test_no_unescaped_ampersand_in_markup` | E19 HTML 文本无裸 `&`（先移除 script/style，避免误判 JS 的 `&&`） |

## 关于 E19 的检查口径

`render_page()` 内联的 `FIND_JS` 和主题注入脚本里存在 JavaScript 的 `&&` 运算符。
这些是脚本代码而非 HTML 文本，因此 E19 会先移除 `<script>` / `<style>` 块，
再检查剩余标记中是否出现 `"& "`、`"&="` 或非实体的裸 `&`。

## 已知源码问题（未在测试中改源码）

`render_page()` 输出的模板只有 `<main id="content">`，没有对应的 `</main>`。
这不在任务要求的 E18 断言范围内（E18 只要求含 `<main`），因此测试保持通过；
建议维护者在 `ai_apps.py` 的 `<a class="totop">` 之后、`</div>` 之前补上闭合标签。
