# claude-tools

Tools that make Claude Code more useful on a Mac. Each one is self-contained, and none of them carries anyone's personal data.

| Tool | What it does | Install |
|---|---|---|
| [**Conductor**](conductor/) | Run Claude Code as a team: a lead **Conductor** session (Opus) hands support tasks to cheaper **Worker** sessions that run in the background, with no extra windows. A menu bar item (`● 2●`) and a dashboard show who's doing what. A priority ladder settles file conflicts, playbooks brief Workers cheaply, and spawning follows your usage budget. | `bash conductor/install.sh` (move the folder to `~/Conductor` first) |
| [Morning Brief](toolkit/Morning%20Brief.md) | A daily markdown brief on your companies, markets, calendar and to-dos, plus breaking-news checks and notifications. | Give the file to Claude Code: "Set up Morning Brief from Morning Brief.md" |
| [Research Agent](toolkit/Research%20Agent.md) | An equity-research workspace: one folder per company, filings filed automatically, models filled from filings. | Same, with Research Agent.md |
| [Next Event](toolkit/Next%20Event.md) | Menu bar item with your current or next calendar event and one-click Join. | Same, with Next Event.md |
| [Claude Usage](toolkit/Claude%20Usage.md) | Menu bar item with your Claude Code session limit %, plus tokens and $ by day, week and month, and a status line. Conductor uses its usage reading for budgeting. | Same, with Claude Usage.md |

## Conductor in 30 seconds
- Type `claude`. Every session is a **Conductor**, on Opus with its operating manual loaded. A second one for a parallel project is "Conductor 2". `command claude` gives plain Claude Code.
- Give it a task. It does the parts that need judgment and hands off mechanical support work (formatting, proofreading, fact-checking, data extraction, research) to Workers on Sonnet or Haiku, then checks and integrates their reports.
- **Ladder:** Conductor #0 > your own sessions #1 > Workers #2+. A hook stops a lower-ranked session from editing a file a higher-ranked one is working on.
- **Budget:** CONSERVE / NORMAL / BURN modes from your real 5-hour usage window cap how many Workers can run. In the last hour of a window with room to spare, it uses the allowance before it resets.
- **Your style:** drop samples of your own writing, formatted documents, Excel models and decks into `~/Conductor/examples/`, then click *Learn From My Examples*. Workers then format and edit like you do. The app walks you through this on first launch.

Needs macOS 13+, Claude Code, python3, and the Xcode command line tools. The installer backs up `~/.claude/settings.json` and `~/.zshrc` before touching them.

## Before using on a work computer
Check your company's AI and software policy, and keep confidential material out of the examples folder.
