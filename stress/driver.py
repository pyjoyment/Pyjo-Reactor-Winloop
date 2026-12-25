"""Repeat the WebSocket test of the guide until the time is over, and print the stack of each process that hangs."""

import collections
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading
import time


HERE = pathlib.Path(__file__).resolve().parent
PYJOYMENT = pathlib.Path.cwd()
SECONDS = float(sys.argv[1])
WORKERS = int(sys.argv[2])

WATCHDOG = 'import faulthandler\nfaulthandler.dump_traceback_later({}, exit=True)\n'
ECHO = (PYJOYMENT / 'docs/guides/testing/echo.py').read_text(encoding='utf-8')
PROVE = WATCHDOG.format(60) + (
    "import runpy, sys\nsys.argv = ['prove', '-l', 't/echo.py']\nrunpy.run_module('Pyjo.Prove', run_name='__main__')\n"
)
results = collections.Counter()
lock = threading.Lock()
end = time.monotonic() + SECONDS


def once():
    home = tempfile.mkdtemp()
    shutil.copy(HERE / 'EchoService.py', home)
    t = pathlib.Path(home, 't')
    t.mkdir()
    (t / 'echo.py').write_text(WATCHDOG.format(30) + ECHO, encoding='utf-8')
    env = {**os.environ, 'PYTHONPATH': str(PYJOYMENT)}
    try:
        p = subprocess.run([sys.executable, '-c', PROVE], cwd=home, capture_output=True, text=True, env=env, timeout=90)
        out = p.stdout + p.stderr
        if 'Timeout (' in out:
            return 'HANG', out
        return ('ok' if 'Result: PASS' in out else 'FAIL'), out
    except subprocess.TimeoutExpired as e:
        return 'HANG of the harness', f'{e.stdout}\n{e.stderr}'
    finally:
        shutil.rmtree(home, ignore_errors=True)


def worker():
    while time.monotonic() < end:
        result, out = once()
        with lock:
            results[result] += 1
            if result != 'ok':
                print(f'=== {result} ===\n{out}\n', flush=True)


threads = [threading.Thread(target=worker) for _ in range(WORKERS)]
for thread in threads:
    thread.start()
for thread in threads:
    thread.join()
print('RESULT', dict(results), flush=True)
sys.exit(any(result != 'ok' for result in results))
