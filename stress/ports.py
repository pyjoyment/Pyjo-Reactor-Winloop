"""How many runs of a loop of Winloop, or socket pairs, one process makes before one fails, and the ports in TIME_WAIT."""

import faulthandler
import signal
import socket
import struct
import subprocess
import sys
import time


if sys.platform == 'win32':
    import winloop as loops
else:
    import uvloop as loops  # pyright: ignore[reportMissingImports]


MODE, SECONDS = sys.argv[1], float(sys.argv[2])
start = time.monotonic()


def report(text):
    out = subprocess.run(['netstat', '-an', '-p', 'tcp'], capture_output=True, text=True).stdout
    print(f'{MODE} {time.monotonic() - start:6.1f}s {text}, TIME_WAIT {out.count("TIME_WAIT")}', flush=True)


class Linger(loops.Loop):
    """The socket of the wakeup fd, whose close resets the connection, which leaves no TIME_WAIT."""

    def run_forever(self):
        self.call_soon(self._linger)
        super().run_forever()

    def _linger(self):
        fd = signal.set_wakeup_fd(-1)
        signal.set_wakeup_fd(fd, warn_on_full_buffer=False)
        sock = socket.socket(fileno=fd)
        try:
            sock.setsockopt(
                socket.SOL_SOCKET, socket.SO_LINGER, struct.pack('hh' if sys.platform == 'win32' else 'ii', 1, 0)
            )
        finally:
            sock.detach()


def pair():
    """socket._fallback_socketpair with a limit of time of its accept, and the state of the client when it is over."""
    with socket.socket() as lsock, socket.socket() as csock:
        lsock.bind(('127.0.0.1', 0))
        lsock.listen()
        csock.setblocking(False)
        first = csock.connect_ex(lsock.getsockname())
        lsock.settimeout(5)
        try:
            lsock.accept()[0].close()
        except TimeoutError:
            error = csock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
            raise RuntimeError(
                f'accept: connect {first}, SO_ERROR {error}, {csock.getsockname()} {lsock.getsockname()}'
            ) from None


if MODE == 'pairs':
    once = pair
else:
    loop = (Linger if MODE == 'linger' else loops.Loop)()

    def once():
        loop.call_soon(loop.stop)
        loop.run_forever()


count = failures = 0
while time.monotonic() - start < SECONDS and failures < 5:
    faulthandler.dump_traceback_later(20, exit=True)
    began = time.monotonic()
    try:
        once()
    except Exception as e:
        failures += 1
        report(f'{count} done, {type(e).__name__}: {e}')
    if time.monotonic() - began > 1:
        report(f'{count} done, one took {time.monotonic() - began:.1f}s')
    count += 1
    if count % 2000 == 0:
        report(f'{count} done')
faulthandler.cancel_dump_traceback_later()
report(f'END {count} done, {failures} failures')
