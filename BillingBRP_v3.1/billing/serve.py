"""Runs the app as a steady background server (no console window, restarts itself on errors)."""
import logging
import os
import sys
import time
from pathlib import Path

from paths import BACKUP  # first: renames an old "output" folder to "backup" before anything opens a file in it

BASE = Path(__file__).parent
LOG = BACKUP / "server.log"
logging.basicConfig(filename=LOG, level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                    encoding="utf-8")
if sys.stderr is None:  # pythonw has no console streams
    sys.stderr = open(LOG, "a", encoding="utf-8")
    sys.stdout = sys.stderr

from waitress import serve  # noqa: E402

import cleanup  # noqa: E402  (empties backup/trash after about 2 months)

cleanup.start()

while True:
    try:
        import app
        logging.info("server starting on http://127.0.0.1:5000")
        serve(app.app, host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), threads=8, channel_timeout=3600)
    except OSError:
        logging.exception("port 5000 busy - another copy is already running")
        break
    except Exception:
        logging.exception("server crashed, restarting in 2s")
        time.sleep(2)
