"""Crash recovery metadata and rolling copies of the committed SQLite database."""

import os
from pathlib import Path
import sqlite3
import tempfile
import threading
import time

copy_lock = threading.Lock()


def init(c):
    c.execute(
        "create table if not exists pending_results(r text,k text,result text,primary key(r,k))"
    )
    c.execute("create table if not exists interrupted(r text,k text,primary key(r,k))")
    c.execute(
        "create table if not exists drafts(r text,k text,body text,primary key(r,k))"
    )


def backup(root):
    """Copy a consistent database image, never replacing a good copy with a partial file."""
    folder = Path(root) / "checkpoints"
    with copy_lock:
        folder.mkdir(mode=0o700, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
            temp = Path(f.name)
        try:
            src = sqlite3.connect(root / "state.db", timeout=10)
            try:
                dst = sqlite3.connect(temp)
                try:
                    src.backup(dst, pages=256)
                    if dst.execute("pragma quick_check").fetchone() != ("ok",):
                        raise ValueError("Checkpoint failed integrity check")
                finally:
                    dst.close()
            finally:
                src.close()
            with temp.open("rb") as f:
                os.fsync(f.fileno())
            latest = folder / "latest.db"
            if latest.exists():
                os.replace(latest, folder / "previous.db")
            os.replace(temp, latest)
            return latest.stat().st_mtime
        finally:
            temp.unlink(missing_ok=True)


def watch(root):
    with sqlite3.connect(root / "state.db") as c:
        last = None
        while True:
            try:
                version = c.execute("pragma data_version").fetchone()[0]
                if version != last:
                    backup(root)
                    last = version
            except (OSError, sqlite3.Error, ValueError) as e:
                print(f"Checkpoint copy failed: {e}", flush=True)
            time.sleep(30)


def status(c, r, root):
    latest = root / "checkpoints" / "latest.db"
    try:
        copied = latest.stat().st_mtime
    except FileNotFoundError:
        copied = None
    return dict(
        copied=copied,
        interrupted=[
            k
            for (k,) in c.execute(
                "select k from interrupted where r=? order by k", (r,)
            )
        ],
    )
