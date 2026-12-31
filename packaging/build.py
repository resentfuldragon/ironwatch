#!/usr/bin/env python3
"""Build a portable source archive and a Debian package without root."""
from pathlib import Path
import gzip
import hashlib
import shutil
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = '1.0.3'
FILES = ('server.py','run.sh','installer.py','install.sh','install-desktop.py','README.md','BUGFIXES.md','THIRD-PARTY-LICENSES.txt')
# Stable names let https://github.com/<owner>/<repo>/releases/latest/download/<name> always
# point at the newest release. Versioned copies are attached as well.
STABLE_NAMES = {'tar': 'ironwatch-linux.tar.gz', 'deb': 'ironwatch-linux-all.deb'}


def check_version():
    """The version shown in the UI and exports must match the package version."""
    expected = {'static/app.js': f"version:'{VERSION}'", 'static/index.html': f'>v{VERSION}<'}
    for name, marker in expected.items():
        if marker not in (ROOT/name).read_text():
            raise SystemExit(f'{name} does not carry version {VERSION}; update it before building.')


def copy_app(target):
    target.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        shutil.copy2(ROOT/name, target/name)
    shutil.copytree(ROOT/'static',target/'static')
    for path in target.rglob('*'):
        path.chmod(0o755 if path.is_dir() or path.name in ('run.sh','install.sh') else 0o644)
    target.chmod(0o755)


def main():
    check_version()
    dist = ROOT/'dist'
    if dist.exists():
        shutil.rmtree(dist)
    dist.mkdir()
    with tempfile.TemporaryDirectory(prefix='ironwatch-build-') as tmp:
        tmp = Path(tmp)
        portable = tmp/'portable/ironwatch'
        copy_app(portable)
        archive = dist/f'ironwatch-{VERSION}-linux.tar.gz'
        def metadata(info):
            info.uid=info.gid=0
            info.uname=info.gname='root'
            info.mtime=0
            return info
        with archive.open('wb') as output, gzip.GzipFile(filename='',fileobj=output,mode='wb',mtime=0) as zipped:
            with tarfile.open(fileobj=zipped,mode='w') as tar:
                tar.add(portable,arcname='ironwatch',filter=metadata)
        deb = tmp/'deb'
        copy_app(deb/'usr/lib/ironwatch')
        (deb/'usr/bin').mkdir(parents=True)
        (deb/'usr/bin/ironwatch').write_text('#!/bin/sh\nexec python3 /usr/lib/ironwatch/server.py --desktop "$@"\n')
        (deb/'usr/bin/ironwatch').chmod(0o755)
        apps = deb/'usr/share/applications';apps.mkdir(parents=True)
        (apps/'ironwatch.desktop').write_text('[Desktop Entry]\nType=Application\nName=IronWatch\nComment=Linux hardware telemetry and drive diagnostics\nExec=ironwatch\nIcon=ironwatch\nTerminal=false\nCategories=System;Monitor;\nStartupNotify=true\n')
        icons=deb/'usr/share/icons/hicolor/scalable/apps';icons.mkdir(parents=True)
        shutil.copy2(ROOT/'static/icon.svg',icons/'ironwatch.svg')
        docs=deb/'usr/share/doc/ironwatch';docs.mkdir(parents=True)
        shutil.copy2(ROOT/'THIRD-PARTY-LICENSES.txt',docs/'copyright')
        deb.chmod(0o755)
        control=deb/'DEBIAN';control.mkdir()
        size=sum(p.stat().st_size for p in (deb/'usr').rglob('*') if p.is_file())//1024+1
        (control/'control').write_text(f'''Package: ironwatch
Version: {VERSION}
Section: utils
Priority: optional
Architecture: all
Maintainer: resentfuldragon <63738831+resentfuldragon@users.noreply.github.com>
Depends: python3 (>= 3.10), xdg-utils
Recommends: smartmontools
Installed-Size: {size}
Homepage: https://github.com/resentfuldragon/ironwatch
Description: Local Linux hardware monitoring and drive diagnostics
 Industrial amber dashboard with CPU, GPU, memory, network, journal,
 and read-only SMART diagnostics. Uses your installed web browser.
''')
        for path in deb.rglob('*'):
            path.chmod(0o755 if path.is_dir() or path == deb/'usr/bin/ironwatch' or path.name in ('run.sh','install.sh') else 0o644)
        # Normalize all timestamps for reproducible package builds.
        import os
        for path in deb.rglob('*'):
            os.utime(path,(0,0))
        subprocess.run(['dpkg-deb','--root-owner-group','--build',str(deb),str(dist/f'ironwatch_{VERSION}_all.deb')],check=True,env={**os.environ,'SOURCE_DATE_EPOCH':'0'})
    shutil.copy2(archive, dist/STABLE_NAMES['tar'])
    shutil.copy2(dist/f'ironwatch_{VERSION}_all.deb', dist/STABLE_NAMES['deb'])
    assets=sorted(p for p in dist.iterdir() if p.is_file())
    (dist/'SHA256SUMS.txt').write_text(''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.name}\n' for p in assets))
    print('Release files:',dist)


if __name__ == '__main__':
    main()
