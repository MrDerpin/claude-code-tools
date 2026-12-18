"""Everything Mac-specific: Terminal windows and tabs (AppleScript), launch scripts, and starting `claude`
in the background. A Windows port would add a sibling module with the same functions."""
import os, shlex, shutil, subprocess, sys

from .store import d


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
    if wid: osa(['tell application "Terminal"', f"try", f"close (every window whose id is {int(wid)})", "end try", "end tell"])

def focus_window(wid):
    if wid: osa(['tell application "Terminal"', "activate", "try",
                 f"set index of (first window whose id is {int(wid)}) to 1", "end try", "end tell"])

def launch_script(name, cwd, env, args, title):
    lines = ["#!/bin/bash", f"cd {shlex.quote(cwd)} || exit 1"]
    lines += [f"export {k}={shlex.quote(str(v))}" for k, v in env.items()]
    lines += [f"printf '\\e]0;%s\\a' {shlex.quote(title)}", "exec claude " + " ".join(shlex.quote(a) for a in args)]
    path = os.path.join(d("run"), name + ".sh")
    with open(path, "w") as f: f.write("\n".join(lines) + "\n")
    os.chmod(path, 0o755)
    return path

def run_headless(wid, cwd, env, args):
    """Run `claude <args>` in the background with no window. Its event stream goes to state/logs/<id>.jsonl."""
    log = open(os.path.join(d("logs"), wid + ".jsonl"), "a")
    exe = shutil.which("claude") or os.path.expanduser("~/.local/bin/claude")
    p = subprocess.Popen([exe, "--permission-mode", "auto", "--output-format", "stream-json", "--verbose"] + args,
                         cwd=cwd, env={**os.environ, **{k: str(v) for k, v in env.items()}},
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

def type_into_terminal(pid, text):
    """Type one line into the Terminal tab running this process (wakes the idle main agent or Steve)."""
    try:
        tty = subprocess.run(["ps", "-o", "tty=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
        if not tty or tty == "??": return False
        out, _ = osa(["on run argv", 'tell application "Terminal"', "repeat with w in windows", "repeat with t in tabs of w",
                      'if tty of t is (item 1 of argv) then', "do script (item 2 of argv) in t", "delay 0.5",
                      'do script "" in t', 'return "ok"', "end if",
                      "end repeat", "end repeat", "end tell", 'return "no"', "end run"], "/dev/" + tty, text)
        return out == "ok"
    except Exception: return False
