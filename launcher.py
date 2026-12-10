"""Open the bundled BTCN2 Web backend, or the public static site if unavailable."""
import argparse
import json
import os
import re
import sys
import tempfile
import time
import webbrowser
from pathlib import Path
from http.server import ThreadingHTTPServer

if sys.stdout is None:
    sys.stdout = open(os.devnull, 'w')
if sys.stderr is None:
    sys.stderr = open(os.devnull, 'w')

import server
import updater

ROOT = Path(__file__).resolve().parent
PUBLIC_URL = 'https://btcnative2.github.io/BTCN2-Web/'


def current():
    base = f'http://127.0.0.1:{server.WEB_PORT}/api/'
    try:
        with server.OPENER.open(base + 'version', timeout=2) as response:
            version = json.load(response)['data']
        if (version.get('service'), version.get('api_version'), version.get('genesis')) != (
            'BTCN2-Web', 1, server.GENESIS
        ):
            return False
        with server.OPENER.open(base + 'status', timeout=5) as response:
            status = json.load(response)['data']
        return status['chain']['chain'] == 'main' and status['genesis'] == server.GENESIS
    except (OSError, ValueError, KeyError, TypeError):
        return False


def notify(message, from_qt):
    print(message, flush=True)
    if from_qt and os.name == 'nt':
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, message, 'BTCN2 Web', 0x30)


def fallback(message, args):
    notify(message + '\nOpening Public Mode. Live data requires an available HTTPS gateway.', args.from_qt)
    if not args.no_browser:
        webbrowser.open(PUBLIC_URL)
    return 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--bundled', action='store_true')
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--from-qt', action='store_true')
    parser.add_argument('--cookie-file', type=Path)
    parser.add_argument('--rpc-port', type=int)
    args = parser.parse_args()
    if args.cookie_file:
        server.COOKIE = args.cookie_file
    if args.rpc_port:
        if not 1 <= args.rpc_port <= 65535:
            parser.error('Invalid RPC port')
        server.PORT = args.rpc_port
    url = f'http://127.0.0.1:{server.WEB_PORT}/'

    if current():
        if not args.no_browser:
            webbrowser.open(url)
        return 0

    try:
        chain = server.rpc('getblockchaininfo')
        genesis = server.rpc('getblockhash', 0)
        network = server.rpc('getnetworkinfo')
        if chain.get('chain') != 'main' or genesis != server.GENESIS:
            return fallback('The local RPC is not BTCN2 mainnet.', args)
    except server.RPCError:
        return fallback('BTCN2 RPC is unavailable. Check loopback RPC and cookie authentication.', args)
    match = re.search(r'/N2:(\d+\.\d+\.\d+)/', network.get('subversion', ''))
    core_version = match.group(1) if match else None

    try:
        http = ThreadingHTTPServer(('127.0.0.1', server.WEB_PORT), server.Handler)
    except OSError:
        for _ in range(20):
            if current():
                if not args.no_browser:
                    webbrowser.open(url)
                return 0
            time.sleep(0.5)
        return fallback('Port 19480 is occupied by another service.', args)

    with http, tempfile.TemporaryDirectory(prefix='btcn2-web-') as temp:
        cache = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'BTCN2-Web' / 'releases'
        version, files, message = updater.select(ROOT, cache, args.offline, args.bundled, core_version)
        if files is not None:
            for name, data in files.items():
                (Path(temp) / name).write_bytes(data)
            server.PUBLIC = Path(temp)
        server.FRONTEND_VERSION = version
        server.UPDATE_STATUS = message
        print(f'BTCN2 Web {version} | {url} | {message}', flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
    return 0


if __name__ == '__main__':
    sys.exit(main())
