# diy_apps —— DIY 专栏应用源码快照（版本控制收口）

这些是手工维护的单文件应用，**不在构建链路上游**，构建不会覆盖。
此目录是它们的唯一版本控制入口，部署路径为 /var/www/aihot-v2/<name>/。

| 文件 | 部署路径 | 说明 |
|---|---|---|
| weave.index.html | /var/www/aihot-v2/weave/index.html | WEAVE 织 · 跨应用聚合器（19 源 + 12 检测器） |
| prism.index.html | /var/www/aihot-v2/prism/index.html | PRISM 棱镜 · 跨源一致性（19 源） |

更新流程：改完产物后，执行 cp /var/www/aihot-v2/weave/index.html diy_apps/weave.index.html 再提交。
