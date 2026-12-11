"""Install a complete Web runtime from a versioned GitHub release."""
import hashlib, json, os, re, shutil, stat, tempfile, urllib.parse, urllib.request, zipfile
from pathlib import Path

from updater import VERSION, ver

API = 'https://api.github.com/repos/btcnative2/BTCN2-Web/releases/latest'
RELEASES = 'https://github.com/btcnative2/BTCN2-Web/releases/download'
HOSTS = {'api.github.com', 'github.com', 'release-assets.githubusercontent.com',
         'objects.githubusercontent.com', 'github-releases.githubusercontent.com'}
MAX_ARCHIVE = 120 * 1024 * 1024
MAX_EXTRACTED = 400 * 1024 * 1024


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, url):
        parsed = urllib.parse.urlsplit(url)
        if parsed.scheme != 'https' or parsed.hostname not in HOSTS or parsed.username or parsed.password or parsed.port not in (None, 443):
            raise ValueError('Untrusted release redirect')
        return super().redirect_request(request, fp, code, msg, headers, url)


def open_url(url):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != 'https' or parsed.hostname not in HOSTS or parsed.username or parsed.password or parsed.port not in (None, 443):
        raise ValueError('Untrusted release URL')
    return urllib.request.build_opener(SafeRedirect()).open(
        urllib.request.Request(url, headers={'User-Agent': 'BTCN2-Web-Runtime-Updater/0.8.9',
                                             'Accept': 'application/vnd.github+json'}), timeout=15)


def release():
    with open_url(API) as response:
        raw = response.read(256 * 1024 + 1)
    if len(raw) > 256 * 1024:
        raise ValueError('Release metadata too large')
    info = json.loads(raw)
    if info.get('draft') or info.get('prerelease'):
        raise ValueError('Latest release is not stable')
    tag = info.get('tag_name', '')
    if not isinstance(tag, str) or not tag.startswith('v'):
        raise ValueError('Invalid release tag')
    version = tag[1:]
    ver(version)
    name = f'BTCN2-Web-v{version}-Windows-x64.zip'
    url = f'{RELEASES}/{tag}/{name}'
    asset = next((a for a in info.get('assets', []) if a.get('name') == name), None)
    if not asset or asset.get('browser_download_url') != url or asset.get('state') != 'uploaded':
        raise ValueError('Complete Windows release asset missing')
    digest = asset.get('digest', '')
    if not isinstance(digest, str) or not re.fullmatch(r'sha256:[0-9a-f]{64}', digest):
        raise ValueError('Release asset has no SHA-256 digest')
    size = asset.get('size')
    if type(size) is not int or not 0 < size <= MAX_ARCHIVE:
        raise ValueError('Release asset size invalid')
    return version, url, digest[7:], size


def current_version(root):
    try:
        version = json.loads((root / 'current.json').read_text('utf-8'))['version']
        parsed = ver(version)
        if (root / version / 'BTCN2-Web.exe').is_file() and (root / version / '_internal' / 'public' / 'index.html').is_file():
            return parsed
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return ver(VERSION)


def install(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    version, url, digest, size = release()
    if ver(version) <= max(ver(VERSION), current_version(root)):
        return False
    staging = Path(tempfile.mkdtemp(prefix='.stage-', dir=root))
    try:
        archive = staging / 'runtime.zip'
        total = 0
        sha = hashlib.sha256()
        with open_url(url) as response, archive.open('wb') as output:
            while chunk := response.read(1024 * 1024):
                total += len(chunk)
                if total > MAX_ARCHIVE or total > size:
                    raise ValueError('Release asset exceeds declared size')
                sha.update(chunk)
                output.write(chunk)
        if total != size or sha.hexdigest() != digest:
            raise ValueError('Release SHA-256 mismatch')
        target = staging / 'files'
        target.mkdir()
        extracted = 0
        seen = set()
        with zipfile.ZipFile(archive) as zipped:
            for entry in zipped.infolist():
                name = entry.filename.replace('\\', '/')
                parts = name.split('/')
                if (not name or name.startswith('/') or '..' in parts or ':' in name or
                        not (name == 'BTCN2-Web.exe' or name.startswith('_internal/')) or
                        stat.S_IFMT(entry.external_attr >> 16) == stat.S_IFLNK or name in seen):
                    raise ValueError('Unsafe release archive path')
                seen.add(name)
                if entry.is_dir():
                    continue
                extracted += entry.file_size
                if entry.file_size > MAX_ARCHIVE or extracted > MAX_EXTRACTED:
                    raise ValueError('Release extraction too large')
                destination = target / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                with zipped.open(entry) as source, destination.open('wb') as output:
                    shutil.copyfileobj(source, output)
        if not (target / 'BTCN2-Web.exe').is_file() or not (target / '_internal' / 'public' / 'index.html').is_file():
            raise ValueError('Incomplete Web runtime')
        build = json.loads((target / '_internal' / 'version.json').read_text('utf-8'))
        if build.get('version') != version or build.get('api_version') != 1 or build.get('channel') != 'stable':
            raise ValueError('Incompatible Web runtime version')
        destination = root / version
        if destination.exists():
            raise ValueError('Release destination already exists')
        target.rename(destination)
        marker = root / 'current.json.tmp'
        marker.write_text(json.dumps({'version': version, 'sha256': digest}) + '\n', encoding='utf-8')
        os.replace(marker, root / 'current.json')
        return True
    finally:
        shutil.rmtree(staging, ignore_errors=True)
