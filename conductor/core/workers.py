"""Starting and stopping Workers, and passing their start/end updates to whoever owns them."""
import os, signal, time

from .budget import budget
from .config import HOME, PLAYBOOKS, STATE, cfg, die, model_label, resolve_model, short_path
from .history import tidy
from .locks import release_locks
from .platform_mac import close_window, launch_script, open_terminal, run_headless, type_into_terminal
from .playbooks import playbooks
from .ports import core_tools, header_list, skills as plugin_skills, tools as plugin_tools
from .registry import is_main, save_worker, session_name, sessions, workers
from .store import alive, d, log_event, read_json, task_event, write_json


def get_worker(wid):
    w = read_json(os.path.join(d("workers"), wid + ".json"))
    if not w: die(f"No worker called {wid}. Run `conductor list`.")
    return w


def do_spawn(spec):
    pb = next(p for p in playbooks() if p["id"] == spec["playbook"])
    pb_id, task, parent, headless = spec["playbook"], spec["task"], spec.get("parent"), spec.get("headless", True)
    b = budget()
    live = [w for w in workers() if w.get("status") in ("starting", "working", "idle")]
    model = resolve_model(spec.get("model") or pb.get("model") or cfg()["default_worker_model"])
    num = max([w.get("num", 0) for w in workers()] + [read_json(os.path.join(d(), "counter.json"), {}).get("n", 0)]) + 1
    write_json(os.path.join(d(), "counter.json"), {"n": num})
    wid = f"w{num}"
    rank = max([w.get("rank", 1) for w in live] + [1]) + 1
    cwd = os.path.abspath(os.path.expanduser(spec.get("dir") or os.getcwd()))
    files = [f.strip() for f in (spec.get("files") or "").split(",") if f.strip()]
    result_path = os.path.join(d("results"), wid + ".md")
    # scripts to run before doing the job by hand: the core ones the playbook names in `tools:`, then its plugin's
    tools = core_tools(header_list(pb.get("tools"))) + plugin_tools(pb.get("plugin"))
    skill_names, skill_dir = plugin_skills(pb.get("plugin"))  # its skills: named here; a skills/ folder loads for its Workers only
    prompt = "\n".join([
        f"You are Worker {wid} ({pb.get('role', pb_id)}), rank #{rank} under the main agent.",
        f"The tool folder ($CONDUCTOR_HOME in playbooks) is {HOME}.",
        f"1. Read your playbook: {pb['path']} (open other files in that folder only if the playbook says to).",
        *(["Scripts for this job (run them first; do by hand only what they can't):"]
          + [f"- python3 \"{path}\": {usage}" for path, usage in tools] if tools else []),
        *([f"Skills for this job: {', '.join(skill_names)}."] if skill_names else []),
        f"2. Do this task:\n\n{task}\n",
        ("3. Files in scope (edit only these): " + "; ".join(files)) if files else "3. No files were assigned for editing. If you need to edit one, ask first (`conductor ask`).",
        f"4. When finished, write your report to {result_path}, run `conductor done \"<one-line summary>\"`, and stop.",
    ])
    title = f"{wid} · {pb.get('role', pb_id)}"
    with open(os.path.join(d("run"), wid + ".prompt.md"), "w") as f: f.write(prompt)
    env = {"CONDUCTOR_ROLE": "worker", "CONDUCTOR_WORKER": wid, "CONDUCTOR_RANK": rank, "CONDUCTOR_HOME": HOME}
    base = ["--model", model, "--append-system-prompt-file", os.path.join(PLAYBOOKS, "_worker-base.md")]
    skills_off = pb.get("skills") == "none" and not (skill_names or skill_dir)   # 2026-12-17: the skills list is ~6k tokens a turn
    if skills_off: base.append("--disable-slash-commands")
    if skill_dir: base += ["--plugin-dir", skill_dir]
    w = {"task_id": spec.get("task_id"), "parent_name": session_name(parent) if parent else "Inbox",
         "id": wid, "num": num, "playbook": pb_id, "role": pb.get("role", pb_id), "color": pb.get("color", "#4A90D9"),
         "model": model, "rank": rank, "task": task, "dir": cwd, "files": files, "status": "starting",
         "headless": headless, "spawned_at": time.time(), "window_id": None, "session_id": None, "pid": None,
         "summary": "", "progress": "", "parent": parent, "skills_off": skills_off,
         "plugin_dir": skill_dir}
    save_worker(w)
    if headless:
        w["pid"] = run_headless(wid, cwd, env, base + ["-p", prompt])
    else:
        script = launch_script(wid, cwd, env, base + ["-n", title, prompt], title)
        w["window_id"] = open_terminal(script, activate=False)
    save_worker(w)
    log_event("spawn", f"{wid} ({w['role']}, {model_label(model)}): {task[:140]}", wid, w["color"])
    task_event(spec.get("task_id"), f"{wid} ({w['role']}, {model_label(model)}) started: {tidy(task, 110)}")
    print(f"Spawned {wid} — {w['role']} on {model_label(model)}, rank #{rank}, {'in the background' if headless else 'in a Terminal window'}, in {short_path(cwd)}. "
          f"Budget: {b['mode']} ({len(live) + 1}/{b['cap']}). Its report will land in {result_path}.")
    return wid


def stop_worker(w, why):
    """Stop a Worker and free its slot."""
    if w.get("pid") and alive(w["pid"]):
        try:
            if w.get("headless"): os.killpg(os.getpgid(int(w["pid"])), signal.SIGTERM)
            else: os.kill(int(w["pid"]), signal.SIGTERM)
        except Exception: pass
        for _ in range(10):
            if not alive(w["pid"]): break
            time.sleep(0.3)
    if not w.get("headless"): close_window(w.get("window_id"))
    release_locks(w.get("session_id"))
    w.update({"status": "stopped", "ended_at": time.time(), "pid": None, "summary": why})
    save_worker(w)


def _notify_parent(w, text):
    """t68: hand a Worker's start/end update to its parent (the main agent or Steve), as a note under its name. Inbox
    Workers (no parent) have no one to tell; the user hears about them from the app's notifications."""
    if not w.get("parent"): return
    key = (w.get("parent_name") or "").strip().lower()
    if not key: return
    p = os.path.join(d("notes"), key + ".json")
    notes = read_json(p, []) or []
    notes.append({"text": text[:1500], "t": time.time(), "from": f"{w['id']} ({w.get('role', 'Worker')})"})
    write_json(p, notes)


def _wake_parent(w):
    """2026-12-07 (the user's ask): the main agent or Steve reads its notes only at its next prompt, tool call or stop. One
    sitting idle at its prompt never heard that its Worker had finished until the user typed something, so its promised
    report never came. Type one line into its Terminal so it picks up the note and reports now. A parent that's mid-turn
    gets the note from its Stop hook instead, and one at a permission prompt ("waiting") is left alone so the typed line
    can't answer the prompt."""
    sid = w.get("parent")
    if not sid: return False
    s = read_json(os.path.join(d("sessions"), sid + ".json"), {}) or {}
    if not (is_main(s) or s.get("role") == "dev") or s.get("status") != "idle" or not alive(s.get("pid")): return False
    mark = os.path.join(d("wake"), sid + ".json")
    if time.time() - ((read_json(mark, {}) or {}).get("t") or 0) < 30: return False   # a burst of finishes: one wake, all notes arrive together
    write_json(mark, {"t": time.time(), "worker": w["id"]})
    ok = type_into_terminal(s.get("pid"), f"Worker {w['id']} finished. Its note is attached: read its report, check the work, then report on it as usual.")
    log_event("wake", f"{w['id']} finished; " + (f"woke {s.get('name') or 'its owner'} to report" if ok
              else f"couldn't find {s.get('name') or 'its owner'}'s Terminal tab, so the note waits for its next prompt"), w["id"], w.get("color", ""))
    return ok


DEV_STARTING = "dev_starting.json"   # set while a new Steve's Terminal is opening; the dashboard shows "Starting"


def dev_starting():
    """True for up to 45 s after `conductor dev` opened a new Steve whose session hasn't registered yet (2026-12-05)."""
    st = read_json(os.path.join(d(), DEV_STARTING), {}) or {}
    t = st.get("t") or 0
    if not st or time.time() - t >= 45: return False
    return not any(x.get("role") == "dev" and (x.get("started_at") or 0) >= t - 1 for x in sessions())   # he came up (or came and went)
