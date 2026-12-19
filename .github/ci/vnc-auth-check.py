#!/usr/bin/env python3
"""Confirm the running noVNC service advertises VNC password auth, not None.

Only negotiate security capabilities on the local smoke-test container; no login
or framebuffer access is attempted.
"""
import os
import select
import subprocess
import sys
import time


def read_exact(stream, count):
    data = b''
    end = time.monotonic() + 6
    while len(data) < count:
        left = max(0, end - time.monotonic())
        if not select.select([stream], [], [], left)[0]:
            raise RuntimeError('timed out reading local RFB security capabilities')
        chunk = os.read(stream.fileno(), count - len(data))
        if not chunk:
            raise RuntimeError('local RFB service closed the connection')
        data += chunk
    return data


def main():
    cid = sys.argv[1]
    # jlesage's SSL VNC mode wraps RFB in TLS; localhost is the only allowed bind.
    cmd = ['docker', 'exec', '-i', cid, 'openssl', 's_client', '-quiet', '-connect', '127.0.0.1:5900']
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as proc:
        try:
            banner = read_exact(proc.stdout, 12)
            if banner not in (b'RFB 003.008\n', b'RFB 003.007\n'):
                raise RuntimeError(f'unexpected RFB version: {banner!r}')
            proc.stdin.write(banner)
            proc.stdin.flush()
            count = read_exact(proc.stdout, 1)[0]
            if not count:
                raise RuntimeError('RFB returned no security types')
            offered = read_exact(proc.stdout, count)
            if set(offered) != {2}:
                raise RuntimeError('RFB must offer password authentication and must not offer None')
        finally:
            proc.kill()


if __name__ == '__main__':
    main()
