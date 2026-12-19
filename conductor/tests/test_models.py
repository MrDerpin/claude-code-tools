"""Which models the login can use (core/models.py): a stand-in claude answers like Claude Code does for an account
without Fable (another model answers), or fails like a logged-out one. The dropdowns (settings_view) list only usable
models, plus a saved one that isn't, and `settings set model.*` refuses a model the check ruled out."""
import json, os
from helpers import ConductorTest, read_file

FAKE = r'''#!/usr/bin/env python3
import json, os, sys
a = sys.argv; model = a[a.index("--model") + 1]
open(os.environ["FAKE_LOG_DIR"] + "/probe-" + model, "w").write(" ".join(a))
if os.environ.get("FAKE_LOGGED_OUT"):
    print(json.dumps({"is_error": True, "result": "Not logged in"})); sys.exit(1)
answered = "claude-opus-5-5" if model == "claude-fable-5-2" else model   # no Fable on this plan: Opus answers instead
print(json.dumps({"is_error": False, "result": "OK", "modelUsage": {answered: {"canonicalModel": answered}}}))
'''


class ModelCheck(ConductorTest):
    def setUp(self):
        super().setUp()
        p = os.path.join(self.fakebin, "claude")
        with open(p, "w") as f: f.write(FAKE)
        os.makedirs(self.fakelog, exist_ok=True)

    def models(self, *a, env=None): return self.cli_json("models", "--json", *a, env=env)
    def choices(self): return [m["label"] for m in self.cli_json("settings", "--json")["model_choices"]]

    def test_never_checked_lists_every_model(self):
        self.assertEqual(self.models()["usable"], ["claude-fable-5-2", "claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"])
        self.assertFalse(os.listdir(self.fakelog))   # reading the list never runs claude

    def test_a_model_answered_by_another_is_hidden(self):
        d = self.models("--refresh")
        self.assertEqual(d["unavailable"], ["claude-fable-5-2"])
        self.assertEqual(self.choices(), ["Opus 5.5", "Sonnet 5.5", "Haiku 5.5"])
        argv = read_file(os.path.join(self.fakelog, "probe-claude-haiku-5-5"))
        for flag in ("--setting-sources project", "--no-session-persistence", "--strict-mcp-config", "--tools"):
            self.assertIn(flag, argv)   # no hooks from user settings, nothing saved, no tools
        self.assertEqual(self.read_dir("sessions"), [])   # the check never shows up as a session

    def test_logged_out_check_hides_nothing_and_keeps_the_last_result(self):
        r = self.cli("models", "--refresh", env={"FAKE_LOGGED_OUT": "1"}, check=False)
        self.assertIn("Couldn't check", r.stdout); self.assertEqual(r.returncode, 1)   # install.sh then says how to log in
        self.assertEqual(len(self.choices()), 4)
        self.models("--refresh")
        self.cli("models", "--refresh", env={"FAKE_LOGGED_OUT": "1"}, check=False)
        self.assertNotIn("Fable 5.2", self.choices())

    def test_if_stale_checks_only_when_old(self):
        self.models("--refresh"); n = len(os.listdir(self.fakelog))
        for f in os.listdir(self.fakelog): os.remove(os.path.join(self.fakelog, f))
        self.models("--if-stale")
        self.assertEqual(os.listdir(self.fakelog), [])
        path = self.path("models.json"); data = json.loads(read_file(path)); data["checked"] -= 8 * 86400
        with open(path, "w") as f: json.dump(data, f)
        self.models("--if-stale")
        self.assertEqual(len(os.listdir(self.fakelog)), n)

    def test_unusable_model_is_refused_and_a_saved_one_still_shows(self):
        self.write_config(conductor_model="claude-fable-5-2")
        self.models("--refresh")
        ch = {m["label"]: m["usable"] for m in self.cli_json("settings", "--json")["model_choices"]}
        self.assertEqual(ch.get("Fable 5.2"), False)   # shown (it's saved) but marked not usable
        r = self.cli("settings", "set", "model.dev", "Fable 5.2", check=False)
        self.assertNotEqual(r.returncode, 0); self.assertIn("can't use Fable 5.2", r.stderr + r.stdout)
