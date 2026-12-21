"""Plugin ports (stage 4): a plugin folder brings its own playbooks, context template, tools and skills; core reads
them from there and never imports a plugin. Deleting any plugin folder must never break the app."""
import json, os, shutil, subprocess, sys
from helpers import CLI, REPO, ConductorTest, read_file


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
        return call["argv"], call["argv"][call["argv"].index("-p") + 2]   # -p, then -- (end of options), then the message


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
                    "voice-pass", "writeup-formatting", "data-extraction", "model-builder"):   # core (work plugins scrapped 2026-12-18)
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
        self.assertEqual(list(st), ["you", "modeling", "writing", "powerpoint"])   # all count as added without plugins_added
        for k in st: self.assertFalse(st[k]["custom"], k)
        self.assertEqual(st["modeling"]["title"], "Modeling")
        self.assertTrue(st["modeling"]["learn"])
        self.assertFalse(st["you"]["learn"])



class AddedPlugins(PluginTest):
    """2026-12-18: a new install has only context/you; each plugin the user adds brings its folder. Removing a plugin
    keeps its folder and files. A config without plugins_added (older setups) counts every plugin as added."""
    def fresh(self):
        self.config["plugins_added"] = ["ai-check"]; self.write_config()
        return {e["kind"] for e in self.cli_json("examples", "--json")}

    def test_new_install_has_only_you(self):
        self.assertEqual(self.fresh(), {"you"})
        ps = {p["id"]: p for p in self.cli_json("plugins", "--json")}
        self.assertTrue(ps["ai-check"]["added"]); self.assertFalse(ps["writing"]["added"]); self.assertFalse(ps["studying"]["added"])
        self.assertFalse(os.path.exists(os.path.join(self.home, "context", "writing")))

    def test_adding_a_plugin_makes_its_folder_from_its_template(self):
        self.fresh()
        out = self.cli("plugins", "add", "writing").stdout
        self.assertIn("Added Writing", out); self.assertIn("writing", out)
        readme = read_file(os.path.join(self.home, "context", "writing", "README.md"))
        self.assertEqual(readme, read_file(os.path.join(self.home, "plugins", "writing", "context-template", "writing", "README.md")))
        self.assertIn("writing", json.loads(read_file(os.path.join(self.home, "config.json")))["plugins_added"])

    def test_a_plugin_listing_anothers_bucket_gets_its_readme(self):
        self.make_plugin("research", {"buckets": ["research", "modeling"]})
        self.fresh(); self.cli("plugins", "add", "research")
        st = {e["kind"]: e for e in self.cli_json("examples", "--json")}
        self.assertEqual(set(st), {"you", "research", "modeling"})
        self.assertEqual(st["modeling"]["title"], "Modeling")

    def test_plugin_workers_only_when_added(self):
        self.fresh()
        ids = lambda: {p["id"] for p in self.cli_json("json")["playbooks"]}
        self.assertNotIn("study", ids())
        self.cli("plugins", "add", "studying")
        self.assertIn("study", ids())

    def test_removing_keeps_the_folder_and_files(self):
        self.fresh(); self.cli("plugins", "add", "writing")
        mine = os.path.join(self.home, "context", "writing", "my essay.md"); self.put(mine, "mine")
        self.cli("plugins", "remove", "writing")
        self.assertTrue(os.path.isfile(mine))
        ps = {p["id"]: p for p in self.cli_json("plugins", "--json")}
        self.assertFalse(ps["writing"]["added"])
        self.assertIn("writing", {e["kind"] for e in self.cli_json("examples", "--json")})   # still shown: it has your files

    def test_remove_on_an_older_setup_keeps_the_others(self):
        self.cli("plugins", "remove", "writing")
        added = set(json.loads(read_file(os.path.join(self.home, "config.json")))["plugins_added"])
        self.assertNotIn("writing", added); self.assertIn("studying", added); self.assertIn("ai-check", added)

    def test_new_install_comes_with_writing_modeling_and_powerpoint(self):
        with open(os.path.join(REPO, "config.example.json")) as f: self.config["plugins_added"] = json.load(f)["plugins_added"]
        self.write_config()
        self.assertEqual({e["kind"] for e in self.cli_json("examples", "--json")}, {"you", "writing", "modeling", "powerpoint"})
        ps = {p["id"]: p for p in self.cli_json("plugins", "--json")}
        self.assertTrue(all(ps[x]["added"] for x in ("ai-check", "writing", "modeling", "powerpoint")))
        self.assertFalse(any(ps[x]["added"] for x in ("reading", "studying", "recruiting")))
        self.assertFalse(os.path.exists(os.path.join(self.home, "Desktop", "Reading")))   # not added: no folder

    def test_a_cut_plugin_still_on_an_old_list_is_ignored(self):
        """2026-12-19: Equity Research, Coding and Inbox were cut. A config that still lists them loads with no warnings,
        no folders or Workers for them, and the rest still work; removing one clears it from the list."""
        self.config["plugins_added"] = ["equity-research", "coding", "inbox", "writing"]; self.write_config()
        r = self.cli("plugins", "--json")
        self.assertEqual(r.stderr, "")
        self.assertEqual({p["id"] for p in json.loads(r.stdout) if p["added"]}, {"writing"})
        self.assertEqual({e["kind"] for e in self.cli_json("examples", "--json")}, {"you", "writing"})
        self.assertFalse(os.path.exists(os.path.join(self.home, "context", "equity-research")))
        self.assertNotIn("email-drafter", {p["id"] for p in self.cli_json("json")["playbooks"]})
        self.cli("plugins", "add", "modeling")
        self.assertIn("modeling", json.loads(read_file(os.path.join(self.home, "config.json")))["plugins_added"])

    def test_unknown_plugin_is_refused(self):
        r = self.cli("plugins", "add", "nope", check=False)
        self.assertNotEqual(r.returncode, 0); self.assertIn("No plugin called 'nope'", r.stderr + r.stdout)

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


class BundledSkills(PluginTest):
    """2026-12-18: Studying and Recruiting ship the skills they run on (socratic-tutor, interview-coach), so they work on
    a fresh install. A user who already has a skill in ~/.claude/skills doesn't get a second copy."""
    def test_skills_ship_with_their_licenses(self):
        for pid, names in (("studying", ["socratic-tutor"]), ("recruiting", ["socratic-tutor", "interview-coach"])):
            for name in names:
                folder = os.path.join(REPO, "plugins", pid, "skills", name)
                self.assertTrue(os.path.isfile(os.path.join(folder, "SKILL.md")), (pid, name))
                self.assertTrue([f for f in os.listdir(folder) if f.startswith("LICENSE")], (pid, name))
            m = json.loads(read_file(os.path.join(REPO, "plugins", pid, ".claude-plugin", "plugin.json")))
            self.assertEqual(m["name"], pid)

    def plugin_dirs(self, script):
        args = script.split()
        return [args[i + 1].strip("'") for i, a in enumerate(args) if a == "--plugin-dir"]

    def test_bob_and_drills_load_the_bundled_skills_for_a_new_user(self):
        self.cli("start")
        # Recruiting brings socratic-tutor and interview-coach, so Studying's copy of socratic-tutor isn't loaded twice
        self.assertEqual(self.plugin_dirs(self.text(self.path("run", "main.sh"))), [os.path.join(self.plugins, "recruiting")])
        folder = os.path.join(self.tmp, "Recruiting"); os.makedirs(folder)
        self.write_config(recruiting_folder=folder, recruiting_track="equity research")
        self.cli("drill")
        self.assertEqual(self.plugin_dirs(self.text(self.path("run", "drill.sh"))), [os.path.join(self.plugins, "recruiting")])

    def test_studying_alone_brings_its_own_copy(self):
        self.write_config(plugins_added=["studying"])
        self.cli("start")
        self.assertEqual(self.plugin_dirs(self.text(self.path("run", "main.sh"))), [os.path.join(self.plugins, "studying")])

    def test_a_removed_plugin_brings_no_skills(self):
        self.write_config(plugins_added=["writing"])
        self.cli("start")
        self.assertEqual(self.plugin_dirs(self.text(self.path("run", "main.sh"))), [])

    def test_skills_the_user_already_has_are_not_loaded_twice(self):
        for name in ("socratic-tutor", "interview-coach"):
            self.put(os.path.join(self.fakehome, ".claude", "skills", name, "SKILL.md"), "---\nname: " + name + "\n---\n")
        self.cli("start")
        self.assertEqual(self.plugin_dirs(self.text(self.path("run", "main.sh"))), [])
        self.make_plugin(manifest={"workers": ["demo-job"]}, skills_dir=True)   # a skill the user doesn't have still loads
        argv, _ = self.spawn("demo-job")
        self.assertIn("--plugin-dir", argv)

    def test_plain_claude_opens_bob_with_the_same_skills(self):
        # the shell wrapper runs `conductor start --here`: Bob in this terminal, same arguments as the dashboard's window
        work = os.path.join(self.tmp, "work"); os.makedirs(work)
        r = subprocess.run([sys.executable, CLI, "start", "--here"], cwd=work, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        call = self.calls("claude")[-1]
        self.assertEqual(call["env"].get("CONDUCTOR_ROLE"), "main")
        self.assertEqual(os.path.realpath(call["cwd"]), os.path.realpath(work))
        a = call["argv"]
        self.assertIn("CONDUCTOR.md", a[a.index("--append-system-prompt-file") + 1])
        self.assertEqual(a[a.index("--plugin-dir") + 1], os.path.join(self.plugins, "recruiting"))
        self.assertEqual(self.calls("osascript"), [])   # no new window
