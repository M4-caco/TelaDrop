"""Stage update files for the Cloudflare Worker: manifest.json + installer split under 25 MiB."""
import hashlib, json, re, shutil, sys
from pathlib import Path

PART = 20 * 1024 * 1024


def stage(source, target):
    source, target = Path(source), Path(target)
    setup = next(source.glob('TelaDrop-Setup-*.exe'))
    apk = next(source.glob('TelaDrop-Android-*.apk'))
    version = re.fullmatch(r'TelaDrop-Setup-(.+)\.exe', setup.name).group(1)
    shutil.rmtree(target, ignore_errors=True)
    (target / version).mkdir(parents=True)
    data = setup.read_bytes()
    parts = []
    for i in range(0, len(data), PART):
        name = f'{version}/setup.{i // PART + 1:03}'
        (target / name).write_bytes(data[i:i + PART]); parts.append(name)
    shutil.copy2(apk, target / 'TelaDrop-Android.apk')
    manifest = {'version': version,
                'installer': {'name': setup.name, 'size': len(data), 'sha256': hashlib.sha256(data).hexdigest(), 'parts': parts},
                'android': {'file': 'TelaDrop-Android.apk', 'sha256': hashlib.sha256(apk.read_bytes()).hexdigest()}}
    (target / 'manifest.json').write_text(json.dumps(manifest, indent=1), encoding='utf-8')
    assert all(p.stat().st_size < 25 * 1024 * 1024 for p in target.rglob('*') if p.is_file())
    return manifest


if __name__ == '__main__':
    print(json.dumps(stage(sys.argv[1], Path(sys.argv[1]) / sys.argv[2]), indent=1))
