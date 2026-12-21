"""Everything Mac-specific: Terminal windows and tabs (AppleScript), launch scripts, and starting `claude`
in the background. A Windows port would add a sibling module with the same functions."""
import os, shlex, shutil, subprocess, sys

from .config import HOME
from .store import d


def own_bin_first(path=None):
    """PATH with this Conductor's bin/ first, so `conductor` in a session it starts is always this one, even when the
    user has another program called conductor (2026-12-19 audit)."""
    path = os.environ.get("PATH", "") if path is None else path
    own = os.path.join(HOME, "bin")
    return own + os.pathsep + path if path.split(os.pathsep)[0] != own else path


def osa(lines, *args):
    cmd = ["osascript"]
    for l in lines: cmd += ["-e", l]
    r = subprocess.run(cmd + list(args), capture_output=True, text=True, timeout=20)
    return r.stdout.strip(), r.stderr.strip()

def open_terminal(script, activate, minimized=False):
    """Run script in a new Terminal window and return its window id. minimized=True (2026-12-03 t41) minimizes it in the
    same AppleScript right after it opens, without activating Terminal."""
    lines = ["on run argv", 'tell application "Terminal"']
    if activate: lines.append("activate")
    if minimized:
        lines += ['set t to do script ("bash " & quoted form of (item 1 of argv))', "set w to front window",
                  "set miniaturized of w to true", "return id of w", "end tell", "end run"]
    else:
        lines += ['set t to do script ("bash " & quoted form of (item 1 of argv))', "delay 0.4",
                  "return id of front window", "end tell", "end run"]
    out, err = osa(lines, script)
    try: return int(out)
    except ValueError:
        if err: print("Terminal said: " + err, file=sys.stderr)
        return None

def close_window(wid):
    if wid: osa(['tell application "Terminal"', "try", f"close (every window whose id is {int(wid)})", "end try", "end tell"])

def focus_window(wid):
    if wid: osa(['tell application "Terminal"', "activate", "try",
                 f"set index of (first window whose id is {int(wid)}) to 1", "end try", "end tell"])

def launch_script(name, cwd, env, args, title):
    lines = ["#!/bin/bash", f"cd {shlex.quote(cwd)} || exit 1"]
    lines += [f"export {k}={shlex.quote(str(v))}" for k, v in env.items()]
    lines += [f"export PATH={shlex.quote(os.path.join(HOME, 'bin'))}:\"$PATH\""]   # this conductor first (own_bin_first)
    lines += [f"printf '\\e]0;%s\\a' {shlex.quote(title)}", "exec claude " + " ".join(shlex.quote(a) for a in args)]
    path = os.path.join(d("run"), name + ".sh")
    with open(path, "w") as f: f.write("\n".join(lines) + "\n")
    os.chmod(path, 0o700)
    return path

def stop_process(pid, group=False):
    """Stop a process (its whole process group when group=True: a background Worker and anything it started). Asks it
    to quit, waits up to 3 s, then forces it. Unix calls live here so a Windows module can swap them (taskkill /T)."""
    import signal, time
    from .store import alive
    if not pid or not alive(pid): return
    try:
        if group: os.killpg(os.getpgid(int(pid)), signal.SIGTERM)
        else: os.kill(int(pid), signal.SIGTERM)
    except Exception: pass
    for _ in range(10):
        if not alive(pid): return
        time.sleep(0.3)
    try: os.kill(int(pid), signal.SIGKILL)
    except Exception: pass

def run_headless(wid, cwd, env, args):
    """Run `claude <args>` in the background with no window. Its event stream goes to state/logs/<id>.jsonl."""
    exe = shutil.which("claude") or os.path.expanduser("~/.local/bin/claude")
    with open(os.path.join(d("logs"), wid + ".jsonl"), "a") as log:   # the child keeps its own copy of the handle
        p = subprocess.Popen([exe, "--permission-mode", "auto", "--output-format", "stream-json", "--verbose"] + args,
                             cwd=cwd, env={**os.environ, **{k: str(v) for k, v in env.items()}, "PATH": own_bin_first()},
                             stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    return p.pid

def tty_of(pid):
    try:
        t = subprocess.run(["ps", "-o", "tty=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
        return "/dev/" + t if t and t != "??" else None
    except Exception: return None

def focus_tty(pid):
    """Bring the Terminal tab running this process to the front (un-minimizing its window)."""
    tty = tty_of(pid)
    if not tty: return False
    out, _ = osa(["on run argv", 'tell application "Terminal"', "repeat with w in windows", "repeat with t in tabs of w",
                  "if tty of t is (item 1 of argv) then", "set miniaturized of w to false", "set selected tab of w to t",
                  "set index of w to 1", "activate", 'return "ok"', "end if", "end repeat", "end repeat", "end tell",
                  'return "no"', "end run"], tty)
    return out == "ok"

def one_typed_line(text):
    """Text safe to type into a Claude Code prompt: printable characters only, never a leading ! / or #."""
    text = "".join(ch if ch.isprintable() else " " for ch in str(text)).strip()
    return "Message: " + text if text[:1] in ("!", "/", "#") else text

def type_into_terminal(pid, text):
    """Type one line into the Terminal tab running this process (wakes the idle main agent or Steve). Control characters
    (a carriage return would be Enter) become spaces, and the line never starts with ! (shell mode), / (a slash
    command) or # in Claude Code's prompt."""
    text = one_typed_line(text)
    try:
        tty = subprocess.run(["ps", "-o", "tty=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
        if not tty or tty == "??": return False
        out, _ = osa(["on run argv", 'tell application "Terminal"', "repeat with w in windows", "repeat with t in tabs of w",
                      'if tty of t is (item 1 of argv) then', "do script (item 2 of argv) in t", "delay 0.5",
                      'do script "" in t', 'return "ok"', "end if",
                      "end repeat", "end repeat", "end tell", 'return "no"', "end run"], "/dev/" + tty, text)
        return out == "ok"
    except Exception: return False
