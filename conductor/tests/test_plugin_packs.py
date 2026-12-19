"""The plugin packs (Coding, Inbox, Reading list): each loads through the ports with no warnings,
brings its Workers and context folder only once added, spawns with a proper brief, and deleting it breaks nothing."""
import json, os, shutil
from helpers import REPO, read_file
from test_plugins import PluginTest

PACKS = {   # id: (workers, context buckets)
    "coding": (["pr-review", "test-writer"], ["coding"]),
    "inbox": (["email-drafter"], ["inbox"]),
    "reading": (["reading-summarizer"], []),
}


class PackTest(PluginTest):
    def setUp(self):
        super().setUp()
        self.config["plugins_added"] = ["ai-check"]; self.write_config()   # packs ship installed, not added

    def spawn(self, playbook, task="job"):
        wdir = self.path("workers")   # the live-Worker cap is 3: finish earlier test Workers first
        for name in sorted(os.listdir(wdir)) if os.path.isdir(wdir) else []:
            w = self.jload(os.path.join(wdir, name))
            if w.get("status") not in ("starting", "working", "idle"): continue
            if w.get("pid"):
                try: os.killpg(os.getpgid(w["pid"]), 9)
                except OSError: pass
                self.wait_for(lambda pid=w["pid"]: not self.alive(pid))
            self.write("workers", name[:-5], {**w, "status": "done", "pid": None})
        return super().spawn(playbook, task)

    @staticmethod
    def alive(pid):
        try: os.kill(pid, 0)
        except OSError: return False
        try: os.waitpid(pid, os.WNOHANG)   # reap it if it's our child
        except ChildProcessError: pass
        try: os.kill(pid, 0)
        except OSError: return False
        return True

    def worker_ids(self): return {p["id"] for p in self.cli_json("json")["playbooks"]}


class Shipped(PackTest):
    def test_each_pack_loads_with_no_warnings_and_is_not_added(self):
        r = self.cli("plugins", "--json")
        self.assertEqual(r.stderr, "")
        ps = {p["id"]: p for p in json.loads(r.stdout)}
        for pid, (workers, _) in PACKS.items():
            p = ps[pid]
            self.assertTrue(p["installed"] and p["available"], pid)
            self.assertFalse(p["added"], pid)
            self.assertEqual((p["opens"], p["view"]), ("window", "work"))
            self.assertTrue(p["icon"] and p["about"], pid)
            self.assertEqual(p["workers"], workers)
        with open(os.path.join(REPO, "config.example.json")) as f:
            self.assertFalse(set(PACKS) & set(json.load(f)["plugins_added"]))

    def test_manifest_keys_and_catalog(self):
        data = json.loads(read_file(os.path.join(REPO, "plugins", "catalog.json")))
        cat, sections = {c["id"]: c for c in data["plugins"]}, [s[0] for s in data["sections"]]
        for pid in PACKS:
            m = json.loads(read_file(os.path.join(REPO, "plugins", pid, "plugin.json")))
            self.assertIn(m["section"], sections); self.assertIn(pid, cat)
        inbox = json.loads(read_file(os.path.join(REPO, "plugins", "inbox", "plugin.json")))
        self.assertEqual(inbox["connectors"], [{"name": "Gmail", "tools": [], "deny": ["*"]}])   # never pre-approved, always denied
        self.assertTrue(any("Never sends" in x for x in inbox["permissions"]), inbox["permissions"])
        reading = json.loads(read_file(os.path.join(REPO, "plugins", "reading", "plugin.json")))
        self.assertEqual((reading["folder_config"], reading["folder_default"]), ("reading_folder", "~/Desktop/Reading"))

    def test_playbook_headers_are_complete(self):
        # the shipped prompts say "the user": never this install's own user's name (from Settings, when there is one;
        # read here rather than written in the test, so the published copy checks the same thing)
        cp = os.path.join(REPO, "config.json")
        owner = (json.loads(read_file(cp)).get("user_name") or "").strip() if os.path.isfile(cp) else ""
        for pid, (workers, _) in PACKS.items():
            for w in workers:
                text = read_file(os.path.join(REPO, "plugins", pid, "playbooks", w, "PLAYBOOK.md"))
                head = text.split("---")[1]
                for key in ("role:", "model:", "skills:", "color:", "use_when:"): self.assertIn(key, head, (w, key))
                self.assertLess(len(text.splitlines()), 60, w)
                if owner: self.assertNotIn(owner, text, w)

    def test_pr_review_and_inbox_forbid_the_dangerous_actions(self):
        pr = read_file(os.path.join(REPO, "plugins", "coding", "playbooks", "pr-review", "PLAYBOOK.md"))
        self.assertIn("Read-only", pr); self.assertIn("Never edit a file", pr)
        mail = read_file(os.path.join(REPO, "plugins", "inbox", "playbooks", "email-drafter", "PLAYBOOK.md"))
        self.assertIn("Never send", mail)


class WhenAdded(PackTest):
    def test_workers_only_once_added(self):
        for pid, (workers, _) in PACKS.items():
            self.assertFalse(set(workers) & self.worker_ids(), pid)
            self.cli("plugins", "add", pid)
            self.assertTrue(set(workers) <= self.worker_ids(), pid)
            pbs = {p["id"]: p for p in self.cli_json("json")["playbooks"]}
            for w in workers: self.assertEqual(pbs[w]["plugin"], pid)
            self.assertIn(f"`{workers[0]}`", self.cli("playbooks", "--write").stdout)

    def test_context_folders_come_with_the_plugin_and_learn_flags_match(self):
        self.assertEqual({e["kind"] for e in self.cli_json("examples", "--json")}, {"you"})
        for pid in PACKS: self.cli("plugins", "add", pid)
        st = {e["kind"]: e for e in self.cli_json("examples", "--json")}
        self.assertEqual({"you", "coding", "inbox"}, set(st))
        self.assertTrue(st["coding"]["learn"])
        self.assertFalse(st["inbox"]["learn"])
        self.assertTrue(os.path.isfile(os.path.join(self.home, "context", "coding", "README.md")))
        self.assertFalse(os.path.exists(os.path.join(self.home, "context", "reading")))   # Reading uses its own folder

    def test_every_worker_spawns_with_a_brief(self):
        for pid, (workers, _) in PACKS.items():
            self.cli("plugins", "add", pid)
            for w in workers:
                with self.subTest(worker=w):
                    argv, prompt = self.spawn(w, "the job")
                    self.assertIn(os.path.join(self.home, "plugins", pid, "playbooks", w, "PLAYBOOK.md"), prompt)
                    self.assertIn("the job", prompt)

    def test_reading_summarizer_gets_the_pdf_tool(self):
        self.cli("plugins", "add", "reading")
        _, prompt = self.spawn("reading-summarizer")
        self.assertIn("pdf_text.py", prompt)

    def test_other_packs_load_no_skills(self):
        for pid, w in (("coding", "pr-review"), ("inbox", "email-drafter"), ("reading", "reading-summarizer")):
            self.cli("plugins", "add", pid)
            argv, _ = self.spawn(w)
            self.assertNotIn("--plugin-dir", argv, pid)


class Removal(PackTest):
    def test_deleting_a_pack_folder_breaks_nothing(self):
        for pid in PACKS:
            self.cli("plugins", "add", pid)
            backup = os.path.join(self.tmp, "bk-" + pid)
            shutil.copytree(os.path.join(self.plugins, pid), backup, symlinks=True)
            mine = os.path.join(self.home, "context", pid, "mine.md"); self.put(mine, "mine")
            shutil.rmtree(os.path.join(self.plugins, pid))
            self.assertNotIn(pid, {p["id"] for p in self.cli_json("plugins", "--json") if p.get("installed")})
            self.assertFalse(set(PACKS[pid][0]) & self.worker_ids())
            self.cli("playbooks", "--write"); self.cli_json("examples", "--json"); self.cli("list")
            self.assertTrue(os.path.isfile(mine))   # the user's files stay
            shutil.copytree(backup, os.path.join(self.plugins, pid), symlinks=True)
