"""Run the real API with an isolated, disposable local snapshot for browser tests."""

from datetime import timedelta
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import uvicorn
from rag.api import create_app
from rag.index import build

if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        if len(sys.argv) > 2:
            from .replay import Sandbox, START

            site = Sandbox(Path(sys.argv[2]))
            app = create_app(
                site.root, data=site.data, permissions=site.policy, clock=lambda: START + timedelta(hours=5)
            )
        else:
            build(Path(tmp))
            app = create_app(Path(tmp))
        uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), access_log=False)
