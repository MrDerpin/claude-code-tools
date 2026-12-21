"""Test harness for the Conductor backend (standard library only: run `python3 -m unittest discover -s tests`).

Every test gets a throwaway Conductor home in a temp folder (CONDUCTOR_HOME), so nothing touches the live state/,
config.json or context/. Code and prompts are linked in read-only; playbooks/ and plugins/ are copied because
`playbooks --write` writes DIRECTORY.md and the plugin tests add and delete plugins. `claude` and `osascript` are replaced by stand-ins on PATH that only record how they were
called, so no test can start a real session or open a Terminal window.
"""
import glob, json, os, shutil, subprocess, sys, tempfile, time, unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLI = os.path.join(REPO, "bin", "conductor")
HOOK = os.path.join(REPO, "hooks", "conductor_hook.py")
LINKED = ["app", "bin", "core", "hooks", "directory", "context-template", "steve", "tools", "CONDUCTOR.md"]

FAKE_TOOL = r'''#!/usr/bin/env python3
# Stand-in for a real program in tests: records argv, cwd and the CONDUCTOR_* env, then optionally sleeps.
import json, os, sys, time
log = os.environ["FAKE_LOG_DIR"]
os.makedirs(log, exist_ok=True)
name = os.path.basename(sys.argv[0])
rec = {"tool": name, "argv": sys.argv[1:], "cwd": os.getcwd(),
       "env": {k: v for k, v in os.environ.items() if k.startswith("CONDUCTOR_")},
       "path0": os.environ.get("PATH", "").split(os.pathsep)[0]}
if name == "claude" and "FAKE_CLAUDE_OUTPUT" in os.environ:   # tests/test_final_report.py: a canned `claude -p` answer
    rec["stdin"] = sys.stdin.read()
dest = os.path.join(log, "%s-%d-%d.json" % (name, time.time_ns(), os.getpid()))
with open(dest + ".tmp", "w") as f: json.dump(rec, f)
os.replace(dest + ".tmp", dest)   # whole file or nothing: a test listing *.json never reads it half-written
if name == "claude" and os.environ.get("FAKE_CLAUDE_SLEEP"): time.sleep(float(os.environ["FAKE_CLAUDE_SLEEP"]))
if name == "claude" and sys.argv[1:3] == ["mcp", "list"] and "FAKE_MCP_LIST" in os.environ:   # tests/test_connectors.py
    print(os.environ["FAKE_MCP_LIST"]); sys.exit(int(os.environ.get("FAKE_MCP_EXIT", "0")))
if name == "claude" and "FAKE_CLAUDE_OUTPUT" in os.environ:
    print(os.environ["FAKE_CLAUDE_OUTPUT"]); sys.exit(0)
if name == "osascript" and not os.environ.get("FAKE_TERMINAL_REFUSES"): print(4242)   # a window id, like Terminal answers
if name == "osascript" and os.environ.get("FAKE_TERMINAL_REFUSES"):
    print("Not authorized to send Apple events to Terminal. (-1743)", file=sys.stderr); sys.exit(1)
'''


def read_file(path, **kw):
    """A file's text, closed straight away (open(...).read() leaves it to the garbage collector)."""
    with open(path, **kw) as f: return f.read()


def dead_pid():
    """A pid that belonged to a process that has already exited."""
    p = subprocess.Popen(["true"]); p.wait()
    return p.pid


class ConductorTest(unittest.TestCase):
    """Base class: self.home is the temp Conductor home; self.cli() and self.hook() run the real code against it."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="conductor-test-")
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(self.home)
        for name in LINKED:
            os.symlink(os.path.join(REPO, name), os.path.join(self.home, name))
        for name in ("playbooks", "plugins"):   # copied: playbooks --write writes DIRECTORY.md; plugin tests add and delete plugins
            shutil.copytree(os.path.join(REPO, name), os.path.join(self.home, name), symlinks=True,
                            ignore=shutil.ignore_patterns("__pycache__"))
        os.makedirs(os.path.join(self.home, "context"))
        self.state = os.path.join(self.home, "state")
        self.fakebin = os.path.join(self.tmp, "fakebin")
        self.fakelog = os.path.join(self.tmp, "fakelog")
        os.makedirs(self.fakebin)
        for tool in ("claude", "osascript"):
            p = os.path.join(self.fakebin, tool)
            with open(p, "w") as f: f.write(FAKE_TOOL)
            os.chmod(p, 0o755)
        self.rate_limits = os.path.join(self.tmp, "rate_limits.json")
        self.config = {"rate_limits_path": self.rate_limits, "usage_ledger_path": os.path.join(self.tmp, "ledger.json"),
                       "caps": {"conserve": 1, "normal": 3, "burn": 6}, "max_workers": 6,
                       "notifications": {"enabled": False}}
        self.write_config()
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("CONDUCTOR_", "CLAUDE"))}   # never inherit the live session's identity
        self.fakehome = os.path.join(self.tmp, "userhome"); os.makedirs(os.path.join(self.fakehome, "Desktop"))
        self.env.update({"CONDUCTOR_HOME": self.home, "FAKE_LOG_DIR": self.fakelog, "HOME": self.fakehome,   # ~ is never the real one
                         "PYTHONUSERBASE": __import__("site").getuserbase(),   # but packages installed with pip --user still load
                         "PATH": self.fakebin + os.pathsep + self.env.get("PATH", "")})

    def tearDown(self):
        mine = os.getpgid(0)
        for w in self.read_dir("workers"):   # stop any stand-in claude still sleeping, never this test run itself
            try:
                pid = int(w.get("pid") or 0)
                if pid and pid != os.getpid() and os.getpgid(pid) != mine: os.killpg(os.getpgid(pid), 15)
            except Exception: pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    def live_pid(self):
        """A live process that isn't this test or an ancestor of the CLI it runs: since the 2026-12-20 audit a Worker
        whose pid is above a command makes that command a Worker's, so the test's own pid can't stand in for one."""
        p = subprocess.Popen(["sleep", "120"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(lambda: (p.kill(), p.wait()))
        return p.pid

    # ---- running the real code ----
    def cli(self, *args, env=None, check=True):
        r = subprocess.run([sys.executable, CLI, *args], capture_output=True, text=True, timeout=60,
                           env={**self.env, **(env or {})}, cwd=self.tmp)
        if check and r.returncode != 0:
            self.fail(f"conductor {' '.join(args)} exited {r.returncode}\nstdout: {r.stdout}\nstderr: {r.stderr}")
        return r

    def cli_json(self, *args, env=None):
        return json.loads(self.cli(*args, env=env).stdout)

    def hook(self, event, session_id, env=None, **fields):
        """Run the hook for one event. Returns (parsed stdout or None, CompletedProcess)."""
        payload = {"hook_event_name": event, "session_id": session_id, "cwd": self.tmp, **fields}
        r = subprocess.run([sys.executable, "-I", HOOK], input=json.dumps(payload), capture_output=True, text=True,
                           timeout=30, env={**self.env, "CLAUDE_PID": str(os.getpid()), **(env or {})})
        out = json.loads(r.stdout) if r.stdout.strip() else None
        return out, r

    # ---- sessions as the hook would register them ----
    def start_session(self, sid, role="solo", rank=None, name=None, worker=None, pid=None):
        env = {"CONDUCTOR_ROLE": role}
        if rank is not None: env["CONDUCTOR_RANK"] = str(rank)
        if name: env["CONDUCTOR_NAME"] = name
        if worker: env["CONDUCTOR_WORKER"] = worker
        if pid: env["CLAUDE_PID"] = str(pid)
        self.hook("SessionStart", sid, env=env)
        return self.read("sessions", sid)

    def as_session(self, sid):
        """Env that makes a CLI call look like it was run from inside that Claude Code session."""
        return {"CLAUDE_CODE_SESSION_ID": sid}

    # ---- state helpers ----
    def write_config(self, **extra):
        self.config.update(extra)
        with open(os.path.join(self.home, "config.json"), "w") as f: json.dump(self.config, f)

    def set_usage(self, five_used=None, minutes_left=None, week_used=None):
        rl = {}
        if five_used is not None:
            rl["five_hour"] = {"used_percentage": five_used, "resets_at": time.time() + 60 * (minutes_left or 200)}
        if week_used is not None:
            rl["seven_day"] = {"used_percentage": week_used, "resets_at": time.time() + 86400}
        with open(self.rate_limits, "w") as f: json.dump(rl, f)

    def path(self, *parts): return os.path.join(self.state, *parts)

    def read(self, folder, name):
        p = self.path(folder, name + ".json")
        if not os.path.exists(p): return None
        with open(p) as f: return json.load(f)

    def write(self, folder, name, data):
        os.makedirs(self.path(folder), exist_ok=True)
        with open(self.path(folder, name + ".json"), "w") as f: json.dump(data, f)

    def jload(self, path):
        with open(path) as f: return json.load(f)

    def put(self, path, text):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f: f.write(text)

    def text(self, path):
        with open(path) as f: return f.read()

    def read_dir(self, folder):
        out = []
        for p in sorted(glob.glob(self.path(folder, "*.json"))):
            try:
                with open(p) as f: out.append(json.load(f))
            except Exception: pass
        return out

    def calls(self, tool="claude"):
        """What the stand-in tools recorded, oldest first."""
        out = []
        for p in sorted(glob.glob(os.path.join(self.fakelog, tool + "-*.json"))):
            with open(p) as f: out.append(json.load(f))
        return out

    def wait_for(self, fn, timeout=10.0):
        end = time.time() + timeout
        while time.time() < end:
            v = fn()
            if v: return v
            time.sleep(0.05)
        return fn()

    def make_worker(self, wid, parent=None, status="working", pid=None, headless=True, **extra):
        """A Worker record as `spawn` writes it, without starting anything."""
        num = int(wid[1:])
        w = {"id": wid, "num": num, "playbook": "proofread", "role": "Proofreader", "color": "#123456",
             "model": "claude-haiku-5-5", "rank": 2, "task": "check the memo", "dir": self.tmp, "files": [],
             "status": status, "headless": headless, "spawned_at": time.time(), "window_id": None,
             "session_id": None, "pid": pid, "summary": "", "progress": "", "parent": parent,
             "parent_name": "", "task_id": None}
        w.update(extra)
        self.write("workers", wid, w)
        return w
