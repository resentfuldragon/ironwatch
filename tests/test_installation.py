import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]

class InstallationTests(unittest.TestCase):
    def run_installer(self, data, *args):
        return subprocess.run([sys.executable,str(ROOT/'installer.py'),*args],env={**os.environ,'XDG_DATA_HOME':str(data)},capture_output=True,text=True)

    def test_install_upgrade_and_uninstall(self):
        with tempfile.TemporaryDirectory(prefix='ironwatch install test ') as temp:
            data=Path(temp)/'data % test'
            for _ in range(2):
                result=self.run_installer(data)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertTrue((data/'ironwatch/server.py').is_file())
                self.assertTrue((data/'ironwatch/.ironwatch-install').is_file())
                self.assertIn('data %% test',(data/'applications/ironwatch.desktop').read_text())
                check=subprocess.run([sys.executable,str(data/'ironwatch/server.py'),'--help'],capture_output=True)
                self.assertEqual(check.returncode,0)
            result=subprocess.run([sys.executable,str(data/'ironwatch/installer.py'),'--uninstall'],env={**os.environ,'XDG_DATA_HOME':str(data)},capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertFalse((data/'ironwatch').exists())
            self.assertFalse((data/'applications/ironwatch.desktop').exists())

    def test_refuse_unmanaged_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            data=Path(temp)
            (data/'ironwatch').mkdir()
            sentinel=data/'ironwatch/keep.txt';sentinel.write_text('keep')
            self.assertNotEqual(self.run_installer(data).returncode,0)
            self.assertNotEqual(self.run_installer(data,'--uninstall').returncode,0)
            self.assertEqual(sentinel.read_text(),'keep')

    def test_refuse_symlink_target(self):
        with tempfile.TemporaryDirectory() as temp:
            data=Path(temp);(data/'elsewhere').mkdir()
            (data/'ironwatch').symlink_to(data/'elsewhere',target_is_directory=True)
            self.assertNotEqual(self.run_installer(data).returncode,0)
            self.assertTrue((data/'elsewhere').is_dir())
