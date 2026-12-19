"""Classify a plain HTTP request rejected by the disposable container's TLS listener."""

import argparse
import socket
import sys
from time import monotonic


ALERT_SIZE = 7  # 5-byte TLS record header plus a 2-byte alert.


def is_fatal_alert(data):
    return (
        len(data) == ALERT_SIZE
        and data[:2] == b'\x15\x03'   # Alert content type and TLS major version.
        and data[2] in (1, 2, 3)      # TLS record-layer version, not negotiated TLS version.
        and data[3:6] == b'\x00\x02\x02'  # Payload length 2; fatal level.
        and data[6] != 0              # Not close_notify.
    )


def probe(port, timeout=5):
    deadline = monotonic() + timeout
    request = (
        f'GET / HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n'
        'Accept: */*\r\nConnection: close\r\n\r\n'
    ).encode('ascii')
    reply = bytearray()
    with socket.create_connection(('127.0.0.1', port), timeout=timeout) as sock:
        sock.sendall(request)
        # Read at most one record plus one byte. A complete alert must be the
        # whole reply; an alert prefix alone is not enough to pass the check.
        while len(reply) <= ALERT_SIZE:
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise TimeoutError('did not receive a complete TLS rejection before timeout')
            sock.settimeout(remaining)
            try:
                chunk = sock.recv(ALERT_SIZE + 1 - len(reply))
            except ConnectionResetError:
                break  # Accept a reset only if the complete alert was already received.
            if not chunk:
                break
            reply.extend(chunk)
    return bytes(reply)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('port', type=int, help='published test port on 127.0.0.1')
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('port must be between 1 and 65535')
    try:
        data = probe(args.port)
    except OSError as exc:
        print(f'Could not confirm a TLS alert on the HTTPS port: {exc}', file=sys.stderr)
        return 1
    if not is_fatal_alert(data):
        print(f'Unexpected reply to plaintext HTTP (first {len(data)} bytes in hex: '
              f'{data.hex() or "none"}); expected only a fatal TLS alert.', file=sys.stderr)
        return 1
    print('Plaintext HTTP was rejected with a fatal TLS alert.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
