"""The rest of the CLI: the dashboard's json feed, say, note, locks, settings, playbooks, plugins, context, dev."""
import json, os, time
from helpers import ConductorTest

# Every top-level key the Swift app reads from `conductor json` (app/Sources/Model.swift, Store.refresh()).
APP_KEYS = {"now", "main", "main_name", "dev", "dev_starting", "dev_name", "max_workers", "settings", "usage_alerts",
            "playbooks", "workers", "review_waiting", "solo", "locks", "events", "budget", "examples", "examples_path"}
# Keys from before the single main agent (2026-12-18). The app must not depend on them.
GONE_KEYS = {"conductor", "conductor_count", "conductors", "max_conductors", "judge_workers", "judge_name",
             "judge_model_label", "judge"}


class DashboardFeed(ConductorTest):
    def test_json_has_every_key_the_app_reads(self):
        j = self.cli_json("json")
        self.assertEqual(APP_KEYS - set(j), set())
        self.assertEqual(GONE_KEYS & set(j), set())
        self.assertEqual(j["main_name"], "Bob")
        self.assertIsNone(j["main"])

    def test_json_shows_bob_steve_workers_and_solo_sessions(self):
        self.start_session("s-main", role="main")
        self.start_session("s-dev", role="dev")
        self.start_session("s-solo")
        self.make_worker("w1", parent="s-main", pid=os.getpid())
        j = self.cli_json("json")
        self.assertEqual((j["main"]["id"], j["main"]["name"]), ("s-main", "Bob"))
        self.assertEqual(j["dev"]["name"], "Steve")
        self.assertEqual([w["id"] for w in j["workers"]], ["w1"])
        self.assertEqual(j["workers"][0]["model_label"], "Haiku 5.5")
        self.assertEqual([s["id"] for s in j["solo"]], ["s-solo"])

    def test_playbook_list_hides_nothing_but_the_app_filters_triage(self):
        ids = {p["id"] for p in self.cli_json("json")["playbooks"]}
        self.assertIn("proofread", ids)
        self.assertIn("model-formatting", ids)


class QuietFeed(ConductorTest):
    def test_a_second_json_call_writes_nothing_when_nothing_changed(self):
        """Stage 5: the app watches state/ for changes, so the feed it reads must not rewrite state/ itself."""
        self.start_session("s-main", role="main")
        self.make_worker("w1", parent="s-main", status="done")
        self.cli("json")
        before = {os.path.join(r, f): os.stat(os.path.join(r, f)).st_mtime_ns
                  for r, _, fs in os.walk(self.state) for f in fs}
        time.sleep(0.05)
        self.cli("json")
        after = {os.path.join(r, f): os.stat(os.path.join(r, f)).st_mtime_ns
                 for r, _, fs in os.walk(self.state) for f in fs}
        changed = sorted(os.path.relpath(p, self.state) for p in after if before.get(p) != after[p])
        self.assertEqual(changed, [])


class StatusAndNotes(ConductorTest):
    def test_say_from_the_main_agent_writes_its_own_status_line(self):
        self.start_session("s-main", role="main")
        self.cli("say", "Checking", "the", "model", env=self.as_session("s-main"))
        self.assertEqual(self.read("say", "s-main")["say"], "Checking the model")
        self.assertEqual(self.cli_json("json")["main"]["say"], "Checking the model")

    def test_note_waits_for_bob_when_he_is_closed(self):
        r = self.cli("note", "Bob", "look at w9's report")
        self.assertIn("Note saved for Bob", r.stdout)
        notes = self.jload(self.path("notes", "bob.json"))
        self.assertEqual(notes[0]["text"], "look at w9's report")
        self.assertIn("look at w9's report", self.cli("note").stdout)

    def test_note_for_steve_is_typed_into_his_window_or_opens_him(self):
        self.cli("note", "Steve", "the app crashed")   # no Steve open: opens one (via osascript)
        self.assertTrue(self.calls("osascript"))
        self.assertFalse(os.path.exists(self.path("notes", "steve.json")))


class Locks(ConductorTest):
    def test_locks_lists_and_unlock_frees(self):
        f = os.path.join(self.tmp, "memo.md")
        self.start_session("s-main", role="main")
        self.hook("PreToolUse", "s-main", tool_name="Edit", tool_input={"file_path": f})
        self.assertIn("memo.md", self.cli("locks").stdout)
        self.cli("unlock", f)
        self.assertIn("No files are locked", self.cli("locks").stdout)


class Settings(ConductorTest):
    def settings(self): return self.cli_json("settings", "--json")

    def test_main_agent_can_be_renamed(self):
        self.assertEqual(self.settings()["main_name"], "Bob")
        self.assertNotEqual(self.cli("settings", "set", "main_name", " ", check=False).returncode, 0)
        self.cli("settings", "set", "main_name", "Ada")
        self.assertEqual(self.settings()["main_name"], "Ada")
        self.assertEqual(self.cli_json("json")["main_name"], "Ada")
        self.assertNotIn("conductor_names", self.settings())
        self.assertNotIn("judge_name", self.settings())

    def test_models_are_listed_and_saved_for_next_open(self):
        st = self.settings()
        self.assertEqual(st["models"]["main_label"], "Opus 5.5")   # model and version, never a bare "Opus"
        self.assertEqual(st["models"]["dev"], st["models"]["main"])   # Steve follows Bob until set
        labels = [m["label"] for m in st["model_choices"]]
        self.assertIn("Sonnet 5.5", labels); self.assertIn("Haiku 5.5", labels)
        self.cli("settings", "set", "model.main", "Sonnet 5.5")
        self.cli("settings", "set", "model.dev", "haiku")
        st = self.settings()
        self.assertEqual(st["models"]["main"], "claude-sonnet-5-5"); self.assertEqual(st["models"]["dev_label"], "Haiku 5.5")
        self.assertEqual(self.cli_json("json")["settings"]["models"]["main_label"], "Sonnet 5.5")
        r = self.cli("settings", "set", "model.main", "gpt-4", check=False)
        self.assertNotEqual(r.returncode, 0); self.assertIn("Unknown model", r.stderr + r.stdout)

    def test_bob_and_steve_open_on_their_models(self):
        self.cli("settings", "set", "model.main", "sonnet"); self.cli("settings", "set", "model.dev", "haiku")
        self.cli("start")
        self.assertIn("--model claude-sonnet-5-5", self.text(self.path("run", "main.sh")))
        self.cli("dev")
        self.assertIn("--model claude-haiku-5-5", self.text(self.path("run", "dev.sh")))

    def test_old_names_are_refused(self):
        for key in ("conductor_names", "judge_name"):
            self.assertNotEqual(self.cli("settings", "set", key, "X", check=False).returncode, 0)

    def test_main_color_is_settable(self):
        self.cli("settings", "set", "color.main", "#112233")
        self.assertEqual(self.settings()["colors"]["main"], "#112233")
        self.assertNotIn("judge", self.settings()["colors"])
        self.assertNotEqual(self.cli("settings", "set", "color.judge", "#112233", check=False).returncode, 0)

    def test_colors_are_validated_and_reset(self):
        self.assertNotEqual(self.cli("settings", "set", "color.dev", "blue", check=False).returncode, 0)
        self.cli("settings", "set", "color.dev", "#112233")
        self.assertEqual(self.settings()["colors"]["dev"], "#112233")
        self.cli("settings", "reset", "colors")
        self.assertEqual(self.settings()["colors"]["dev"], "#00A2FF")

    def test_dev_name_cannot_clash_with_the_main_agent(self):
        r = self.cli("settings", "set", "dev_name", "bob", check=False)
        self.assertNotEqual(r.returncode, 0)
        self.cli("settings", "set", "dev_name", "Sam")
        self.assertEqual(self.settings()["dev_name"], "Sam")


class Playbooks(ConductorTest):
    def test_directory_lists_visible_playbooks_only(self):
        out = self.cli("playbooks", "--write").stdout
        self.assertIn("| `proofread` | Proofreader | haiku |", out)
        self.assertNotIn("`triage`", out)   # hidden: true
        self.assertTrue(os.path.exists(os.path.join(self.home, "playbooks", "DIRECTORY.md")))


class Plugins(ConductorTest):
    def test_installed_plugins_are_listed_with_availability(self):
        ps = {p["id"]: p for p in self.cli_json("plugins", "--json")}
        for pid in ("ai-check", "morning-brief", "recruiting", "studying", "modeling", "writing", "powerpoint", "reading"):
            self.assertIn(pid, ps)   # the four work plugins came back 2026-12-18 as plugins you add
            self.assertTrue(ps[pid]["installed"]); self.assertTrue(ps[pid]["added"])   # no plugins_added key: all added
        self.assertEqual(ps["studying"]["worker_roles"], ["Study Coach"])
        self.assertTrue(ps["ai-check"]["available"])

    def test_plugin_missing_what_it_requires_is_unavailable(self):
        os.remove(os.path.join(self.home, "app"))   # AI Check requires app/checkers/run_checks.py
        ps = {p["id"]: p for p in self.cli_json("plugins", "--json")}
        self.assertFalse(ps["ai-check"]["available"])
        self.assertIn("app/checkers/run_checks.py is missing", ps["ai-check"]["why"])


class Context(ConductorTest):
    def test_examples_seeds_every_bucket_with_a_readme(self):
        st = {e["kind"]: e for e in self.cli_json("examples", "--json")}
        for k in ("you", "writing", "modeling", "powerpoint"):
            self.assertIn(k, st)
            self.assertTrue(os.path.exists(os.path.join(self.home, "context", k, "README.md")))
        self.assertEqual(st["modeling"]["state"], "empty")
        self.assertNotIn("studying", st)   # 2026-12-18: Studying has its own folder outside context/

    def test_new_files_make_a_bucket_ready_to_learn(self):
        self.cli("examples")
        self.put(os.path.join(self.home, "context", "modeling", "lbo.xlsx"), "x")
        st = {e["kind"]: e for e in self.cli_json("examples", "--json")}
        self.assertEqual((st["modeling"]["state"], st["modeling"]["files"]), ("ready", 1))

    def test_teach_check_matches_a_description_without_a_model(self):
        m = self.cli_json("teach", "--check", "--note", "excel models")
        self.assertEqual((m["status"], m["match"]), ("match", "modeling"))
        m = self.cli_json("teach", "--check", "--note", "examples of my emails")   # filler words must be ignored
        self.assertEqual((m["status"], m["match"]), ("match", "writing"))
        m = self.cli_json("teach", "--check", "--note", "random stuff")
        self.assertEqual(m["status"], "unclear")


class Steve(ConductorTest):
    def test_dev_opens_a_terminal_and_shows_starting(self):
        r = self.cli("dev")
        self.assertIn("Opened Steve", r.stdout)
        self.assertTrue(self.calls("osascript"))
        script = self.text(self.path("run", "dev.sh"))
        self.assertIn("CONDUCTOR_ROLE=dev", script)
        self.assertIn("steve/STEVE.md", script)
        self.assertIn("--plugin-dir", script)
        self.assertTrue(self.cli_json("json")["dev_starting"])

    def test_dev_help_opens_nothing(self):
        self.cli("dev", "--help")
        self.assertEqual(self.calls("osascript"), [])


class MainAgent(ConductorTest):
    """One main agent, Bob (2026-12-18): drops and typed tasks go straight to him; no routing call, no Orchestrator."""

    def drop(self, *args, env=None, check=True):
        return self.cli("drop", *args, env=env, check=check)

    def test_drop_goes_to_bob_when_he_is_open(self):
        self.start_session("s-main", role="main")
        r = self.drop("--note", "Summarize the 10-K")
        t = self.read("inbox", "t1")
        self.assertEqual((t["to"], t["to_name"], t["status"], t["delivered"]), ("s-main", "Bob", "assigned", False))
        self.assertEqual(t["note"], "Summarize the 10-K")
        self.assertIn("Bob", r.stdout)
        self.assertEqual(self.calls("claude"), [])   # no model call to route it

    def test_drop_opens_bob_with_the_task_when_he_is_closed(self):
        f = os.path.join(self.tmp, "deck.pptx"); self.put(f, "x")
        r = self.drop("--note", "Polish this deck", f)
        script = self.text(self.path("run", "main.sh"))
        self.assertIn("CONDUCTOR_ROLE=main", script)
        self.assertIn("CONDUCTOR.md", script)
        self.assertIn("Polish this deck", script)
        self.assertIn(f, script)
        self.assertTrue(self.calls("osascript"))   # a Terminal window opened
        t = self.read("inbox", "t1")
        self.assertTrue(t["delivered"])   # handed over as his first message, so the hook must not repeat it
        self.assertIn("Opened Bob", r.stdout)

    def test_drop_needs_a_file_or_a_note(self):
        r = self.drop(os.path.join(self.tmp, "missing.pdf"), check=False)
        self.assertNotEqual(r.returncode, 0)

    def test_start_focuses_bob_instead_of_opening_a_second(self):
        self.start_session("s-main", role="main")
        r = self.cli("start")
        self.assertIn("already open", r.stdout)
        self.assertFalse(os.path.exists(self.path("run", "main.sh")))

    def test_start_opens_bob_on_opus(self):
        self.cli("start")
        script = self.text(self.path("run", "main.sh"))
        self.assertIn("CONDUCTOR_ROLE=main", script)
        self.assertIn("CONDUCTOR_NAME=Bob", script)
        self.assertIn("claude-opus-5-5", script)

    def test_live_reports_whether_bob_is_open(self):
        self.assertNotEqual(self.cli("live", check=False).returncode, 0)
        self.start_session("s-main", role="main")
        self.assertEqual(self.cli("live").returncode, 0)

    def test_claim_makes_a_session_bob_only_if_none_is_open(self):
        self.start_session("s-solo")
        self.cli("claim", env=self.as_session("s-solo"))
        self.assertEqual((self.read("sessions", "s-solo")["role"], self.read("sessions", "s-solo")["name"]), ("main", "Bob"))
        self.start_session("s-other")
        r = self.cli("claim", env=self.as_session("s-other"), check=False)
        self.assertNotEqual(r.returncode, 0)

    def test_orchestrator_commands_are_gone(self):
        for cmd in ("assign", "judge-chat", "requests", "yield", "decline", "next-name", "count", "_route", "_negotiate"):
            r = self.cli(cmd, check=False)
            self.assertIn("Unknown command", r.stderr, cmd)


class Help(ConductorTest):
    def test_help_and_unknown_command(self):
        self.assertIn("spawn <playbook>", self.cli("help").stdout)
        r = self.cli("frobnicate", check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Unknown command", r.stderr)


class History(ConductorTest):
    def test_a_controller_prompt_and_its_reply_make_a_history_row(self):
        self.start_session("s-main", role="main")
        self.hook("UserPromptSubmit", "s-main", prompt="Proofread the memo")
        self.hook("PreToolUse", "s-main", tool_name="Read", tool_input={"file_path": "/x"})
        self.cli("say", "Final report. Done: memo fixed", env=self.as_session("s-main"))
        self.hook("Stop", "s-main", last_assistant_message="Fixed 3 typos in the memo.")
        rows = self.cli_json("history", "--json")["rows"]
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["owner"], rows[0]["prompt"], rows[0]["kind"]), ("Bob", "Proofread the memo", "prompt"))
        self.assertIn("Fixed 3 typos", rows[0]["outcome_full"])


class UsageFeed(ConductorTest):
    def test_usage_json_has_what_the_usage_tab_reads(self):
        u = self.cli_json("usage", "--json")
        for k in ("totals", "days", "series", "workers", "budget"):
            self.assertIn(k, u)
        self.assertEqual(set(u["totals"]), {"window", "today", "week", "month", "year"})
        self.assertEqual(len(u["days"]), 14)
        self.assertIn("7D", u["series"])


class RecruitingDrill(ConductorTest):
    def setUp(self):
        super().setUp()
        self.folder = os.path.join(self.tmp, "Recruiting Folder")
        os.makedirs(os.path.join(self.folder, "Technical Prep Items"))
        for guide in ("Red Book.pdf", "400 Questions Guide.pdf"):
            self.put(os.path.join(self.folder, "Technical Prep Items", guide), "pdf")
        self.write_config(recruiting_folder=self.folder, recruiting_track="equity research")

    def test_drill_opens_a_sonnet_session_in_the_recruiting_folder(self):
        r = self.cli("drill", "DCF")
        self.assertIn("Opened a technical prep session", r.stdout)
        self.assertTrue(self.calls("osascript"))
        script = self.text(self.path("run", "drill.sh"))
        self.assertIn(f"cd '{self.folder}'", script)
        self.assertIn("--model claude-sonnet-5-5", script)
        self.assertIn("socratic-tutor", script)
        self.assertIn("Directory/Technical Prep.md", script)
        self.assertIn("Area: DCF", script)
        self.assertIn("equity research", script)                # tailored to the track
        self.assertIn("Red Book.pdf", script)                   # the question banks in Technical Prep Items/
        self.assertIn("400 Questions Guide.pdf", script)

    def test_drill_without_a_track_asks_for_one_first(self):
        self.write_config(recruiting_track="")
        r = self.cli("drill", check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("recruiting for", r.stderr)
        self.assertEqual(self.calls("osascript"), [])

    def test_drill_model_can_be_raised(self):
        self.cli("drill", "--model", "opus")
        self.assertIn("--model claude-opus-5-5", self.text(self.path("run", "drill.sh")))

    def test_drill_without_a_recruiting_folder_opens_nothing(self):
        self.write_config(recruiting_folder=os.path.join(self.tmp, "missing"))
        r = self.cli("drill", check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("plugins setup recruiting", r.stderr)
        self.assertEqual(self.calls("osascript"), [])

    def test_recruiting_uses_its_own_folder_not_a_context_bucket(self):
        st = {e["kind"]: e for e in self.cli_json("examples", "--json")}
        self.assertNotIn("recruiting", st)   # 2026-12-18: Recruiting keeps its own Desktop folder
        ps = {p["id"]: p for p in self.cli_json("plugins", "--json")}
        self.assertNotIn("buckets", ps["recruiting"])
        self.assertEqual(ps["recruiting"]["folder_config"], "recruiting_folder")
        self.assertIn("socratic-tutor", ps["recruiting"]["skills"])


class AuditMessages(ConductorTest):
    """2026-12-18 audit: plugin messages, needs setup, ids in any case, and small polish."""

    def test_plugins_list_shows_needs_setup_and_fits_long_names(self):
        self.write_config(plugins_added=["studying", "recruiting", "morning-brief"])
        out = self.cli("plugins").stdout
        study = next(l for l in out.splitlines() if "Studying" in l)
        self.assertIn("needs setup (conductor plugins setup studying", study)
        self.assertIn("needs setup (conductor plugins setup recruiting", next(l for l in out.splitlines() if "Recruiting" in l))
        mb = next(l for l in out.splitlines() if "Morning Brief" in l)
        self.assertIn("Morning Brief ", mb)   # the column is wide enough for the longest name: a space after it
        rows = {p["id"]: p for p in self.cli_json("plugins", "--json")}
        self.assertTrue(rows["studying"]["needs_setup"]); self.assertNotIn("needs_setup", rows["morning-brief"])

    def test_add_prints_setup_and_pairing_hints_and_ignores_case(self):
        self.write_config(plugins_added=[])
        out = self.cli("plugins", "add", "Studying").stdout
        self.assertIn("Added Studying.", out); self.assertIn("conductor plugins setup studying", out)
        self.put(os.path.join(self.home, "plugins", "mail", "plugin.json"),
                 json.dumps({"name": "Mail", "opens": "window", "view": "work", "suggests": ["writing"]}))
        out = self.cli("plugins", "add", "mail").stdout
        self.assertIn("Mail works best with Writing: conductor plugins add writing", out)
        self.assertIn("Removed Mail", self.cli("plugins", "remove", "MAIL").stdout)
        r = self.cli("plugins", "add", check=False)
        self.assertNotEqual(r.returncode, 0); self.assertIn("Usage: conductor plugins add <id>", r.stderr)
        self.cli("plugins", "setup", "Recruiting", "--track", "Consulting", "--folder", os.path.join(self.tmp, "Rec"))
        self.assertEqual(self.jload(os.path.join(self.home, "config.json"))["recruiting_track"], "Consulting")

    def test_spawning_a_playbook_of_a_plugin_not_added_says_how_to_add_it(self):
        self.write_config(plugins_added=[])
        r = self.cli("spawn", "study", "make a guide", check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("study is part of Studying, which isn't added: conductor plugins add studying", r.stderr)

    def test_tools_show_the_plugins_display_name(self):
        self.put(os.path.join(self.home, "plugins", "reading", "tools", "count.py"), '"""count.py <file>: counts."""\n')
        self.write_config(plugins_added=["ai-check", "reading"])
        out = self.cli("tools").stdout
        self.assertIn("[Reading list plugin]", out); self.assertNotIn("[reading plugin]", out)

    def test_worker_prompt_file_ends_with_a_newline_and_steps_stay_numbered(self):
        self.write_config(plugins_added=["reading"])
        self.cli("spawn", "reading-summarizer", "summarize it", env={"FAKE_CLAUDE_SLEEP": "20"})
        text = self.text(self.path("run", "w1.prompt.md"))
        self.assertTrue(text.endswith("\n"))
        for line in text.splitlines():
            if "pdf_text.py" in line or line.startswith("Scripts"): self.assertTrue(line.startswith("   "), line)

    def test_help_lines_are_indented_under_their_command(self):
        out = self.cli("help").stdout
        lines = out[out.index("  plugins [--json]"):].splitlines()[1:7]
        for line in lines: self.assertTrue(line.startswith("      "), line)
