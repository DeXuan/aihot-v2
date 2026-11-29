security(nginx): 修复 ^~ location 绕过备份屏蔽，24 个 .bak 曾可公网下载

## 问题

server 级早有屏蔽规则 `location ~ (\.bak|\.prev|\.tmp|~|\.swp|\.orig) { return 404; }`，
但实测 **24 个备份文件仍可公网 200 下载，合计 2403.7 KB**，含 weave / prism /
parallax / echo / nexus-web 等自研应用的完整旧版源码（parallax 单个 637 KB）。

根因：站内有 **42 个 `location ^~ /web/xxx/`** 块。nginx 的 `^~` 语义是
「前缀命中后**跳过正则 location 匹配**」→ 这些块内的 `.bak` 完全绕过 server 级
正则屏蔽。反讽的是走兜底 `location /web/` 的 agora / commit / server-diy 反而
被屏蔽住了（返回 404）。

## 两次修法（第一次踩空）

- 方案 A：在每个 ^~ 块内嵌套 `location ~ (...) { return 404; }`
  → **实测失效**。含 `alias` 的 location 内嵌套正则 location 会被 nginx 忽略，
  造 `.bak-testguard` 仍返回 200。
- 方案 B（采用）：块内用 `if ($uri ~ "\.(bak|prev|tmp|swp|orig)([-._]|$)") { return 404; }`
  `if + return` 是 nginx 官方认可的「安全 if」用法（不涉及 other modules）。
  实测 .bak / .prev / .tmp / .orig / .bak-2026 五种后缀全部 404。

forge 块是 proxy_pass 反代（非静态 alias），不插护栏——嵌套规则会抢走 /api/ 转发。

## 处置

1. 清理公网产物目录 30 个备份文件（2,932.7 KB），分 3 批删除，每批实测 404：
   - 先建备份 `/root/bak_cleanup_<ts>/`，30 个文件 md5 逐一校验一致
   - 残留 0 个
2. 41 个静态 ^~ 块补 if 护栏（备份 `/root/aihot-v2.conf.bak-bakguard*`）
3. nginx -t 通过、reload 生效

## 验证

- 5 种后缀注入测试文件（.bak / .prev / .tmp / .orig / .bak-2026）全部 404
- **41 个子应用首页全部 200，零误伤**（逐个实测）
- 关键页正常：/web/、weave、prism、gravity、inquiry、metro3d、token-dashboard、
  data/token-data.js 全部 200
- 9 个被清备份所属应用（weave/prism/parallax/echo/nexus-web/gravity/simulation/
  budget/calibration）功能不受影响

## 遗留

仓库 /opt/aihot-v2/ 内仍有 84 个未被 git 跟踪的备份（4.16 MB），已被 .gitignore
覆盖、不暴露于公网，本轮按用户选择保留作为回滚依据。