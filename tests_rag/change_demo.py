"""Browser tests change their own temporary site via the real publisher, never via HTTP."""

from pathlib import Path
import sys
from datetime import timedelta
from .replay import Sandbox, ROW, URL

if __name__ == "__main__":
    s = Sandbox(Path(sys.argv[1]), initialize=False)
    action = sys.argv[2]
    if action == "pending":
        s.stage()
    elif action == "approve":
        s.now += timedelta(hours=1)
        s.extend()
    elif action == "withdraw":
        s.now += timedelta(hours=2)
        s.remove()
    elif action == "conflict":
        s.now += timedelta(hours=2)
        s.approve(
            dict(ROW, id="alternate", title="2026 年补充通知（模拟）", url=URL.replace("1.htm", "4.htm"))
        )
    elif action == "resolve":
        s.now += timedelta(hours=3)
        s.approve(
            dict(
                ROW,
                id="alternate",
                title="2026 年补充通知（模拟）",
                url=URL.replace("1.htm", "4.htm"),
                supersedes=ROW["id"],
                end="2026-06-13T12:00",
            )
        )
    else:
        raise ValueError(action)
