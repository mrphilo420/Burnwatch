"""Tests for the modular-monolith boundary: manifests, jobs, and privacy."""

import json
import os
import tempfile
import unittest

import numpy as np

import conformal
from burnwatch.jobs import JobStore


class CalibrationManifestTests(unittest.TestCase):
    def _bundle(self):
        nA = len(conformal.active_detectors()) * len(conformal.BUDGETS)
        return conformal.CalibrationBundle(
            cal_scores=np.zeros((99, nA)), cal_maxima=np.zeros(99),
            g_mu=np.zeros(nA), g_sigma=np.ones(nA), futility_thr=-1.0,
            n_dev=10, m=99)

    def test_save_load_roundtrip_verifies_manifest(self):
        bundle = self._bundle()
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "cal.npz")
            bundle.save(path)
            loaded = conformal.CalibrationBundle.load(path)
            self.assertTrue(loaded.verify_manifest())
            self.assertEqual(loaded.manifest["schema_version"], 2)
            self.assertIn("npz_sha256", loaded.manifest)

    def test_legacy_meta_is_not_compatible(self):
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "legacy.npz")
            open(path, "wb").close()
            with open(path + ".json", "w") as f:
                json.dump({"base_model": "gpt2", "corpus": "imdb"}, f)
            self.assertFalse(conformal.cache_compatible(path))

    def test_checksum_mismatch_is_refused(self):
        bundle = self._bundle()
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "cal.npz")
            bundle.save(path)
            with open(path, "ab") as f:
                f.write(b"corruption")
            with self.assertRaises(ValueError):
                conformal.CalibrationBundle.load(path)

    def test_mondrian_strata_survive_a_roundtrip(self):
        nA = len(conformal.active_detectors()) * len(conformal.BUDGETS)
        strata = np.tile(np.array([0, 1]), 50)[:99]
        bundle = conformal.CalibrationBundle(
            cal_scores=np.zeros((99, nA)), cal_maxima=np.zeros(99),
            g_mu=np.zeros(nA), g_sigma=np.ones(nA), futility_thr=-1.0,
            n_dev=10, m=99, cal_strata=strata,
            stratum_edges=(128, 512))
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "cal.npz")
            bundle.save(path)
            loaded = conformal.CalibrationBundle.load(path)
            self.assertTrue(loaded.verify_manifest())
            np.testing.assert_array_equal(loaded.cal_strata, strata)
            self.assertEqual(loaded.stratum_edges, (128, 512))


class JobStoreTests(unittest.TestCase):
    def test_job_is_pollable_immediately(self):
        with tempfile.TemporaryDirectory() as root:
            store = JobStore(os.path.join(root, "jobs.sqlite3"))
            job = store.register({"id": "abc123", "kind": "screen",
                                  "status": "queued", "created": 1.0})
            found = store.get("abc123")
            self.assertIsNotNone(found)
            self.assertEqual(found["status"], "queued")
            self.assertIs(job, store.memory["abc123"])

    def test_restart_marks_orphans_failed(self):
        with tempfile.TemporaryDirectory() as root:
            path = os.path.join(root, "jobs.sqlite3")
            store = JobStore(path)
            store.register({"id": "orphan", "kind": "screen",
                            "status": "running", "created": 1.0})
            store.memory.clear()
            reopened = JobStore(path)
            reopened.fail_orphans()
            self.assertEqual(reopened.get("orphan")["status"], "error")


class PrivacyBoundaryTests(unittest.TestCase):
    def test_public_result_strips_text_and_filename(self):
        import app
        result = {"text": "secret", "A": {"text": "secret", "alert": True},
                  "file": {"name": "essay.docx", "n_words": 10}}
        clean = app._public_result(result)
        self.assertNotIn("text", clean)
        self.assertNotIn("text", clean["A"])
        self.assertNotIn("name", clean["file"])
        self.assertEqual(clean["file"]["n_words"], 10)


if __name__ == "__main__":
    unittest.main()
