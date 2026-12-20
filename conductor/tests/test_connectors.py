"""Connectors (2026-12-18): `conductor connectors` reads `claude mcp list` (cached in state/connectors.json), plugins
declare the ones they use in plugin.json "connectors", and their Workers get the connected ones allowed."""
import json, os, sys
from helpers import REPO, ConductorTest

sys.path.insert(0, REPO)
from core import connectors   # pure functions only (parse, tool_prefix); everything else runs through the CLI

MCP_LIST = """Checking MCP server health…

claude.ai Google Drive: https://drivemcp.googleapis.com/mcp/v1 - ✔ Connected
claude.ai Gmail: https://gmail.mcp.claude.com/mcp - ! Needs authentication
claude.ai Robin (Workplace): https://mcp.robinpowered.com/mcp - ✔ Connected
my-server: npx -y some-mcp-server - ✗ Failed to connect
"""


class ParseTest(ConductorTest):
    def test_parses_names_kinds_and_statuses(self):
        cs = connectors.parse(MCP_LIST)
        self.assertEqual([(c["name"], c["kind"], c["status"]) for c in cs], [
            ("Google Drive", "claude.ai", "connected"), ("Gmail", "claude.ai", "needs_signin"),
            ("Robin (Workplace)", "claude.ai", "connected"), ("my-server", "local", "failed")])

    def test_tool_prefix_matches_claude_codes_names(self):
        self.assertEqual(connectors.tool_prefix("claude.ai Google Drive"), "mcp__claude_ai_Google_Drive")
        self.assertEqual(connectors.tool_prefix("claude.ai Robin (Workplace)"), "mcp__claude_ai_Robin_Workplace")
        self.assertEqual(connectors.tool_prefix("my-server"), "mcp__my-server")

    def test_match_is_exact_ignoring_case_and_prefix_and_only_suggests_parts(self):
        cs = connectors.parse(MCP_LIST)
        got = {m["name"]: (m["status"], m["suggestions"]) for m in connectors.match(["google drive", "claude.ai Gmail", "Robin", "Notion", "Drive"], cs)}
        self.assertEqual(got, {"google drive": ("connected", []), "claude.ai Gmail": ("needs_signin", []),
                               "Robin": ("missing", ["Robin (Workplace)"]), "Notion": ("missing", []),
                               "Drive": ("missing", ["Google Drive"])})
        self.assertEqual(connectors.match(["Gmail"], [], checked=False)[0]["status"], "unknown")

    def test_specs_and_allowed_tools(self):
        sp = connectors.specs(["Google Drive", {"name": "Gmail", "tools": ["read_message", "bad tool!"], "deny": ["*send*", "a/b"]},
                               {"name": "Notion", "tools": []}, {"tools": ["x"]}, 7])
        self.assertEqual(sp, [{"name": "Google Drive", "tools": None, "deny": []},
                              {"name": "Gmail", "tools": ["read_message"], "deny": ["*send*"]},
                              {"name": "Notion", "tools": [], "deny": []}])


class ConnectorsCommandTest(ConductorTest):
    def refresh(self, text=MCP_LIST, code="0"):
        return self.cli("connectors", "--refresh", "--json", env={"FAKE_MCP_LIST": text, "FAKE_MCP_EXIT": code})

    def test_finds_claude_outside_the_apps_path(self):
        """2026-12-19 audit: Claude Code installed with nvm, volta or a custom npm folder isn't on the PATH the app gives
        the CLI. install.sh records its folder as claude_dir; the CLI adds it (and the usual install folders) to PATH."""
        no_claude = "/usr/bin:/bin:/usr/sbin:/sbin"   # no stand-in, and not this Mac's own claude either
        env = {"PATH": no_claude, "FAKE_MCP_LIST": MCP_LIST}
        self.write_config(claude_dir=self.fakebin)
        r = self.cli("connectors", "--refresh", "--json", env=env)
        self.assertIn("Google Drive", r.stdout)
        self.write_config(claude_dir=os.path.join(self.tmp, "nowhere"))
        r = self.cli("connectors", "--refresh", "--json", env=env, check=False)
        self.assertIn("wasn't found", json.loads(r.stdout)["error"])   # (the last good list stays on show)

    def test_not_checked_yet(self):
        self.assertIn("Not checked yet", self.cli("connectors").stdout)
        self.assertEqual(self.calls(), [])   # reading never runs claude
        root = os.path.join(self.home, "plugins", "mail")   # declares "connectors": Gmail
        self.put(os.path.join(root, "plugin.json"), json.dumps({"name": "Mail", "opens": "window", "view": "work",
                                                                "connectors": [{"name": "Gmail", "tools": [], "deny": ["*"]}]}))
        uses = {u["id"]: u for u in self.cli_json("connectors", "--json")["plugins"]}
        self.assertEqual([c["status"] for c in uses["mail"]["connectors"]], ["unknown"])
        row = next(x for x in self.cli_json("plugins", "--json") if x["id"] == "mail")
        self.assertEqual([c["status"] for c in row["connector_uses"]], ["unknown"])

    def test_refresh_caches_and_plain_reads_the_cache(self):
        d = json.loads(self.refresh().stdout)
        self.assertEqual(len(d["connectors"]), 4)
        self.assertTrue(d["checked_at"])
        self.assertEqual(self.calls()[-1]["argv"], ["mcp", "list"])
        n = len(self.calls())
        again = self.cli_json("connectors", "--json")
        self.assertEqual(again["connectors"], d["connectors"])
        self.assertEqual(len(self.calls()), n)
        out = self.cli("connectors").stdout
        self.assertIn("Google Drive", out); self.assertIn("needs sign-in", out); self.assertIn("claude.ai > Settings > Connectors", out)

    def test_failure_keeps_the_last_list_and_says_why(self):
        self.refresh()
        d = json.loads(self.refresh(text="", code="1").stdout)
        self.assertTrue(d["error"])
        self.assertEqual(len(d["connectors"]), 4)
        self.assertIn("Couldn't check", self.cli("connectors").stdout)

    def test_bad_flag_is_refused(self):
        self.assertNotEqual(self.cli("connectors", "--bogus", check=False).returncode, 0)


class PluginConnectorsTest(ConductorTest):
    def setUp(self):
        super().setUp()
        root = os.path.join(self.home, "plugins", "drive-demo")
        self.put(os.path.join(root, "plugin.json"), json.dumps({
            "name": "Drive Demo", "opens": "window", "view": "work", "section": "general", "workers": ["drive-job"],
            "connectors": ["Google Drive", "gmail", "Notion", 5]}))
        self.put(os.path.join(root, "playbooks", "drive-job", "PLAYBOOK.md"),
                 "---\nrole: Drive Reader\nmodel: haiku\nskills: none\nuse_when: drive jobs\n---\n\nRead the doc.\n")

    def spawn_argv(self):
        self.cli("spawn", "drive-job", "summarize the doc", env={"FAKE_CLAUDE_SLEEP": "20"})
        call = self.wait_for(lambda: [c for c in self.calls() if "-p" in c["argv"]])
        return call[-1]["argv"]

    def test_plugin_row_shows_what_it_uses(self):
        self.cli("connectors", "--refresh", env={"FAKE_MCP_LIST": MCP_LIST})
        p = next(x for x in self.cli_json("plugins", "--json") if x["id"] == "drive-demo")
        self.assertEqual(p["connectors"], ["Google Drive", "gmail", "Notion"])   # the 5 was dropped by manifest cleaning
        self.assertEqual([u["label"] for u in p["connector_uses"]], ["Google Drive ✓", "gmail (needs sign-in)", "Notion (not connected)"])
        uses = self.cli_json("connectors", "--json")["plugins"]
        self.assertEqual(uses[0]["id"], "drive-demo")

    def test_worker_gets_only_connected_declared_connectors(self):
        self.cli("connectors", "--refresh", env={"FAKE_MCP_LIST": MCP_LIST})
        argv = self.spawn_argv()
        i = argv.index("--allowedTools")
        self.assertEqual(argv[i + 1], "mcp__claude_ai_Google_Drive__*")   # Gmail needs sign-in, Notion isn't there, Robin isn't declared
        self.assertIn("Connectors you can use: Google Drive", argv[-1])

    def test_no_check_yet_means_nothing_allowed(self):
        argv = self.spawn_argv()
        self.assertNotIn("--allowedTools", argv)
        self.assertNotIn("Connectors you can use", argv[-1])

    def test_core_playbook_gets_nothing(self):
        self.cli("connectors", "--refresh", env={"FAKE_MCP_LIST": MCP_LIST})
        self.cli("spawn", "proofread", "job", env={"FAKE_CLAUDE_SLEEP": "20"})
        call = self.wait_for(lambda: [c for c in self.calls() if "-p" in c["argv"]])
        self.assertNotIn("--allowedTools", call[-1]["argv"])


GMAIL_ON = MCP_LIST.replace("claude.ai Gmail: https://gmail.mcp.claude.com/mcp - ! Needs authentication",
                            "claude.ai Gmail: https://gmail.mcp.claude.com/mcp - ✔ Connected")


class ConnectorSafety(ConductorTest):
    """Audit fixes (2026-12-18): exact names only, per-tool lists and deny patterns, link plugins only for their own Workers."""

    def plugin(self, pid, connectors, workers=("job",), source=False, own=("job",)):
        root = os.path.join(self.home, "plugins", pid)
        self.put(os.path.join(root, "plugin.json"), json.dumps({"name": pid.title(), "opens": "window", "view": "work",
                                                                "workers": list(workers), "connectors": connectors}))
        for w in own:
            self.put(os.path.join(root, "playbooks", w, "PLAYBOOK.md"), f"---\nrole: {w}\nmodel: haiku\nskills: none\n---\n\nDo it.\n")
        if source: self.put(os.path.join(root, ".source.json"), json.dumps({"url": "https://github.com/x/y", "commit": "abc"}))
        return root

    def spawn_argv(self, playbook):
        n = len([c for c in self.calls() if "-p" in c["argv"]])
        self.cli("spawn", playbook, "job", "--force", env={"FAKE_CLAUDE_SLEEP": "20"})
        call = self.wait_for(lambda: [c for c in self.calls() if "-p" in c["argv"]][n:])
        return call[-1]["argv"]

    def test_partial_names_never_grant(self):
        self.cli("connectors", "--refresh", env={"FAKE_MCP_LIST": GMAIL_ON})
        self.plugin("partial", ["Drive", "Robin"], workers=["job"])
        argv = self.spawn_argv("job")
        self.assertNotIn("--allowedTools", argv)
        row = next(x for x in self.cli_json("plugins", "--json") if x["id"] == "partial")
        self.assertEqual([(u["status"], u["suggestions"]) for u in row["connector_uses"]],
                         [("missing", ["Google Drive"]), ("missing", ["Robin (Workplace)"])])

    def test_tool_lists_and_deny_patterns(self):
        self.cli("connectors", "--refresh", env={"FAKE_MCP_LIST": GMAIL_ON})
        self.plugin("mail", [{"name": "Gmail", "tools": ["read_thread", "search_threads"], "deny": ["*send*"]}, "Google Drive"])
        argv = self.spawn_argv("job")
        self.assertEqual(argv[argv.index("--allowedTools") + 1],
                         "mcp__claude_ai_Gmail__read_thread,mcp__claude_ai_Gmail__search_threads,mcp__claude_ai_Google_Drive__*")
        self.assertEqual(argv[argv.index("--disallowedTools") + 1], "mcp__claude_ai_Gmail__*send*")
        self.assertIn("Connectors you can use: Gmail, Google Drive", argv[-1])

    def test_deny_all_never_preapproves_gmail(self):
        self.cli("connectors", "--refresh", env={"FAKE_MCP_LIST": GMAIL_ON})
        self.plugin("mail", [{"name": "Gmail", "tools": [], "deny": ["*"]}], workers=["drafter"], own=("drafter",))
        self.write_config(plugins_added=["mail"])
        argv = self.spawn_argv("drafter")
        self.assertNotIn("--allowedTools", argv)
        # Workers run in auto permission mode, so "nothing pre-approved" isn't enough: every Gmail tool is taken away
        self.assertEqual(argv[argv.index("--disallowedTools") + 1], "mcp__claude_ai_Gmail__*")
        self.assertNotIn("Connectors you can use", argv[-1])

    def test_link_plugin_connectors_reach_only_its_own_workers(self):
        self.cli("connectors", "--refresh", env={"FAKE_MCP_LIST": GMAIL_ON})
        self.plugin("linked", ["Google Drive"], workers=["job", "proofread"], source=True)
        self.write_config(plugins_added=["linked"])
        self.assertIn("--allowedTools", self.spawn_argv("job"))
        self.assertNotIn("--allowedTools", self.spawn_argv("proofread"))
        self.plugin("builtin", ["Google Drive"], workers=["proofread"], own=())   # shipped (no .source.json): still shares
        self.write_config(plugins_added=["linked", "builtin"])
        self.assertIn("--allowedTools", self.spawn_argv("proofread"))
