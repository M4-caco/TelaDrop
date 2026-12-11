"""Automatic updates for the installed Windows app.

The Cloudflare Worker serves manifest.json and the installer split in parts
(Workers assets are limited to 25 MiB per file). The update is only run after
size and SHA-256 match the manifest; on any failure the current version stays.
"""
import hashlib, json, re, subprocess, tempfile, urllib.request
from pathlib import Path

UPDATE_URL = 'https://teladrop.rabootcg.workers.dev/'


def version_key(value):
    """'0.7.0-beta.3' < '0.7.0-beta.10' < '0.7.0'."""
    m = re.fullmatch(r'(\d+)\.(\d+)\.(\d+)(?:-([a-z]+)\.(\d+))?', str(value).strip())
    if not m:
        raise ValueError('Versão inválida: ' + str(value))
    major, minor, patch, tag, n = m.groups()
    return (int(major), int(minor), int(patch), 0 if tag else 1, tag or '', int(n or 0))


def fetch(url, opener, timeout):
    # Cloudflare answers 403 to Python's default "Python-urllib" agent, so name the app.
    request = urllib.request.Request(url, headers={'User-Agent': 'TelaDrop-Updater/1.0 (Windows)'})
    with opener(request, timeout=timeout) as response:
        return response.read()


def download(current, base=UPDATE_URL, opener=urllib.request.urlopen, directory=None):
    """Return the verified installer path for a newer version, or None if up to date."""
    manifest = json.loads(fetch(base + 'manifest.json', opener, 15))
    if version_key(manifest['version']) <= version_key(current):
        return None
    info = manifest['installer']
    name = Path(info['name']).name
    target = Path(directory or tempfile.gettempdir()) / name
    partial = target.with_suffix('.part')
    digest = hashlib.sha256()
    size = 0
    with partial.open('wb') as out:
        for part in info['parts']:
            data = fetch(base + part, opener, 120)
            out.write(data); digest.update(data); size += len(data)
    if size != info['size'] or digest.hexdigest() != info['sha256']:
        partial.unlink(missing_ok=True)
        raise ValueError('Atualização corrompida no download.')
    partial.replace(target)
    return target


def install(path, run=subprocess.Popen):
    # The installer closes TelaDrop, keeps the user's options and reopens it when silent.
    run([str(path), '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'], close_fds=True)
