#!/usr/bin/env python3
"""Install or uninstall IronWatch for the current Linux user, without sudo."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

MARKER = '.ironwatch-install'
FILES = ('server.py', 'run.sh', 'installer.py', 'install.sh', 'install-desktop.py', 'README.md', 'BUGFIXES.md', 'THIRD-PARTY-LICENSES.txt')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--uninstall', action='store_true')
    args = parser.parse_args()
    if sys.platform != 'linux' or sys.version_info < (3, 10):
        parser.exit(1, 'IronWatch requires Linux and Python 3.10 or newer.\n')
    source = Path(__file__).resolve().parent
    data = Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share').expanduser()
    if not data.is_absolute():
        parser.exit(1, 'XDG_DATA_HOME must be an absolute path.\n')
    target = data/'ironwatch'
    shortcut = data/'applications/ironwatch.desktop'
    if target.is_symlink() or (target.exists() and not (target/MARKER).is_file()):
        parser.exit(1, f'Refusing to change an unmanaged folder: {target}\n')
    if args.uninstall:
        if target.exists():
            # Remove only the shortcut belonging to this managed installation.
            if shortcut.is_file() and str(target) in shortcut.read_text():
                shortcut.unlink()
            shutil.rmtree(target)
        print('IronWatch uninstalled. No hardware settings were changed.')
        return
    if source == target:
        subprocess.run([sys.executable, str(target/'install-desktop.py')], check=True)
        print('IronWatch is already installed. Application shortcut refreshed.')
        return
    for name in FILES:
        if not (source/name).is_file():
            parser.exit(1, f'Incomplete download: missing {name}\n')
    if not (source/'static/index.html').is_file():
        parser.exit(1, 'Incomplete download: missing static assets.\n')
    data.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.ironwatch-stage-', dir=data) as temp:
        stage = Path(temp)/'app'
        stage.mkdir()
        for name in FILES:
            shutil.copy2(source/name, stage/name)
        shutil.copytree(source/'static', stage/'static')
        (stage/MARKER).write_text('IronWatch managed installation\n')
        for path in stage.rglob('*'):
            path.chmod(0o755 if path.is_dir() or path.name in ('run.sh', 'install.sh') else 0o644)
        stage.chmod(0o755)
        backup = Path(temp)/'previous'
        previous_shortcut = shortcut.read_bytes() if shortcut.is_file() else None
        if target.exists():
            target.rename(backup)
        try:
            stage.rename(target)
            subprocess.run([sys.executable, str(target/'install-desktop.py')], check=True)
        except Exception:
            if target.exists():
                shutil.rmtree(target)
            if backup.exists():
                backup.rename(target)
            if previous_shortcut is not None:
                shortcut.parent.mkdir(parents=True, exist_ok=True)
                shortcut.write_bytes(previous_shortcut)
            elif shortcut.exists():
                shortcut.unlink()
            raise
    refresh = shutil.which('update-desktop-database')
    if refresh:
        subprocess.run([refresh, str(shortcut.parent)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('Installed! Open your application menu and click IronWatch.')
    print('You can now delete the extracted download folder.')
    print(f'To uninstall: python3 "{target}/installer.py" --uninstall')


if __name__ == '__main__':
    main()
