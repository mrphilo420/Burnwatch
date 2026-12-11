"""Tests for the Turnitout evasion-fingerprint layer."""

import json
import unittest

import slop
import turnitout_layer


class TurnitoutLayerTests(unittest.TestCase):
    def test_clean_text_has_no_layer_evidence(self):
        report = turnitout_layer.scan(
            "The cat sat on the mat. It was a sunny day. We went home.")
        self.assertEqual(report["total"], 0)
        self.assertEqual(report["hard_total"], 0)
        self.assertEqual(report["score"], 0)
        self.assertEqual(report["risk"], "low")
        self.assertEqual(report["classification"], "no layer evidence")

    def test_normal_academic_text_stays_low(self):
        text = (
            "We analyze the results using a finite-difference scheme. "
            "The method converges quickly and requires fewer iterations. "
            "The findings are consistent with prior work, and the error "
            "decreases with grid spacing. Further experiments will examine "
            "boundary conditions and stability.")
        report = turnitout_layer.scan(text)
        self.assertLess(report["score"], 15)
        self.assertEqual(report["hard_total"], 0)

    def test_ai_trigger_phrases_are_detected(self):
        text = (
            "The multifaceted framework provides a robust framework for the "
            "interplay between teams. State-of-the-art systems create a "
            "paradigm shift, and the potential is a double-edged sword.")
        report = turnitout_layer.scan(text)
        names = {signal["name"] for signal in report["signals"]}
        self.assertIn("multifaceted", names)
        self.assertIn("provides a robust framework", names)
        self.assertIn("the interplay between", names)
        self.assertIn("state-of-the-art", names)
        self.assertIn("paradigm shift", names)
        self.assertIn("double-edged sword", names)
        self.assertGreaterEqual(report["hard_total"], 5)

    def test_rare_register_cluster_is_detected(self):
        text = (
            "We scrutinize the data, corroborate the findings, delineate the "
            "boundary, and ascertain the upshot. The result is a conundrum "
            "that we elucidate in the next section.")
        report = turnitout_layer.scan(text)
        self.assertTrue(any(c["category"] == "register"
                            for c in report["clusters"]))
        self.assertGreaterEqual(report["metrics"]["rare_synonym_hits"], 4)
        self.assertEqual(report["classification"], "humanizer fingerprint")

    def test_invisible_unicode_and_homoglyphs_are_hard_artifacts(self):
        text = "hello\u200bworld p\u0430ypal"
        report = turnitout_layer.scan(text)
        self.assertEqual(report["metrics"]["unicode_hard"], 1)
        self.assertEqual(report["metrics"]["homoglyph_words"], 1)
        self.assertEqual(report["hard_total"], 2)
        self.assertGreaterEqual(report["score"], 15)
        self.assertEqual(report["classification"], "Unicode artifacts")
        spans = report["spans"]
        self.assertTrue(any(span.get("codepoint") == "U+200B" for span in spans))
        self.assertTrue(any(span["name"] == "mixed-script token" for span in spans))

    def test_unusual_space_is_soft(self):
        report = turnitout_layer.scan("alpha\u00a0beta")
        self.assertEqual(report["metrics"]["unicode_soft"], 1)
        self.assertEqual(report["metrics"]["unicode_hard"], 0)
        self.assertEqual(report["hard_total"], 0)

    def test_soft_hyphen_is_soft(self):
        report = turnitout_layer.scan("co\u00adoperate")
        self.assertEqual(report["metrics"]["unicode_hard"], 0)
        self.assertEqual(report["metrics"]["unicode_soft"], 1)

    def test_emoji_zwj_is_not_an_artifact(self):
        report = turnitout_layer.scan("family \U0001F468\u200D\U0001F469\u200D\U0001F467")
        self.assertEqual(report["metrics"]["unicode_hard"], 0)

    def test_slop_exposes_a_separate_layer_mark_stream(self):
        text = "The multifaceted framework provides a robust framework."
        marks = slop.turnitout_marks(text)
        self.assertEqual(len(marks), len(text.split()))
        self.assertGreater(sum(marks), 0)

    def test_slop_scan_carries_the_layer(self):
        text = ("The multifaceted framework provides a robust framework, "
                "and the interplay between teams is consequential.")
        result = slop.scan(text)
        self.assertIn("turnitout", result)
        self.assertGreaterEqual(result["combined_total"], result["total"])
        self.assertGreater(result["turnitout"]["hard_total"], 0)
        self.assertTrue(result["spans"])
        for span in result["spans"]:
            self.assertGreaterEqual(span["start"], 0)
            self.assertLessEqual(span["end"], len(text))
            self.assertLessEqual(span["start"], span["end"])

    def test_layer_report_is_json_serializable(self):
        report = turnitout_layer.scan(
            "We scrutinize the data and corroborate the findings.")
        json.dumps(report)

    def test_layer_marks_match_word_count(self):
        text = "hello\u200bworld p\u0430ypal and ordinary words"
        marks = turnitout_layer.per_word_marks(text)
        self.assertEqual(len(marks), len(text.split()))
        self.assertGreater(sum(marks), 0)

    def test_span_cap_keeps_counts_and_reports_truncation(self):
        text = "We scrutinize, corroborate, delineate, and ascertain. " * 20
        full = turnitout_layer.scan(text)
        capped = turnitout_layer.scan(text, max_spans=10)
        self.assertEqual(full["total"], capped["total"])
        self.assertEqual(capped["spans_truncated"], len(full["spans"]) - 10)
        self.assertEqual(len(capped["spans"]), 10)

    def test_compression_metrics_need_enough_text(self):
        short = turnitout_layer.scan("short text")
        self.assertFalse(short["metrics"]["compression"]["available"])
        long_text = " ".join(["alpha beta gamma delta"] * 20)
        long_report = turnitout_layer.scan(long_text)
        self.assertTrue(long_report["metrics"]["compression"]["available"])
        self.assertIn("zlib_ratio", long_report["metrics"]["compression"])


if __name__ == "__main__":
    unittest.main()
