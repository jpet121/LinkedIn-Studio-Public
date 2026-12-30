"""Check the launch files shipped with LinkedIn Studio."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent


class Launchers(unittest.TestCase):
    def test_launch_files(self):
        windows = (ROOT / 'Start.cmd').read_text()
        self.assertIn('cd /d "%~dp0"', windows)
        self.assertIn('python -B studio.py --open', windows)
        for name in ('Start.command', 'Start.sh', 'Start.desktop'):
            path = ROOT / name
            self.assertNotIn(b'\r', path.read_bytes())
            if os.name == 'posix':
                self.assertTrue(os.access(path, os.X_OK), name)
        desktop = (ROOT / 'Start.desktop').read_text()
        self.assertIn('Terminal=true', desktop)
        self.assertIn('Start.sh', desktop)
        self.assertIn('${1:?}', desktop)
        self.assertIn('exec sh ./Start.command', (ROOT / 'Start.sh').read_text())
        self.assertIn('%k', desktop)
        validator = shutil.which('desktop-file-validate')
        if validator:
            subprocess.run([validator, str(ROOT / 'Start.desktop')], check=True, timeout=10)

    @unittest.skipUnless(os.name == 'posix', 'POSIX launcher test')
    def test_shell_launcher_from_another_folder(self):
        with tempfile.TemporaryDirectory() as temporary:
            parent = Path(temporary)
            project = parent / 'Project with spaces'
            project.mkdir()
            launcher = shutil.copy2(ROOT / 'Start.command', project)
            fake_python = parent / 'python3'
            fake_python.write_text('#!/bin/sh\nprintf "%s\\n" "$PWD" "$@"\n')
            fake_python.chmod(0o755)
            result = subprocess.run([launcher], cwd=parent,
                                    env={**os.environ, 'PATH': str(parent) + os.pathsep + os.environ['PATH']},
                                    capture_output=True, text=True, check=True, timeout=10)
            self.assertEqual(result.stdout.splitlines(), [str(project.resolve()), '-B', 'studio.py', '--open'])


if __name__ == '__main__':
    unittest.main()
