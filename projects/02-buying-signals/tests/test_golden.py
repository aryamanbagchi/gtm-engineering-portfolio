"""Golden tests (CP1b): the generalisation must not change lemlist by one byte.

Compares fresh outputs with tests/fixtures/golden/ (recorded before the change by `python3 tests/golden.py capture`).
The lemlist part is skipped when the git-ignored workspace or goldens are absent (e.g. a public clone).
"""
import hashlib
import json
import unittest
from pathlib import Path

import golden

MANIFEST = golden.GOLDEN / "MANIFEST.json"


@unittest.skipUnless(MANIFEST.exists(), "no recorded goldens (git-ignored)")
class GoldenTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        cls.fresh = golden.compute(include_lemlist=golden.SRC.is_dir())

    def _check(self, prefix):
        names = [n for n in self.manifest if n.startswith(prefix)]
        self.assertTrue(names, "no goldens for " + prefix)
        for n in names:
            self.assertIn(n, self.fresh, n + " not produced")
            got = hashlib.sha256(self.fresh[n].encode()).hexdigest()
            if got != self.manifest[n]:
                self.fail("%s differs from the golden (see tests/fixtures/golden/%s)" % (n, n))

    def test_fixture_demo_desk_byte_identical(self):
        self._check("fixture/")

    @unittest.skipUnless(golden.SRC.is_dir(), "lemlist workspace absent")
    def test_lemlist_every_run_every_rule_version_identical(self):
        self._check("evaluate/")

    @unittest.skipUnless(golden.SRC.is_dir(), "lemlist workspace absent")
    def test_lemlist_rendered_desks_identical(self):
        self._check("render/")

    @unittest.skipUnless(golden.SRC.is_dir(), "lemlist workspace absent")
    def test_lemlist_v6_replay_identical(self):
        self._check("replay/")


if __name__ == "__main__":
    unittest.main()
