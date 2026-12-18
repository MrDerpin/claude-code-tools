"""The `conductor` commands: one cmd_<name>(args) function per command, plus the COMMANDS table and main().

Each command only parses its arguments, calls the core modules below and prints. bin/conductor is just a launcher
for main(). Run `conductor help` for the list.
"""
import json, os, re, shutil, signal, subprocess, sys, time

from .config import *         # paths, config.json, names and labels
from .store import *          # state/ files and event feeds
from .platform_mac import *   # Terminal windows, background claude runs
from .budget import budget
from .playbooks import parse_front, playbooks, write_directory
from .cost import *           # reply costs from transcripts
from .registry import *       # sessions, Workers, refresh()
from .locks import *          # file locks
from .history import *        # History rows, tidy(), the overlap check
from .history import _words
from .usage import *          # usage totals, shares, monthly alerts
from .settings import *       # the Settings sheet
from .context import *        # the context folder and its matcher
from .context import _slug
from .plugins import *        # dashboard plugins
from .workers import *        # spawn, stop, Worker updates
from .workers import _notify_parent, _wake_parent

CLI = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "bin", "conductor")   # to re-run ourselves


# ---------- commands ----------
MAIN_FILE = "main.json"   # the main agent's Terminal window id, and its status line when `say` runs outside a session

def _open_main(cwd, first=None, activate=True):
    """Open the main agent (Bob, on his model from Settings) in a new Terminal window, with `first` as its first message if given."""
    model, name = main_model(), MN()
    script = launch_script("main", cwd, {"CONDUCTOR_ROLE": "main", "CONDUCTOR_RANK": 0, "CONDUCTOR_HOME": HOME, "CONDUCTOR_NAME": name},
                           ["--model", model, "-n", name, "--append-system-prompt-file", os.path.join(HOME, "CONDUCTOR.md")]
                           + ([first] if first else []), name)
    win = open_terminal(script, activate=activate)
    write_json(os.path.join(d(), MAIN_FILE), {"say": "Starting up", "updated": time.time(), "window_id": win, "cwd": cwd})
    log_event("main", f"{name} started in {short_path(cwd)} on {model_label(model)}", name, MAIN_COLOR)
    return model

def cmd_start(a):
    """start [dir]: open the main agent in a new Terminal window, or bring it forward if it's already open."""
    refresh()
    m = live_main()
    if m:
        print(f"{m.get('name') or MN()} is already open. Bringing it forward.")
        if not focus_tty(m.get("pid")): focus_window((read_json(os.path.join(d(), MAIN_FILE), {}) or {}).get("window_id"))
        return
    cwd = os.path.abspath(os.path.expanduser(a[0])) if a else os.path.expanduser("~")
    if not os.path.isdir(cwd): die(f"No such folder: {cwd}.")
    model = _open_main(cwd)
    print(f"Opened {MN()} ({model_label(model)}) in {short_path(cwd)}.")

def cmd_live(a):
    """live: exit 0 if the main agent is open, 1 if not (used by the claude shell wrapper)."""
    refresh()
    sys.exit(0 if live_main() else 1)

def cmd_claim(a):
    """claim: make the session you run this from the main agent (use from inside Claude Code), if none is open."""
    s = my_session()
    if not s: die("Run this from inside a Claude Code session.")
    if is_main(s): print(f"This session is already {s.get('name')}."); return
    refresh()
    m = live_main()
    if m and m["id"] != s["id"]: die(f"{m.get('name') or MN()} is already open in another session. Close it first.")
    s["role"], s["rank"], s["name"] = "main", 0, MN()
    write_json(os.path.join(d("sessions"), s["id"] + ".json"), s)
    log_event("main", f"A session became {MN()}", MN(), MAIN_COLOR)
    print(f"You're {MN()} now. Operating manual: " + os.path.join(HOME, "CONDUCTOR.md") + " (read it if you haven't).")
    if s.get("model") and s["model"] != main_model():
        print(f"Note: this session is on {model_label(s['model'])}; {MN()}'s model in Settings is {model_label(main_model())}. Switch with /model if you like.")

def cmd_spawn(a):
    """spawn <playbook> "<task>" [--model m] [--dir path] [--files a,b] [--terminal] [--force]: start a Worker.
        Headless by default (runs in the background, no window, exits when done). --terminal opens a visible window instead.
        The main agent and Steve share one pool: when it's full, wait for a Worker to finish or kill one."""
    opts, pos, i = {}, [], 0
    while i < len(a):
        if a[i].startswith("--") and a[i] not in ("--force", "--terminal"):
            opts[a[i][2:]] = a[i + 1] if i + 1 < len(a) else ""; i += 2
        else:
            if a[i] not in ("--force", "--terminal"): pos.append(a[i])
            i += 1
    if len(pos) < 2: die('Usage: conductor spawn <playbook> "<task>" [--model sonnet] [--dir path] [--files a,b]')
    pb_id, task = pos[0], " ".join(pos[1:])
    pb = next((p for p in playbooks() if p["id"] == pb_id), None)
    if not pb: die(f"No playbook '{pb_id}'. Options: " + ", ".join(p["id"] for p in playbooks()))
    refresh()
    b = budget()
    live = live_workers()
    me = my_session() or {}
    my_worker = (read_json(os.path.join(d("workers"), me["worker_id"] + ".json"), {}) or {}) if me.get("worker_id") else {}
    if is_main(me) or me.get("role") == "dev": parent = me["id"]
    elif my_worker: parent = my_worker.get("parent")   # a Worker's helper belongs to the same owner
    else: parent = None   # `conductor learn`, or run from a plain shell -> the Inbox row
    task_id = current_task(me["id"]) if is_main(me) else my_worker.get("task_id")
    if len(live) >= b["max_workers"]:
        die(f"{len(live)} Workers are already running, which is the maximum ({b['max_workers']}). "
            "Wait for one to finish or kill one.")
    if len(live) >= b["cap"] and "--force" not in a:
        die(f"Budget mode is '{b['mode']}' ({b['why']}): cap is {b['cap']} live worker(s) and {len(live)} are open. "
            "Finish or kill one first, or add --force if it's clearly worth it.")
    do_spawn({"playbook": pb_id, "task": task, "model": opts.get("model"), "files": opts.get("files") or "",
              "dir": opts.get("dir") or me.get("cwd") or os.getcwd(), "headless": "--terminal" not in a, "parent": parent,
              "task_id": task_id})


def cmd_list(a):
    """list: everything that's running."""
    refresh()
    b = budget()
    print(f"Budget: {b['mode'].upper()} — {b['why']}. Worker cap {b['cap']}.")
    m = live_main()
    if not m: print(f"{MN()}: not open")
    else:
        line = main_say(m) or m.get("activity") or ""
        print(f"Main agent:\n  {m.get('name') or MN():<8} {m.get('status', ''):<39} {model_label(m.get('model')):<11} "
              f"{short_path(m.get('cwd')):<28} {line[:100]}")
    dv = live_dev()
    if dv:
        line = (read_json(os.path.join(d("say"), dv["id"] + ".json"), {}) or {}).get("say") or dv.get("activity") or ""
        print(f"Developer:\n  {dv.get('name') or DN():<8} {dv.get('status', ''):<39} {model_label(dv.get('model')):<11} {short_path(dv.get('cwd')):<28} {line[:100]}")
    ws = workers()
    if ws:
        print("Workers:")
        for w in ws:
            age = int((time.time() - w.get("spawned_at", time.time())) / 60)
            line = w.get("summary") or w.get("progress") or w.get("activity") or w["task"][:70]
            print(f"  {w['id']:<4} #{w['rank']:<2} {w['status']:<8} {model_label(w.get('model')):<11} {w['role']:<22} {age:>3}m  {line}")
    solo = [s for s in sessions() if s.get("role") == "solo" and s.get("status") != "ended"]
    if solo:
        print("Your other sessions:")
        for s in solo: print(f"  {model_label(s.get('model')):<11} {s.get('status', ''):<8} {short_path(s.get('cwd')):<40} {s.get('activity', '')[:60]}")

def cmd_kill(a):
    """kill <id>|all: stop a Worker (and close its window if it has one)."""
    if not a: die("Usage: conductor kill <worker id>|all")
    targets = [w for w in workers() if w.get("status") in ("starting", "working", "idle", "done")] if a[0] == "all" else [get_worker(a[0])]
    for w in targets:
        if w.get("pid") and alive(w["pid"]):
            try:
                if w.get("headless"): os.killpg(os.getpgid(int(w["pid"])), signal.SIGTERM)
                else: os.kill(int(w["pid"]), signal.SIGTERM)
            except Exception: pass
            for _ in range(10):
                if not alive(w["pid"]): break
                time.sleep(0.3)
            if alive(w["pid"]):
                try: os.kill(int(w["pid"]), signal.SIGKILL)
                except Exception: pass
        time.sleep(0.3)
        if not w.get("headless"): close_window(w.get("window_id"))
        release_locks(w.get("session_id"))
        if w.get("status") != "done": w["status"] = "stopped"
        w["ended_at"], w["pid"] = time.time(), None
        save_worker(w)
        log_event("kill", f"{w['id']} closed", w["id"], w.get("color", ""))
        task_event(w.get("task_id"), f"{w['id']} was stopped before it finished")
        print(f"Closed {w['id']}.")

def cmd_focus(a):
    """focus <worker id>|<session id>|main: bring that Terminal window or tab to the front."""
    if not a: die("Usage: conductor focus <worker id>|<session id>|main")
    s = read_json(os.path.join(d("sessions"), a[0] + ".json"))
    if s:   # a session id (the dashboard's clickable "Needs you")
        if not focus_tty(s.get("pid")): die("Couldn't find that session's Terminal tab.")
        return
    if a[0] in ("main", "conductor"):   # "conductor": the app before 2026-12-18
        m = live_main()
        if m and focus_tty(m.get("pid")): return
        focus_window((read_json(os.path.join(d(), MAIN_FILE), {}) or {}).get("window_id")); return
    w = get_worker(a[0])
    if w.get("headless"): die(f"{w['id']} runs in the background, so there's no window. Its report: state/results/{w['id']}.md")
    focus_window(w.get("window_id"))

def _worker_from_args(a):
    if a and re.fullmatch(r"w\d+", a[0]): return get_worker(a[0]), a[1:]
    wid = os.environ.get("CONDUCTOR_WORKER")
    if not wid: die("Which worker? Pass the id first, e.g. conductor done w3 \"summary\".")
    return get_worker(wid), a


def cmd_done(a):
    """done [id] "<summary>": a worker marks its task finished (its report goes in state/results/<id>.md)."""
    w, rest = _worker_from_args(a)
    w["status"], w["summary"], w["finished_at"] = "done", " ".join(rest)[:300], time.time()
    save_worker(w)
    release_locks(w.get("session_id"))
    log_event("done", f"{w['id']} finished: {w['summary']}", w["id"], w.get("color", ""))
    _notify_parent(w, f"[Worker end] {w['id']} finished: {w['summary']} Report: {os.path.join(STATE, 'results', w['id'] + '.md')}")
    _wake_parent(w)
    print(f"Marked {w['id']} done. Whoever started you has been told; stop here.")

def cmd_tell(a):
    """tell <id> "<message>": follow-up for a finished background Worker. It resumes its own session, so its context is
        cached and cheap. (For a Worker in a Terminal window, use SendMessage instead.)"""
    if len(a) < 2: die('Usage: conductor tell <worker id> "<message>"')
    w = get_worker(a[0]); msg = " ".join(a[1:])
    if not w.get("headless"):
        die(f"{w['id']} runs in a Terminal window. Use your SendMessage tool to \"{w['id']} · {w['role']}\" instead.")
    if w.get("pid") and alive(w["pid"]): die(f"{w['id']} is still working. Wait for it to finish (or kill it), then tell it.")
    if not w.get("session_id"): die(f"{w['id']} never started a session, so there's nothing to resume. Spawn a new Worker.")
    refresh(); b = budget()
    live = [x for x in workers() if x.get("status") in ("starting", "working", "idle")]
    if len(live) >= b["max_workers"] or (len(live) >= b["cap"] and "--force" not in a):
        die(f"Worker cap reached ({len(live)} running; {b['mode']} allows {b['cap']}, hard max {b['max_workers']}).")
    env = {"CONDUCTOR_ROLE": "worker", "CONDUCTOR_WORKER": w["id"], "CONDUCTOR_RANK": w["rank"], "CONDUCTOR_HOME": HOME}
    msg += f"\n\nWhen finished, update your report at {os.path.join(STATE, 'results', w['id'] + '.md')} and run `conductor done \"<summary>\"` again."
    w["pid"] = run_headless(w["id"], w["dir"], env, ["--model", w["model"], "--resume", w["session_id"]]
                            + (["--disable-slash-commands"] if w.get("skills_off") else [])
                            + (["--plugin-dir", w["plugin_dir"]] if w.get("plugin_dir") else []) + ["-p", msg])
    w.update({"status": "working", "summary": "", "ended_at": None})
    save_worker(w)
    sp = os.path.join(d("sessions"), w["session_id"] + ".json")  # same session id: reopen its record
    s = read_json(sp)
    if s:
        s.update({"status": "working", "pid": w["pid"], "activity": "Follow-up: " + msg[:80]}); s.pop("ended_at", None); write_json(sp, s)
    log_event("tell", f"Follow-up → {w['id']}: {msg[:140]}", w["id"], w.get("color", ""))
    task_event(w.get("task_id"), f"Follow-up to {w['id']}: {tidy(msg, 120)}")
    print(f"Sent to {w['id']}; it's working on it in the background.")


def cmd_teach(a):
    """teach [--check] [--note "<what these are examples of>"] [--into <section> | --new "<name>"] <file> [file...]
        --check: print JSON saying whether the note clearly matches a section (nothing is copied).
        No --into/--new: a clear match goes straight in; an unclear note is refused (exit 2) so nothing is created silently.
        --into: add to an existing section. --new: create a section with that name (Use for: the note, else the name)."""
    note, into, new_name, check, files, i = "", "", "", False, [], 0
    while i < len(a):
        if a[i] == "--note": note = a[i + 1] if i + 1 < len(a) else ""; i += 2
        elif a[i] == "--into": into = a[i + 1] if i + 1 < len(a) else ""; i += 2
        elif a[i] == "--new": new_name = a[i + 1] if i + 1 < len(a) else ""; i += 2
        elif a[i] == "--check": check = True; i += 1
        else: files.append(os.path.abspath(os.path.expanduser(a[i]))); i += 1
    ensure_examples()
    if check:
        if not note.strip(): die("Give --note \"<what these are examples of>\".")
        print(json.dumps(match_section(note))); return
    files = [f for f in files if os.path.isfile(f)]
    if not files: die("Drop at least one file.")
    if not (note.strip() or into or new_name.strip()): die("Say what these are examples of, e.g. \"emails\".")
    if into:
        slug = into.strip().strip("/")
        if "/" in slug or slug.startswith(".") or not os.path.isdir(os.path.join(EXAMPLES, slug)): die(f"No section called {into}. Run `conductor examples`.")
        label = slug
    elif new_name.strip():
        slug = _slug(new_name)
        if not slug: die("Give the new section a name.")
        label = new_name.strip()
    else:
        m = match_section(note)
        if not m["match"]:
            print(json.dumps(m)); die("That description doesn't clearly match a section. Use --into <section> or --new \"<name>\".", 2)
        slug = m["match"]; label = slug
    dpath = os.path.join(EXAMPLES, slug)
    if not os.path.isdir(dpath):
        os.makedirs(dpath)
        use = note.strip() or new_name.strip()
        exts = {os.path.splitext(f)[1].lower() for f in files}
        kind = "Excel models" if exts & {".xlsx", ".xlsm", ".xls"} else "slide decks" if exts & {".pptx", ".key"} else "documents"
        with open(os.path.join(dpath, "README.md"), "w") as f:
            f.write(f"# {new_name.strip() or use}\n\nUse for: {use}\nKind: {kind}\n\nExamples dropped on the dashboard. "
                    "Learn turns them into NOTES.md, which Workers read for tasks that match the line above.\n")
    for f in files: shutil.copy2(f, os.path.join(dpath, os.path.basename(f)))
    log_event("teach", f"{len(files)} example(s) added to \"{label[:80]}\"", "Style", "#C9A227")
    print(f"Copied {len(files)} file(s) to {short_path(dpath)} (originals untouched).")
    cmd_learn([slug])

def cmd_examples(a):
    """examples: what's in context/ (your work samples and context) and whether it's been learned."""
    st = examples_status()
    if "--json" in a: print(json.dumps(st)); return
    words = {"learned": "learned ✓", "stale": "new files, run `conductor learn`", "ready": "files added, run `conductor learn`",
             "notes": "notes only (no example files)", "empty": "empty, add examples", "context": "context files (read as is)"}
    print(f"Context folder: {short_path(EXAMPLES)}")
    for e in st: print(f"  {e['kind']:<19} {e['files']} file(s) · {words[e['state']]}")

def cmd_learn(a):
    """learn [section ...]: distill new work examples into each folder's NOTES.md (one Worker per folder)."""
    st = [e for e in examples_status() if e["state"] in ("ready", "stale") and (not a or e["kind"] in a)]
    if not st: print("Nothing new to learn. Add files to " + short_path(EXAMPLES) + " first."); return
    for e in st:
        cmd_spawn(["learn-style", f"Learn from the examples in {e['path']} and write or update {e['path']}/NOTES.md. "
                                  f"Start NOTES.md with the line `Use for: {e['desc']}`.",
                   "--files", os.path.join(e["path"], "NOTES.md"), "--dir", e["path"]] + (["--force"] if "--force" in a else []))

def cmd_usage(a):
    """usage: spending and tokens (window, today, week, month, year), the last 14 days, and what each Worker cost."""
    u = usage_summary()
    if "--json" in a: print(json.dumps(u)); return
    for k in ("window", "today", "week", "month", "year"):
        print(f"  {k:<7} ${u['totals'][k]['cost']:>9,.2f}  {u['totals'][k]['tokens']:>12,} tokens")
    print(f"Workers today: ${u['workers_cost']:.2f} (saved ${u['workers_saved']:.2f} vs running them on Opus)")

def cmd_drop(a):
    """drop [--note "what you want done"] [file...]: hand a task (files, typed text, or both) to the main agent. Open:
        it arrives with its next prompt or tool use (and a line is typed into its Terminal if it's idle). Closed: it
        opens with the task as its first message. No model call decides anything here."""
    note, files, i = "", [], 0
    while i < len(a):
        if a[i] == "--note": note = a[i + 1] if i + 1 < len(a) else ""; i += 2
        else: files.append(os.path.abspath(os.path.expanduser(a[i]))); i += 1
    files, note = [f for f in files if os.path.exists(f)], note.strip()
    if not files and not note: die("Drop at least one file that exists, or type what you want done (--note).")
    n = len(os.listdir(d("inbox"))) + 1
    tid = f"t{n}"
    while os.path.exists(os.path.join(d("inbox"), tid + ".json")): n += 1; tid = f"t{n}"
    refresh()
    m = live_main()
    task = {"id": tid, "files": files, "note": note, "created": time.time(), "status": "assigned",
            "to": m["id"] if m else "main", "to_name": (m or {}).get("name") or MN(), "delivered": False}
    log_event("drop", (f"Dropped {len(files)} file(s)" if files else "Typed a task") + (f": {note[:100]}" if note else ""), "Inbox", MAIN_COLOR)
    if m:   # the hook hands it over at its next prompt, tool use or stop
        write_json(os.path.join(d("inbox"), tid + ".json"), task)
        idle = m.get("status") != "working"
        if idle: type_into_terminal(m.get("pid"), f"New task {tid} from the dashboard. The details are attached; please handle it.")
        print(f"Got it ({tid}). Sent to {task['to_name']}" + (", who was idle, so a line was typed into its Terminal." if idle else "; it sees it at its next step."))
        return
    task["delivered"] = True   # it's the first message, so the hook mustn't hand it over again
    write_json(os.path.join(d("inbox"), tid + ".json"), task)
    first = (f"New task {tid} from the user (dashboard): {note or 'no note, so infer the most useful job from the files'}\n"
             + "".join(f"- {f}\n" for f in files)
             + "Do it yourself or hand parts to Workers (`conductor spawn`), whichever is cheaper.")
    cwd = os.path.dirname(files[0]) if files else os.path.expanduser("~")
    _open_main(cwd, first, activate=False)
    print(f"Got it ({tid}). Opened {MN()} with it as the first message.")

def cmd_ask(a):
    """ask "<question>": a Worker that can't go on without an answer. The main agent or Steve, whichever started it, is
        asked. An Inbox Worker (or one whose owner has closed) gets a Terminal so the user can answer in its own session."""
    w, rest = _worker_from_args(a)
    q = " ".join(rest).strip()
    if not q: die('Usage: conductor ask "<one clear question>"')
    w.update({"status": "needs_you", "question": q[:500], "asked_at": time.time(), "ask_notified": False})
    save_worker(w)
    owner = w.get("parent")
    log_event("ask", f"{w['id']} needs input: {q[:140]}", w["id"], w.get("color", ""))
    task_event(w.get("task_id"), f"{w['id']} asked: {tidy(q, 120)}")
    if owner and alive_parent(owner):
        print(f"Your question goes to {session_name(owner)}, who will reply with `conductor tell`. "
              "End your turn now with a one-line note. You'll be resumed with the answer.")
        return
    subprocess.Popen([sys.executable, CLI, "_open_chat", w["id"]], stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    print("A Terminal window will open for the user in this same session. End your turn now with a one-line note. "
          "When he's there, restate in 1-2 lines what you were doing, ask the question, then finish the task with his answer.")

def cmd__open_chat(a):
    """(internal) once the asking Worker's background run ends, reopen its session in a Terminal for the user."""
    w = get_worker(a[0])
    end = time.time() + 600
    while w.get("pid") and alive(w["pid"]) and time.time() < end:
        time.sleep(1)
    w = get_worker(a[0])
    if w.get("status") != "needs_you" or not w.get("session_id"): return
    env = {"CONDUCTOR_ROLE": "worker", "CONDUCTOR_WORKER": w["id"], "CONDUCTOR_RANK": w["rank"], "CONDUCTOR_HOME": HOME}
    title = f"{w['id']} · {w.get('role')} needs you"
    script = launch_script(w["id"] + "-chat", w["dir"], env,
                           ["--resume", w["session_id"], "--model", w["model"], "-n", title,
                            "the user is here now. In 1-2 lines, say what you were doing, then ask your question."], title)
    w.update({"window_id": open_terminal(script, activate=True), "headless": False, "pid": None})
    save_worker(w)
    log_event("ask", f"Opened a Terminal so you can answer {w['id']}.", w["id"], w.get("color", ""))


def dev_prompt(text, log_text=None):
    """Steve's special case (the user's ask, 2026-12-05): every prompt for them shows his Terminal, never a background
    run. Open: type it into his tab and bring the window forward (un-minimized). Closed: open them in a new front window
    with it as his first message. Returns what happened, for the caller to print."""
    refresh()
    dv = live_dev()
    if dv:   # typed as one line: a newline would send the message in pieces
        if not type_into_terminal(dv.get("pid"), " ".join(text.split("\n"))): die(f"{DN()} is open but his Terminal tab wasn't found.")
        focus_tty(dv.get("pid"))
        if log_text: log_event("dev", log_text, DN(), DEV_COLOR)
        return f"Typed it into {DN()}'s Terminal and brought it forward" + (" (he's mid-task, so it's queued for his next turn)." if dv.get("status") == "working" else ".")
    _open_dev(HOME, text)
    return f"Opened {DN()} in a new Terminal window with it as his first message."

def _open_dev(cwd, first=None):
    model = dev_model()
    script = launch_script("dev", cwd, {"CONDUCTOR_ROLE": "dev", "CONDUCTOR_RANK": 0, "CONDUCTOR_HOME": HOME, "CONDUCTOR_NAME": DN()},
                           ["--model", model, "-n", DN(), "--append-system-prompt-file", os.path.join(STEVE_DIR, "STEVE.md"),
                            "--plugin-dir", os.path.join(STEVE_DIR, "plugins")] + ([first] if first else []), DN())
    write_json(os.path.join(d(), DEV_STARTING), {"t": time.time(), "cwd": cwd})
    open_terminal(script, activate=True)   # a normal front window, never minimized or headless
    log_event("dev", f"Opening {DN()} (developer) in {short_path(cwd)} on {model_label(model)}" + (f" with: {first[:100]}" if first else ""), DN(), DEV_COLOR)

def cmd_dev(a):
    """dev [dir] [--ask "<the user's exact words>"]: open (or bring forward) Steve, the developer (Opus), in a Terminal. He edits
        the dashboard app and fixes or restructures the core code (bin/conductor, hooks, app), with his own dev skills
        (steve/plugins) and the shared Worker pool. --ask (the main agent, for coding requests) passes the user's words
        through unchanged: a new Steve gets them as his first message; an open one has them typed into his Terminal.
        Either way his Terminal comes to the front: Steve never runs in the background."""
    if a and a[0] in ("-h", "--help", "help"):
        print(cmd_dev.__doc__.replace("\n        ", "\n")); return
    ask = None
    if "--ask" in a:
        i = a.index("--ask"); ask = (a[i + 1] if i + 1 < len(a) else "").strip(); a = a[:i] + a[i + 2:]
        if not ask: die('Usage: conductor dev --ask "<the user\'s exact words>"')
    bad = [x for x in a if x.startswith("-")]
    if bad: die(f"Unknown option {bad[0]}. Usage: conductor dev [dir] [--ask \"<the user's exact words>\"]")
    if ask:
        print(dev_prompt(ask, f"{(my_session() or {}).get('name') or 'Someone'} passed a request to {DN()}: {ask[:100]}")); return
    refresh()
    dv = live_dev()
    if dv:
        focus_tty(dv.get("pid")); print(f"Brought {DN()} forward."); return
    cwd = os.path.abspath(os.path.expanduser(a[0])) if a else HOME
    if not os.path.isdir(cwd): die(f"No such folder: {cwd}. {DN()} wasn't opened.")
    _open_dev(cwd)
    print(f"Opened {DN()} ({model_label(dev_model())}) in {short_path(cwd)}.")

def cmd_drill(a):
    """drill [area] [--model sonnet|opus]: open a technical interview drill in a Terminal, inside the recruiting folder,
        tailored to recruiting_track. It runs on the socratic-tutor skill, draws questions from the question banks in
        Technical Prep Items/ (only the parts that matter for the track) and saves levels to Technical Prep Items/Technical
        Prep.md. A folder's own Directory/Technical Prep.md, if any, adds its rules. Sonnet by default (Opus is costly)."""
    model = "sonnet"
    if "--model" in a:
        i = a.index("--model"); model = a[i + 1] if i + 1 < len(a) else model; a = a[:i] + a[i + 2:]
    area = " ".join(a).strip()
    folder = os.path.expanduser(cfg().get("recruiting_folder") or "")
    track = cfg().get("recruiting_track") or ""
    if not folder or not os.path.isdir(folder) or not track:
        die("Say what you're recruiting for first: open Recruiting in the Plugins menu, or run "
            "`conductor plugins setup recruiting --track \"<e.g. Investment banking>\" [--folder <your recruiting folder>]`.")
    model = resolve_model(model)
    prep = os.path.join(folder, "Technical Prep Items")
    banks = sorted(f for f in os.listdir(prep) if not f.startswith((".", "~$")) and f != "Technical Prep.md"
                   and os.path.isfile(os.path.join(prep, f))) if os.path.isdir(prep) else []
    first = (f"Technical prep session for {track} interviews. Load the socratic-tutor skill and run the session on it "
             "(behavioral and fit on the interview-coach skill). If Directory/Technical Prep.md exists, follow it too. "
             "Tracker: Technical Prep Items/Technical Prep.md. "
             + (f"Question banks in Technical Prep Items/: {', '.join(banks)}. Draw questions from them, only the parts that matter "
                f"for {track}; open just the section for the area at hand, never a whole guide (for a PDF: "
                f"python3 \"{os.path.join(HOME, 'tools', 'pdf_text.py')}\" <file> --toc or --find \"<words>\", then --pages). " if banks else "")
             + "Start with spaced review from the redo list, then "
             + (f"work this area. Area: {area}." if area else "take the area furthest below its target.")
             + " Save state to the tracker when we finish.")
    script = launch_script("drill", folder, {"CONDUCTOR_HOME": HOME}, ["--model", model, "-n", "Technical prep", first], "Technical prep")
    open_terminal(script, activate=True)
    log_event("drill", f"Technical prep drill opened on {model_label(model)}" + (f": {area}" if area else ""), "Recruiting", SOLO_COLOR)
    print(f"Opened a technical prep session ({model_label(model)}) in {short_path(folder)}" + (f" on {area}." if area else "."))

def cmd_progress(a):
    """progress [id] "<note>": a worker posts a short progress note."""
    w, rest = _worker_from_args(a)
    w["progress"] = " ".join(rest)[:200]; save_worker(w)
    log_event("progress", f"{w['id']}: {w['progress']}", w["id"], w.get("color", ""))
    if w["progress"].lower().startswith("starting"):   # t68: start updates go to the parent; other progress notes stay dashboard-only
        _notify_parent(w, f"[Worker start] {w['id']}: {w['progress']}")
    print("Noted.")

def cmd_say(a):
    """say "<what you're doing>": the main agent's (or Steve's) status line on the dashboard."""
    me = my_session()
    path = os.path.join(d("say"), me["id"] + ".json") if is_main(me) or (me or {}).get("role") == "dev" else os.path.join(d(), MAIN_FILE)
    c = read_json(path, {}) or {}
    c.update({"say": " ".join(a)[:240], "updated": time.time()})
    write_json(path, c)
    log_event("say", c["say"], (me or {}).get("name") or MN(), DEV_COLOR if (me or {}).get("role") == "dev" else MAIN_COLOR)
    print("Dashboard updated.")

def cmd_budget(a):
    """budget: usage mode (conserve / normal / burn) and how many workers it allows."""
    b = budget()
    if "--json" in a: print(json.dumps(b)); return
    print(f"{b['mode'].upper()}: {b['why']}. Up to {b['cap']} live worker(s).")

def cmd_playbooks(a):
    """playbooks [--write]: print the playbook directory (--write regenerates DIRECTORY.md)."""
    write_directory()
    print(open(os.path.join(PLAYBOOKS, "DIRECTORY.md")).read())


def cmd_tools(a):
    """tools [--json]: the scripts in tools/ and in each plugin's tools/ that do mechanical jobs (proofing, dash fixes,
        Word and deck checks, PDF lookup, topic indexes, quotes) without a model. Run one before doing that job by hand."""
    from .ports import added, core_tools, tools as plugin_tools
    rows = [{"plugin": "", "path": p, "usage": u} for p, u in core_tools()]
    rows += [{"plugin": m["id"], "path": p, "usage": u} for m in added() for p, u in plugin_tools(m["id"])]
    if "--json" in a: print(json.dumps(rows, indent=1)); return
    if not rows: print("No tools yet."); return
    for r in rows:
        print(f"python3 \"{r['path']}\"" + (f"  [{r['plugin']} plugin]" if r["plugin"] else ""))
        print(f"    {r['usage']}")


def cmd_models(a):
    """models [--refresh | --if-stale] [--json]: the Claude models your Claude Code login can use, which are the ones the
        model dropdowns list. --refresh checks again (a one-word request to each model, a fraction of a cent each);
        --if-stale only when the last check is over a week old (the app runs that at launch)."""
    from .models import cached, refresh, stale, usable
    data = refresh() if "--refresh" in a or ("--if-stale" in a and stale()) else cached()
    if "--json" in a: print(json.dumps({**data, "usable": usable()})); return
    if data.get("error"): print(data["error"])
    when = time.strftime("%Y-%m-%d %H:%M", time.localtime(data["checked"])) if data.get("checked") else "never (run conductor models --refresh)"
    print(f"Checked: {when}")
    print("Can use: " + ", ".join(model_label(m) for m in usable()))
    if data.get("unavailable"): print("Not on this login: " + ", ".join(model_label(m) for m in data["unavailable"]))


def cmd_locks(a):
    """locks: which session holds which file."""
    ls = live_locks()
    if not ls: print("No files are locked."); return
    for l in ls: print(f"  #{l['rank']} {l.get('who', '?'):<14} {short_path(l['path'])}")

def cmd_unlock(a):
    """unlock <path>|all: free a file lock by hand."""
    if not a: die("Usage: conductor unlock <path>|all")
    if a[0] == "all":
        for fn in os.listdir(d("locks")): os.remove(os.path.join(STATE, "locks", fn))
    else:
        try: os.remove(lock_path(os.path.abspath(os.path.expanduser(a[0]))))
        except OSError: pass
    print("Unlocked.")

def cmd_clear(a):
    """clear [--parent <session id>]: remove finished/stopped workers from the dashboard (with --parent, only that
        session's; the hook runs this when the main agent or Steve closes)."""
    n = 0
    parent = a[a.index("--parent") + 1] if "--parent" in a and a.index("--parent") + 1 < len(a) else None
    for w in workers():
        if parent and w.get("parent") != parent: continue
        if w.get("status") in ("done", "exited", "stopped", "failed") and not alive(w.get("pid")):
            archive_worker(w)
            os.remove(os.path.join(STATE, "workers", w["id"] + ".json")); n += 1
            for p in (os.path.join(STATE, "logs", w["id"] + ".jsonl"), os.path.join(STATE, "run", w["id"] + ".prompt.md"),
                      os.path.join(STATE, "run", w["id"] + ".sh")):
                if os.path.exists(p): os.remove(p)
    print(f"Cleared {n} finished worker(s).")

def cmd_note(a):
    """note <name> "<text>": leave a note for the main agent (by name, or "main") or for a Worker's owner. It's handed
        over with that session's next prompt or tool use, so nobody opens a session just to deliver it. A note for Steve
        is typed into his Terminal (or opens them). `note` alone lists the notes still waiting."""
    nd = d("notes")
    if not a:
        any_ = False
        for fn in sorted(os.listdir(nd)):
            if fn.endswith(".json"):
                for x in (read_json(os.path.join(nd, fn), []) or []):
                    any_ = True; print(f"{fn[:-5]}: {x['text'][:160]} ({time.strftime('%-I:%M %p', time.localtime(x['t']))}, from {x.get('from', '?')})")
        if not any_: print("No notes waiting.")
        return
    if len(a) < 2: die('Usage: conductor note <name> "<text>"')
    name, text = a[0].strip(), " ".join(a[1:]).strip()
    if name.lower() == "main": name = MN()
    me = my_session()
    who = (me or {}).get("name") or "someone"
    if name.lower() == DN().lower():   # Steve's special case (2026-12-05): a note is a prompt, so it shows his Terminal now
        print(dev_prompt(f"[Note from {who}] {text}", f"Note for {DN()} from {who}: {text[:120]}")); return
    p = os.path.join(nd, name.lower() + ".json")
    notes = read_json(p, []) or []
    notes.append({"text": text[:1500], "t": time.time(), "from": who})
    write_json(p, notes)
    m = live_main()
    open_now = bool(m) and (m.get("name") or "").lower() == name.lower()
    log_event("note", f"Note left for {name}: {text[:120]}", who, MAIN_COLOR)
    print(f"Note saved for {name}." + (" They're open, so it arrives with their next prompt or tool use." if open_now
          else " They aren't open; it's handed over the next time they run. Don't open a session just for this."))


def cmd_overlap(a):
    """overlap "<task>" [file...] [--hours N]: before delegating, show who is working on what right now and what
        finished in the last hour (default) that looks like the same job, with report paths."""
    hours = 1.0
    if "--hours" in a:
        i = a.index("--hours"); hours = float(a[i + 1]); a = a[:i] + a[i + 2:]
    files = [x for x in a if os.path.exists(os.path.expanduser(x))]
    task = " ".join(x for x in a if x not in files)
    if not task and not files: die('Usage: conductor overlap "<task>" [file...] [--hours N]')
    refresh()
    print("\n".join(overlap_report(task, [os.path.abspath(os.path.expanduser(f)) for f in files], hours)))

def cmd_log(a):
    """log [n]: the last n events (default 20)."""
    n = int(a[0]) if a else 20
    for e in tail_events(n):
        print(time.strftime("%-I:%M %p", time.localtime(e["t"])), f"[{e['who'] or e['kind']}]", e["text"])


def main_say(m):
    """The main agent's status line: its own say file, or the one `say` wrote from outside a session."""
    return ((read_json(os.path.join(d("say"), m["id"] + ".json"), {}) or {}).get("say")
            or (read_json(os.path.join(d(), MAIN_FILE), {}) or {}).get("say", ""))

def cmd_json(a):
    """json: the full picture for the dashboard app."""
    by_sid = refresh()
    m = live_main()
    ws = workers()
    dv = live_dev()
    try: shares = usage_shares([x for x in (m, dv) if x], ws)
    except Exception: shares = {}
    worker_sids = {w.get("session_id") for w in ws}
    pbs = playbooks(); role_colors = {p["id"]: p.get("color", "") for p in pbs}
    for w in ws:
        s = by_sid.get(w.get("session_id") or "")
        if s:
            w["activity"], w["activity_at"], w["context"] = s.get("activity", ""), s.get("activity_at"), s.get("context")
        w["model_label"] = model_label(w.get("model"))
        w["color"] = role_colors.get(w.get("playbook")) or w.get("color", "")
        w["has_result"] = os.path.exists(os.path.join(STATE, "results", w["id"] + ".md"))
        w.update({("cost_" + k): v for k, v in worker_cost(w).items()})
    solo = []
    for s in sorted(by_sid.values(), key=lambda s: -s.get("activity_at", 0) if s.get("activity_at") else 0):
        if s.get("status") == "ended" or s["id"] in worker_sids or is_main(s) or s.get("role") in ("dev", "judge"): continue   # "judge": Orchestrator runs before 2026-12-18
        solo.append({**s, "model_label": model_label(s.get("model")), "cwd_short": short_path(s.get("cwd")), "color": SOLO_COLOR})
    try: ua = usage_alerts()
    except Exception: ua = {"monthly": None, "alerts": []}
    def row(x, color):   # the main agent's or Steve's row; "active" = working, needs you, or one of its Workers is running
        return {**x, "model_label": model_label(x.get("model")), "cwd_short": short_path(x.get("cwd")), "color": color,
                "usage_share": shares.get(x["id"]), "say": main_say(x) if x is m else
                (read_json(os.path.join(d("say"), x["id"] + ".json"), {}) or {}).get("say", ""),
                "active": x.get("status") in ("working", "waiting") or
                          any(w.get("parent") == x["id"] and w.get("status") in ("starting", "working", "idle") for w in ws)}
    out = {
        "now": time.time(),
        "home": HOME,
        "main_name": MN(),
        "main": row(m, MAIN_COLOR) if m else None,
        "dev_name": DN(),
        "dev_starting": (not dv) and dev_starting(),   # a new Steve's Terminal is opening; his session isn't up yet
        "dev": row(dv, DEV_COLOR) if dv else None,     # his Workers stay in "workers" (parent = his session id)
        "max_workers": cfg()["max_workers"],
        "workers": ws,
        "solo": solo,
        "locks": [{**l, "path_short": short_path(l["path"])} for l in live_locks() if l.get("rank") != 1],  # main, Steve + Workers only
        "budget": budget(),
        "events": tail_events(40)[::-1],
        "playbooks": [{k: p.get(k, "") for k in ("id", "role", "model", "color", "use_when", "plugin")} for p in pbs],
        "settings": settings_view(),
        "usage_alerts": ua,
        "examples": examples_status(),
        "examples_path": EXAMPLES,
    }
    print(json.dumps(out))

def cmd_settings(a):
    """settings [--json] | settings set <key> <value> | settings reset colors|names|notifications: what the dashboard's
        Settings sheet calls; saves to config.json. Keys: main_name, dev_name, model.main|dev (a model id, alias or label
        like "Sonnet 5.5"; takes effect the next time that agent opens), color.main|worker|dev,
        color.role.<playbook id>, notify.enabled|finished|needs_you|usage (on/off). Open sessions keep their names
        until they close."""
    def save(fn):
        try: raw = json.load(open(CONFIG_PATH))
        except Exception: raw = {}
        fn(raw); write_json(CONFIG_PATH, raw)
    if not a or a[0] == "--json":
        print(json.dumps(settings_view()) if a else json.dumps(settings_view(), indent=2)); return
    if a[0] == "reset" and len(a) > 1:
        what = a[1]
        if what == "colors": save(lambda r: (r.pop("colors", None), r.pop("role_colors", None)))
        elif what == "names": save(lambda r: r.update({"main_name": DEFAULTS["main_name"], "dev_name": DEFAULTS["dev_name"]}))
        elif what == "notifications": save(lambda r: r.pop("notifications", None))
        else: die("Usage: conductor settings reset colors|names|notifications")
        print(f"Reset {what}."); return
    if a[0] != "set" or len(a) < 3: die("Usage: conductor settings set <key> <value>  (see `conductor help`)")
    key, val = a[1], " ".join(a[2:]).strip()
    if key in ("main_name", "dev_name"):
        if not val: die("A name can't be empty.")
        other = DN() if key == "main_name" else MN()
        if val.lower() == other.lower(): die(f"{other} already has that name. Pick a different one.")
        save(lambda r: r.update({key: val[:40]}))
    elif key in ("model.main", "model.dev"):
        m = resolve_model(val)
        from .models import cached as models_cached, usable
        if m not in MODEL_CHOICES and not re.fullmatch(r"claude-[a-z0-9.\-]+", m or ""):
            die(f"Unknown model {val}. Choices: {', '.join(model_label(x) for x in usable())}.")
        if m in (models_cached().get("unavailable") or []):
            die(f"Your Claude login can't use {model_label(m)} (checked with `conductor models`). Choices: {', '.join(model_label(x) for x in usable())}.")
        save(lambda r: r.update({"conductor_model" if key == "model.main" else "dev_model": m}))
        who = MN() if key == "model.main" else DN()
        open_now = live_main() if key == "model.main" else live_dev()
        print(f"{who} will use {model_label(m)}" + (f" the next time {who} opens. The open session keeps its model (/model in its window switches it)." if open_now else "."))
        return
    elif key.startswith("color."):
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", val): die("Colors are #RRGGBB, e.g. #D97757.")
        part = key[6:]
        if part in DEFAULT_COLORS: save(lambda r: r.setdefault("colors", {}).update({part: val.upper()}))
        elif part.startswith("role.") and part[5:] in {p["id"] for p in playbooks()}:
            save(lambda r: r.setdefault("role_colors", {}).update({part[5:]: val.upper()}))
        else: die(f"Unknown color {part}. Use main, worker, dev, or role.<playbook id>.")
    elif key.startswith("notify."):
        part = key[7:]
        if part not in DEFAULTS["notifications"]: die("Use notify.enabled, notify.finished, notify.needs_you or notify.usage.")
        save(lambda r: r.setdefault("notifications", {}).update({part: val.lower() in ("1", "on", "true", "yes")}))
    else: die(f"Unknown setting {key}.")
    print(f"Saved {key}.")
    if key.startswith("color."):   # a fresh process reads the new colors, then warns about look-alikes
        os.execv(sys.executable, [sys.executable, CLI, "_color_check"])

def cmd__color_check(a):
    for w in color_warnings(): print("Warning: " + w["text"])


def cmd_history(a):
    """history [--json|--backfill]: every task (drops, typed tasks, prompts to the main agent), newest first, with
        its follow-ups and Workers. The dashboard's History tab reads this. Survives clear and cleanup."""
    if a and a[0] == "--backfill":
        added, outs = history_backfill(); print(f"Backfilled {added} prompt(s) and {outs} outcome(s) from the main agent's transcripts."); return
    rows = history_rows()
    if a and a[0] == "--json": print(json.dumps({"rows": rows, "main_name": MN()})); return
    for r in rows[:40]:
        print(f"{time.strftime('%b %d %H:%M', time.localtime(r['created']))}  {r['owner']:<10} {r['prompt'][:60]:<60}  → {r['outcome'][:60]}")


def cmd_plugins(a):
    """plugins [--json] [--data <id>] | plugins add|remove <id> | plugins setup studying --system semester|quarter [--summer] [--folder P] |
    plugins setup recruiting --track "<what you're recruiting for>" [--folder P]: list installed dashboard plugins, print one
    window plugin's data (read-only), add or remove a plugin (its folders always stay), or set up Studying's folder and terms
        or Recruiting's track."""
    if a[:1] == ["add"]: return plugin_add(a[1:])
    if a[:1] == ["remove"]: return plugin_remove(a[1:])
    if a[:2] == ["setup", "studying"]: return plugin_setup_terms(a[2:])
    if a[:2] == ["setup", "recruiting"]: return plugin_setup_recruiting(a[2:])
    if "--data" in a:
        i = a.index("--data")
        pid = a[i + 1] if i + 1 < len(a) else ""
        m = next((x for x in plugin_list() if x["id"] == pid), None)
        if not m or m.get("opens") != "window": die(f"No window plugin called '{pid}'.")
        extra = {k: m[k] for k in ("track", "tracks", "folder") if k in m}   # its window's setup card reads these
        if not m["available"]: print(json.dumps({"ok": False, "error": m["why"], **extra})); return
        if m.get("folder_config") and (not m.get("folder_ready") or (m.get("setup") == "track" and not m.get("track"))):
            print(json.dumps({"ok": False, "setup": True, "error": "Not set up yet.", **extra})); return
        script = os.path.join(HOME, "plugins", pid, m.get("data", ""))
        r = subprocess.run([sys.executable, "-I", script, m.get("folder", "")], capture_output=True, text=True, timeout=30)
        try: out = json.loads(r.stdout)
        except ValueError: out = None
        if isinstance(out, dict): print(json.dumps({**out, **extra})); return
        print(r.stdout.strip() or json.dumps({"ok": False, "error": (r.stderr.strip().splitlines() or ["The plugin's script failed."])[-1], **extra})); return
    ps = plugin_list()
    if "--json" in a: print(json.dumps(ps)); return
    for m in ps:
        state = ("ready" if m["available"] else m["why"]) if m.get("added", True) else f"not added (conductor plugins add {m['id']})"
        print(f"  {m.get('section', ''):<13} {m['name']:<16} {state}")


def cmd_guide(a):
    """guide [name]: print one guide from directory/ (no name lists them). Prompts point here so their details load only when needed."""
    gd = os.path.join(HOME, "directory")
    names = sorted(f[:-3] for f in os.listdir(gd) if f.endswith(".md")) if os.path.isdir(gd) else []
    if not a:
        for n in names:
            first = next((l.strip() for l in open(os.path.join(gd, n + ".md"), encoding="utf-8").read().splitlines()[1:] if l.strip()), "")
            print(f"  {n}: {first}")
        return
    n = a[0].strip().lower().removesuffix(".md")
    if n not in names: die(f"No guide called {n}. Guides: {', '.join(names)}")
    print(open(os.path.join(gd, n + ".md"), encoding="utf-8").read().rstrip())

def cmd_help(a):
    print("conductor — run Claude Code as one main agent with Workers.\n")
    for name, fn in COMMANDS.items():
        if fn.__doc__ and name != "help" and not name.startswith("_"):
            import inspect
            print("  " + inspect.cleandoc(fn.__doc__).replace("\n", "\n      "))

COMMANDS = {
    # the main agent and Steve
    "start": cmd_start, "claim": cmd_claim, "live": cmd_live, "dev": cmd_dev, "drill": cmd_drill, "say": cmd_say,
    "drop": cmd_drop, "note": cmd_note, "focus": cmd_focus,
    # Workers
    "spawn": cmd_spawn, "list": cmd_list, "kill": cmd_kill, "tell": cmd_tell, "ask": cmd_ask, "done": cmd_done,
    "progress": cmd_progress, "clear": cmd_clear, "budget": cmd_budget, "playbooks": cmd_playbooks,
    "tools": cmd_tools, "models": cmd_models,
    # files and context
    "locks": cmd_locks, "unlock": cmd_unlock, "overlap": cmd_overlap, "examples": cmd_examples, "learn": cmd_learn,
    "teach": cmd_teach, "guide": cmd_guide,
    # the dashboard app
    "json": cmd_json, "usage": cmd_usage, "history": cmd_history, "settings": cmd_settings, "plugins": cmd_plugins,
    "log": cmd_log, "help": cmd_help,
    # internal
    "_open_chat": cmd__open_chat, "_color_check": cmd__color_check,
}


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    fn = COMMANDS.get(args[0] if args else "help")
    if not fn: die(f"Unknown command '{args[0]}'. Try `conductor help`.")
    fn(args[1:])
