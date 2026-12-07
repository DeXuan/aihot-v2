# _shells/ —— DIY 聚合壳源码与配套补丁

收编 `251bd66` 误删入口导致的 11 个零入口孤岛子应用的完整过程记录。

## 三个壳

| 壳 | 标题 | tab | 收编的子应用 |
|---|---|---|---|
| `inquiry/` | 假设检验场 INQUIRY | 3 | PROBE 探针 / TRIAL 试 / HERESY 异端 |
| `audit/` | 人生审计台 AUDIT | 4 | FRICTION 摩擦 / DRIFT 漂 / PACTS 协定 / HALO 光环 |
| `chronicle/` | 叙事编年 CHRONICLE | 4 | SAGA 传 / FOSSIL 化石 / IDIOM 语纹 / PROXY 替 |

骨架与既有 7 壳（ledger / budget / calibration / gravity / shengling / simulation /
governance）同构：单页多 tab iframe、`KEY='<name>.shell.v1'`、`APPS` + `URLS`、
`ensureIframe` 懒加载、`hideLoaders` 6 秒兜底、hash 深链、`storeGet/storeSet`、
方向键循环导航、skip-link。

## 落地三件套（缺一不可）

1. **壳源码** —— 本目录 `*/index.html`
2. **nginx location** —— `/etc/nginx/conf.d/aihot-v2.conf`，3 壳 + 11 子应用共 14 条
   （⚠ 该文件**不在 git 仓库内**，改动无版本控制，务必先 `cp` 备份）
3. **render.py 三处** —— `APP_ICONS` 图标 + `DIY_APP_CATS` 分类 + `DIY_ARTICLES` 卡片

## 脚本清单

| 脚本 | 用途 |
|---|---|
| `patch_nginx.py` | 补 14 条 location，幂等（已存在则 skip），锚点在 `location ^~ /web/ledger/` 之前 |
| `patch_render.py` | 插 3 个图标 + 3 张卡片 |
| `patch_cats_literal.py` | 插 3 个 url 到 `DIY_APP_CATS` **字面量** |
| `patch_classify.py` | 同步写 `diy_classify.json`（仅保持一致，不改它构建也生效——见下） |
| `dryrun_assert.py` | 构建前导入模块预演硬断言，避免白跑几分钟 |
| `verify_patch.py` | 校验三处是否都插进去了 |
| `verify_cards.py` | 校验卡片实际渲染 |
| `verify_orphan_zero.py` | 三条件判可达性，输出孤岛数 |
| `e2e_shells.mjs` | 逐 tab 点击后实测 iframe 内容（87 断言） |
| `precommit_check.py` | 提交前一站式校验（语法 + 断言预演 + md5） |

## 🔴 六个必踩的坑

1. **`diy_classify.json` 是失效的「唯一源」**。`render.py:818` 注释写「数据唯一源：
   build_v2/diy_classify.json（改动请改该文件后重跑补丁）」，但**代码从不读取该 json**，
   `render_diy_all()` 直接遍历 `DIY_APP_CATS` 字面量；那个「补丁」脚本也不存在。
   → 只改 json **不生效**（本轮先踩了一次），必须改字面量，再用 `patch_classify.py`
   同步回写 json 保持副本一致。

2. **构建硬断言** `render.py:583`：`assert cat_urls == {a["url"] for a in primary}`，
   其中 `primary = [a for a in apps if a["url"] not in DIY_APP_MERGES]`。
   → 新壳必须**同时**进 `DIY_ARTICLES`(chip="AI 应用") 和 `DIY_APP_CATS`，
   且**绝不能**进 `DIY_APP_MERGES`。

3. **nginx 前缀必须 `^~`**。正则 location 里 `alias` + `try_files $uri` 会把整条 URI
   拼上去 → 404。

4. **`add_header` 一票否决继承**。location 内一旦出现 `add_header`，就**不再继承**
   server 级那组，六条安全头必须逐条重写。

5. **`frame-ancestors` 必须放宽到 `'self'`**。server 级是 `'none'`，子应用要能被壳
   内嵌就必须在独立 location 里放宽。缺它的表现极具误导：**HTTP 200、响应头全对、
   DOM 完整，用户看到一片空白**（`ERR_BLOCKED_BY_RESPONSE`）。

6. **9006 端口验证必须显式写 `https://127.0.0.1:9006/...`**。`aihot-daily.conf`(9004)
   与 `aihot-v2.conf`(9006) 声明同一 `server_name`，nginx 只采纳先加载者并报
   `conflicting server name ... ignored`。默认 443 会落到 9004 的 server → 测出来
   只有 3/6 头，误判补丁「没生效」。

## 验证基线

```
CHROME_BIN=/usr/bin/google-chrome node _qa/e2e_shells.mjs   # 87/87
python3 _metro3d/_shells/verify_orphan_zero.py              # 孤岛数 0
python3 _metro3d/_shells/precommit_check.py                 # 提交前全绿
```

iframe 内容判据 `contentDocument.body.innerHTML.length > 500`，实测 50510~164179 字符。
⚠ 必须**先逐 tab 点击激活**：懒加载 tab 未激活时 iframe 只有 `data-src` 无 `src`，
`contentDocument` 是 `about:blank` → 长度 0 → 假失败。
