# 依赖可复现说明（aihot-v2）

> **目的**：让任何人或任何一台新主机，能依据仓库内容 + 上游产物，用确定版本复现生产构建。
> **范围**：Python 构建链与运维脚本。不含上游站点（`/var/www/aihot-daily`）、nginx 证书、PostgreSQL 数据本身。
> **基线核验**：2026-11-18，生产主机 `root@<YOUR_TAILSCALE_IP_A>`（hostname `<CLOUD_VM>`）；
> 本文件与仓库根 `requirements.txt` 是该仓库**唯一的依赖声明**（此前无任何 requirements / pyproject / setup.py）。

---

## 一、环境矩阵

| 组件 | 生产实测版本 | 冷启动最低要求 | 必需性 | 核验方式 / 说明 |
|---|---|---|---|---|
| OS | Ubuntu 24.04.5 LTS，kernel 6.8.0-117-generic | Ubuntu 22.04 / 24.04 x86_64 | 必需 | `/etc/os-release`、`uname -r`。**注**：早期 README/交接写的是 22.04，实测已升级为 24.04.5 |
| Python | 3.12.3（GCC 13.3.0 构建） | `>=3.12,<3.13` | 必需 | `python3 -V`；与 `requirements.txt` 头注释一致 |
| pip | 24.0（`/usr/lib/python3/dist-packages`） | 随 Python 自带即可 | 冷启动必需 | `python3 -m pip --version` |
| psycopg2（import 名） | 2.9.9（发行包 `python3-psycopg2 2.9.9-1build1`，apt 安装） | `psycopg2-binary==2.9.9` | 必需（缺失则 PG 功能全降级） | `python3 -c "import psycopg2; print(psycopg2.__version__)"` → `2.9.9 (dt dec pq3 ext lo64)` |
| PostgreSQL | 16.15（cluster `16/main`，5432 online） | 16.x（与生产一致；更低版本未验证） | 必需 | `psql --version`、`pg_lsclusters` |
| libpq | libpq5 16.15 | 随 binary 轮子自带 | 运行期 | `dpkg -l 'libpq*'`；`libpq-dev` **未安装** |
| nginx | 1.24.0 (Ubuntu) | 任意较新版本 | 仅公网服务，构建不调用 | `nginx -v` |
| Node.js | v20.20.2 | >= 20（配 `ws`）；>= 22 可免 `ws` | **仅 QA** | `node -v`；见 §四.5 |
| npm 包 `ws` | 8.22.0 | 同版本 | **仅 QA**（Node < 22 时） | `package.json` 写 `^8.22.0`，`package-lock.json` 锁 `8.22.0`，线上 `/opt/aihot-v2/node_modules/ws` 实测 8.22.0 |
| npm | 10.8.2 | 随 Node | **仅 QA** | `npm -v` |
| Chrome / Chromium | Google Chrome 157.0.8103.78 | 任意较新版本 | **仅 QA** | `google-chrome --version`；可用 `CHROME_BIN` 覆盖 |
| gcc | 13.3.0 | 仅源码编译 psycopg2 时需要 | 条件必需 | `gcc --version` |
| python3-dev | 3.12.3-0ubuntu2.1（已安装） | 仅源码编译 psycopg2 时需要 | 条件必需 | `dpkg -l python3-dev` |
| libpq-dev | **未安装** | 仅源码编译 psycopg2 时需要 | 条件必需 | `dpkg -l libpq-dev`（空）；生产走 apt 预编译包 |
| 时区 | Asia/Shanghai | 同 | 必需 | `timedatectl show -p Timezone`；构建按本地日期分组 |
| locale | zh_CN.UTF-8 | UTF-8 | 建议 | `locale`；非 UTF-8 环境建议 `PYTHONUTF8=1` |

**必需性口径**：
- **必需** = 要产出与线上等价的首页/PG 数据/榜单，必须满足；
- **仅 QA** = 只影响 `_qa/` 下的 Node + CDP 巡检，不影响 `build_v2.py`；
- **条件必需** = 取决于安装 psycopg2 的方式（轮子/apt 包 vs 源码包）。

### 1.1 一键核验

```bash
python3 -V
python3 -c "import psycopg2; print(psycopg2.__version__)"
psql --version && pg_lsclusters
node -v && npm -v
google-chrome --version
```

---

## 二、冷启动步骤（从零到可跑 `python3 build_v2.py --check`）

> **目标判据**：输出 `上游 OK：index.html <N>B` 与 `PG 连通：OK`，退出码 0。
> **重要**：`--check` 在 PG 不可用时**也返回 0**（只打印 `PG 连通：不可用（将降级）`）。
> 因此必须读输出文本，不能只看退出码（详见 §四.9）。

### 2.0 前置：上游产物（不在本仓库）

构建输入是另一个站点的产物：`$AIHOT_UPSTREAM_DIR/index.html`，默认 `/var/www/aihot-daily`。
- 文件缺失 → 退出码 **2**；
- HTML 不含 `</html>`（截断）→ 退出码 **3**。

上游由 Hermes/`generate.py` 生成，不属于本仓库，也不由本仓库的冷启动流程创建。

### 2.1 系统包

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip
# Ubuntu 24.04 自带 Python 3.12，无需 PPA。
# Ubuntu 22.04 默认 python3 是 3.10，需先装 3.12（如 deadsnakes PPA），
# 否则不满足 requirements.txt 的 >=3.12。
# 仅当要装源码包 psycopg2（而非本仓库默认的 binary 轮子）才需要：
# sudo apt install -y gcc python3-dev libpq-dev
```

### 2.2 代码放置（路径是硬编码的）

```bash
# 在仓库根目录执行
sudo mkdir -p /opt/aihot-v2
sudo rsync -a ./ /opt/aihot-v2/
```

**必须放在 `/opt/aihot-v2`**：`build_search_index.py`、`topics_pages.py`、`section_pages.py`、
`patch_related.py`、`topic_classify.py`、`gen_arch_titles.py`、`gen_topic_docs.py` 写死了
`sys.path.insert(0, "/opt/aihot-v2")`；`index_items.py`、`build_search_index.py`、
`build_v2/ai_apps.py` 写死 `/var/www/aihot-v2` 作为产物根。换路径要改代码，不建议。

### 2.3 创建 venv 并安装依赖

```bash
cd /opt/aihot-v2
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -c "import psycopg2; print(psycopg2.__version__)"   # 期望 2.9.9
```

> **沿用系统 Python 的等价做法（生产现状）**：
> ```bash
> sudo apt install -y python3-psycopg2   # 2.9.9-1build1
> ```
> 之后直接用 `/usr/bin/python3 build_v2.py`。此时**不要**再用 pip 往系统环境装包（PEP 668，见 §四.4）。
> venv 方案则需把 systemd 单元的 `ExecStart` 改成 `/opt/aihot-v2/.venv/bin/python`。

### 2.4 运行目录

```bash
sudo mkdir -p /var/www/aihot-v2 /var/lib/aihot-v2 /etc/aihot
```

### 2.5 PG 凭据文件（只写占位符，禁止提交真值）

文件：`/etc/aihot/pg.env`，权限 `600`、属主 `root`。
`build_v2/config.py:load_pg_env()` 与 `migrations/seed_config.py:load_pg_env()` 会自动读取
（不覆盖已存在的环境变量）：

```ini
# aihot-v2 数据库凭据（仅本机可读；禁止入库、禁止写入任何产物）
AIHOT_PG_HOST=<PG_HOST>
AIHOT_PG_PORT=5432
AIHOT_PG_DATABASE=<DB_NAME>
AIHOT_PG_USER=<DB_USER>
AIHOT_PG_PASSWORD=<DB_PASSWORD>
```

也支持单条 DSN（优先于分项变量）：

```ini
AIHOT_PG_DSN=host=<PG_HOST> port=5432 dbname=<DB_NAME> user=<DB_USER> password=<DB_PASSWORD>
```

```bash
sudo chown root:root /etc/aihot/pg.env
sudo chmod 600 /etc/aihot/pg.env
```

可选覆盖（代码默认值见括号）：`AIHOT_PG_SCHEMA`（`aihot`）、`AIHOT_UPSTREAM_DIR`
（`/var/www/aihot-daily`）、`AIHOT_V2_OUT_DIR`（`/var/www/aihot-v2`）、
`AIHOT_V2_STATE_DIR`（`/var/lib/aihot-v2`）。

### 2.6 建表 + 灌入种子配置（幂等）

```bash
psql "<PG 连接串>" -f /opt/aihot-v2/migrations/001_init.sql
psql "<PG 连接串>" -f /opt/aihot-v2/migrations/002_rank.sql
sudo -E /opt/aihot-v2/.venv/bin/python /opt/aihot-v2/migrations/seed_config.py
```

`seed_config.py` 缺凭据会 **fail-fast 退出**，不会使用任何默认口令。

### 2.7 冒烟：`python3 build_v2.py --check`

```bash
cd /opt/aihot-v2
.venv/bin/python build_v2.py --check
# 期望输出：
# [HH:MM:SS] 上游 OK：index.html <N>B
# [HH:MM:SS] PG 连通：OK
# 退出码 0
```

**没有上游、只想验证 Python 依赖/导入链**时，可造一个最小 fixture（**仅用于冒烟**）：

```bash
sudo mkdir -p /tmp/aihot-upstream
printf '<html><body>smoke</body></html>\n' | sudo tee /tmp/aihot-upstream/index.html
AIHOT_UPSTREAM_DIR=/tmp/aihot-upstream .venv/bin/python build_v2.py --check
```

该路径会打印 `PG 连通：不可用（将降级）` 且仍返回 0 —— 说明导入链与上游校验通过，
**不代表** PG 可用，也**不要**用 fixture 跑完整构建。

### 2.8 完整构建

```bash
cd /opt/aihot-v2
.venv/bin/python build_v2.py
# 产物：/var/www/aihot-v2/index.html（tmp + os.replace 原子写；失败保留上一版）
```

构建内部有两种调用方式，都要求**同一个解释器**已安装 `requirements.txt`：

- 子进程（`sys.executable`）：`tools/normalize_font_size.py`、`build_search_index.py`、
  `patch_related.py`、`topics_pages.py`、`section_pages.py`、`patch_subpages_theme.py`；
- 进程内 `import`：`seo_fixup`、`tools/precompress_gzip.py`、`tools/rank_builder.py`（榜单）。

因此 venv 与系统 Python **二选一，不要混跑**。

### 2.9 常驻调度（生产现状）

systemd 单元**不在仓库内**（`deploy/*.service`、`deploy/*.timer`、`deploy/*.conf`
被 `.gitignore` 排除），线上实际调度：

| 单元 | 时间 | 命令 |
|---|---|---|
| `aihot-v2-build.timer` | 00:05 / 09:05 / 18:05（Asia/Shanghai） | `build_v2.py` |
| `aihot-v2-parse-log.timer` | 23:45 | `tools/parse_access_log.py` |
| `aihot-v2-build-stats.timer` | 00:10 | `build_stats.py` |
| `aihot-v2-build-search.timer` | 00:13 | `build_search_index.py` |
| `aihot-daily-check.timer` | 00:10 | `daily_check.py` |
| `aihot-theme-inject.timer` | 每 10 分钟 | `patch_subpages_theme.py` |

从线上提取：`systemctl cat aihot-v2-build.service`。
注意 `deploy/deploy.sh` 的 P5-1 会 `cp deploy/aihot-v2-build.service`，但该文件被 `.gitignore`
排除 —— **新克隆仓库直接跑 deploy.sh 会在此步失败**（见 §四.7）。

---

## 三、依赖盘点结论

### 3.1 扫描方法

- 对仓库内**全部 `*.py`** 做 AST 遍历（`ast.Import` / `ast.ImportFrom`），
  **包含函数内 import**，排除 `.git`、`__pycache__`、`node_modules`；
- 判定标准库用 `sys.stdlib_module_names`，再剔除仓库内本地模块；
- 本次扫描基准（2026-11-18）：**91 个 `.py`、501 条 import 语句、43 个顶层模块名**；
- 未解析/第三方结果只有 `psycopg2`，其余非标准库名全部是仓库内模块。

### 3.2 第三方依赖清单（全仓只有 1 个）

| import 名 | requirements 分发名 | 锁定版本 | 使用位置 | 生产必需性 |
|---|---|---|---|---|
| `psycopg2` | `psycopg2-binary` | `2.9.9` | `build_v2/config.py:pg_connect()`（PG 配置，ImportError 仅告警降级）、`build_stats.py`、`migrations/seed_config.py:connect()`、`tools/rank_builder.py`、`tools/parse_access_log.py` | **必需**（缺失时页面仍能出，但 PG 配置/入库/PV 榜全部降级） |

归档代码另有 1 处：`_qa/attic/build_v2_trace2.py`（`pg_connect()`），与生产同一个包，
**不引入任何额外依赖**。

### 3.3 标准库清单（无需在 requirements 声明）

- **生产构建链实际 import**：
  `__future__`、`argparse`、`collections`、`datetime`、`glob`、`gzip`、`hashlib`、`html`、
  `http`、`io`、`json`、`math`、`os`、`re`、`shutil`、`ssl`、`subprocess`、`sys`、`time`、`urllib`
- **全仓额外用到**（QA/工具/测试）：
  `ast`、`base64`、`concurrent.futures`、`importlib`、`py_compile`、`socket`、`socketserver`、
  `tempfile`、`unittest`、`zlib`

### 3.4 明确不存在（不要凭印象添加）

`requests`、`urllib3`、`httpx`、`aiohttp`、`Pillow(PIL)`、`playwright`、`selenium`、`pyppeteer`、
`lxml`、`beautifulsoup4(bs4)`、`PyYAML(yaml)`、`Jinja2`、`python-dotenv`、`pandas`、`numpy`、
`openpyxl`、`python-dateutil`、`pytz`、`redis`、`Flask`、`FastAPI`、`boto3`、`tqdm`。

实际做法：HTTP 一律 `urllib.request`（标准库）；HTML 解析用正则 + `html.unescape`；
JSON 用标准库；gzip 用标准库 `gzip`。

### 3.5 归档目录 / 非生产目录

| 目录 | 内容 | 第三方依赖 | 处置 |
|---|---|---|---|
| `_qa/attic/`（含 `_bak_20261017/`） | 历史构建脚本副本、一次性探针 | 仅 `psycopg2`（与生产同包） | 排除出生产依赖，不额外声明 |
| `_archive_20261021/` | 纯 HTML 备份，**无 `.py`** | 无 | 排除 |
| `_metro3d/` | 另一项目的 `_shells`/`src` 工具，全部标准库 | 无 | 不在构建链内 |
| `_qa/*.js`、`_qa/*.mjs` | Node + Chrome DevTools Protocol 巡检 | npm `ws`（仅 Node<22 时回退用） | **仅 QA**，不算 Python 依赖 |
| `tests/`（若存在） | 标准库 `unittest` 单测，无 pytest | 无 | 开发用，非构建链 |
| 根目录其余 `patch_*.py` | 历史一次性补丁脚本，仅标准库 | 无 | 非构建链（`patch_subpages_theme.py` 除外，它在构建链内） |

> **结论：归档目录没有引入生产之外的第三方包。`requirements.txt` 只需一行。**

### 3.6 分发名 vs import 名（关键映射）

- `psycopg2-binary` 安装后 **import 名是 `psycopg2`**，版本同为 2.9.9；
- `psycopg2`（源码包）与 `psycopg2-binary` **互斥**：二者安装同一包目录，同时装会互相覆盖，
  表现为版本号或 `libpq` 行为不一致；
- 验证真实生效版本应看 import，而不是 `pip show` 的名字：
  `python3 -c "import psycopg2; print(psycopg2.__version__)"`。

### 3.7 为什么写 `psycopg2-binary` 而不是 `psycopg2`

- **生产实测**：发行包是 apt 的 `python3-psycopg2 2.9.9-1build1`（源码构建），
  import 版本 2.9.9；生产并未安装 `libpq-dev`；
- **可复现优先**：`psycopg2-binary==2.9.9` 在 PyPI 提供 `cp312-cp312-manylinux_2_17_x86_64`
  轮子（已核对 PyPI 文件列表），Ubuntu 22.04/24.04 冷启动**不需要 gcc / libpq-dev**；
- **若要逐字节对齐生产**：改用 `psycopg2==2.9.9`（需 `gcc python3-dev libpq-dev`），
  或直接 `apt install python3-psycopg2`（2.9.9-1build1）。
  三者 import 名相同，**只能选一种**，不要混装。

---

## 四、已知环境陷阱

1. **psycopg2 无轮子时需编译链**：源码包安装报 `pg_config executable not found`，
   需 `gcc` + `python3-dev` + `libpq-dev`。生产当前用 apt 包，`libpq-dev` 并未安装。
2. **Python 3.13 不适用于 2.9.9**：`psycopg2-binary==2.9.9` 的 PyPI 文件只有 cp37–cp312 轮子，
   **没有 cp313**；3.13 上会退回源码编译（需第 1 条的编译链）或失败。
   这是 `requirements.txt` 锁定 `>=3.12,<3.13` 的硬理由。
3. **分发名 ≠ import 名**：`psycopg2-binary` → `import psycopg2`；两者不可同装（§3.6）。
4. **Ubuntu 24.04 PEP 668**：`/usr/lib/python3.12/EXTERNALLY-MANAGED` 存在（实测），
   系统 `pip install` 会报 `externally-managed-environment`。用 venv（推荐）或
   `apt install python3-psycopg2`；不要用 `--break-system-packages` 污染系统解释器。
5. **Node 版本与全局 WebSocket**：`_qa/cdp_util.js` 的 `WS()` 优先用全局 `WebSocket`
   （**Node >= 22**），低版本回退 `require('ws')`。生产实测 Node **v20.20.2** + `ws@8.22.0`，
   因此 QA 前必须 `npm ci`（或 `npm install`）。只装 Node 不装 `ws` 会报
   `需要 Node>=22 的全局 WebSocket，或安装 ws 模块`。**Chrome 同样仅 QA 需要**，构建链不调用浏览器。
6. **硬编码路径**：7 个脚本写死 `sys.path.insert(0, "/opt/aihot-v2")`；
   `index_items.py`、`build_search_index.py`、`build_v2/ai_apps.py` 写死 `/var/www/aihot-v2`。
   不在该布局运行时，部分 `try/except ImportError` 会**静默降级**（专题/归档页分类变空、
   搜索索引丢字段），不会报错退出。
7. **systemd 单元不入库**：`.gitignore` 排除了 `deploy/aihot-v2-build.service|timer`、
   `deploy/*.conf`，而 `deploy.sh` 的 P5-1/P5-2 要 `cp` 这些文件 →
   新克隆执行部署脚本会中断。需先从线上 `systemctl cat` 导出，或按 §2.9 自行编写。
8. **时区/日期**：构建按本地日期分组排序（`datetime.date.today()`），生产 `Asia/Shanghai`。
   在 UTC 容器里跑会出现「今天的卡片落到昨天」；显式 `TZ=Asia/Shanghai` 或设置系统时区。
9. **`--check` 的退出码不能证明 PG 可用**：`build_v2.py --check` 在 PG 连不上时仍 `return 0`，
   只打印 `PG 连通：不可用（将降级）`；同理缺 `psycopg2` 也不会让构建失败，配置会降级到
   `data/config-cache.json` → 内置默认值。CI 若需断言 PG，应额外执行
   `python3 -c "import psycopg2; ..."` 或校验 `aihot.news_item` 行数。
10. **上游不是本仓库**：缺 `/var/www/aihot-daily/index.html` → 退出码 2；缺 `</html>` → 退出码 3。
    只验证 Python 依赖时可用 §2.7 的 fixture，但不要用它跑完整构建。
11. **编码**：源码与产物均为 UTF-8（文件读取显式 `encoding="utf-8"`）。非 UTF-8 locale 下
    中文日志/子进程输出可能乱码，建议 `export PYTHONUTF8=1`。

---

## 五、本轮验证记录（2026-11-18）

| 验证项 | 结果 |
|---|---|
| 仓库根 `python3 -c "import sys; print(sys.version)"` | `3.13.14 (tags/v3.13.14:fd17997, Jun 10 2026, 13:03:48) [MSC v.1944 64 bit (AMD64)]` —— 本机 Windows 开发机，非生产 |
| 生产 `python3 -V`（SSH） | `3.12.3` |
| 生产 `python3 build_v2.py --check` | `上游 OK：index.html 1097707B` / `PG 连通：OK` / `EXIT=0` |
| 本机 fixture 冒烟 `build_v2.py --check` | `EXIT=0`（PG 不可用分支，符合预期） |
| 本机缺上游 `build_v2.py --check` | `EXIT=2`（与 §2.0 一致） |
| PyPI 文件列表核对 `psycopg2-binary==2.9.9` | 有 cp312 manylinux x86_64 轮子；**无 cp313 轮子** |
| 依赖名核对脚本（分发名 → import 名） | 全部命中代码扫描结果，无缺失、无多余（脚本已删除） |
| 生产 `dpkg -l 'python3-psycopg2'` | `python3-psycopg2 2.9.9-1build1` |
| 生产 Node / ws / Chrome | v20.20.2 / 8.22.0 / 157.0.8103.78 |
| 生产 PG / OS / TZ | 16.15（16/main online）/ Ubuntu 24.04.5 / Asia/Shanghai |
