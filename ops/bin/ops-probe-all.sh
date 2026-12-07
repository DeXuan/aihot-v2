#!/bin/sh
# 合并巡检：数据层探活 + 应用层深度元素校验（T1+T6）
/usr/bin/python3 /usr/local/bin/ops-probe.py
/usr/bin/python3 /usr/local/bin/app-deep-check.py
