#!/usr/bin/env python3
"""Cost line for result cards. Antigravity gives plugins no token or cost log, so nothing is measured.

Same command line as the Claude Code version, so the references work unchanged:
    python3 cost.py <base> [--since T] [--task T-04] [--budget N] [--json] [--result] [--rework T-01 ...]

Prints one honest line and exits 0 (never 3: there is no budget cap without a measurement).
"""
import json
import sys

LINE = "Cost: not tracked on Antigravity"

if "--json" in sys.argv:
    print(json.dumps({"tracked": False, "line": LINE}))
elif "--result" in sys.argv or "--rework" in sys.argv:
    pass  # nothing to report: the card and TASKS.md Result line simply omit cost
else:
    print(LINE)
