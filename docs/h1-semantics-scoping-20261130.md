# #13 多 h1 语义梳理 —— scoping 备忘（2026-11-30）

## 现状实测
- humanport：6 个 h1（1 主 display + 5 分节 class="h1" 带锚点 id/tabindex）
- rift：3 个 h1（1 品牌 class=brand + 推演台 + 启动失败[JS 注入，line~1793 innerHTML]）
- **CSS 风险**：两页合计 ~30 处裸 `h1` 元素选择器（humanport 19 / rift 11）——降级 h1→h2 会级联改样式

## 实施路径（留待独立窗口）
1. 逐规则归属：30 处裸选择器各自服务哪个 h1（landing-title/分节/brand/错误横幅）
2. 分节 h1→h2 时同步把对应 CSS 选择器改为 `h1, h2` 或迁 class
3. rift 的 JS 注入横幅在 JS 字符串内改（保留 class="card" 容器）
4. 验证：每页 h1=1（CDP）+ 视觉截图对比 + 零 console 错误
5. 无仓库源（humanport/rift 均为 live 独立页）→ 改动持久，无需重建

## 工作量重估
原路线图估 1 人日 → 实际含 CSS 归属 + 双页视觉回归 ≈ 1.5-2 人日。建议与 #14（render.py 拆模块）不同窗口分别执行。

## ✅ 已实施（2026-11-30 03:40）
- humanport：5 分节 h1→h2（class="h1" 保留），主 h1=1；#spec-title 实测 H2/40.96px/600 显示样式零损失
- rift：推演台→h2 class="h1"（19px/650 保样式）+ JS 注入「启动失败」→h2；brand h1=1
- 验证：CDP 双页 h1=1/h2 层级正确/零 console 错误/1280 零溢出
- **CSS 风险实测推翻**：裸 h1 选择器未命中降级元素（样式走 class 层），无需逐规则归属
- 备份：.bak-h1-20261130-033807；两页为 live 独立页（无仓库源），改动持久
