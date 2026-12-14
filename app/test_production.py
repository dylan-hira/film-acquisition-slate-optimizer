"""Startup configuration checks without installing packages or loading models."""
import json
from pathlib import Path
import tempfile
import unittest

from start_production import production_command


class ProductionStartupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        for name, version in [('awards_risk', '1.7.1'), ('revenue', '1.6.1')]:
            target = self.root / 'environments' / name
            (target / 'sklearn').mkdir(parents=True)
            (target / 'sklearn/__init__.py').touch()
            (target / 'ready.json').write_text(json.dumps([f'scikit-learn=={version}']))
        (self.root / 'cache').mkdir()
        (self.root / 'cache/original_text_basis.joblib').touch()

    def tearDown(self):
        self.temp.cleanup()

    def test_host_port_and_secure_flags_without_installer(self):
        command = production_command(self.root, {'PORT': '12345'})
        self.assertIn('--server.port=12345', command)
        self.assertIn('--server.address=0.0.0.0', command)
        self.assertIn('--server.enableCORS=true', command)
        self.assertIn('--server.enableXsrfProtection=true', command)
        self.assertIn('--server.enableAgentApi=false', command)
        self.assertIn('--server.enableStaticServing=false', command)
        self.assertNotIn('pip', command)
        self.assertNotIn('launch.py', command)
        self.assertNotIn('setup.py', command)

    def test_invalid_ports_fail_before_startup(self):
        for value in ['', 'abc', '0', '65536', '-1']:
            with self.subTest(port=value), self.assertRaises(ValueError):
                production_command(self.root, {'PORT': value})

    def test_wrong_or_missing_dependency_targets_fail(self):
        marker = self.root / 'environments/revenue/ready.json'
        marker.write_text(json.dumps(['scikit-learn==1.7.1']))
        with self.assertRaisesRegex(RuntimeError, 'Wrong revenue'):
            production_command(self.root, {})
        marker.unlink()
        with self.assertRaisesRegex(RuntimeError, 'Missing preinstalled revenue'):
            production_command(self.root, {})

    def test_missing_verified_text_cache_fails(self):
        (self.root / 'cache/original_text_basis.joblib').unlink()
        with self.assertRaisesRegex(RuntimeError, 'Missing verified text cache'):
            production_command(self.root, {})


if __name__ == '__main__':
    unittest.main()
