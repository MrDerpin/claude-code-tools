"""Context health (2026-12-18): each context folder's state with one reason (empty, not learned, out of date, long,
too many samples, ok), in `conductor json`'s examples rows and `conductor context health`, and the one-click relearn."""
import json, os, time

from helpers import ConductorTest


class ContextHealth(ConductorTest):
    def setUp(self):
        super().setUp()
        self.put(os.path.join(self.home, "plugins", "notes", "plugin.json"),   # a plain (learn: false) context folder
                 json.dumps({"name": "Notes", "opens": "window", "view": "work", "buckets": ["notes"], "learn": False}))
        self.cli("examples")   # seeds the buckets (you/, the plugins' folders) with their READMEs

    def bucket(self, name):
        return os.path.join(self.home, "context", name)

    def add(self, bucket, name, text="sample\n", age_days=0):
        p = os.path.join(self.bucket(bucket), name)
        self.put(p, text)
        if age_days:
            t = time.time() - age_days * 86400
            os.utime(p, (t, t))
        return p

    def health(self):
        out = self.cli_json("context", "health", "--json")
        return out["summary"], {f["kind"]: f for f in out["folders"]}

    def test_a_folder_with_nothing_is_empty(self):
        _, h = self.health()
        self.assertEqual(h["writing"]["health"], "empty")
        self.assertIn("Learn", h["writing"]["health_reason"])
        self.assertEqual(h["notes"]["health"], "empty")   # learn off: Add files, no Learn
        self.assertFalse(h["writing"]["can_learn"])

    def test_samples_without_notes_are_not_learned_and_offer_learn(self):
        self.add("writing", "essay.md")
        _, h = self.health()
        self.assertEqual(h["writing"]["health"], "not learned")
        self.assertTrue(h["writing"]["can_learn"])
        self.assertEqual(h["writing"]["files"], 1)
        self.assertGreater(h["writing"]["size"], 0)

    def test_notes_newer_than_samples_are_ok(self):
        self.add("writing", "essay.md", age_days=2)
        self.add("writing", "NOTES.md", "Use for: essays\n- Closed em dashes.\n")
        _, h = self.health()
        self.assertEqual((h["writing"]["health"], h["writing"]["health_reason"]), ("ok", ""))
        self.assertEqual(h["writing"]["notes_words"], 7)   # "-" counts: words are split on spaces
        self.assertLess(h["writing"]["notes_age_days"], 1)

    def test_a_sample_added_after_the_notes_makes_them_out_of_date(self):
        self.add("writing", "NOTES.md", "Use for: essays\n", age_days=3)
        self.add("writing", "new essay.md")
        _, h = self.health()
        self.assertEqual(h["writing"]["health"], "out of date")
        self.assertIn("after the notes", h["writing"]["health_reason"])
        self.assertTrue(h["writing"]["can_learn"])

    def test_notes_older_than_90_days_are_out_of_date(self):
        self.add("writing", "essay.md", age_days=120)
        self.add("writing", "NOTES.md", "Use for: essays\n", age_days=100)
        _, h = self.health()
        self.assertEqual(h["writing"]["health"], "out of date")
        self.assertIn("100 days old", h["writing"]["health_reason"])

    def test_long_notes_ask_for_a_relearn(self):
        self.add("writing", "essay.md", age_days=1)
        self.add("writing", "NOTES.md", "word " * 2600)
        _, h = self.health()
        self.assertEqual(h["writing"]["health"], "long")
        self.assertIn("2,600 words", h["writing"]["health_reason"])
        self.assertTrue(h["writing"]["can_learn"])

    def test_more_than_ten_samples_is_too_many(self):
        for i in range(11): self.add("writing", f"essay {i}.md", age_days=1)
        _, h = self.health()
        self.assertEqual(h["writing"]["health"], "too many samples")
        self.assertIn("11 samples", h["writing"]["health_reason"])
        self.assertFalse(h["writing"]["can_learn"])   # pick the best ones first; Learn would read them all

    def test_plain_context_folders_are_only_ever_empty_or_ok(self):
        for i in range(15): self.add("notes", f"note {i}.md", age_days=200)
        self.add("you", "about me.md")
        _, h = self.health()
        self.assertEqual(h["notes"]["health"], "ok")
        self.assertEqual(h["you"]["health"], "ok")

    def test_summary_counts_folders_needing_attention_apart_from_empty_ones(self):
        self.add("writing", "essay.md")
        self.add("modeling", "lbo.xlsx")
        s, h = self.health()
        empty = sum(1 for f in h.values() if f["health"] == "empty")
        self.assertEqual((s["attention"], s["empty"]), (2, empty))
        self.assertTrue(s["text"].startswith("2 folders need attention"))
        self.assertIn("2 folders need attention", self.cli("context", "health").stdout)

    def test_dashboard_feed_carries_health_on_each_bucket(self):
        self.add("writing", "essay.md")
        rows = {e["kind"]: e for e in self.cli_json("json")["examples"]}
        for k in ("health", "health_reason", "can_learn", "notes_words", "size"):
            self.assertIn(k, rows["writing"])
        self.assertEqual(rows["writing"]["health"], "not learned")

    def test_learning_a_named_folder_with_long_notes_relearns_and_asks_to_tighten(self):
        self.add("writing", "essay.md", age_days=1)
        self.add("writing", "NOTES.md", "word " * 2600)
        self.assertIn("Nothing new to learn", self.cli("learn").stdout)   # a bare learn still only picks new samples
        self.cli("learn", "writing", "--force")
        ws = [w for w in self.read_dir("workers") if w.get("playbook") == "learn-style"]
        self.assertEqual(len(ws), 1)
        self.assertIn("cut it back", ws[0]["task"])

    def test_usage_line(self):
        r = self.cli("context", check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("context health", r.stderr)


class LearnSkipsTooMany(ContextHealth):
    def test_bare_learn_skips_too_many_samples_and_says_why(self):
        for i in range(12): self.add("writing", f"s{i}.md")
        self.add("modeling", "model.md")
        out = self.cli("learn", "--force").stdout
        self.assertIn("Skipped writing: 12 samples", out)
        dirs = {os.path.basename(w["dir"]) for w in self.read_dir("workers") if w.get("playbook") == "learn-style"}
        self.assertEqual(dirs, {"modeling"})
        self.cli("learn", "writing", "--force")   # named: learned anyway
        self.assertIn("writing", {os.path.basename(w["dir"]) for w in self.read_dir("workers") if w.get("playbook") == "learn-style"})

    def test_cli_reasons_name_the_command_not_a_click(self):
        self.add("writing", "essay.md")
        out = self.cli("context", "health").stdout
        self.assertNotIn("lick", out)
        self.assertIn("conductor learn writing", out)
