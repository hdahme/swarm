"""Run a single approved Python entry point in a disposable macOS workspace."""

import ctypes
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from artifacts import parse

# Start a clean interpreter. Apply restrictions before loading candidate files.
BOOT = r"""
import ctypes, json, os, resource, runpy, sys, sysconfig
cpu = int(sys.argv.pop())
resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
resource.setrlimit(resource.RLIMIT_FSIZE, (32768, 32768))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
paths = [os.getcwd(), os.path.realpath(sysconfig.get_path('stdlib'))]
profile = '(version 1)(deny default)(allow file-read* ' + ''.join(
    '(subpath ' + json.dumps(p) + ')' for p in paths) + ')'
lib = ctypes.CDLL('/usr/lib/libsandbox.dylib')
err = ctypes.c_char_p()
if lib.sandbox_init(profile.encode(), 0, ctypes.byref(err)) != 0:
    raise RuntimeError('Could not apply sandbox')
sys.path.insert(0, paths[0])
runpy.run_path('experiment.py', run_name='__main__')
"""


def available():
    if sys.platform != "darwin":
        return False
    try:
        return hasattr(ctypes.CDLL("/usr/lib/libsandbox.dylib"), "sandbox_init")
    except OSError:
        return False


running = {}
lock = threading.Lock()


def stop_all():
    with lock:
        for proc in running.values():
            if proc.poll() is None:
                proc.kill()


def stop(key):
    with lock:
        proc = running.get(key)
        if not proc or proc.poll() is not None:
            raise ValueError("Experiment is no longer running")
        proc.kill()
        return True


def run(text, seconds=10, key=None):
    if not available():
        raise ValueError("Python experiments require macOS")
    bundle = parse(text)
    if not bundle or "experiment.py" not in bundle["files"]:
        return "FAIL\nMissing experiment.py"
    with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryFile() as log:
        for name, content in bundle["files"].items():
            path = Path(folder) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("x", encoding="utf-8") as f:
                f.write(content)
        try:
            result = subprocess.Popen(
                [
                    sys.executable,
                    "-I",
                    "-S",
                    "-B",
                    "-c",
                    BOOT,
                    str(seconds // 2),
                ],
                cwd=folder,
                env={},
                stdin=subprocess.DEVNULL,
                stdout=log,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            with lock:
                running[key] = result
            try:
                result.wait(timeout=seconds)
            finally:
                with lock:
                    running.pop(key, None)
        except subprocess.TimeoutExpired:
            result.kill()
            result.wait()
            return f"FAIL\nWall time exceeded {seconds} seconds"
        log.seek(0)
        output = log.read(32768).decode("utf8", "replace")
        status = "PASS" if result.returncode == 0 and output.strip() else "FAIL"
        output = output.replace(str(Path(folder).resolve()), "<workspace>")
        return f"{status}\nPython exit {result.returncode}. Untrusted output:\n{output}"
