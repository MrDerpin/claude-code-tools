"""Workers: spawn, the budget caps, progress/done/ask/tell, kill, clear, and dead-process cleanup."""
import glob, json, os, shlex, time
from helpers import ConductorTest, dead_pid, read_file


class Budget(ConductorTest):
    def budget(self): return self.cli_json("budget", "--json")

    def test_no_usage_reading_is_normal(self):
        b = self.budget()
        self.assertEqual((b["mode"], b["cap"]), ("normal", 3))

    def test_high_session_use_conserves(self):
        self.set_usage(five_used=90)
        self.assertEqual((self.budget()["mode"], self.budget()["cap"]), ("conserve", 1))

    def test_weekly_limit_conserves_even_with_session_room(self):
        self.set_usage(five_used=10, week_used=95)
        self.assertEqual(self.budget()["mode"], "conserve")

    def test_unused_window_about_to_reset_burns(self):
        self.set_usage(five_used=40, minutes_left=30)
        self.assertEqual((self.budget()["mode"], self.budget()["cap"]), ("burn", 6))

    def test_cap_never_exceeds_max_workers(self):
        self.write_config(max_workers=2)
        self.set_usage(five_used=40, minutes_left=30)
        self.assertEqual(self.budget()["cap"], 2)


class Spawn(ConductorTest):
    def spawn(self, *args, env=None, check=True):
        return self.cli("spawn", *args, env={"FAKE_CLAUDE_SLEEP": "20", **(env or {})}, check=check)

    def test_sessions_find_this_conductor_first(self):
        """2026-12-19 audit: another program called `conductor` on the PATH must never answer a Worker's, Bob's or
        Steve's `conductor say`: every session they start has this folder's bin/ first."""
        own = os.path.join(self.home, "bin")
        self.spawn("proofread", "check it", "--dir", self.tmp)
        self.assertEqual(self.wait_for(lambda: self.calls("claude"))[0]["path0"], own)
        self.spawn("proofread", "watch it", "--dir", self.tmp, "--terminal")
        script = self.wait_for(lambda: [f for f in glob.glob(os.path.join(self.path("run"), "w2.sh"))])[0]
        self.assertIn("export PATH=" + shlex.quote(own) + ':"$PATH"', read_file(script))

    def test_spawn_starts_a_headless_worker_with_its_playbook(self):
        f = os.path.join(self.tmp, "memo.md")
        r = self.spawn("proofread", "check the memo", "--files", f, "--dir", self.tmp)
        self.assertIn("Spawned w1", r.stdout)
        w = self.read("workers", "w1")
        self.assertEqual((w["playbook"], w["role"], w["model"], w["status"], w["headless"]),
                         ("proofread", "Proofreader", "claude-haiku-5-5", "starting", True))
        self.assertEqual(w["files"], [f])
        self.assertEqual(w["rank"], 2)
        call = self.wait_for(lambda: self.calls("claude"))[0]
        argv = call["argv"]
        self.assertEqual(argv[argv.index("--model") + 1], "claude-haiku-5-5")
        self.assertTrue(argv[argv.index("--append-system-prompt-file") + 1].endswith("playbooks/_worker-base.md"))
        prompt = argv[argv.index("-p") + 2]   # -p, then -- (end of options), then the message
        self.assertIn("You are Worker w1 (Proofreader)", prompt)
        self.assertIn("check the memo", prompt)
        self.assertIn(f, prompt)
        self.assertIn(os.path.join(self.state, "results", "w1.md"), prompt)
        self.assertEqual(call["env"]["CONDUCTOR_ROLE"], "worker")
        self.assertEqual(call["env"]["CONDUCTOR_WORKER"], "w1")
        self.assertEqual(os.path.realpath(call["cwd"]), os.path.realpath(self.tmp))

    def argv_of_spawn(self, playbook):
        self.spawn(playbook, "job")
        return self.wait_for(lambda: self.calls("claude"))[-1]["argv"]

    def test_playbook_without_skills_starts_without_the_skills_list(self):
        self.assertIn("--disable-slash-commands", self.argv_of_spawn("proofread"))       # skills: none

    def test_playbook_that_uses_skills_keeps_them(self):
        self.assertNotIn("--disable-slash-commands", self.argv_of_spawn("deck-polish"))  # may use the pptx skill

    def test_follow_up_keeps_the_same_skills_setting(self):
        self.spawn("proofread", "job")
        w = self.read("workers", "w1")
        self.wait_for(lambda: self.calls("claude"))
        os.killpg(os.getpgid(w["pid"]), 15)   # its first run has finished
        self.write("workers", "w1", {**w, "status": "done", "pid": None, "session_id": "s-w1"})
        self.cli("tell", "w1", "one more thing", env={"FAKE_CLAUDE_SLEEP": "20"})
        resumed = self.wait_for(lambda: [c for c in self.calls("claude") if "--resume" in c["argv"]])
        self.assertIn("--disable-slash-commands", resumed[0]["argv"])

    def test_model_flag_overrides_the_playbook(self):
        self.spawn("proofread", "check", "--model", "sonnet")
        self.assertEqual(self.read("workers", "w1")["model"], "claude-sonnet-5-5")

    def test_ids_keep_counting_up(self):
        self.spawn("proofread", "one")
        self.spawn("proofread", "two")
        self.assertEqual(self.read("workers", "w2")["task"], "two")
        self.assertEqual(self.read("workers", "w2")["rank"], 3)

    def test_unknown_playbook_is_refused(self):
        r = self.spawn("nope", "x", check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("No playbook 'nope'", r.stderr)

    def test_budget_cap_refuses_unless_forced(self):
        self.set_usage(five_used=90)   # conserve: cap 1
        self.spawn("proofread", "one")
        r = self.spawn("proofread", "two", check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Budget mode is 'conserve'", r.stderr)
        self.spawn("proofread", "two", "--force")
        self.assertIsNotNone(self.read("workers", "w2"))

    def test_hard_max_cannot_be_forced(self):
        self.write_config(max_workers=1)
        self.spawn("proofread", "one")
        r = self.spawn("proofread", "two", "--force", check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("which is the maximum (1)", r.stderr)

    def test_full_pool_refuses_steve_instead_of_borrowing_from_bob(self):
        # one main agent now: no borrow requests between agents, a full pool just says no
        self.write_config(max_workers=1)
        self.start_session("s-main", role="main")
        self.start_session("s-dev", role="dev")
        self.spawn("proofread", "Bob's job", env=self.as_session("s-main"))
        r = self.spawn("proofread", "Steve's job", env=self.as_session("s-dev"), check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("which is the maximum (1)", r.stderr)
        self.assertFalse(os.path.isdir(self.path("requests")) and os.listdir(self.path("requests")))

    def test_worker_spawned_by_the_main_agent_belongs_to_it(self):
        self.start_session("s-main", role="main")
        self.spawn("proofread", "check", env=self.as_session("s-main"))
        w = self.read("workers", "w1")
        self.assertEqual((w["parent"], w["parent_name"]), ("s-main", "Bob"))

    def test_steve_shares_the_pool(self):
        self.start_session("s-dev", role="dev")
        self.spawn("proofread", "check", env=self.as_session("s-dev"))
        self.assertEqual(self.read("workers", "w1")["parent"], "s-dev")


class Lifecycle(ConductorTest):
    def setUp(self):
        super().setUp()
        self.start_session("s-main", role="main")   # Bob
        self.make_worker("w4", parent="s-main", parent_name="Bob", session_id="s-w4")

    def test_progress_notes_stay_on_the_dashboard(self):   # 2026-12-18: start notes too (tests/test_final_report.py)
        self.cli("progress", "w4", "Starting: proofread memo.md")
        self.assertEqual(self.read("workers", "w4")["progress"], "Starting: proofread memo.md")
        self.cli("progress", "w4", "halfway")
        self.assertFalse(os.path.exists(self.path("notes", "bob.json")))

    def test_done_marks_it_and_tells_the_parent(self):
        self.cli("done", "w4", "Fixed 12 typos")
        w = self.read("workers", "w4")
        self.assertEqual((w["status"], w["summary"]), ("done", "Fixed 12 typos"))
        notes = self.jload(self.path("notes", "bob.json"))
        self.assertIn("[Worker end] w4 finished: Fixed 12 typos", notes[0]["text"])
        self.assertIn("results/w4.md", notes[0]["text"])

    def test_worker_id_comes_from_env_inside_a_worker(self):
        self.cli("done", "all good", env={"CONDUCTOR_WORKER": "w4"})
        self.assertEqual(self.read("workers", "w4")["summary"], "all good")

    def test_ask_sets_needs_you_for_its_controller(self):
        r = self.cli("ask", "w4", "Which tab is the summary?")
        w = self.read("workers", "w4")
        self.assertEqual((w["status"], w["question"]), ("needs_you", "Which tab is the summary?"))
        self.assertIn("goes to Bob", r.stdout)

    def test_tell_resumes_a_finished_worker_in_its_own_session(self):
        self.make_worker("w4", parent="s-main", status="done", session_id="s-w4", pid=None)
        self.cli("tell", "w4", "also check the footnotes", env={"FAKE_CLAUDE_SLEEP": "20"})
        w = self.read("workers", "w4")
        self.assertEqual(w["status"], "working")
        argv = self.wait_for(lambda: self.calls("claude"))[0]["argv"]
        self.assertEqual(argv[argv.index("--resume") + 1], "s-w4")
        self.assertIn("also check the footnotes", argv[argv.index("-p") + 2])   # -p, then -- (end of options), then the message

    def test_tell_refuses_a_worker_still_running(self):
        self.make_worker("w4", parent="s-main", status="working", session_id="s-w4", pid=self.live_pid())
        r = self.cli("tell", "w4", "x", check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("still working", r.stderr)

    def test_kill_stops_a_running_worker(self):
        self.cli("spawn", "proofread", "long job", env={"FAKE_CLAUDE_SLEEP": "30"})
        w = self.read("workers", "w5")
        self.assertTrue(w["pid"])
        self.cli("kill", "w5")
        w = self.read("workers", "w5")
        self.assertEqual((w["status"], w["pid"]), ("stopped", None))

    def test_refresh_marks_dead_workers(self):
        self.make_worker("w6", parent="s-main", status="working", pid=dead_pid())
        self.make_worker("w7", parent="s-main", status="working", pid=dead_pid())
        os.makedirs(self.path("results"), exist_ok=True)
        self.put(self.path("results", "w7.md"), "report")
        self.cli("list")
        self.assertEqual(self.read("workers", "w6")["status"], "exited")
        self.assertEqual(self.read("workers", "w7")["status"], "done")

    def test_clear_archives_finished_workers(self):
        self.make_worker("w6", parent="s-main", status="done", pid=None, summary="ok")
        r = self.cli("clear")
        self.assertIn("Cleared 1", r.stdout)
        self.assertIsNone(self.read("workers", "w6"))
        self.assertIsNotNone(self.read("workers", "w4"))   # still working: kept
        hist = [json.loads(l) for l in self.text(self.path("history.jsonl")).splitlines()]
        self.assertEqual(hist[-1]["id"], "w6")


class LogCleanup(ConductorTest):
    def old(self, path, days):
        self.put(path, "{}\n")
        t = time.time() - days * 86400
        os.utime(path, (t, t))

    def test_old_logs_of_workers_no_longer_on_the_board_are_deleted(self):
        self.make_worker("w4", status="working", pid=os.getpid())
        self.old(self.path("logs", "w90.jsonl"), 4)        # gone from the board, 4 days old: delete
        self.old(self.path("run", "w90.prompt.md"), 4)
        self.old(self.path("run", "w90-chat.sh"), 4)
        self.old(self.path("logs", "w91.jsonl"), 1)        # gone from the board, 1 day old: keep for now
        self.old(self.path("logs", "w4.jsonl"), 9)         # still on the board: keep however old
        self.old(self.path("run", "dev.sh"), 9)            # not a Worker's file: keep
        self.cli("list")
        self.assertFalse(os.path.exists(self.path("logs", "w90.jsonl")))
        self.assertFalse(os.path.exists(self.path("run", "w90.prompt.md")))
        self.assertFalse(os.path.exists(self.path("run", "w90-chat.sh")))
        self.assertTrue(os.path.exists(self.path("logs", "w91.jsonl")))
        self.assertTrue(os.path.exists(self.path("logs", "w4.jsonl")))
        self.assertTrue(os.path.exists(self.path("run", "dev.sh")))
