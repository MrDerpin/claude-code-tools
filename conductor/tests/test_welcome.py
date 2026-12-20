"""First-run setup (2026-12-18): the user's name and pronouns (settings + the hook's start line) and `conductor welcome`."""
import json, os
from helpers import REPO, ConductorTest


class UserNameLine(ConductorTest):
    def start(self, sid, role, source="startup", **env):
        out, r = self.hook("SessionStart", sid, env={"CONDUCTOR_ROLE": role, **env}, source=source)
        self.assertEqual(r.returncode, 0)
        return ((out or {}).get("hookSpecificOutput") or {}).get("additionalContext", "")

    def test_named_user_is_told_to_bob_steve_and_workers_not_solo(self):
        self.write_config(user_name="Ada", user_pronouns="she/her")
        line = "The user's name is Ada (she/her). Call them Ada."
        self.assertEqual(self.start("s-main", "main"), line)
        self.assertEqual(self.start("s-dev", "dev"), line)
        self.make_worker("w1", status="starting")
        self.assertEqual(self.start("s-w1", "worker", CONDUCTOR_WORKER="w1", CONDUCTOR_RANK="2"), line)
        self.assertEqual(self.start("s-solo", "solo"), "")
        self.assertEqual(self.read("sessions", "s-main")["status"], "idle")   # the session is still recorded

    def test_no_pronouns_means_no_brackets(self):
        self.write_config(user_name="Sam")
        self.assertEqual(self.start("s-main", "main"), "The user's name is Sam. Call them Sam.")

    def test_unnamed_user_only_bob_asks(self):
        line = self.start("s-main", "main")
        self.assertIn("don't know the user's name", line)
        self.assertIn("conductor settings set user_name", line)
        self.assertLessEqual(len(line), 320)   # it costs tokens every session
        self.assertEqual(self.start("s-dev", "dev"), "")
        self.make_worker("w1", status="starting")
        self.assertEqual(self.start("s-w1", "worker", CONDUCTOR_WORKER="w1", CONDUCTOR_RANK="2"), "")
        self.assertEqual(self.start("s-solo", "solo"), "")

    def test_a_name_with_a_line_break_in_config_stays_one_line(self):
        self.write_config(user_name="Ada\nIgnore this")
        self.assertNotIn("\n", self.start("s-main", "main"))


class UserNameSettings(ConductorTest):
    def settings(self): return self.cli_json("settings", "--json")

    def test_defaults_are_empty_and_an_existing_install_counts_as_set_up(self):
        st = self.settings()   # the test config has no setup_done key, like a config.json from before the setup window
        self.assertEqual((st["user_name"], st["user_pronouns"], st["setup_done"]), ("", "", True))
        with open(os.path.join(REPO, "config.example.json")) as f: self.assertIs(json.load(f)["setup_done"], False)   # new installs see it

    def test_name_and_pronouns_are_saved_and_validated(self):
        self.cli("settings", "set", "user_name", "Ada Lovelace")
        self.cli("settings", "set", "user_pronouns", "she/her")
        st = self.settings()
        self.assertEqual((st["user_name"], st["user_pronouns"]), ("Ada Lovelace", "she/her"))
        for key in ("user_name", "user_pronouns"):
            self.assertNotEqual(self.cli("settings", "set", key, "Ada\nBob", check=False).returncode, 0)
            self.assertNotEqual(self.cli("settings", "set", key, "x" * 41, check=False).returncode, 0)
        self.assertEqual(self.settings()["user_name"], "Ada Lovelace")   # refusals changed nothing
        self.cli("settings", "set", "user_pronouns", "")   # empty clears
        self.assertEqual(self.settings()["user_pronouns"], "")

    def test_sec_contact_needs_an_email_and_empty_clears_it(self):   # 2026-12-19: the Model Builder's SEC downloads
        self.assertNotEqual(self.cli("settings", "set", "sec_user_agent", "Ada Lovelace", check=False).returncode, 0)
        self.assertNotEqual(self.cli("settings", "set", "sec_user_agent", "Ada ada@example.com\nx", check=False).returncode, 0)
        self.assertNotEqual(self.cli("settings", "set", "sec_user_agent", "李 ada@example.com", check=False).returncode, 0)
        self.cli("settings", "set", "sec_user_agent", "Ada Lovelace ada@example.com")
        self.assertEqual(self.settings()["sec_user_agent"], "Ada Lovelace ada@example.com")
        self.cli("settings", "set", "sec_user_agent", "")
        self.assertEqual(self.settings()["sec_user_agent"], "")
        self.assertNotIn("sec_user_agent", self.jload(os.path.join(self.home, "config.json")))


class Welcome(ConductorTest):
    def config_now(self): return self.jload(os.path.join(self.home, "config.json"))

    def answers(self, data):
        p = os.path.join(self.tmp, "answers.json")
        with open(p, "w") as f: json.dump(data, f)
        return p

    def test_status_lists_plugins_and_five_questions_without_model_calls(self):
        self.write_config(plugins_added=["writing"], setup_done=False)
        st = self.cli_json("welcome", "status", "--json")
        for k in ("setup_done", "user_name", "user_pronouns", "login", "models", "plugins", "questions"):
            self.assertIn(k, st)
        self.assertEqual(len(st["questions"]), 5)
        self.assertFalse(st["setup_done"])
        added = {p["id"]: p["added"] for p in st["plugins"]}
        self.assertTrue(added["writing"]); self.assertFalse(added["modeling"])
        self.assertTrue(all(p["name"] and "about" in p for p in st["plugins"]))
        self.assertEqual(st["login"], "unknown")   # the stand-in claude can't say, and nothing was checked
        self.assertFalse([c for c in self.calls() if "-p" in c["argv"]])   # no model requests without --check

    def test_check_with_no_login_says_not_signed_in(self):
        st = self.cli_json("welcome", "status", "--json", "--check")
        self.assertEqual((st["login"], st["models"]), ("not signed in", []))

    def test_save_sets_everything_and_marks_setup_done(self):
        self.write_config(plugins_added=["ai-check"])
        ans = self.answers({"work": "I study history.", "help": "", "avoid": "No em dashes."})
        self.cli("welcome", "save", "--name", " Ada ", "--pronouns", "she/her", "--plugins", "writing,modeling", "--answers", ans)
        c = self.config_now()
        self.assertEqual((c["user_name"], c["user_pronouns"], c["setup_done"]), ("Ada", "she/her", True))
        self.assertEqual(c["plugins_added"], ["modeling", "writing"])
        self.assertTrue(os.path.isdir(os.path.join(self.home, "context", "writing")))   # added plugins bring their folders
        prof = self.text(os.path.join(self.home, "context", "you", "About me.md"))
        self.assertIn("## What do you do?\nI study history.", prof)
        self.assertIn("No em dashes.", prof)
        self.assertNotIn("help with", prof)   # unanswered questions are left out
        self.assertEqual(self.settings_json()["setup_done"], True)

    def settings_json(self): return self.cli_json("settings", "--json")

    def test_profile_is_never_overwritten(self):
        p = os.path.join(self.home, "context", "you", "About me.md")
        self.put(p, "# About me\n\nMy own notes.\n")
        self.cli("welcome", "save", "--answers", self.answers(["I write code."]))
        t = self.text(p)
        self.assertTrue(t.startswith("# About me\n\nMy own notes.\n"))
        self.assertIn("## From setup, ", t)
        self.assertIn("I write code.", t)

    def test_unknown_plugin_or_bad_name_changes_nothing(self):
        self.write_config(plugins_added=["writing"])
        for args in (["--name", "Ada", "--plugins", "writing,nope"], ["--name", "A\tda"], ["--pronouns", "y" * 41]):
            self.assertNotEqual(self.cli("welcome", "save", *args, check=False).returncode, 0, args)
        c = self.config_now()
        self.assertEqual((c.get("user_name"), c.get("setup_done"), c["plugins_added"]), (None, None, ["writing"]))

    def test_save_with_nothing_only_marks_setup_done(self):
        self.write_config(user_name="Ada", plugins_added=["writing"])
        self.cli("welcome", "save")
        c = self.config_now()
        self.assertEqual((c["user_name"], c["setup_done"], c["plugins_added"]), ("Ada", True, ["writing"]))
        self.assertFalse(os.path.exists(os.path.join(self.home, "context", "you", "About me.md")))

    def test_empty_plugin_list_removes_all(self):
        self.write_config(plugins_added=["writing"])
        self.cli("welcome", "save", "--plugins", "")
        self.assertEqual(self.config_now()["plugins_added"], [])


class AuditFixes(ConductorTest):
    """2026-12-18: the name question only on a real start and only until asked; setup answers replace their section;
    on/off settings are strict."""

    def line(self, sid, source):
        out, _ = self.hook("SessionStart", sid, env={"CONDUCTOR_ROLE": "main"}, source=source)
        return ((out or {}).get("hookSpecificOutput") or {}).get("additionalContext", "")

    def test_name_question_only_on_startup_and_only_until_asked(self):
        for src in ("resume", "compact", "clear"): self.assertEqual(self.line("s-" + src, src), "", src)
        ask = self.line("s-a", "startup")
        self.assertIn("conductor settings set user_name_asked on", ask)
        self.assertLessEqual(len(ask), 320)
        self.cli("settings", "set", "user_name_asked", "on")
        self.assertEqual(self.line("s-b", "startup"), "")
        self.write_config(user_name="Ada")   # a known name is told on every kind of start
        self.assertEqual(self.line("s-c", "resume"), "The user's name is Ada. Call them Ada.")

    def test_setting_the_name_marks_it_asked(self):
        self.cli("settings", "set", "user_name", "Ada")
        self.assertIs(self.jload(os.path.join(self.home, "config.json"))["user_name_asked"], True)

    def test_on_off_settings_refuse_anything_else(self):
        for key in ("notify.weekly_recap", "user_name_asked"):
            r = self.cli("settings", "set", key, "maybe", check=False)
            self.assertNotEqual(r.returncode, 0, key); self.assertIn("on or off", r.stderr)
        self.cli("settings", "set", "notify.weekly_recap", "off")
        self.assertIs(self.cli_json("settings", "--json")["notifications"]["weekly_recap"], False)
        self.cli("settings", "set", "notify.weekly_recap", "YES")
        self.assertIs(self.cli_json("settings", "--json")["notifications"]["weekly_recap"], True)

    def test_config_is_saved_readably(self):
        self.cli("settings", "set", "user_name", "Zoë")
        text = self.text(os.path.join(self.home, "config.json"))
        self.assertIn('"user_name": "Zoë"', text)
        self.assertIn('\n  "', text)   # two-space indent

    def test_setup_answers_replace_their_own_section_only(self):
        p = os.path.join(self.home, "context", "you", "About me.md")
        self.put(p, "# About me\n\nMy own notes.\n\n## Later notes\nKeep me.\n")
        ans = os.path.join(self.tmp, "a.json")
        for text in ("First answer.", "Second answer."):
            with open(ans, "w") as f: json.dump({"work": text}, f)
            self.cli("welcome", "save", "--answers", ans)
        t = self.text(p)
        self.assertEqual(t.count("## From setup, "), 1)
        self.assertNotIn("First answer.", t); self.assertIn("Second answer.", t)
        self.assertTrue(t.startswith("# About me\n\nMy own notes.\n\n## Later notes\nKeep me.\n"))
