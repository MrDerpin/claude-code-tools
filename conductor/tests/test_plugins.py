"""Plugin ports (stage 4): a plugin folder brings its own playbooks, context template, tools and skills; core reads
them from there and never imports a plugin. Deleting any plugin folder must never break the app."""
import json, os, shutil
from helpers import ConductorTest


class PluginTest(ConductorTest):
    def setUp(self):
        super().setUp()
        self.plugins = os.path.join(self.home, "plugins")

    def make_plugin(self, pid="demo", manifest=None, playbook=True, skills_header="none", template=True, tool=False,
                    skills_dir=False):
        root = os.path.join(self.plugins, pid)
        m = {"name": "Demo", "icon": "star", "opens": "window", "view": "work", "section": "general",
             "buckets": [pid], "workers": [pid + "-job"]}
        m.update(manifest or {})
        self.put(os.path.join(root, "plugin.json"), json.dumps(m))
        if playbook:
            self.put(os.path.join(root, "playbooks", pid + "-job", "PLAYBOOK.md"),
                     f"---\nrole: Demo Worker\nmodel: haiku\nskills: {skills_header}\ncolor: \"#112233\"\n"
                     "use_when: demo jobs\n---\n\n# Demo Worker\n\nDo the demo job.\n")
        if template:
            self.put(os.path.join(root, "context-template", pid, "README.md"),
                     "# Demo Things\n\nUse for: Demo spreadsheets in house style.\n\nDrop 2–3 examples here.\n")
        if tool:
            self.put(os.path.join(root, "tools", "check_demo.py"),
                     '"""check_demo.py <file.xlsx>: lists cells that break the house style. Prints JSON."""\nprint("{}")\n')
            self.put(os.path.join(root, "tools", "_helper.py"), '"""Not a tool: a helper the tools import."""\n')
        if skills_dir:
            self.put(os.path.join(root, "skills", "demo-skill", "SKILL.md"), "---\nname: demo-skill\ndescription: d\n---\nx\n")
        return root

    def spawn(self, playbook, task="job"):
        n = len(self.calls("claude"))
        self.cli("spawn", playbook, task, env={"FAKE_CLAUDE_SLEEP": "20"})
        call = self.wait_for(lambda: self.calls("claude")[n:])[0]
        return call["argv"], call["argv"][call["argv"].index("-p") + 1]


class WorkersPort(PluginTest):
    def test_plugin_playbook_is_listed_and_spawnable(self):
        root = self.make_plugin()
        pbs = {p["id"]: p for p in self.cli_json("json")["playbooks"]}
        self.assertEqual(pbs["demo-job"]["role"], "Demo Worker")
        self.assertIn("| `demo-job` | Demo Worker | haiku |", self.cli("playbooks", "--write").stdout)
        argv, prompt = self.spawn("demo-job")
        self.assertIn(os.path.join(root, "playbooks", "demo-job", "PLAYBOOK.md"), prompt)
        self.assertEqual(self.read("workers", "w1")["playbook"], "demo-job")

    def test_plugin_lists_its_own_workers_by_role(self):
        self.make_plugin(manifest={"workers": ["demo-job", "proofread", "no-such-playbook"]})
        ps = {p["id"]: p for p in self.cli_json("plugins", "--json")}
        self.assertEqual(ps["demo"]["worker_roles"], ["Demo Worker", "Proofreader"])

    def test_a_core_playbook_wins_over_a_plugin_one_with_the_same_id(self):
        self.make_plugin()
        self.put(os.path.join(self.plugins, "demo", "playbooks", "proofread", "PLAYBOOK.md"),
                 "---\nrole: Impostor\nmodel: opus\n---\nx\n")
        pbs = {p["id"]: p for p in self.cli_json("json")["playbooks"]}
        self.assertEqual(pbs["proofread"]["role"], "Proofreader")

    def test_real_work_playbooks_live_in_their_plugins(self):
        pbs = {p["id"]: p for p in self.cli_json("json")["playbooks"]}
        for pid, owner in (("study", "studying"), ("ai-synthesis", "ai-check")):
            self.assertEqual(pbs[pid]["plugin"], owner, pid)
            self.assertTrue(os.path.isfile(os.path.join(self.home, "plugins", owner, "playbooks", pid, "PLAYBOOK.md")), pid)
        for pid in ("proofread", "fact-check", "source-research", "learn-style", "model-formatting", "deck-polish",
                    "voice-pass", "writeup-formatting", "ramp-up", "data-extraction"):   # core (work plugins scrapped 2026-12-18)
            self.assertEqual(pbs[pid]["plugin"], "", pid)

    def test_every_plugin_worker_exists_and_every_plugin_is_available(self):
        pbs = {p["id"] for p in self.cli_json("json")["playbooks"]}
        for p in self.cli_json("plugins", "--json"):
            if not p.get("installed"): continue
            for w in p.get("workers", []): self.assertIn(w, pbs, f"{p['id']} lists {w}")
            if p["id"] != "morning-brief":   # an app this test home doesn't have
                self.assertTrue(p["available"], f"{p['id']}: {p.get('why')}")


class ContextPort(PluginTest):
    def test_plugin_template_seeds_its_bucket(self):
        self.make_plugin()
        st = {e["kind"]: e for e in self.cli_json("examples", "--json")}
        self.assertEqual(st["demo"]["title"], "Demo Things")
        self.assertEqual(st["demo"]["desc"], "Demo spreadsheets in house style.")
        self.assertFalse(st["demo"]["custom"])
        self.assertIn("Use for: Demo spreadsheets", self.text(os.path.join(self.home, "context", "demo", "README.md")))

    def test_plugin_can_mark_its_bucket_plain_context(self):
        self.make_plugin(manifest={"learn": False})
        st = {e["kind"]: e for e in self.cli_json("examples", "--json")}
        self.assertFalse(st["demo"]["learn"])

    def test_removing_a_plugin_never_deletes_its_context(self):
        root = self.make_plugin()
        self.cli("examples")
        mine = os.path.join(self.home, "context", "demo", "my model.xlsx")
        self.put(mine, "x")
        shutil.rmtree(root)
        st = {e["kind"]: e for e in self.cli_json("examples", "--json")}
        self.assertTrue(os.path.exists(mine))
        self.assertEqual(st["demo"]["files"], 1)        # still listed, as a folder of its own
        self.assertEqual(st["demo"]["title"], "Demo Things")

    def test_template_never_overwrites_a_readme_already_there(self):
        self.make_plugin()
        self.put(os.path.join(self.home, "context", "demo", "README.md"), "# Mine\n\nUse for: my own words\n")
        self.cli("examples")
        self.assertEqual(self.text(os.path.join(self.home, "context", "demo", "README.md")), "# Mine\n\nUse for: my own words\n")

    def test_real_buckets_come_from_their_plugins(self):
        st = {e["kind"]: e for e in self.cli_json("examples", "--json")}
        self.assertEqual(list(st), ["you", "writing", "modeling", "equity-research", "powerpoint", "recruiting"])
        for k in st: self.assertFalse(st[k]["custom"], k)
        self.assertEqual(st["modeling"]["title"], "Modeling")
        self.assertTrue(st["modeling"]["learn"])
        self.assertFalse(st["recruiting"]["learn"])
        self.assertFalse(st["you"]["learn"])


class ToolsPort(PluginTest):
    def test_plugin_tools_are_listed_in_its_workers_brief(self):
        root = self.make_plugin(tool=True)
        _, prompt = self.spawn("demo-job")
        tool = os.path.join(root, "tools", "check_demo.py")
        self.assertIn(f"python3 \"{tool}\"", prompt)
        self.assertIn("lists cells that break the house style", prompt)
        self.assertNotIn("_helper.py", prompt)

    def test_core_playbooks_get_no_tools_list(self):
        self.make_plugin(tool=True)
        _, prompt = self.spawn("proofread")
        self.assertNotIn("check_demo.py", prompt)


class SkillsPort(PluginTest):
    def test_declared_skills_keep_skills_on_and_are_named(self):
        self.make_plugin(manifest={"skills": ["socratic-tutor"]})
        argv, prompt = self.spawn("demo-job")
        self.assertNotIn("--disable-slash-commands", argv)
        self.assertIn("socratic-tutor", prompt)

    def test_plugin_skills_folder_is_loaded_only_for_its_workers(self):
        root = self.make_plugin(skills_dir=True)
        argv, _ = self.spawn("demo-job")
        self.assertEqual(argv[argv.index("--plugin-dir") + 1], root)
        self.assertNotIn("--disable-slash-commands", argv)
        argv, _ = self.spawn("proofread")
        self.assertNotIn("--plugin-dir", argv)

    def test_follow_up_loads_the_same_skills_folder(self):
        root = self.make_plugin(skills_dir=True)
        self.spawn("demo-job")
        w = self.read("workers", "w1")
        os.killpg(os.getpgid(w["pid"]), 15)   # its first run has finished
        self.write("workers", "w1", {**w, "status": "done", "pid": None, "session_id": "s-w1"})
        self.cli("tell", "w1", "one more thing", env={"FAKE_CLAUDE_SLEEP": "20"})
        argv = self.wait_for(lambda: [c for c in self.calls("claude") if "--resume" in c["argv"]])[0]["argv"]
        self.assertEqual(argv[argv.index("--plugin-dir") + 1], root)

    def test_plugin_without_skills_keeps_the_playbook_setting(self):
        self.make_plugin()
        argv, _ = self.spawn("demo-job")
        self.assertIn("--disable-slash-commands", argv)


class Removal(PluginTest):
    def test_deleting_any_plugin_folder_breaks_nothing(self):
        backup = os.path.join(self.tmp, "plugins-backup")
        shutil.copytree(self.plugins, backup, symlinks=True)
        for pid in sorted(os.listdir(backup)):
            if not os.path.isdir(os.path.join(backup, pid)): continue
            with self.subTest(plugin=pid):
                shutil.rmtree(os.path.join(self.plugins, pid))
                feed = self.cli_json("json")
                self.assertNotIn(pid, {p["id"] for p in self.cli_json("plugins", "--json") if p.get("installed")})
                self.assertTrue(feed["playbooks"])
                self.cli("playbooks", "--write")
                self.cli_json("examples", "--json")
                self.cli("list")
                self.cli_json("settings", "--json")
                shutil.copytree(os.path.join(backup, pid), os.path.join(self.plugins, pid), symlinks=True)

    def test_no_plugins_folder_at_all_breaks_nothing(self):
        shutil.rmtree(self.plugins)
        self.cli_json("json")
        self.assertEqual([p for p in self.cli_json("plugins", "--json") if p.get("installed")], [])
        st = {e["kind"] for e in self.cli_json("examples", "--json")}
        self.assertIn("you", st)
        self.cli("spawn", "proofread", "job", env={"FAKE_CLAUDE_SLEEP": "20"})

    def test_broken_manifest_is_skipped(self):
        self.put(os.path.join(self.plugins, "broken", "plugin.json"), "{not json")
        self.put(os.path.join(self.plugins, "broken", "playbooks", "b-job", "PLAYBOOK.md"), "---\nrole: B\n---\nx\n")
        self.assertNotIn("broken", {p["id"] for p in self.cli_json("plugins", "--json")})
        self.assertNotIn("b-job", {p["id"] for p in self.cli_json("json")["playbooks"]})
