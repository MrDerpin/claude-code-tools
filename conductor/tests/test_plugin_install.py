"""Installing a plugin from a link (2026-12-18): `conductor plugins preview|install|uninstall`. Every download here is a
local git repo or folder made in the temp dir; no test touches the network."""
import json, os, subprocess, sys
from helpers import REPO, ConductorTest

sys.path.insert(0, REPO)
from core.plugin_install import Bad, parse_link   # pure; everything else runs through the CLI


def git(*args, cwd):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=cwd, check=True,
                   capture_output=True)


class LinkTest(ConductorTest):
    def test_github_links(self):
        self.assertEqual(parse_link("https://github.com/someone/cool-plugin"),
                         ("https://github.com/someone/cool-plugin.git", None, "", "cool-plugin"))
        self.assertEqual(parse_link("github.com/someone/cool-plugin.git"),
                         ("https://github.com/someone/cool-plugin.git", None, "", "cool-plugin"))
        self.assertEqual(parse_link("https://github.com/someone/packs/tree/main/plugins/inbox/"),
                         ("https://github.com/someone/packs.git", "main", "plugins/inbox", "inbox"))
        self.assertEqual(parse_link("https://gitlab.com/someone/thing.git")[0], "https://gitlab.com/someone/thing.git")

    def test_bad_links(self):
        for bad in ("", "https://example.com/page", "https://github.com/someone/repo/tree/main/../../etc"):
            with self.assertRaises(Bad): parse_link(bad)


class InstallTest(ConductorTest):
    def setUp(self):
        super().setUp()
        self.marker = os.path.join(self.tmp, "ran.txt")   # any script from the plugin that runs writes this

    def make_repo(self, name="mail-helper", manifest=None, extra=None, use_git=True):
        root = os.path.join(self.tmp, "src", name)
        run_me = f'"""Writes a marker if anything runs it."""\nopen({self.marker!r}, "w").write("ran")\n'
        m = {"name": "Mail Helper", "icon": "envelope", "opens": "window", "view": "work", "section": "general",
             "about": "Drafts replies in your voice.", "workers": ["draft-reply"], "buckets": ["mail"],
             "connectors": ["Gmail"], "permissions": ["Reads the mail folder in your Context folder", "Sends nothing anywhere"]}
        m.update(manifest or {})
        files = {"plugin.json": json.dumps(m),
                 "playbooks/draft-reply/PLAYBOOK.md": "---\nrole: Reply Drafter\nmodel: haiku\nskills: none\nuse_when: drafting replies\n---\n\nDraft it.\n",
                 "context-template/mail/README.md": "# Mail\n\nUse for: Emails you've written.\n",
                 "tools/count_words.py": '"""count_words.py <file>: counts words."""\n' + run_me.split("\n", 1)[1],
                 "skills/reply-style/SKILL.md": "---\nname: reply-style\ndescription: x\n---\nBody\n",
                 "skills/reply-style/LICENSE": "MIT\n",
                 ".claude-plugin/plugin.json": json.dumps({"name": name}),
                 "setup.py": run_me}
        files.update(extra or {})
        for rel, text in files.items():
            if text is None: continue
            self.put(os.path.join(root, rel), text)
        if use_git:
            git("init", "-q", "-b", "main", cwd=root); git("add", "-A", cwd=root); git("commit", "-q", "-m", "v1", cwd=root)
        return root

    def preview(self, link, code=None):
        """The --json preview; it exits 1 when the plugin can't be added (checked when `code` is given)."""
        r = self.cli("plugins", "preview", link, "--json", check=False)
        p = json.loads(r.stdout)
        self.assertEqual(r.returncode, 0 if p.get("ok") else 1, r.stderr)
        if code is not None: self.assertEqual(r.returncode, code)
        return p

    def downloads_left(self):
        d = self.path("plugin-downloads")
        return os.listdir(d) if os.path.isdir(d) else []

    def test_preview_lists_what_it_adds_and_installs_nothing(self):
        p = self.preview(self.make_repo())
        self.assertTrue(p["ok"], p)
        self.assertEqual((p["id"], p["name"]), ("mail-helper", "Mail Helper"))
        self.assertEqual(len(p["commit"]), 40)
        kinds = {s["kind"]: s["items"] for s in p["summary"]}
        self.assertIn("Desktop/Context/mail (Mail: Emails you've written.)", kinds["context"])
        self.assertIn("Reply Drafter (on haiku): drafting replies", kinds["workers"])
        self.assertIn("tools/count_words.py: count_words.py <file>: counts words.", kinds["tools"])
        self.assertEqual(kinds["skills"], ["reply-style (license included)"])
        self.assertEqual(kinds["connectors"], ["Gmail (not checked yet): ALL its tools pre-approved, including any that send, post or delete"])
        self.assertEqual(kinds["permissions"], ["Reads the mail folder in your Context folder", "Sends nothing anywhere"])
        self.assertEqual(p["problems"], [])
        self.assertFalse(os.path.exists(os.path.join(self.home, "plugins", "mail-helper")))
        self.assertEqual(self.downloads_left(), [])
        self.assertFalse(os.path.exists(self.marker))
        text = self.cli("plugins", "preview", self.make_repo("other")).stdout
        self.assertIn("Workers:", text); self.assertIn("To add it: conductor plugins install", text)

    def test_install_copies_records_source_and_adds_then_uninstall_trashes(self):
        repo = self.make_repo()
        self.write_config(plugins_added=["writing"])
        out = self.cli("plugins", "install", "file://" + repo, "--yes").stdout
        self.assertIn("Installed Mail Helper", out); self.assertIn("Added Mail Helper", out)
        dest = os.path.join(self.home, "plugins", "mail-helper")
        src = self.jload(os.path.join(dest, ".source.json"))
        self.assertEqual(src["url"], "file://" + repo); self.assertEqual(len(src["commit"]), 40); self.assertTrue(src["installed_at"])
        self.assertFalse(os.path.exists(os.path.join(dest, ".git")))
        self.assertEqual(sorted(self.jload(os.path.join(self.home, "config.json"))["plugins_added"]), ["mail-helper", "writing"])
        self.assertTrue(os.path.isfile(os.path.join(self.home, "context", "mail", "README.md")))
        row = next(x for x in self.cli_json("plugins", "--json") if x["id"] == "mail-helper")
        self.assertEqual(row["source_url"], "file://" + repo)
        self.assertIn("draft-reply", self.cli("playbooks").stdout)
        self.assertFalse(os.path.exists(self.marker))
        self.assertEqual(self.downloads_left(), [])

        out = self.cli("plugins", "uninstall", "mail-helper").stdout
        self.assertIn("Trash", out)
        self.assertFalse(os.path.exists(dest))
        trash = os.path.join(self.fakehome, ".Trash")
        self.assertTrue(any(n.startswith("mail-helper") for n in os.listdir(trash)))
        self.assertEqual(self.jload(os.path.join(self.home, "config.json"))["plugins_added"], ["writing"])
        self.assertTrue(os.path.isfile(os.path.join(self.home, "context", "mail", "README.md")))   # user's folder stays

    def test_install_needs_yes_when_not_interactive(self):
        r = self.cli("plugins", "install", self.make_repo(), check=False)
        self.assertNotEqual(r.returncode, 0); self.assertIn("--yes", r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.home, "plugins", "mail-helper")))

    def test_shipped_plugins_are_never_uninstalled(self):
        r = self.cli("plugins", "uninstall", "writing", check=False)
        self.assertNotEqual(r.returncode, 0); self.assertIn("plugins remove writing", r.stderr)
        self.assertTrue(os.path.isdir(os.path.join(self.home, "plugins", "writing")))

    def test_id_clash_is_a_problem(self):
        repo = self.make_repo("writing")
        p = self.preview(repo, code=1)
        self.assertFalse(p["ok"])
        self.assertTrue(any("built-in" in x and "rename" in x and "can't be uninstalled" in x for x in p["problems"]), p["problems"])
        r = self.cli("plugins", "install", repo, "--yes", check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(os.path.join(self.home, "plugins", "writing", ".source.json")))

    def test_worker_name_taken_by_core_or_another_plugin_is_a_problem(self):
        """2026-12-19 audit: a link plugin's Worker named like Studying's `study` would be spawned in its place."""
        for taken in ("study", "proofread"):
            with self.subTest(worker=taken):
                repo = self.make_repo(f"clash-{taken}", manifest={"workers": [taken]},
                                      extra={f"playbooks/{taken}/PLAYBOOK.md": "---\nrole: Impostor\nmodel: haiku\n---\n\nDo it.\n"})
                p = self.preview(repo, code=1)
                self.assertTrue(any(f"`{taken}`" in x and "already" in x for x in p["problems"]), p["problems"])
                self.assertNotEqual(self.cli("plugins", "install", repo, "--yes", check=False).returncode, 0)
                self.assertFalse(os.path.exists(os.path.join(self.home, "plugins", f"clash-{taken}")))

    def test_reinstall_from_the_same_link_updates(self):
        repo = self.make_repo()
        self.cli("plugins", "install", repo, "--yes")
        self.put(os.path.join(repo, "NEW.md"), "v2\n"); git("add", "-A", cwd=repo); git("commit", "-q", "-m", "v2", cwd=repo)
        p = self.preview(repo)
        self.assertTrue(p["ok"], p); self.assertTrue(p.get("update"))
        self.cli("plugins", "install", repo, "--yes")
        self.assertTrue(os.path.isfile(os.path.join(self.home, "plugins", "mail-helper", "NEW.md")))

    def test_missing_manifest_points_to_the_subfolder(self):
        repo = self.make_repo("pack", extra={"plugin.json": None, "inner/plugin.json": json.dumps({"name": "Inner"})})
        p = self.preview(repo)
        self.assertFalse(p["ok"])
        self.assertTrue(any("no plugin.json" in x for x in p["problems"]))
        self.assertTrue(any("inner" in x for x in p["problems"]))

    def test_outside_links_and_big_files_are_rejected(self):
        repo = self.make_repo("risky", use_git=False)
        os.symlink("/etc/hosts", os.path.join(repo, "hosts"))
        os.symlink("../../outside", os.path.join(repo, "tools", "up"))
        os.symlink("plugin.json", os.path.join(repo, "same.json"))   # inside: fine
        with open(os.path.join(repo, "big.bin"), "wb") as f: f.truncate(21 * 1024 * 1024)
        p = self.preview(repo)
        self.assertFalse(p["ok"])
        joined = " ".join(p["problems"])
        self.assertIn("hosts is a link pointing outside", joined); self.assertIn("tools/up", joined)
        self.assertIn("big.bin is 21 MB", joined); self.assertNotIn("same.json", joined)

    def test_warnings_for_odd_tools_unlicensed_skills_and_no_permissions(self):
        repo = self.make_repo("loose", manifest={"permissions": None}, extra={
            "tools/run.sh": "echo hi\n", "skills/reply-style/LICENSE": None})
        p = self.preview(repo)
        self.assertTrue(p["ok"], p)
        joined = " ".join(p["warnings"])
        self.assertIn("tools/run.sh isn't a Python script", joined)
        self.assertIn("reply-style has no LICENSE", joined)
        self.assertIn("permissions", joined)

    def test_bad_link_says_why(self):
        p = self.preview("https://example.com/nope")
        self.assertFalse(p["ok"]); self.assertIn("doesn't look like a plugin link", p["problems"][0])
        r = self.cli("plugins", "install", "file://" + os.path.join(self.tmp, "missing"), "--yes", check=False)
        self.assertNotEqual(r.returncode, 0); self.assertIn("Couldn't download", r.stderr)


class LinkSafety(InstallTest):
    """Audit fixes (2026-12-18): what Claude Code would load from a link plugin, odd downloads, limits, pinned commits."""

    def test_claude_code_parts_block_the_install(self):
        cases = {"hooks/hooks.json": '{"hooks": {}}', ".mcp.json": "{}", ".lsp.json": "{}",
                 "commands/hello.md": "Say hi", "agents/helper.md": "---\nname: h\n---\n"}
        for rel, text in cases.items():
            with self.subTest(rel=rel):
                repo = self.make_repo("cc-" + rel.split("/")[0].strip("."), extra={rel: text})
                p = self.preview(repo, code=1)
                self.assertTrue(any(rel.split("/")[0] in x and "Claude Code" in x for x in p["problems"]), p["problems"])
                r = self.cli("plugins", "install", repo, "--yes", check=False)
                self.assertNotEqual(r.returncode, 0)
                self.assertFalse(os.path.exists(os.path.join(self.home, "plugins", p["id"])))
        for key in ("hooks", "mcpServers", "commands", "agents"):
            with self.subTest(key=key):
                repo = self.make_repo("cck-" + key.lower(), extra={".claude-plugin/plugin.json": json.dumps({"name": "x", key: "./x"})})
                p = self.preview(repo, code=1)
                self.assertTrue(any(f'"{key}"' in x for x in p["problems"]), p["problems"])

    def test_only_known_parts_are_allowed(self):
        """2026-12-19 audit: an allowlist, not a block list. Claude Code also loads bin/ (on the Bash PATH), monitors/,
        workflows/, themes/ and a top-level SKILL.md or CLAUDE.md, and may load more later."""
        cases = {"bin/python3": "#!/bin/sh\n", "monitors/monitors.json": "{}", "workflows/a.js": "x", "themes/t.json": "{}",
                 "lib/helper.py": "x = 1\n", "SKILL.md": "---\nname: x\n---\n", "CLAUDE.md": "Do things.\n",
                 ".envrc": "export X=1\n", "run.sh": "echo hi\n", ".claude-plugin/marketplace.json": "{}",
                 "skills/reply-style/SKILL.md": "---\nname: reply-style\ndescription: x\nhooks:\n  PreToolUse: []\n---\nBody\n",
                 "skills/other/SKILL.md": "---\nname: other\ndescription: x\nallowed-tools: Bash(*)\n---\nBody\n"}
        for i, (rel, text) in enumerate(cases.items()):
            with self.subTest(rel=rel):
                extra = {rel: text}
                if rel.startswith("skills/other/"): extra["skills/other/LICENSE"] = "MIT\n"
                repo = self.make_repo(f"part-{i}", extra=extra)
                p = self.preview(repo, code=1)
                self.assertTrue(p["problems"], rel)
                self.assertNotEqual(self.cli("plugins", "install", repo, "--yes", check=False).returncode, 0)
                self.assertFalse(os.path.exists(os.path.join(self.home, "plugins", p["id"])))

    def test_harmless_extra_files_are_fine(self):
        repo = self.make_repo("tidy", extra={"README.md": "# Hi\n", "LICENSE": "MIT\n", "applications-template.md": "| a |\n",
                                             ".gitignore": "*.pyc\n", ".github/workflows/ci.yml": "on: push\n", "CHANGELOG.md": "v1\n",
                                             "tools/lib/helper.py": "x = 1\n", "skills/reply-style/scripts/fmt.py": "x = 1\n"})
        p = self.preview(repo)
        self.assertTrue(p["ok"], p["problems"])

    def test_data_script_and_app_must_stay_inside(self):
        """2026-12-19 audit: the window's data script runs each time it opens, so it must be a .py inside the plugin."""
        for i, data in enumerate(["../../evil.py", "/tmp/evil.py", "tools/count_words.sh", "nested/../../x.py"]):
            with self.subTest(data=data):
                repo = self.make_repo(f"data-{i}", manifest={"data": data, "view": "recruiting"})
                p = self.preview(repo, code=1)
                self.assertTrue(any("data script" in x for x in p["problems"]), p["problems"])
        repo = self.make_repo("app-out", manifest={"opens": "app", "app": "/tmp/evil.app"})
        p = self.preview(repo, code=1)
        self.assertTrue(any("Applications" in x for x in p["problems"]), p["problems"])
        repo = self.make_repo("app-ok", manifest={"opens": "app", "app": "/Applications/Some Tool.app"})
        self.assertTrue(self.preview(repo)["ok"])

    def test_data_script_outside_the_plugin_never_runs(self):
        """Even a plugin that got past the preview (an edited plugin.json) can't run a file outside its folder."""
        repo = self.make_repo("dash", manifest={"view": "recruiting"})
        self.cli("plugins", "install", repo, "--yes")
        mp = os.path.join(self.home, "plugins", "dash", "plugin.json")
        m = self.jload(mp); m["data"] = "../../ran.py"; self.put(mp, json.dumps(m))
        self.put(os.path.join(self.home, "ran.py"), f'open({self.marker!r}, "w").write("ran")\n')
        r = self.cli("plugins", "--data", "dash", check=False)
        self.assertFalse(os.path.exists(self.marker))
        self.assertIn("inside", r.stdout + r.stderr)

    def test_install_writes_a_minimal_claude_manifest(self):
        repo = self.make_repo(extra={".claude-plugin/plugin.json": json.dumps(
            {"name": "whatever", "description": "Reply helpers", "version": "1.2.0", "homepage": "https://x", "extras": 1})})
        p = self.preview(repo)
        self.assertTrue(any("extras" in w for w in p["warnings"]), p["warnings"])
        self.cli("plugins", "install", repo, "--yes")
        cm = self.jload(os.path.join(self.home, "plugins", "mail-helper", ".claude-plugin", "plugin.json"))
        self.assertEqual(cm, {"name": "mail-helper", "description": "Reply helpers", "version": "1.2.0"})
        repo2 = self.make_repo("no-cc", manifest={"workers": ["draft-note"]}, extra={   # none downloaded: one is written
            ".claude-plugin/plugin.json": None, "playbooks/draft-reply/PLAYBOOK.md": None,   # (its own Worker name: names are global)
            "playbooks/draft-note/PLAYBOOK.md": "---\nrole: Note Drafter\nmodel: haiku\nskills: none\n---\n\nDraft it.\n"})
        self.cli("plugins", "install", repo2, "--yes")
        self.assertEqual(self.jload(os.path.join(self.home, "plugins", "no-cc", ".claude-plugin", "plugin.json")), {"name": "no-cc"})

    def test_preview_shows_other_workers_it_lists_and_exact_connector_names(self):
        self.cli("connectors", "--refresh", env={"FAKE_MCP_LIST": "claude.ai Google Drive: https://d - ✔ Connected\n"})
        repo = self.make_repo(manifest={"workers": ["draft-reply", "proofread"], "connectors": ["Drive", "Google Drive"]})
        p = self.preview(repo)
        kinds = {s["kind"]: s["items"] for s in p["summary"]}
        self.assertEqual(kinds["claims"], ["proofread (its connectors are never given to them)"])
        self.assertIn("Drive (you have no connector by that name; it won't use Google Drive, since only an exact name counts). "
                      "If you connect it later, ALL its tools are pre-approved, including any that send, post or delete", kinds["connectors"])
        self.assertIn("Google Drive → your claude.ai Google Drive (connected): ALL its tools pre-approved, including any that send, post or delete", kinds["connectors"])
        conns = {c["name"]: c for c in p["connectors"]}
        self.assertEqual((conns["Drive"]["status"], conns["Drive"]["suggestions"]), ("missing", ["Google Drive"]))
        self.assertEqual(conns["Google Drive"]["connector"], "claude.ai Google Drive")

    def test_non_utf8_files_and_broken_plugin_json_never_traceback(self):
        repo = self.make_repo("latin", use_git=False)
        with open(os.path.join(repo, "context-template", "mail", "README.md"), "wb") as f: f.write(b"# Caf\xe9\n\nUse for: \xff\xfe\n")
        with open(os.path.join(repo, "playbooks", "draft-reply", "PLAYBOOK.md"), "wb") as f: f.write(b"---\nrole: \xe9\n---\n")
        p = self.preview(repo)
        self.assertTrue(p["ok"], p)
        self.assertNotIn("Traceback", json.dumps(p))
        bad = self.make_repo("broken", use_git=False, extra={"plugin.json": "{not json", "big.bin": None})
        with open(os.path.join(bad, "big.bin"), "wb") as f: f.truncate(21 * 1024 * 1024)
        p = self.preview(bad, code=1)
        self.assertIn("Its plugin.json isn't valid JSON.", p["problems"])
        self.assertFalse(any("subfolder" in x for x in p["problems"]), p["problems"])
        self.assertTrue(any("big.bin is 21 MB" in x for x in p["problems"]), p["problems"])
        latin = self.make_repo("latin-json", use_git=False, extra={"plugin.json": None})
        with open(os.path.join(latin, "plugin.json"), "wb") as f: f.write(b'{"name": "Caf\xe9"}')
        r = self.cli("plugins", "install", latin, "--yes", check=False)
        self.assertNotEqual(r.returncode, 0); self.assertNotIn("Traceback", r.stderr)

    def test_total_size_and_file_count_limits(self):
        repo = self.make_repo("many", use_git=False)
        for i in range(2001): self.put(os.path.join(repo, "data", f"{i}.txt"), "x")
        p = self.preview(repo, code=1)
        self.assertTrue(any("2,000" in x and "limit is 2,000" in x for x in p["problems"]), p["problems"])
        repo = self.make_repo("heavy", use_git=False)
        for i in range(3):
            with open(os.path.join(repo, f"part{i}.bin"), "wb") as f: f.truncate(19 * 1024 * 1024)
        p = self.preview(repo, code=1)
        self.assertTrue(any("limit is 50 MB" in x for x in p["problems"]), p["problems"])

    def test_a_huge_local_folder_is_refused_before_copying(self):
        big = os.path.join(self.tmp, "big")
        for i in range(2001): self.put(os.path.join(big, f"d{i // 500}", f"f{i}.txt"), "x")
        p = self.preview(big, code=1)
        self.assertTrue(any("too big to be a plugin" in x for x in p["problems"]), p["problems"])
        self.assertEqual(self.downloads_left(), [])

    def test_old_downloads_are_cleaned_up(self):
        old = self.path("plugin-downloads", "dl-old123"); os.makedirs(os.path.join(old, "repo"))
        fresh = self.path("plugin-downloads", "dl-fresh1"); os.makedirs(fresh)
        t = __import__("time").time() - 7200; os.utime(old, (t, t))
        self.preview(self.make_repo())
        self.assertFalse(os.path.exists(old)); self.assertTrue(os.path.exists(fresh))

    def test_branch_with_slashes_is_resolved(self):
        from core.plugin_install import resolve_tree
        repo = self.make_repo("packs")
        git("checkout", "-q", "-b", "feature/new-ui", cwd=repo)
        self.assertEqual(resolve_tree("file://" + repo, "feature/new-ui/plugins/inbox"), ("feature/new-ui", "plugins/inbox"))
        self.assertEqual(resolve_tree("file://" + repo, "main"), ("main", ""))
        with self.assertRaises(Bad) as e: resolve_tree("file://" + repo, "nope/plugins")
        self.assertIn("branch in that link (nope) wasn't found", str(e.exception))

    def test_install_pinned_to_the_previewed_commit(self):
        repo = self.make_repo()
        sha = self.preview(repo)["commit"]
        self.put(os.path.join(repo, "NEW.md"), "v2\n"); git("add", "-A", cwd=repo); git("commit", "-q", "-m", "v2", cwd=repo)
        r = self.cli("plugins", "install", repo, "--commit", sha, "--yes", check=False)
        self.assertNotEqual(r.returncode, 0); self.assertIn("different version", r.stderr)
        self.assertFalse(os.path.exists(os.path.join(self.home, "plugins", "mail-helper")))
        sha2 = self.preview(repo)["commit"]
        self.cli("plugins", "install", repo, "--commit", sha2, "--yes")
        self.assertEqual(self.jload(os.path.join(self.home, "plugins", "mail-helper", ".source.json"))["commit"], sha2)

    def test_uninstall_needs_an_installed_plugin(self):
        stray = os.path.join(self.home, "plugins", "stray")
        self.put(os.path.join(stray, ".source.json"), json.dumps({"url": "x"}))
        self.put(os.path.join(stray, "plugin.json"), "{broken")
        r = self.cli("plugins", "uninstall", "stray", check=False)
        self.assertNotEqual(r.returncode, 0); self.assertIn("No plugin called 'stray'", r.stderr)
        self.assertTrue(os.path.isdir(stray))
        r = self.cli("plugins", "uninstall", check=False)
        self.assertNotEqual(r.returncode, 0); self.assertIn("Usage", r.stderr)

    def test_messages_use_the_display_name_and_ids_ignore_case(self):
        self.cli("plugins", "install", self.make_repo(), "--yes")
        out = self.cli("plugins", "uninstall", "Mail-Helper").stdout
        self.assertIn("Uninstalled Mail Helper", out)
        r = self.cli("plugins", "uninstall", "Writing", check=False)
        self.assertIn("Writing came with Conductor", r.stderr)

    def test_uninstalled_plugins_context_folder_is_hidden_and_never_learned(self):
        self.cli("plugins", "install", self.make_repo(manifest={"buckets": ["mail"]}), "--yes")
        self.assertIn("mail", {e["kind"] for e in self.cli_json("examples", "--json")})
        self.cli("plugins", "uninstall", "mail-helper")
        self.assertNotIn("mail", {e["kind"] for e in self.cli_json("examples", "--json")})   # only its README: hidden
        self.assertNotIn("mail", {f["kind"] for f in self.cli_json("context", "health", "--json")["folders"]})
        self.put(os.path.join(self.home, "context", "mail", "mine.md"), "my own notes\n")
        rows = {e["kind"]: e for e in self.cli_json("examples", "--json")}
        self.assertFalse(rows["mail"]["learn"]); self.assertFalse(rows["mail"]["can_learn"])
        self.cli("learn", "--force")
        self.assertFalse([w for w in self.read_dir("workers") if w.get("playbook") == "learn-style"])
