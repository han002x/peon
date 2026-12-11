"""Distribution layout contract: source and machine-local state stay separate."""
from pathlib import Path
import subprocess
import sys
import unittest

from tools.ple_eval import KIT

HARNESS = Path(__file__).resolve().parents[1]
ROOT = HARNESS.parent


class RepositoryLayoutTests(unittest.TestCase):
    def test_profile_and_harness_are_sibling_sources(self):
        self.assertEqual(HARNESS.name, 'harness')
        self.assertTrue((ROOT / 'profile/distribution.yaml').is_file())
        self.assertTrue((HARNESS / 'tools/build_peon_candidate.py').is_file())
        self.assertFalse((ROOT / 'profile/.git').exists())
        self.assertFalse((ROOT / 'profile/.env').exists())

    def test_kit_remains_external_to_harness_source(self):
        self.assertEqual(KIT, ROOT / 'ple-kit')

    def test_candidate_builder_can_run_from_repository_root(self):
        result = subprocess.run([sys.executable, '-m', 'harness.tools.build_peon_candidate', '--help'],
                                cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('destination', result.stdout)

    def test_distribution_has_no_machine_local_approval_state(self):
        config = (ROOT / 'profile/config.yaml').read_text()
        self.assertNotIn('command_allowlist:', config)
        self.assertNotIn('onboarding:', config)
