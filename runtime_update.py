"""Install a newer complete BTCN2 Web Windows runtime from its GitHub release."""

import hashlib
import io
import json
import os
import re
import shutil
import stat
import tempfile
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

from updater import VERSION, ver

RELEASE = 'https://api.github.com/repos/btcnative2/BTCN2-Web/releases/latest'
DOWNLOAD_PREFIX = 'https://github.com/btcnative2/BTCN2-Web/releases/download/'
MAX_ZIP = 100 * 1024 * 1024
MAX_UNPACKED = 200 * 1024 * 1024
MAX_FILES = 300


def fetch(url, limit):
    request = urllib.request.Request(url, headers={'User-Agent': 'BTCN2-Qt-Web-Updater/0.9.2'})
    with urllib.request.urlopen(request, timeout=8) as response:
        final = urllib.parse.urlsplit(response.url)
        if final.scheme != 'https' or final.hostname not in {
            'api.github.com', 'github.com', 'release-assets.githubusercontent.com',
            'objects.githubusercontent.com', 'github-releases.githubusercontent.com',
        }:
            raise ValueError('Untrusted release host')
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError('Release exceeds size limit')
    return data


def release_asset(metadata, minimum_version=VERSION):
    version = metadata['tag_name'].removeprefix('v')
    if metadata.get('draft') or metadata.get('prerelease') or ver(version) <= ver(minimum_version):
        return None
    name = f'BTCN2-Web-v{version}-Windows-x64.zip'
    assets = [asset for asset in metadata.get('assets', []) if asset.get('name') == name]
    if len(assets) != 1:
        raise ValueError('Release lacks a unique Windows runtime')
    asset = assets[0]
    url = f'{DOWNLOAD_PREFIX}v{version}/{name}'
    digest = asset.get('digest', '')
    if asset.get('browser_download_url') != url or not re.fullmatch(r'sha256:[0-9a-f]{64}', digest):
        raise ValueError('Release URL or SHA-256 digest invalid')
    if not isinstance(asset.get('size'), int) or not 0 < asset['size'] <= MAX_ZIP:
        raise ValueError('Release size invalid')
    return version, url, asset['size'], digest[7:]


def validated_entries(archive, expected_version):
    entries = archive.infolist()
    if len(entries) > MAX_FILES:
        raise ValueError('Too many files in Web runtime')
    names = set()
    total = 0
    for info in entries:
        name = info.filename
        path = PurePosixPath(name)
        parts = path.parts
        if (not name or '\\' in name or ':' in name or path.is_absolute() or
                path.as_posix() != name.rstrip('/') or
                any(part in ('', '.', '..') for part in parts) or name in names):
            raise ValueError('Unsafe Web runtime path')
        names.add(name)
        mode = (info.external_attr >> 16) & 0o170000
        if mode not in (0, stat.S_IFREG, stat.S_IFDIR):
            raise ValueError('Unsupported Web runtime file type')
        if info.is_dir():
            continue
        total += info.file_size
        if total > MAX_UNPACKED:
            raise ValueError('Web runtime expands beyond limit')
    if 'BTCN2-Web.exe' not in names or '_internal/version.json' not in names:
        raise ValueError('Web runtime is incomplete')
    marker = json.loads(archive.read('_internal/version.json'))
    if marker.get('version') != expected_version or marker.get('api_version') != 1:
        raise ValueError('Web runtime version or API mismatch')
    if not archive.read('BTCN2-Web.exe', pwd=None).startswith(b'MZ'):
        raise ValueError('Web launcher is not a Windows executable')
    return entries


def installed(root, version):
    folder = root / version
    try:
        marker = json.loads((folder / '_internal' / 'version.json').read_text('utf-8'))
        return (marker.get('version') == version and marker.get('api_version') == 1 and
                (folder / 'BTCN2-Web.exe').is_file() and
                (folder / '_internal' / 'public' / 'index.html').is_file())
    except (OSError, ValueError):
        return False


def install(root, version, data):
    root.mkdir(parents=True, exist_ok=True)
    if installed(root, version):
        return
    destination = root / version
    if destination.exists():
        raise ValueError('Existing Web version directory is incomplete')
    stage = Path(tempfile.mkdtemp(prefix='.web-stage-', dir=root))
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            entries = validated_entries(archive, version)
            for info in entries:
                if info.is_dir():
                    continue
                target = stage.joinpath(*PurePosixPath(info.filename).parts)
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(info) as source, target.open('wb') as output:
                    shutil.copyfileobj(source, output)
        if not (stage / '_internal' / 'public' / 'index.html').is_file():
            raise ValueError('Web frontend is missing')
        stage.rename(destination)
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def check(root):
    minimum_version = VERSION
    try:
        selected = json.loads((root / 'current.json').read_text('utf-8'))['version']
        if ver(selected) > ver(minimum_version) and installed(root, selected):
            minimum_version = selected
    except (OSError, ValueError, KeyError, TypeError):
        pass
    metadata = json.loads(fetch(RELEASE, 65536))
    asset = release_asset(metadata, minimum_version)
    if asset is None:
        print('No newer stable BTCN2 Web runtime.', flush=True)
        return
    version, url, size, digest = asset
    if not installed(root, version):
        data = fetch(url, MAX_ZIP)
        if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
            raise ValueError('GitHub asset size or SHA-256 mismatch')
        install(root, version, data)
    if not installed(root, version):
        raise ValueError('Installed Web runtime failed validation')
    marker = root / 'current.json'
    temp = root / 'current.json.tmp'
    temp.write_text(json.dumps({'version': version}), encoding='utf-8')
    os.replace(temp, marker)
    print(f'Installed BTCN2 Web {version}.', flush=True)
