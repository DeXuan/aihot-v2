# 补丁 P1：vb-board 服务端缓存 + 站点限速（待 T1 窗口应用）

## 背景
- /web/vb-board/api/ 的 proxy_cache_valid 为死配置（全机无 proxy_cache_path）
- /web/ 主站与 vb-board API 无 limit_req，可被无限抓取（VB 抓取 700KB/次）

## 应用步骤
1. 新建 /etc/nginx/conf.d/proxy-cache.conf（http 级，只此一份）：
   proxy_cache_path /var/cache/nginx/vb levels=1:2 keys_zone=vb_cache:10m
                    max_size=100m inactive=24h use_temp_path=off;
2. mkdir -p /var/cache/nginx/vb && chown www-data:www-data /var/cache/nginx/vb
3. /etc/nginx/conf.d/aihot-v2.conf 的 location /web/vb-board/api/ 内，在 proxy_cache_valid 行前加：
   proxy_cache vb_cache;
   proxy_cache_key "$scheme$request_method$host$uri$is_args$args";
   limit_req zone=forge_ai burst=20 nodelay;
4. server 块内（或需要限速的静态 location）加：limit_req zone=forge_ai burst=40 nodelay;
   （注意 limit_req_zone 已在 /etc/nginx/conf.d/forge-ai-zone.conf 定义：30r/m，勿重复定义）
5. nginx -t && nginx -s reload
6. 验证：连续两次 curl /web/vb-board/api/products，第二次应命中缓存（X-VB-Proxy 头仍在，响应时间显著下降）

## 回滚
删除新增行 + rm proxy-cache.conf + nginx -t && reload；/var/cache/nginx/vb 可删。
