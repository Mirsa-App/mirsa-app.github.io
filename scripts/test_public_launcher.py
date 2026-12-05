"""Offline source and throttle tests. Never downloads, runs the installer or contacts Apple."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

SOURCE = Path(__file__).resolve().parents[1] / 'm.py'
spec = importlib.util.spec_from_file_location('public_launcher', SOURCE)
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.docs = Path(self.temp.name)
        self.state = self.docs / '.mirsa-web' / 'attempt.json'

    def start(self, now=1000):
        with launcher.attempt_gate(self.docs, clock=lambda: now):
            pass

    def test_all_five_languages_have_all_messages(self):
        for key, translations in launcher.MESSAGES.items():
            self.assertEqual(set(translations), {'ar','en','de','kmr','ckb'})
            for language in translations:
                with mock.patch.dict(os.environ, {'MIRSA_LANG': language}):
                    self.assertNotIn('{seconds}', launcher.message(key, seconds=60))

    def test_cooldown_then_success_releases_rejected_lock(self):
        self.start()
        with self.assertRaises(SystemExit): self.start(1059)
        self.start(1060)
        self.assertEqual(json.loads(self.state.read_text()), {'started':1060})

    def test_concurrent_and_interrupted_run(self):
        with self.assertRaises(RuntimeError):
            with launcher.attempt_gate(self.docs, clock=lambda:1000):
                with self.assertRaises(SystemExit): self.start(1060)
                raise RuntimeError('interrupted')
        self.start(1060)

    def test_second_process_sees_cooldown(self):
        self.start()
        code = f'''import importlib.util,pathlib
s=importlib.util.spec_from_file_location('m',{str(SOURCE)!r});m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
with m.attempt_gate(pathlib.Path({str(self.docs)!r}),clock=lambda:1001):pass
'''
        result = subprocess.run([sys.executable,'-c',code],capture_output=True,text=True)
        self.assertNotEqual(result.returncode,0)
        self.assertIn('59',result.stderr)

    def test_clock_rollback_starts_one_new_cooldown(self):
        self.start(1000)
        with self.assertRaises(SystemExit): self.start(500)
        self.assertEqual(json.loads(self.state.read_text())['started'],500)
        self.start(560)

    def test_state_bounded_and_bad_values_fail_closed(self):
        self.start()
        for raw in ['x','[]','{}','{"started":true}','{"started":-1}','{"started":NaN}','{"started":Infinity}','x'*257]:
            self.state.write_text(raw)
            with self.assertRaises(SystemExit): self.start(1100)

    def test_interrupted_empty_state_waits_once(self):
        self.start()
        self.state.write_text('')
        with self.assertRaises(SystemExit): self.start(1100)
        self.start(1160)

    def test_network_errors_are_safe_and_localized(self):
        home=self.docs/'home';docs=home/'Documents';docs.mkdir(parents=True)
        previous=os.getcwd()
        try:
            with mock.patch.object(launcher.pathlib.Path,'home',return_value=home), mock.patch.object(launcher,'launch',side_effect=OSError('PRIVATE-secret/path')),mock.patch.dict(os.environ,{'MIRSA_LANG':'ar'}):
                with self.assertRaises(SystemExit) as caught:launcher.main()
                self.assertNotIn('PRIVATE',str(caught.exception))
                self.assertIn('بأمان',str(caught.exception))
        finally: os.chdir(previous)

    def test_download_read_is_bounded(self):
        class Response:
            def read(self,limit):
                self.limit=limit
                return b'x'*limit
            def __enter__(self):return self
            def __exit__(self,*args):pass
        response=Response()
        with mock.patch.object(launcher.urllib.request,'urlopen',return_value=response),mock.patch.object(launcher.runpy,'run_path') as run:
            with self.assertRaises(SystemExit):launcher.launch()
            self.assertEqual(response.limit,launcher.MAX_PINNED_FILE_BYTES+1)
            run.assert_not_called()

    def test_private_permissions(self):
        self.start()
        self.assertEqual(self.state.stat().st_mode & 0o777,0o600)
        self.assertEqual(self.state.parent.stat().st_mode & 0o777,0o700)
        self.state.chmod(0o644)
        with self.assertRaises(SystemExit): self.start(1100)

    def test_directory_permissions_fail_closed(self):
        self.start()
        self.state.parent.chmod(0o755)
        with self.assertRaises(SystemExit): self.start(1100)

    def test_state_symlink_does_not_change_target(self):
        self.start(); self.state.unlink()
        target=self.docs/'target'; target.write_text('original')
        self.state.symlink_to(target)
        with self.assertRaises(SystemExit): self.start(1100)
        self.assertEqual(target.read_text(),'original')

    def test_state_directory_symlink(self):
        target=self.docs/'target'; target.mkdir()
        (self.docs/'.mirsa-web').symlink_to(target)
        with self.assertRaises(SystemExit): self.start()
        self.assertFalse((target/'attempt.json').exists())

    def test_hardlink_does_not_change_target(self):
        self.start()
        other=self.docs/'copy'; os.link(self.state,other)
        before=other.read_bytes()
        with self.assertRaises(SystemExit): self.start(1100)
        self.assertEqual(other.read_bytes(),before)

    def test_hash_mismatch_never_executes_or_writes(self):
        class Response:
            def read(self, limit): return b'untrusted'
            def __enter__(self): return self
            def __exit__(self,*args): pass
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(launcher.urllib.request,'urlopen',return_value=Response()), mock.patch.object(launcher.runpy,'run_path') as run:
            previous=os.getcwd()
            try:
                os.chdir(folder)
                with self.assertRaises(SystemExit): launcher.launch()
                self.assertEqual(list(Path(folder).iterdir()),[])
                run.assert_not_called()
            finally: os.chdir(previous)

    def test_both_hashes_checked_before_any_write(self):
        import hashlib
        class Response:
            def __init__(self,data):self.data=data
            def read(self,limit):return self.data[:limit]
            def __enter__(self):return self
            def __exit__(self,*args):pass
        valid=b'bootstrap'
        files=(('mirsa-terminal-bootstrap.py','bootstrap.py',hashlib.sha256(valid).hexdigest()),('mirsa-terminal-release.json','review-release.json','0'*64))
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(launcher,'FILES',files), mock.patch.object(launcher.urllib.request,'urlopen',side_effect=[Response(valid),Response(b'wrong')]), mock.patch.object(launcher.runpy,'run_path') as run:
            previous=os.getcwd()
            try:
                os.chdir(folder)
                with self.assertRaises(SystemExit): launcher.launch()
                self.assertEqual(list(Path(folder).iterdir()),[])
                run.assert_not_called()
            finally: os.chdir(previous)

if __name__=='__main__': unittest.main()
