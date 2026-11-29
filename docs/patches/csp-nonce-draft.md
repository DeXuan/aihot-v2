# 补丁 P2（草案）：CSP nonce 收紧 —— 依赖 T1 完成后再实施

## 现状
script-src 'self' 'unsafe-inline' 'unsafe-eval' blob:；抽样 index 3 个内联 script、ai-apps 9 个、onclick= 0 个。

## 实施方案（生成器级）
1. build_v2 渲染 index.html 时生成 16 字节随机 nonce（每次构建刷新）
2. 给每个内联 <script> 加 nonce 属性
3. CSP 改为：script-src 'self' 'nonce-{N}' blob:（先保留 'unsafe-eval'）
4. 观察 1 周无 CSP 报错后，排查 eval/Function 用法决定是否去掉 'unsafe-eval'
5. 注意：ai-apps.html 等 9 个内联 script 的页面走同一渲染函数则一并受益；若各自独立模板需逐个改

## 风险
任何遗漏的内联 script 会被 CSP 拦截导致页面瘫痪 → 必须先在测试构建上全页 console 巡检（用 A3 的 CDP 脚本）再上线。
