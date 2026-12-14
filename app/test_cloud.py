"""Free-host setup and scheduling guards; real prediction parity is checked separately."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'cloud'))
import setup_runtime
import backend


class CloudSetupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.app = Path(self.temp.name)
        for name in setup_runtime.VERSIONS:
            target = self.app / 'environments' / name
            (target / 'sklearn').mkdir(parents=True)
            (target / 'sklearn/__init__.py').touch()
            (target / 'ready.json').write_text('[]')

    def tearDown(self):
        self.temp.cleanup()

    def test_distinct_clean_processes_verify_both_versions(self):
        results = [SimpleNamespace(), SimpleNamespace(stdout='1.7.1\n'), SimpleNamespace(stdout='1.6.1\n')]
        with patch.object(setup_runtime.subprocess, 'run', side_effect=results) as run:
            self.assertEqual(setup_runtime.initialize_runtime(self.app), setup_runtime.VERSIONS)
        calls = run.call_args_list
        self.assertNotEqual(calls[1].args[0][-1], calls[2].args[0][-1])
        self.assertIn('-s', calls[1].args[0])
        self.assertNotIn('PYTHONPATH', calls[1].kwargs['env'])

    def test_wrong_version_does_not_fall_back_to_ui_environment(self):
        with patch.object(setup_runtime.subprocess, 'run', side_effect=[SimpleNamespace(), SimpleNamespace(stdout='1.6.1\n')]):
            with self.assertRaisesRegex(RuntimeError, 'awards_risk must use scikit-learn 1.7.1'):
                setup_runtime.initialize_runtime(self.app)

    def test_missing_target_is_reported(self):
        (self.app / 'environments/awards_risk/ready.json').unlink()
        with patch.object(setup_runtime.subprocess, 'run', return_value=SimpleNamespace()):
            with self.assertRaisesRegex(RuntimeError, 'environment is incomplete'):
                setup_runtime.initialize_runtime(self.app)

    def test_python_version_is_explicit(self):
        with patch.object(setup_runtime.sys, 'version_info', (3, 14)):
            with self.assertRaisesRegex(RuntimeError, 'Select Python 3.13'):
                setup_runtime.initialize_runtime(self.app)


class LowMemorySchedulingTests(unittest.TestCase):
    def test_cloud_requests_serialize_without_changing_default_mode(self):
        for mode, expected_peak in [('1', 1), ('0', 2)]:
            with self.subTest(mode=mode):
                guard = threading.Lock()
                active = 0
                peak = 0

                def task(*args):
                    nonlocal active, peak
                    with guard:
                        active += 1
                        peak = max(peak, active)
                    time.sleep(.05)
                    with guard:
                        active -= 1
                    return 'scheduler sentinel'

                with patch.dict('os.environ', {'FILMSLATE_LOW_MEMORY': mode}), patch.object(backend, '_score', side_effect=task):
                    with ThreadPoolExecutor(max_workers=2) as pool:
                        values = list(pool.map(lambda _: backend.score(None, 'Cannes', 2022), range(2)))
                self.assertEqual(values, ['scheduler sentinel'] * 2)
                self.assertEqual(peak, expected_peak)

    def test_failed_request_releases_queue(self):
        with patch.dict('os.environ', {'FILMSLATE_LOW_MEMORY': '1'}), patch.object(backend, '_score', side_effect=[RuntimeError('test'), 'released']):
            with self.assertRaises(RuntimeError):
                backend.score(None, 'Cannes', 2022)
            self.assertEqual(backend.score(None, 'Cannes', 2022), 'released')


if __name__ == '__main__':
    unittest.main()
