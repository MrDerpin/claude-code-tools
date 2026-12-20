"""Cost per plugin and the weekly recap (2026-12-18): `conductor usage --by-plugin`, `conductor recap`, and the
notifications.weekly_recap setting."""
import json, os, time

from helpers import ConductorTest, REPO, read_file


def reply(i, ts, model="claude-opus-5-5", inp=1000, out=1000):
    """One assistant reply line as Claude Code logs it (with usage)."""
    return json.dumps({"type": "assistant", "requestId": f"req{i}", "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts)),
                       "message": {"id": f"msg{i}", "model": model, "usage": {"input_tokens": inp, "output_tokens": out}}})


class ByPlugin(ConductorTest):
    def history(self, *rows):
        os.makedirs(self.state, exist_ok=True)
        with open(self.path("history.jsonl"), "a") as f:
            for r in rows: f.write(json.dumps(r) + "\n")

    def hrow(self, wid, playbook, cost, days_ago=1, opus=None, tokens=1000):
        return {"id": wid, "playbook": playbook, "t": time.time() - days_ago * 86400, "cost": cost,
                "opus_cost": cost * 4 if opus is None else opus, "tokens": tokens, "status": "done"}

    def log(self, name, title=None, lines=(), age_days=0, project="-proj"):
        """A session log in the fake ~/.claude/projects, named after a session (claude -n) when title is given."""
        p = os.path.join(self.fakehome, ".claude", "projects", project, name + ".jsonl")
        body = ([json.dumps({"type": "custom-title", "customTitle": title, "sessionId": name})] if title else []) + list(lines)
        self.put(p, "\n".join(body) + "\n")
        if age_days:
            t = time.time() - age_days * 86400; os.utime(p, (t, t))
        return p

    def groups(self, *extra):
        u = self.cli_json("usage", "--by-plugin", "--json", *extra)
        return u, {g["id"]: g for g in u["groups"]}

    def test_workers_are_grouped_by_the_plugin_their_playbook_comes_from(self):
        self.history(self.hrow("w1", "proofread", 0.5), self.hrow("w2", "proofread", 0.25),   # shared playbook Writing lists
                     self.hrow("w3", "study", 2.0),                                           # in plugins/studying/playbooks
                     self.hrow("w4", "learn-style", 0.1),                                     # no plugin claims it
                     self.hrow("w5", "model-formatting", 1.0))
        u, g = self.groups()
        self.assertEqual((g["writing"]["name"], g["writing"]["workers"]), ("Writing", 2))
        self.assertAlmostEqual(g["writing"]["cost"], 0.75)
        self.assertAlmostEqual(g["writing"]["saved"], 2.25)   # 4x on Opus
        self.assertEqual(g["studying"]["name"], "Studying")
        self.assertEqual((g["core"]["name"], g["core"]["workers"]), ("Core", 1))
        self.assertEqual(g["modeling"]["workers"], 1)
        self.assertEqual([x["id"] for x in u["groups"]][0], "studying")   # biggest first
        self.assertEqual(u["total"]["workers"], 5)
        self.assertAlmostEqual(u["total"]["cost"], 3.85)

    def test_only_the_asked_for_days_count(self):
        self.history(self.hrow("w1", "proofread", 0.5, days_ago=1), self.hrow("w2", "proofread", 9.0, days_ago=10))
        _, g = self.groups()
        self.assertEqual(g["writing"]["workers"], 1)
        _, g = self.groups("--days", "30")
        self.assertEqual(g["writing"]["workers"], 2)

    def test_workers_still_on_the_dashboard_count_too(self):
        self.make_worker("w9", status="working", playbook="proofread")
        _, g = self.groups()
        self.assertEqual(g["writing"]["workers"], 1)

    def test_bob_and_steve_count_under_their_names(self):
        now = time.time()
        self.log("bob1", "Bob", [reply(1, now - 3600)])                        # found by the name in its first line
        steve = self.log("steve1", None, [reply(2, now - 600), reply(3, now - 500)])
        self.write("sessions", "steve1", {"id": "steve1", "role": "dev", "status": "ended", "transcript": steve})   # by its record
        self.log("w12", "w12 · Proofreader", [reply(4, now - 60)])            # a Worker's window: not Bob's
        self.log("bob-old", "Bob", [reply(5, now - 20 * 86400)], age_days=20)  # outside the week
        self.log("bob2", "Bob", [reply(6, now - 30 * 86400), reply(7, now - 100)])   # only this week's reply counts
        _, g = self.groups()
        self.assertEqual((g["main"]["name"], g["main"]["workers"]), ("Bob", 0))
        self.assertAlmostEqual(g["main"]["cost"], 0.048)   # two Opus replies of 1k in + 1k out
        self.assertEqual(g["main"]["saved"], 0)
        self.assertEqual(g["dev"]["name"], "Steve")
        self.assertAlmostEqual(g["dev"]["cost"], 0.048)

    def test_a_renamed_main_agent_shows_under_its_new_name(self):
        self.write_config(main_name="Ada")
        self.log("ada1", "Ada", [reply(1, time.time() - 60)])
        _, g = self.groups()
        self.assertEqual(g["main"]["name"], "Ada")

    def test_plain_text_table(self):
        self.assertIn("Nothing ran", self.cli("usage", "--by-plugin").stdout)
        self.history(self.hrow("w1", "proofread", 0.5))
        out = self.cli("usage", "--by-plugin").stdout
        self.assertIn("Writing", out); self.assertIn("1 Worker ", out); self.assertIn("Total", out)
        self.assertNotEqual(self.cli("usage", "--by-plugin", "--days", "x", check=False).returncode, 0)


class Recap(ConductorTest):
    def test_nothing_ran_means_no_recap(self):
        r = self.cli_json("recap", "--json")
        self.assertFalse(r["active"])
        self.assertRegex(r["week"], r"^\d{4}-W\d{2}$")

    def test_recap_reads_like_a_notification(self):
        rows = [{"id": f"w{i}", "playbook": "proofread", "t": time.time() - 3600, "cost": 0.13, "opus_cost": 0.71,
                 "tokens": 5000} for i in range(31)]
        rows += [{"id": "w99", "playbook": "model-formatting", "t": time.time() - 3600, "cost": 9.0, "opus_cost": 18.0, "tokens": 9}]
        os.makedirs(self.state, exist_ok=True)
        with open(self.path("history.jsonl"), "w") as f: f.write("".join(json.dumps(r) + "\n" for r in rows))
        r = self.cli_json("recap", "--json")
        self.assertTrue(r["active"])
        self.assertTrue(2 <= len(r["lines"]) <= 4)
        self.assertEqual(r["lines"][0], "This week: $13 across 32 Workers.")
        self.assertIn("Modeling $9 (1 Worker, saved $9 vs Opus)", r["lines"][1])
        self.assertIn("Writing $4", r["lines"][1])
        self.assertIn("This week:", self.cli("recap").stdout)


class WeeklyRecapSetting(ConductorTest):
    def test_on_by_default_and_can_be_turned_off(self):
        self.assertTrue(self.cli_json("settings", "--json")["notifications"]["weekly_recap"])
        self.cli("settings", "set", "notify.weekly_recap", "off")
        self.assertFalse(self.cli_json("settings", "--json")["notifications"]["weekly_recap"])

    def test_new_installs_have_it_on(self):
        ex = json.loads(read_file(os.path.join(REPO, "config.example.json")))
        self.assertTrue(ex["notifications"]["weekly_recap"])


class AuditFixes(ByPlugin):
    """2026-12-18: a removed plugin's own Workers keep their plugin; the recap's savings count Workers only."""

    def test_removed_plugins_own_workers_keep_their_plugin(self):
        self.write_config(plugins_added=["writing"])   # Studying isn't added any more
        self.history(self.hrow("w1", "study", 1.0), self.hrow("w2", "reading-summarizer", 0.5))
        _, g = self.groups()
        self.assertEqual((g["studying"]["name"], g["studying"]["workers"]), ("Studying", 1))
        self.assertEqual(g["reading"]["name"], "Reading list")
        self.assertNotIn("core", g)

    def test_recap_savings_count_workers_only(self):
        now = time.time()
        self.log("bob1", "Bob", [reply(i, now - 600 + i, model="claude-sonnet-5-5", inp=200000, out=200000) for i in range(5)])
        self.history(self.hrow("w1", "proofread", 1.0, opus=2.0), self.hrow("w2", "model-formatting", 1.0, opus=2.0))
        r = self.cli_json("recap", "--json")
        main = next(g for g in r["by_plugin"]["groups"] if g["id"] == "main")
        self.assertGreater(main["saved"], 1)   # Bob on Sonnet: cheaper than Opus, but that's not a Worker saving
        self.assertIn("All Workers together saved $2 vs running them on Opus.", r["lines"])
