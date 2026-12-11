"""Tests for the registered Turnitout conformal action and cache upgrade."""

import json
import os
import tempfile
import unittest

import numpy as np

import conformal


class TurnitoutActionTests(unittest.TestCase):
    def test_route_contains_the_turnitout_action(self):
        self.assertIn(("turnitout", 1024), conformal.DEFAULT_ROUTE)

    def test_detector_family_registers_the_turnitout_action(self):
        self.assertIn("turnitout", conformal.active_detectors())
        self.assertEqual(
            len(conformal.active_detectors()) * len(conformal.BUDGETS), 20)

    def test_prefix_doc_scores_aggregates_word_marks(self):
        docs = ["word " * 200]

        def marks(_doc):
            return [1] + [0] * 199

        scores = conformal.prefix_doc_scores(docs, marks)
        self.assertEqual(scores.shape, (1, len(conformal.BUDGETS)))
        for j, budget in enumerate(conformal.BUDGETS):
            self.assertAlmostEqual(scores[0, j], 1.0 / min(budget, 199))

    def test_turnitout_doc_scores_are_nonzero_for_layer_evidence(self):
        doc = ("In order to provide a robust framework, we scrutinize the "
               "multifaceted interplay between systems. " * 20)
        scores = conformal.turnitout_doc_scores([doc])
        self.assertEqual(scores.shape, (1, len(conformal.BUDGETS)))
        self.assertGreater(scores[0, 0], 0.0)


class TurnitoutCacheUpgradeTests(unittest.TestCase):
    def test_upgrade_adds_turnitout_columns_and_manifest(self):
        old_detectors = [d for d in conformal.active_detectors()
                         if d != "turnitout"]
        old_actions = [(d, b) for d in old_detectors for b in conformal.BUDGETS]
        m, n_dev = 10, 5
        docs = [f"document {i} " + "word " * 60 for i in range(m + n_dev)]
        dev_docs, cal_docs = docs[:n_dev], docs[n_dev:]

        rng = np.random.default_rng(7)
        cal_scores = rng.normal(size=(m, len(old_actions)))
        dev_old = rng.normal(size=(n_dev, len(old_actions)))
        cal_slop = np.zeros((m, len(conformal.BUDGETS)))
        cal_slop[0, 0] = 0.25
        cal_slop[3, 1] = 0.125
        dev_slop = np.zeros((n_dev, len(conformal.BUDGETS)))
        dev_slop[2, 3] = 0.5
        cal_tt = np.zeros((m, len(conformal.BUDGETS)))
        cal_tt[1, 0] = 0.5
        cal_tt[4, 3] = 0.25
        dev_tt = np.zeros((n_dev, len(conformal.BUDGETS)))
        dev_tt[1, 0] = 0.5

        slop_cols = {b: old_actions.index(("slop", b))
                     for b in conformal.BUDGETS}
        for j, b in enumerate(conformal.BUDGETS):
            cal_scores[:, slop_cols[b]] = cal_slop[:, j]
            dev_old[:, slop_cols[b]] = dev_slop[:, j]

        old_config = dict(conformal.config_dict())
        old_config["detectors"] = old_detectors
        old_config["route"] = [[d, b] for d, b in conformal.DEFAULT_ROUTE
                              if d != "turnitout"]
        old = conformal.CalibrationBundle(
            cal_scores=cal_scores,
            cal_maxima=np.zeros(m),
            g_mu=np.zeros(len(old_actions)),
            g_sigma=np.ones(len(old_actions)),
            futility_thr=-1.0,
            n_dev=n_dev,
            m=m,
            corpus=conformal.CORPUS,
            manifest={"schema_version": 2, "config": old_config,
                      "m": m, "n_dev": n_dev, "corpus": conformal.CORPUS},
        )

        original = (conformal.fetch_human_docs, conformal.score_docs,
                    conformal.slop_doc_scores, conformal.turnitout_doc_scores)
        conformal.fetch_human_docs = lambda n, corpus=None, progress=None: docs
        conformal.score_docs = lambda docs, progress=None: dev_old
        # The upgrade calls slop_doc_scores only for cal_docs and
        # turnitout_doc_scores for both splits; key off lengths.
        conformal.slop_doc_scores = lambda docs: cal_slop if len(docs) == m else dev_slop
        conformal.turnitout_doc_scores = lambda docs: cal_tt if len(docs) == m else dev_tt
        try:
            with tempfile.TemporaryDirectory() as tmp:
                path = os.path.join(tmp, "cal.npz")
                old.save(path)
                # save() writes the live config; restore the old manifest so
                # the upgrade sees the pre-turnitout family it expects.
                with open(path + ".json", "w") as stream:
                    json.dump({"schema_version": 2, "config": old_config,
                               "m": m, "n_dev": n_dev,
                               "corpus": conformal.CORPUS}, stream)
                upgraded = conformal.upgrade_bundle_for_turnitout(path, old)
                self.assertIsNotNone(upgraded)
                self.assertEqual(upgraded.cal_scores.shape,
                                 (m, len(conformal._all_actions())))
                self.assertTrue(upgraded.selfcheck())
                self.assertTrue(upgraded.verify_manifest())
                self.assertIn("turnitout",
                              upgraded.manifest["config"]["detectors"])
        finally:
            (conformal.fetch_human_docs, conformal.score_docs,
             conformal.slop_doc_scores, conformal.turnitout_doc_scores) = original


if __name__ == "__main__":
    unittest.main()
