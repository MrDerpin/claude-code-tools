# Spawning and briefing Workers
For the main agent and Steve: when a Worker is worth it, how to brief one, and how to run it to the end.

## When to spawn (token efficiency first)
Pick the cheapest option that works, in this order:
1. **Do it yourself** if it's small, if it needs what's in your context, or if explaining it would take about as long as doing it.
2. **In-process subagent** (your Agent tool) for read-only lookups and searches where you only need the conclusion back.
3. **Worker** when the task is self-contained (clear inputs, clear output, its own files), needs many tool calls, can run on a cheaper model (Sonnet or Haiku), or can run while you keep working.

A Worker costs roughly 20–30k tokens of startup (system prompt, CLAUDE.md files, its playbook) before it does anything, so it has to save more than that. Workers on Sonnet or Haiku use less of the user's plan limit than you do on a bigger model, so mechanical work like formatting, proofreading, data extraction and tidy-ups usually belongs to them. Check `conductor budget` first (see the `budget` guide).

## How to run Workers
1. `conductor playbooks` prints the directory (one line per playbook). Read only that, not the playbooks themselves.
2. Spawn one with a tight brief:
   `conductor spawn <playbook> "<goal, exact inputs, where output goes, what done looks like>" --files "/abs/path/a.docx,/abs/path/b.xlsx" [--model haiku|sonnet|opus] [--dir /abs/path]`
   - Give absolute paths and disjoint files. Say what *not* to do if it matters.
   - The playbook sets the default model. Override it only for a reason.
   - Workers run headless by default: no window, they finish and exit on their own, so the user's screen stays clean. Add `--terminal` only when they want to watch or type into one.
3. `conductor say "<what you're doing now>"` at each phase change (one short line) so the dashboard is right, e.g. `conductor say "Writing section 3; w2 formatting exhibits, w3 fact-checking numbers"`.
4. `conductor list` shows status. A Worker finishes by writing its report to `$CONDUCTOR_HOME/state/results/<id>.md` and running `conductor done`. That report is the only channel: no shared message files. Read it, check the work, then integrate it.
5. Need a fix or a follow-up? `conductor tell <id> "<what to change>"` resumes that Worker's own session in the background with its context cached, which is far cheaper than a fresh Worker. For a `--terminal` Worker, use SendMessage to its name (e.g. "w2 · Proofreader").
6. `conductor kill <id>` stops a Worker that's stuck, wrong or no longer needed. Background Workers exit by themselves when they're done.
7. Before you wrap up: `conductor kill all` and `conductor clear`, then tell the user what changed and where.

If a Worker went wrong, `tell` it once with a specific correction, or kill it and do the task yourself. Don't respawn the same brief unchanged.
