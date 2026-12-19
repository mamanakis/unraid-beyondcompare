#!/usr/bin/env python3
"""Confirm the running noVNC service advertises VNC password auth, not None.

Only negotiate security capabilities on the local smoke-test container; no login
or framebuffer access is attempted.
"""
import os
import select
import subprocess
import sys
import threading
import time


def _read_exact_windows(stream, count, timeout=6):
    result = bytearray()
    error = []

    def reader():
        try:
            while len(result) < count:
                chunk = os.read(stream.fileno(), count - len(result))
                if not chunk:
                    error.append(RuntimeError('local RFB service closed the connection'))
                    return
                result.extend(chunk)
        except OSError as exc:
            error.append(exc)

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        raise RuntimeError('timed out reading local RFB security capabilities')
    if error:
        raise error[0]
    return bytes(result)


def read_exact(stream, count):
    if os.name == 'nt':
        return _read_exact_windows(stream, count)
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


def probe_command(cid):
    # The web stack can use a Unix RFB socket even if raw VNC/TCP is disabled.
    transport = subprocess.check_output([
        'docker', 'exec', cid, 'sh', '-ec',
        'if [ -S /tmp/vnc.sock ]; then printf unix; else printf tcp; fi',
    ], text=True)
    prefix = ['docker', 'exec', '-i', cid]
    if transport == 'unix':
        return '/tmp/vnc.sock', [*prefix, 'nc.openbsd', '-U', '/tmp/vnc.sock']
    if transport == 'tcp':
        # Keep compatibility with images that use the loopback TLS listener.
        return '127.0.0.1:5900 (TLS)', [
            *prefix, 'openssl', 's_client', '-quiet', '-connect', '127.0.0.1:5900',
        ]
    raise RuntimeError(f'unexpected VNC transport probe result: {transport!r}')


def check_security_types(cmd):
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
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
                raise RuntimeError(f'expected only VNC password authentication; got RFB types {list(offered)}')
        finally:
            proc.kill()


def main():
    cid = sys.argv[1]
    endpoint, cmd = probe_command(cid)
    print(f'Checking noVNC password requirement through {endpoint}', flush=True)
    check_security_types(cmd)


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        sys.exit(f'noVNC authentication smoke check failed: {exc}')
