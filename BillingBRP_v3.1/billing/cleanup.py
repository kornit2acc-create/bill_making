"""Scheduled clean-up of backup/trash (bills deleted or replaced by an edit).

Files stay in the trash for TRASH_KEEP_DAYS days (default 60 = about 2 months, change it with "trash_keep_days"
in config.json), then they are deleted for good. Runs when the server starts and then once a day.
Only files directly inside backup/trash are touched - never bills, the ledger, users or anything else.
"""
import json
import logging
import re
import threading
import time
from datetime import datetime, timedelta

from paths import BACKUP, BASE

TRASH = BACKUP / "trash"
DEFAULT_DAYS = 60
STAMP = re.compile(r"^(\d{8}-\d{6})_")      # app.trash() names files <time it was trashed>_<original name>


def keep_days():
    try:
        d = json.loads((BASE / "config.json").read_text(encoding="utf-8-sig")).get("trash_keep_days", DEFAULT_DAYS)
        return d if isinstance(d, (int, float)) and d >= 1 else DEFAULT_DAYS
    except (OSError, ValueError):
        return DEFAULT_DAYS


def trashed_at(p):
    """When the file went into the trash: from its name, else (older files) from the file time."""
    m = STAMP.match(p.name)
    if m:
        try:
            return datetime.strptime(m.group(1), "%Y%m%d-%H%M%S")
        except ValueError:
            pass
    return datetime.fromtimestamp(p.stat().st_mtime)


def purge_trash(days=None, now=None):
    """Delete trash files older than `days`. Returns how many were removed."""
    days = keep_days() if days is None else days
    limit = (now or datetime.now()) - timedelta(days=days)
    removed = 0
    if not TRASH.is_dir():
        return 0
    for p in TRASH.iterdir():
        try:
            if p.is_file() and trashed_at(p) < limit:
                p.unlink()
                removed += 1
        except OSError:
            logging.exception("trash clean-up: could not delete %s", p)
    if removed:
        logging.info("trash clean-up: deleted %d file(s) older than %s days", removed, days)
    return removed


def _loop():
    while True:
        try:
            purge_trash()
        except Exception:
            logging.exception("trash clean-up failed")
        time.sleep(24 * 3600)


def start():
    """Start the daily clean-up in a background thread (called once by serve.py)."""
    threading.Thread(target=_loop, name="trash-cleanup", daemon=True).start()
