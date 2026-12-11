import math
import tempfile
import unittest
from pathlib import Path

import numpy as np

import conformal
import docutils
import slop
from burnwatch.domain.stats import (
    DEFAULT_LENGTH_EDGES,
    length_stratum,
    mondrian_conformal_p,
)


class ConformalCoreTests(unittest.TestCase):
    def test_rank_uses_conservative_tie_rule(self):
        self.assertEqual(conformal.conformal_p([1.0, 1.0, 0.2], 1.0), 0.75)
        self.assertEqual(conformal.conformal_p([0.1, 0.2, 0.3], 0.9), 0.25)

    def test_resolution_counts_match_theory(self):
        self.assertEqual(conformal.resolution_b(0, 0.01), 99)
        self.assertEqual(conformal.resolution_a(0, 0.01, 1 / 12), 1199)
        self.assertEqual(conformal.resolution_a(0, 0.001, 1 / 12), 11999)
        self.assertEqual(conformal.resolution_a(260, 0.01, 1 / 16), 1599)

    def test_sparse_a_plan_uses_one_full_weight_action(self):
        plan = conformal.a_weight_plan(4000, 0.05, 20, sparse=True)
        self.assertEqual(plan["n_active"], 1)
        self.assertEqual(plan["w"], 1.0)
        self.assertTrue(plan["resolution_ok"])
        weights = conformal.default_a_weights(4000, 0.05, sparse=True)
        self.assertEqual(weights[conformal.DEFAULT_A_ACTION], 1.0)
        self.assertAlmostEqual(sum(weights.values()), 1.0)
        self.assertEqual(sum(1 for w in weights.values() if w > 0), 1)

    def test_simes_resolution_matches_the_manuscript_table(self):
        self.assertAlmostEqual(conformal.harmonic(12), 3.103210678, places=8)
        self.assertAlmostEqual(conformal.harmonic(16), 3.380728993, places=8)
        # Table 2, row 3: m >= ceil(H_12/alpha) - 1
        self.assertEqual(conformal.resolution_simes(0.05, 12), 62)
        self.assertEqual(conformal.resolution_simes(0.01, 12), 310)
        self.assertEqual(conformal.resolution_simes(0.001, 12), 3103)
        # perfectly dependent ranks collapse to the single-hypothesis count
        self.assertEqual(conformal.resolution_simes(0.01, 12, corrected=False), 99)
        # row 1 for comparison: equal Bonferroni weights at K = 12
        self.assertEqual(math.ceil(12 / 0.01) - 1, 1199)

    def test_simes_thresholds_and_first_viable_step(self):
        level = conformal.simes_level(0.05, 16, corrected=True)
        self.assertAlmostEqual(level, 0.05 / conformal.harmonic(16))
        self.assertEqual(conformal.simes_threshold(0.05, 16, 16, corrected=False), 0.05)
        # m = 260 at alpha = 0.05: the first threshold reaching 1/(m+1) is k = 5
        self.assertEqual(conformal.simes_first_viable_step(260, 0.05, 16), 5)
        # with m = 9 the grid floor 1/10 blocks every corrected step
        self.assertIsNone(conformal.simes_first_viable_step(9, 0.05, 16))

    def test_audit_and_reference_counts_match_the_manuscript_table(self):
        self.assertEqual([conformal.audit_zero_events(a) for a in (0.05, 0.01, 0.001)],
                         [59, 299, 2995])
        self.assertEqual([conformal.reference_tail_size(a) for a in (0.05, 0.01, 0.001)],
                         [200, 1000, 10000])
        self.assertEqual(conformal.reference_uniformity_size(), 18445)
        # the count really is the smallest N0 pushing the limit below alpha
        for alpha in (0.05, 0.01, 0.001):
            n0 = conformal.audit_zero_events(alpha)
            self.assertLess(1 - 0.05 ** (1.0 / n0), alpha)
            self.assertGreaterEqual(1 - 0.05 ** (1.0 / (n0 - 1)), alpha)

    def test_resolution_table_carries_simes_and_table2(self):
        table = conformal.resolution_table(260)
        n_actions = len(conformal.active_detectors()) * len(conformal.BUDGETS)
        self.assertEqual(table["n_actions"], n_actions)
        self.assertAlmostEqual(table["harmonic"], conformal.harmonic(n_actions))
        by_alpha = {row["alpha"]: row for row in table["rows"]}
        row = by_alpha[0.05]
        self.assertEqual(row["simes_m_req"],
                         conformal.resolution_simes(0.05, n_actions))
        self.assertTrue(row["simes_ok"])
        self.assertTrue(row["b_ok"])
        self.assertEqual(row["simes_first_step"], 6)
        self.assertFalse(by_alpha[0.01]["simes_ok"])   # needs m >= 359
        t2 = table["table2"]
        self.assertEqual([r["m"] for r in t2["calibration_a"]], [399, 1999, 19999])
        self.assertEqual([r["m"] for r in t2["calibration_b"]], [19, 99, 999])
        self.assertEqual([r["n0"] for r in t2["audit_zero_events"]], [59, 299, 2995])
        self.assertEqual([r["n_dev"] for r in t2["reference_tail"]], [200, 1000, 10000])
        self.assertEqual(t2["reference_uniformity"]["n_dev"], 18445)

    def test_validity_gate_uses_the_minimum_word_count(self):
        ok, reason = conformal.validity_gate("")
        self.assertFalse(ok)
        ok, reason = conformal.validity_gate("word " * conformal.MIN_TOKENS)
        self.assertTrue(ok)
        self.assertIsNone(reason)

    def test_route_contains_slop_action(self):
        self.assertIn(("slop", 1024), conformal.DEFAULT_ROUTE)

    def test_complete_route_freezes_after_failure_futility_stop(self):
        actions = conformal._all_actions()
        index = {action: i for i, action in enumerate(actions)}
        scores = __import__("numpy").zeros((1, len(actions)))
        scores[0, index[("ll", 128)]] = float("-inf")
        scores[0, index[("ll", 256)]] = 10.0
        maxima = conformal._route_stop_maxima(
            scores,
            conformal.DEFAULT_ROUTE,
            __import__("numpy").zeros(len(actions)),
            __import__("numpy").ones(len(actions)),
            0.0,
            index,
        )
        self.assertTrue(__import__("numpy").isneginf(maxima[0]))


class SlopTests(unittest.TestCase):
    def test_hard_markers_return_spans_and_categories(self):
        result = slop.scan(
            "It cannot be overstated. Let's be honest: the market rewards speed."
        )
        self.assertGreaterEqual(result["total"], 3)
        self.assertTrue(result["spans"])
        self.assertIn("structure", {span["category"] for span in result["spans"]})

    def test_soft_signals_are_reported_separately(self):
        result = slop.scan("Everyone really wants to simply move forward.")
        self.assertEqual(result["total"], 0)
        self.assertGreater(result["soft_total"], 0)

    def test_word_marks_match_text_length(self):
        text = "In today's digital landscape, teams navigate uncertainty."
        self.assertEqual(len(slop.per_word_marks(text)), len(text.split()))


class DocumentValidationTests(unittest.TestCase):
    def test_allowed_plain_text_extracts(self):
        data = b"A plain text document."
        ok, error = docutils.validate("sample.txt", data)
        self.assertTrue(ok)
        self.assertIsNone(error)
        self.assertEqual(docutils.extract_text("sample.txt", data), "A plain text document.")

    def test_unsupported_extension_is_rejected(self):
        ok, error = docutils.validate("sample.exe", b"MZ")
        self.assertFalse(ok)
        self.assertIn("Unsupported file type", error)

    def test_oversized_file_is_rejected(self):
        ok, error = docutils.validate("sample.txt", b"x" * (docutils.MAX_FILE_BYTES + 1))
        self.assertFalse(ok)
        self.assertIn("too large", error)


class MondrianConformalTests(unittest.TestCase):
    def test_length_strata_boundaries(self):
        self.assertEqual(DEFAULT_LENGTH_EDGES, (128, 512))
        self.assertEqual(length_stratum("word " * 128), 0)
        self.assertEqual(length_stratum("word " * 129), 1)
        self.assertEqual(length_stratum("word " * 512), 1)
        self.assertEqual(length_stratum("word " * 513), 2)
        with self.assertRaises(ValueError):
            length_stratum("word", edges=(10, 10))

    def test_mondrian_p_uses_only_the_test_stratum(self):
        scores = [0.1, 0.2, 0.9, 0.95]
        strata = [0, 0, 1, 1]
        p, m_used, fallback = mondrian_conformal_p(
            scores, 0.93, strata, 1, min_stratum=1
        )
        self.assertAlmostEqual(p, 2.0 / 3.0)
        self.assertEqual(m_used, 2)
        self.assertFalse(fallback)
        pooled, pooled_m, _ = mondrian_conformal_p(
            scores, 0.93, strata, 1, min_stratum=3
        )
        self.assertAlmostEqual(pooled, 2.0 / 5.0)
        self.assertEqual(pooled_m, 4)

    def test_mondrian_p_falls_back_for_a_sparse_stratum(self):
        p, m_used, fallback = mondrian_conformal_p(
            [0.1, 0.2, 0.9], 0.85, [0, 0, 1], 1, min_stratum=2
        )
        self.assertAlmostEqual(p, 2.0 / 4.0)
        self.assertEqual(m_used, 3)
        self.assertTrue(fallback)

    def test_mondrian_p_handles_failure_and_misaligned_inputs(self):
        p, m_used, fallback = mondrian_conformal_p(
            [0.1, 0.2], float("-inf"), [0, 0], 0
        )
        self.assertEqual((p, m_used, fallback), (1.0, 0, True))
        with self.assertRaises(ValueError):
            mondrian_conformal_p([0.1], 0.5, [0, 1], 0)

    def test_screen_b_mondrian_path_reports_stratum(self):
        actions = conformal._all_actions()
        bundle = type("Bundle", (), {})()
        bundle.cal_scores = np.zeros((4, len(actions)))
        bundle.cal_maxima = np.array([0.0, 1.0, 2.0, 3.0])
        bundle.cal_strata = np.array([0, 0, 1, 1])
        bundle.stratum_edges = DEFAULT_LENGTH_EDGES
        bundle.g_mu = np.zeros(len(actions))
        bundle.g_sigma = np.ones(len(actions))
        bundle.futility_thr = -10.0
        bundle.m = 4
        bundle.n_actions = len(actions)
        bundle.action_index = {action: index for index, action in enumerate(actions)}
        pre = {action: 0.0 for action in conformal.DEFAULT_ROUTE}
        pre[conformal.DEFAULT_ROUTE[0]] = 3.0
        result = conformal.screen_b(
            "word " * 200, bundle, 0.7, pre=pre, mondrian=True, min_stratum=1
        )
        self.assertEqual(result["construction"], "Mondrian")
        self.assertEqual(result["stratum"], 1)
        self.assertEqual(result["m_stratum"], 2)
        self.assertFalse(result["stratum_fallback"])
        self.assertTrue(result["alert"])


if __name__ == "__main__":
    unittest.main()
