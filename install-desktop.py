#!/usr/bin/env python3
"""Install a per-user launcher referencing this extracted folder."""
from pathlib import Path
import os


def desktop_string(value):
    return str(value).replace('\\', '\\\\').replace('\n', '\\n').replace('\r', '\\r')


def quote(value):
    # Exec arguments have a second quoting layer after Desktop Entry unescaping.
    # Literal percent signs must not become desktop field codes, e.g. %f.
    argument = str(value).replace('%', '%%')
    argument = ''.join('\\' + c if c in '\\"`$' else c for c in argument)
    return desktop_string('"' + argument + '"')


def main():
    root = Path(__file__).resolve().parent
    applications = Path(os.environ.get('XDG_DATA_HOME') or Path.home()/'.local/share')/'applications'
    applications.mkdir(parents=True, exist_ok=True)
    launcher = applications/'ironwatch.desktop'
    launcher.write_text('[Desktop Entry]\nType=Application\nName=IronWatch\nComment=Linux hardware telemetry and drive diagnostics\n'
        + 'Exec=python3 ' + quote(root/'server.py') + ' --desktop\n'
        + 'Icon=' + desktop_string(root/'static/icon.svg') + '\nTerminal=false\nCategories=System;Monitor;\nStartupNotify=true\n')
    print(f'Installed {launcher}. Keep the app folder at {root}.')


if __name__ == '__main__':
    main()
