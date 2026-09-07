#!/usr/bin/env python3
"""热点雷达 CLI — 委托给 api.hot_radar 的单点实现，避免双份采集代码。

用法：
    python api/hot-radar/scripts/collect.py          # 人类可读报告
    python api/hot-radar/scripts/collect.py --json   # 结构化 JSON
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from api.hot_radar import main  # noqa: E402

if __name__ == "__main__":
    main()
