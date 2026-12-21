"""Fixes from the 2026-12-18 audit: notes that two writers leave at once, the hook's lock timeout following config,
`tell`/`learn` treating --force as a flag, and dates formatted without strftime's Unix-only %-I/%-d/%-m."""
import glob, json, os, subprocess, sys, time


from helpers import CLI, ConductorTest, REPO


class Notes(ConductorTest):
    def test_notes_left_at_the_same_moment_all_arrive(self):
        env = self.env
        procs = [subprocess.Popen([sys.executable, CLI, "note", "Bob", f"note {i}"], env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for i in range(8)]
        for p in procs: p.wait()
        texts = sorted(x["text"] for x in self.read("notes", "bob"))
        self.assertEqual(texts, sorted(f"note {i}" for i in range(8)))
        self.assertFalse(glob.glob(self.path("notes", "*.lock")))   # the lock is let go

    def test_hook_hands_over_notes_and_leaves_no_lock(self):
        self.start_session("s-main", role="main")
        self.cli("note", "Bob", "first")
        out, _ = self.hook("UserPromptSubmit", "s-main", prompt="hi")
        self.assertIn("first", out["hookSpecificOutput"]["additionalContext"])
        self.cli("note", "Bob", "second")   # written after the hand-over: kept for next time, not archived unseen
        self.assertEqual([x["text"] for x in self.read("notes", "bob")], ["second"])
        self.assertFalse(glob.glob(self.path("notes", "*.lock")))


class LockTimeout(ConductorTest):
    def test_hook_uses_the_configured_lock_timeout(self):
        f = os.path.join(self.tmp, "memo.md")
        self.start_session("s-main", role="main")
        self.start_session("s-w", role="worker", rank=2)
        self.hook("PreToolUse", "s-main", tool_name="Edit", tool_input={"file_path": f})
        lp = glob.glob(self.path("locks", "*.json"))[0]
        with open(lp) as fh: lock = json.load(fh)
        lock["t"] = time.time() - 15 * 60
        with open(lp, "w") as fh: json.dump(lock, fh)
        out, _ = self.hook("PreToolUse", "s-w", tool_name="Edit", tool_input={"file_path": f})
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")   # default 30 min: still held
        self.write_config(lock_ttl_minutes=10)
        out, _ = self.hook("PreToolUse", "s-w", tool_name="Edit", tool_input={"file_path": f})
        self.assertIsNone(out)                                                       # 10 min: expired


class ForceFlag(ConductorTest):
    def test_tell_keeps_force_out_of_the_message(self):
        self.cli("spawn", "proofread", "job")
        w = self.read("workers", "w1")
        self.wait_for(lambda: self.calls("claude"))
        try: os.killpg(os.getpgid(w["pid"]), 15)
        except ProcessLookupError: pass   # its first run already finished
        self.write("workers", "w1", {**w, "status": "done", "pid": None, "session_id": "s-w1"})
        self.cli("tell", "w1", "one more thing", "--force", env={"FAKE_CLAUDE_SLEEP": "20"})
        resumed = self.wait_for(lambda: [c for c in self.calls("claude") if "--resume" in c["argv"]])
        msg = resumed[0]["argv"][resumed[0]["argv"].index("-p") + 2]   # -p, then -- (end of options), then the message
        self.assertTrue(msg.startswith("one more thing\n"))
        self.assertNotIn("--force", msg)

    def test_learn_force_still_learns(self):
        d = os.path.join(self.home, "context", "talks")   # a custom section (you/ is read as is, never learned)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "talk.md"), "w") as f: f.write("a talk\n")
        out = self.cli("learn", "--force").stdout
        self.assertNotIn("Nothing new to learn", out)


class Dates(ConductorTest):
    def test_no_leading_zeros_without_unix_only_codes(self):
        code = ("import sys; sys.path.insert(0, %r); from datetime import datetime; from core.store import fmt_date; "
                "print(fmt_date(datetime(2026, 3, 5, 9, 7), '%%a %%-m/%%-d %%-I:%%M %%p')); "
                "print(fmt_date(datetime(2026, 12, 15, 0, 30), '%%-I %%p, %%b %%-d'))") % REPO
        out = subprocess.run([sys.executable, "-c", code], env=self.env, capture_output=True, text=True).stdout.splitlines()
        self.assertEqual(out, ["Thu 3/5 9:07 AM", "12 AM, Dec 15"])   # run against the test home, not the live config


class Leftovers(ConductorTest):
    def test_unanswered_question_is_let_go_after_a_day(self):
        self.write("workers", "w1", {"id": "w1", "num": 1, "status": "needs_you", "pid": None, "role": "Proofreader",
                                     "task": "job", "rank": 2, "asked_at": time.time() - 90000, "spawned_at": time.time() - 90000})
        self.cli("list")
        w = self.read("workers", "w1")
        self.assertEqual(w["status"], "stopped")
        self.assertIn("unanswered", w["summary"])

    def test_kill_all_with_nothing_running_says_so(self):
        self.write("workers", "w1", {"id": "w1", "num": 1, "status": "done", "pid": None, "role": "Proofreader",
                                     "task": "job", "rank": 2, "ended_at": time.time()})
        self.assertIn("No Workers running", self.cli("kill", "all").stdout)
        self.assertEqual(self.read("workers", "w1")["status"], "done")

    def test_workers_spawned_at_once_get_different_ids(self):
        env = self.env
        procs = [subprocess.Popen([sys.executable, CLI, "spawn", "proofread", f"job {i}", "--force"], env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for i in range(4)]
        for p in procs: p.wait()
        ids = sorted(os.listdir(self.path("workers")))
        self.assertEqual(len(ids), 4, ids)


class BigAudit(ConductorTest):
    """2026-12-18 runtime audit: things a user or a stray file could do that used to lose data or break every command."""
    def test_a_broken_config_is_never_rewritten(self):
        p = os.path.join(self.home, "config.json")
        with open(p, "w") as f: f.write('{"main_name": "Rob", "plugins_added": ["writing"],}')
        r = self.cli("settings", "set", "dev_name", "Ann", check=False)
        self.assertNotEqual(r.returncode, 0); self.assertIn("isn't valid JSON", r.stderr)
        r = self.cli("plugins", "remove", "writing", check=False)
        self.assertNotEqual(r.returncode, 0)
        with open(p) as f: self.assertIn('"Rob"', f.read())   # untouched
        self.assertEqual(self.cli("list", check=False).returncode, 0)   # reading still works, on defaults

    def test_odd_state_files_dont_break_commands(self):
        os.makedirs(self.path("sessions"), exist_ok=True); os.makedirs(self.path("workers"), exist_ok=True)
        with open(self.path("sessions", "x.json"), "w") as f: f.write("[1]")
        with open(self.path("workers", "w9.json"), "w") as f: f.write('"str"')
        self.write("workers", "w8", {"id": "w8", "status": "done"})   # no task, role or rank
        for cmd in (["list"], ["json"], ["history"], ["usage"], ["clear"]):
            self.assertEqual(self.cli(*cmd, check=False).returncode, 0, cmd)

    def test_note_names_stay_inside_notes(self):
        self.cli("note", "../sessions/evil", "hi")
        self.assertFalse(os.path.exists(self.path("sessions", "evil.json")))
        self.cli("note", "Bob Smith/x", "hi")
        self.assertEqual(self.cli("list", check=False).returncode, 0)
        r = self.cli("settings", "set", "main_name", "Bob/Jr", check=False)
        self.assertNotEqual(r.returncode, 0)

    def test_spawn_refuses_a_missing_folder_and_an_unknown_model(self):
        r = self.cli("spawn", "proofread", "x", "--dir", "/no/such/folder", check=False)
        self.assertNotEqual(r.returncode, 0); self.assertIn("isn't a folder", r.stderr)
        r = self.cli("spawn", "proofread", "x", "--model", "bogus", check=False)
        self.assertNotEqual(r.returncode, 0); self.assertIn("Unknown model", r.stderr)
        self.assertFalse(os.listdir(self.path("workers")) if os.path.isdir(self.path("workers")) else [])

    def test_parallel_spawns_respect_the_cap(self):
        self.write_config(caps={"conserve": 2, "normal": 2, "burn": 2})
        # The stand-in Workers stay alive (FAKE_CLAUDE_SLEEP): otherwise, on a busy machine, an early one finishes while the
        # later spawns wait for the lock and frees its slot, and a correct cap looks broken (seen 2026-12-18). tearDown stops them.
        env = {**self.env, "FAKE_CLAUDE_SLEEP": "30"}
        procs = [subprocess.Popen([sys.executable, CLI, "spawn", "proofread", f"job {i}"], env=env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for i in range(5)]
        for p in procs: p.wait()
        self.assertEqual(len([f for f in os.listdir(self.path("workers")) if f.endswith(".json")]), 2)

    def test_no_typing_into_a_main_agent_at_a_permission_prompt(self):
        self.start_session("s-main", role="main", pid=os.getpid())
        self.hook("Notification", "s-main", message="Claude needs your permission to use Bash")
        out = self.cli("drop", "--note", "do x").stdout
        self.assertNotIn("typed", out)

    def test_a_second_start_doesnt_open_a_second_window(self):
        self.cli("start"); n = len(self.calls("osascript"))
        out = self.cli("start").stdout
        self.assertIn("starting up already", out)
        self.assertEqual(len(self.calls("osascript")), n + 1)   # only a bring-forward, no new window

    def test_terminal_refusal_is_reported(self):
        r = self.cli("start", env={"FAKE_TERMINAL_REFUSES": "1"}, check=False)
        self.assertNotEqual(r.returncode, 0); self.assertIn("Automation", r.stderr)

    def test_a_bad_plugin_manifest_breaks_nothing(self):
        d = os.path.join(self.home, "plugins", "odd"); os.makedirs(d)
        with open(os.path.join(d, "plugin.json"), "w") as f: json.dump({"name": 5, "order": "2", "buckets": "notes"}, f)
        for cmd in (["json"], ["plugins", "--json"], ["examples", "--json"], ["playbooks"]):
            self.assertEqual(self.cli(*cmd, check=False).returncode, 0, cmd)
        self.assertFalse(any(len(x) == 1 for x in os.listdir(os.path.join(self.home, "context"))))   # no e/n/o/s/t folders

    def test_a_removed_plugins_untouched_folder_is_hidden(self):
        self.config["plugins_added"] = ["writing"]; self.write_config()
        self.cli("examples")
        self.cli("plugins", "remove", "writing")
        kinds = {e["kind"] for e in self.cli_json("examples", "--json")}
        self.assertNotIn("writing", kinds)

    def test_teach_keeps_a_file_with_the_same_name(self):
        a = os.path.join(self.tmp, "one", "a.txt"); b = os.path.join(self.tmp, "two", "a.txt")
        for p, t in ((a, "first"), (b, "second")):
            os.makedirs(os.path.dirname(p)); open(p, "w").close()
            with open(p, "w") as f: f.write(t)
        self.cli("teach", "--into", "you", a); self.cli("teach", "--into", "you", b)
        names = sorted(os.listdir(os.path.join(self.home, "context", "you")))
        self.assertIn("a.txt", names); self.assertIn("a (2).txt", names)


class RecruitingStarters(ConductorTest):
    def test_setup_starts_the_pipeline_files_and_never_overwrites(self):
        root = os.path.join(self.tmp, "Rec")
        out = self.cli("plugins", "setup", "recruiting", "--track", "investment banking", "--folder", root).stdout
        self.assertIn("Applications.md", out)
        self.assertTrue(os.path.isfile(os.path.join(root, "Networking", "Outreach Log.md")))
        self.assertEqual(self.read_cfg()["recruiting_track"], "Investment banking")   # the listed track's own spelling
        with open(os.path.join(root, "Applications.md"), "w") as f: f.write("mine")
        out = self.cli("plugins", "setup", "recruiting", "--track", "Consulting", "--folder", root).stdout
        with open(os.path.join(root, "Applications.md")) as f: self.assertEqual(f.read(), "mine")
        self.assertIn("was kept", out)

    def read_cfg(self):
        with open(os.path.join(self.home, "config.json")) as f: return json.load(f)
