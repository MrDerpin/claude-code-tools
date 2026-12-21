# claude-tools

Tools that make Claude Code more useful on a Mac. Each one is self-contained, and none of them carries anyone's personal data.

| Tool | What it does | Install |
|---|---|---|
| [**Claude Dashboard**](conductor/) | Run Claude Code as a small team: one lead session, **Bob**, plans each job and hands support tasks to cheaper **Worker** sessions in the background; **Steve**, the developer, changes the dashboard itself when you ask. A menu bar item and a dashboard show who's doing what, with **Plugins** (Morning Brief, Recruiting, AI Check, Reading list, Modeling, Writing, Slides, Studying) you add on its Plugins page. | See [Install](#install-claude-dashboard) below |
| [Modeling Agent](conductor/playbooks/model-builder/PLAYBOOK.md) | Part of Claude Dashboard's **Modeling** plugin. It turns **your own** Excel model template into a historical model of one company, so you can go straight to projecting. It fills in the company name, exchange and ticker and the segment names wherever your template has a place for them, plus at least five years of historicals, from filings you drop in or from SEC EDGAR (US-listed companies). Each number gets a source, formulas and projections are never touched, it saves a copy instead of changing your file, and it lists what it couldn't find. Segment numbers from the SEC need your name and email in Settings > SEC filings (the SEC asks for this; it's sent only to the SEC). **You need a model template in the Modeling folder of Context** (Desktop > Context > Modeling), plus 1–2 finished models, then click Learn. Without a template it won't build a model. | Comes with Claude Dashboard: ask Bob "build a model for <ticker> from my template" |
| [Morning Brief](toolkit/Morning%20Brief.md) | A daily markdown brief on your companies, markets, calendar and to-dos, plus breaking-news checks and notifications. | Give the file to Claude Code: "Set up Morning Brief from Morning Brief.md" |
| [Next Event](toolkit/Next%20Event.md) | Menu bar item with your current or next calendar event and one-click Join. | Same, with Next Event.md |
| [Claude Usage](toolkit/Claude%20Usage.md) | Menu bar item with your Claude Code session limit %, plus tokens and $ by day, week and month, and a status line. Claude Dashboard uses its usage reading for budgeting. | Same, with Claude Usage.md |

## Install Claude Dashboard
1. Download this repo: the green **Code** button > **Download ZIP** (then unzip it), or `git clone https://github.com/MrDerpin/claude-code-tools.git`.
2. Move its `conductor` folder to your home folder and name it `Conductor` (so it's `~/Conductor`). Not Desktop, Documents or Downloads: macOS blocks background access there.
3. In Terminal: `bash ~/Conductor/install.sh`. It takes a minute (it builds the app), then the dashboard opens a short setup window.

What it changes: it adds a hook to `~/.claude/settings.json` and a few lines to `~/.zshrc` (both backed up first), so from then on plain `claude` opens Bob (`command claude` is plain Claude Code). It also puts a `conductor` command in `~/.local/bin`, a **Context** folder link on your Desktop, the app in `/Applications/Claude Apps`, and a start-at-login item. It makes four one-word Claude requests to see which models your plan includes. `bash ~/Conductor/uninstall.sh` undoes all of it and keeps your files.

## Claude Dashboard in 30 seconds
- **New to it?** Read the one-page [Quick start](conductor/QUICKSTART.md). The app shows it on first launch, and the **?** button brings it back.
- Type `claude`. That opens **Bob** (Sonnet by default) with his operating manual loaded; if Bob is already open you get an ordinary session. `command claude` gives plain Claude Code.
- Give him a task. He does the parts that need judgment and hands mechanical work (formatting, proofreading, fact-checking, data extraction, research) to Workers on Haiku or Sonnet, then checks their reports.
- **Scripts before tokens:** `conductor tools` lists scripts that do mechanical jobs with no model at all (proofing, dash fixes, Word and deck checks, PDF lookups, topic indexes, quotes). Workers get the ones that fit their job.
- **Or use the dashboard:** drop files or type a task on the Agents tab and Bob gets it.
- **Change anything by asking.** Models, names, colors, notifications, new plugins: ask Steve (click his row). Settings (gear) covers the common ones.
- **Ladder:** Bob and Steve #0 > your own sessions #1 > Workers #2+. A hook stops a lower-ranked session from editing a file a higher-ranked one is working on.
- **Budget:** CONSERVE / NORMAL / BURN modes from your real 5-hour usage window cap how many Workers can run.
- **Your style:** add samples of your own writing and documents on the Context tab, and Workers format and edit like you do.
- **Plugins:** Writing, Modeling, Slides and AI Check come added; the first three each have a folder in the **Context** folder on your Desktop (next to You). Click **Add** on the Plugins page for more: Studying, Recruiting and Reading list get their own Desktop folders. Removing one keeps your files. Plugins plug in through ports (playbooks, context, tools, skills); see [conductor/plugins/README.md](conductor/plugins/README.md).

Needs macOS 13+, Claude Code, python3, and the Xcode command line tools. Usage budgeting and the monthly usage alerts read the status line file that [Claude Usage](toolkit/Claude%20Usage.md) writes; the installer doesn't set that up, so install Claude Usage too (without it, the dashboard runs in NORMAL mode and shows no usage alerts). Optional, for the Word, PowerPoint, Excel and PDF scripts: `pip3 install python-docx python-pptx openpyxl lxml pymupdf`.

## Before using on a work computer
Check your company's AI and software policy, and keep confidential material out of the context folder.
