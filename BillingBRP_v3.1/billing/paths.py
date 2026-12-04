"""Where the shop's data lives: the `backup` folder next to the program files.

Everything the program saves (bill PDFs, the CSV indexes, users, the log ...) is in this one folder,
so copying it is a complete backup. Older versions called it `output`; it is renamed on first start.
"""
import logging
import shutil
from pathlib import Path

BASE = Path(__file__).parent
BACKUP = BASE / "backup"
_OLD = BASE / "output"

if _OLD.is_dir() and not BACKUP.exists():
    try:
        _OLD.rename(BACKUP)
    except OSError:  # a file in it is still open (e.g. an old server is running) -> copy instead
        shutil.copytree(_OLD, BACKUP)
        logging.warning("could not rename %s, copied it to %s instead", _OLD, BACKUP)
BACKUP.mkdir(exist_ok=True)
