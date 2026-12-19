"""AI Check's Overall (app/checkers/overall.py via run_checks.check): weighted average of the checkers that scored,
zero weight for checkers that couldn't score, verdict thresholds and reasons. No model, no Node needed: the checker
functions are fakes returning fixed outputs, except the last test, which runs the real runner if node is installed."""
import json, os, shutil, subprocess, sys, unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECKERS = os.path.join(REPO, "app", "checkers")
sys.path.insert(0, CHECKERS)
import overall as ov  # noqa: E402
import run_checks as rc  # noqa: E402

TEXT = " ".join(["word"] * 300) + "."

AVOID_REASONS = {
    "issues": [
        {"type": "tier1", "text": "delve", "severity": "high"},
        {"type": "tier1", "text": "delve into", "severity": "high"},
        {"type": "tier1", "text": "testament to", "severity": "high"},
        {"type": "transition", "text": "Moreover", "severity": "medium"},
        {"type": "transition", "text": "Furthermore", "severity": "medium"},
        {"type": "negative-parallelism", "text": "is not just a skill; it is", "severity": "high"},
        {"type": "uniformity", "text": "Sentence lengths cluster around 13 words (low variation)", "severity": "medium"},
    ],
    "type_counts": {"tier1": 3, "transition": 2, "negative-parallelism": 1, "uniformity": 1},
    "flagged_passages": [],
}
LYNOTE_REASONS = {"signals": [
    {"name": "formulaic_markers", "strength": 1.0, "note": "Matched 9 common AI-like phrase patterns."},
    {"name": "low_burstiness", "strength": 0.63, "note": "Sentence-length variation is low; burstiness=0.23."},
    {"name": "compressibility", "strength": 0.2, "note": "Compression ratio=0.55."},   # under 0.5: not a reason
]}


def fake(score, words=300, reasons=None, note="ok"):
    def fn(_text):
        if score is None:
            return None, note, {}
        return float(score), note, dict(reasons or {}, words_scored=words)
    return fn


def run(avoid, lynote, text=TEXT):
    return rc.check(text, [("avoid-ai-writing", "AI Writing Detector (avoid-ai-writing)", avoid),
                           ("lynote", "Lynote AI Text Detector (local)", lynote)])


class OverallTest(unittest.TestCase):
    def test_weighted_average_full_coverage(self):
        out = run(fake(40), fake(60))
        o = out["overall"]
        a, l = ov.WEIGHTS["avoid-ai-writing"]["base"], ov.WEIGHTS["lynote"]["base"]
        self.assertAlmostEqual(o["score"], round((a * 40 + l * 60) / (a + l), 1))
        self.assertEqual(o["coverage"], 1.0)
        shares = {w["id"]: w["share"] for w in o["weights"]}
        self.assertAlmostEqual(shares["avoid-ai-writing"] + shares["lynote"], 1.0, places=2)
        self.assertGreater(shares["avoid-ai-writing"], shares["lynote"])   # the better-grounded checker counts more
        self.assertEqual(out["average"], 50)   # the plain average stays for the Deeper look Worker
        self.assertEqual([r["id"] for r in out["results"]], ["avoid-ai-writing", "lynote"])
        self.assertNotIn("words_scored", out["results"][0]["reasons"])   # moved up to the result row
        self.assertEqual(out["results"][0]["words_scored"], 300)

    def test_coverage_scales_weight_by_words_scored(self):
        # 125 words: avoid-ai-writing at 125/150, Lynote at 125/250
        o = run(fake(20, words=125), fake(80, words=125))["overall"]
        wa = ov.WEIGHTS["avoid-ai-writing"]["base"] * 125 / 150
        wl = ov.WEIGHTS["lynote"]["base"] * 125 / 250
        self.assertAlmostEqual(o["score"], round((wa * 20 + wl * 80) / (wa + wl), 1))
        self.assertAlmostEqual(o["coverage"], round((wa + wl) / 1.0, 3))

    def test_checker_that_cannot_score_gets_zero_weight(self):
        o = run(fake(30), fake(None, note="not scored: needs at least 80 words (got 50)"))["overall"]
        self.assertEqual(o["score"], 30.0)   # only avoid-ai-writing counts, however low Lynote's number would be
        w = {x["id"]: x for x in o["weights"]}
        self.assertEqual(w["lynote"]["share"], 0.0)
        self.assertEqual(w["lynote"]["coverage"], 0.0)
        self.assertIsNone(w["lynote"]["score"])
        self.assertIn("1 checker", o["note"])

    def test_broken_checker_gets_zero_weight(self):
        def boom(_t):
            raise RuntimeError("node missing")
        out = run(boom, fake(70))
        self.assertTrue(out["results"][0]["note"].startswith("error:"))
        self.assertEqual(out["overall"]["score"], 70.0)

    def test_nothing_scored(self):
        o = run(fake(None), fake(None))["overall"]
        self.assertIsNone(o["score"])
        self.assertIsNone(o["verdict"])
        self.assertEqual(o["reasons"], [])
        self.assertIn("No checker", o["note"])

    def test_verdict_thresholds(self):
        self.assertEqual(ov.verdict(0)[0], "Low AI signals")
        self.assertEqual(ov.verdict(19.9)[0], "Low AI signals")
        self.assertEqual(ov.verdict(20)[0], "Some AI signals")
        self.assertEqual(ov.verdict(39.9)[0], "Some AI signals")
        self.assertEqual(ov.verdict(40)[0], "Strong AI signals")
        self.assertEqual(ov.verdict(100), ("Strong AI signals", "strong"))
        self.assertEqual(run(fake(10), fake(10))["overall"]["level"], "low")
        self.assertEqual(run(fake(30), fake(30))["overall"]["level"], "some")
        self.assertEqual(run(fake(55), fake(45))["overall"]["level"], "strong")

    def test_scores_are_clamped_and_inverted_when_asked(self):
        self.assertEqual(ov.normalize(140, {}), 100.0)
        self.assertEqual(ov.normalize(-5, {}), 0.0)
        self.assertEqual(ov.normalize(30, {"invert": True}), 70.0)

    def test_unknown_checker_uses_default_weight(self):
        out = rc.check(TEXT, [("avoid-ai-writing", "A", fake(0)), ("new-one", "New", fake(100))])
        d, a = ov.DEFAULT["base"], ov.WEIGHTS["avoid-ai-writing"]["base"]
        self.assertAlmostEqual(out["overall"]["score"], round(100 * d / (a + d), 1))

    def test_reasons_come_from_checker_findings(self):
        text = ("This is one sentence of about the same length as the rest. " * 20).strip()
        o = run(fake(45, reasons=AVOID_REASONS), fake(50, reasons=LYNOTE_REASONS), text=text)["overall"]
        r = o["reasons"]
        self.assertEqual(len(r), 3)
        # AI-typical words: both checkers flag it, avoid-ai-writing's phrases with the count, "delve into" folded into "delve"
        self.assertTrue(r[0].startswith("AI-typical words (3): delve, \"testament to\""), r[0])
        self.assertIn("(avoid-ai-writing + Lynote)", r[0])
        self.assertNotIn("delve into", r[0])
        # even sentence lengths uses run_checks' sentence_lengths numbers and credits both checkers
        sl = [x for x in r if x.startswith("Even sentence lengths")]
        self.assertEqual(len(sl), 1)
        self.assertIn("SD 0.0", sl[0])
        self.assertIn("avoid-ai-writing + Lynote", sl[0])
        # Lynote's weak compressibility signal (0.2) is never a reason
        self.assertFalse(any("Repetitive" in x for x in r))
        self.assertTrue(any(x.startswith("Negative parallelism") or x.startswith("Stock transitions") for x in r))

    def test_lynote_only_reason_uses_its_note(self):
        o = run(fake(0), fake(15, reasons={"signals": [
            {"name": "transition_density", "strength": 1.0, "note": "Found 3 explicit discourse transitions across 160 words."}]}))["overall"]
        self.assertEqual(o["reasons"], ["Stock transitions: Found 3 explicit discourse transitions across 160 words (Lynote)"])
        self.assertEqual(o["level"], "low")

    def test_clean_text_has_no_reasons(self):
        o = run(fake(0, reasons={"issues": []}), fake(5, reasons={"signals": []}))["overall"]
        self.assertEqual(o["reasons"], [])

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_real_runner_prints_overall(self):
        sample = ("In today's fast-paced world, it is important to note that effective communication is a testament to "
                  "strong leadership. Moreover, leaders must delve into the nuanced dynamics of their teams. Furthermore, "
                  "they need to unlock the full potential of every member. Additionally, a comprehensive approach to "
                  "feedback fosters a culture of trust. However, it is not only about giving feedback but also about "
                  "receiving it. Therefore, leaders should create safe spaces where ideas can flourish. Ultimately, this "
                  "leads to better outcomes for everyone involved. In conclusion, effective communication is not just a "
                  "skill; it is a cornerstone of organizational success. By embracing transparency, leveraging feedback, "
                  "and fostering collaboration, leaders can navigate the complex landscape of modern work.")
        p = subprocess.run([sys.executable, "-I", os.path.join(CHECKERS, "run_checks.py")], input=sample.encode(),
                           capture_output=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stderr.decode())
        o = json.loads(p.stdout)["overall"]
        self.assertIsNotNone(o["score"])
        self.assertIn(o["level"], ("some", "strong"))
        self.assertTrue(o["reasons"])


if __name__ == "__main__":
    unittest.main()
