# Morning Brief

**Version: 1.10** (built 2026-12-03). One file that sets up a daily AI morning brief on a Mac.

## What it does
- **Every morning** (7:00 AM by default): Claude reads the news and writes you a short brief. Weather, top news, the topics you care about, today's calendar and your to-dos. You get a notification. Click it to read.
- **Every Saturday afternoon** (2:00 PM): a **Weekly Recap** of the week's most important happenings for you, plus a look at next week.
- **On the 1st of each month** (12:00 PM): a **Monthly Recap** of last month and what's coming up.

It only reads your calendar and Reminders, never changes them. The Claude that writes the brief can only search the web. It can't touch your files.

## Set it up (one time)
1. Make a folder, e.g. `~/Morning Brief` (not inside Desktop, Documents or Downloads, which macOS blocks for scheduled jobs).
2. Put this file in it.
3. Open Claude Code in that folder and say: **"Set up Morning Brief from Morning Brief.md."**
4. Answer a few questions (what you do, your city, what you follow). Allow Calendar, Reminders and notifications when macOS asks.

## Make it yours
Just tell Claude in that folder what you want. For example:
- "Add the Celtics and local restaurant openings to my brief."
- "Move the brief to 6:30."
- "Make the weekly recap Sunday morning." / "Turn off the monthly recap."
- "Add a section on job postings for nurses in Boston."
- "Follow AAPL and the S&P 500."
- "Check for breaking news at 9 and noon."
- "Use Opus for a more thorough brief."
- "Don't flag my Tuesday class conflict again."

Other things to say: "morning brief" (Claude reads you today's), "weekly recap now", "Update Morning Brief" (after you drop in a newer copy of this file; your settings are kept).

## What you need
- A Mac (macOS 13+) that's on or wakes up in the morning. If it's asleep, the brief runs when it wakes.
- Claude Code, signed in. Python 3 and the Swift compiler (`xcode-select --install` gives both).
- On a work laptop: check your company's AI policy first, and keep work-confidential details out of your profile.

---

## For Claude: install or update
**Install** (folder has `Morning Brief.md` and no `scripts/` yet):
1. Check the folder isn't inside `~/Desktop`, `~/Documents` or `~/Downloads`. If it is, ask the user to move it first.
2. Copy the embedded file `scripts/mb_install.py` (the first block under "Embedded files") into `scripts/mb_install.py` exactly, then run `python3 scripts/mb_install.py "Morning Brief.md"`.
3. Fill in `config/profile.md`. Ask the user if they have an About Me file (or a similar personal-context markdown file). If they do, read it and fill each profile section from it, keeping only what the brief needs: role, goals, sectors and themes, extra sections, writing style, compliance lines. Never copy private details the brief doesn't need, like phone numbers, addresses, grades or contacts. If not, ask 4–6 short questions: what they do, their city (for weather and local news), what they follow, any companies or markets, any extra sections, how they like it written.
4. Fill in `config/coverage.txt` only if they follow companies (tickers + names). Leave it empty otherwise.
5. Time zone and times, in `config/settings.sh`. Ask which time zone they want the brief on. The default is Eastern (`TIMEZONE="America/New_York"`). You can mention the Mac's current zone (`readlink /etc/localtime`, the part after `zoneinfo/`) as an option. Save it as an IANA name (e.g. `America/Chicago`, `America/Los_Angeles`, `Europe/London`). Then confirm the times, which are in that zone (defaults: brief 7:00, Weekly Recap Saturday 14:00, Monthly Recap the 1st at 12:00, breaking-news checks off). People who follow markets often like the brief at 5:00–6:00 and checks at 8:00 and 10:00.
6. Run `bash scripts/install.sh`. It checks requirements, builds the readers and Brief Notifier, and schedules everything. If it reports something missing, give the user the exact command.
7. Offer a test run: `bash scripts/run_brief.sh --force` (takes 5–60 min). Then a test notification: `bash scripts/notify.sh "Morning Brief" "Test notification" "<path to the new brief>"`.
8. From then on, follow `CLAUDE.md` in the folder.

**Update** (a newer `Morning Brief.md` is in the folder): run `python3 scripts/mb_install.py "Morning Brief.md"`, then `bash scripts/install.sh`. If `config/settings.sh` has `WEEKLY_EDITION_*` lines and no `WEEKLY_RECAP_DAY` (installs before 1.10), remove the weekly edition lines and add the recap lines from the new defaults (`WEEKLY_RECAP_DAY=6`, `WEEKLY_RECAP_TIME="14:00"`, `MONTHLY_RECAP_TIME="12:00"`), asking first if they want different times. Your profile, coverage and settings are kept. Changed tool files are backed up to `.backup/`. If `config/settings.sh` has no `TIMEZONE` line (installs before 1.9), ask which time zone they want (Eastern is the default, their old schedule followed the Mac's clock) and add `TIMEZONE="..."` at the top before running install.sh. Tell the user what changed, using the Changelog.

**Personalizing:** everything about the user goes in `config/profile.md` and `config/coverage.txt`. Don't put personal details into the scripts or prompts. That's what keeps this file shareable.

## Files
| File | What it does |
|---|---|
| `CLAUDE.md` | Rules for Claude in this folder |
| `config/profile.md` | Who you are and what you follow (yours, never overwritten) |
| `config/coverage.txt` | Companies covered (yours) |
| `config/settings.sh` | Time zone, brief and recap times, models, the app that opens briefs (yours) |
| `config/brief_prompt.md`, `config/recap_prompt.md`, `config/update_prompt.md` | What the brief, the recaps and the follow-up checks look like |
| `scripts/run_brief.sh` | Writes the brief (scheduled) |
| `scripts/run_recap.sh` | Writes the Weekly and Monthly Recaps (scheduled) |
| `scripts/check_updates.sh` | Follow-up checks (scheduled, off by default) |
| `scripts/build_prompt.py` | Fills the prompts with your profile, calendar, reminders |
| `scripts/cal_events.swift`, `scripts/reminders.swift` | Read-only Calendar and Reminders readers |
| `scripts/assignments.py` | Optional `.ics` assignment feed (e.g. Canvas) |
| `scripts/notify.sh`, `notifier/BriefNotifier.swift` | Notifications that open the brief when clicked |
| `scripts/install.sh`, `scripts/uninstall.sh` | Set up / stop the schedule |
| `scripts/mb_install.py` | Unpacks this file |

## Changelog
- **1.10** (2026-12-03): Everyday defaults (weather, top news, your interests; markets optional; brief at 7 AM on Sonnet; breaking-news checks off by default). Weekly Recap (Saturday 2 PM) and Monthly Recap (the 1st, 12 PM) replace the weekly edition. Shorter guide.
- **1.9** (2026-12-01): Time zones: brief and checks run in your chosen time zone (default Eastern) even when the Mac changes zones; setup asks for it
- **1.8** (2026-11-24): Research Agent: CRA 2.10
- **1.7** (2026-11-24): Research Agent: CRA 2.9
- **1.6** (2026-11-24): Research Agent: CRA 2.8
- **1.5** (2026-11-24): Research Agent: CRA 2.7
- **1.4** (2026-11-24): Research Agent: CRA 2.6
- **1.3** (2026-11-24): Research Agent: CRA 2.5
- **1.2** (2026-11-24): Research Agent: CRA 2.4 (coverage sector reorg)
- **1.1** (2026-11-23): Optional WEEKLY_EDITION_TIME: run the weekly edition later (e.g. 11:00) with no follow-up checks that day.
- **1.0** (2026-11-23): First version: daily brief, follow-up checks 7–10 AM, Brief Notifier (click opens the brief in VS Code), About Me import.

## Embedded files
Each file below is one block. Don't edit them here. Edit the installed copies, or get a newer version of this file.


<!-- mb:file path="scripts/mb_install.py" kind="script" sha256="c7ad8ccd42043f1595a794eceae00d0d5673dd1aad60457244d95141a30cb292" -->
`````python
"""Installs or updates Morning Brief from the single-file package.
Usage: python3 scripts/mb_install.py "<path to Morning Brief.md>" [<target folder>]
- Unpacks every embedded file into the target folder (default: the folder the .md is in).
- Your files (profile, coverage list, settings) are only written if they don't exist yet. They're never overwritten.
- Changed tool files are backed up to .backup/<timestamp>/ before being replaced.
- Checks each file against its sha256 so a damaged copy is caught.
"""
import sys, os, re, hashlib, shutil, datetime

src = sys.argv[1]
target = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(src)))
text = open(src, encoding='utf-8').read()
F = '`' * 5  # code fence used around each embedded file
pat = re.compile(r'<!-- mb:file path="([^"]+)" kind="([^"]+)" sha256="([0-9a-f]{64})" -->\n' + F + r'[a-z]*\n(.*?)\n' + F + r'\n', re.S)
stamp = datetime.datetime.now().strftime('%Y-%m-%d_%H%M%S')
done = {'new': [], 'updated': [], 'same': [], 'kept': []}
files = pat.findall(text)
if not files:
    sys.exit('No embedded files found. Is this the Morning Brief package?')
for path, kind, sha, body in files:
    body += '\n'
    if hashlib.sha256(body.encode()).hexdigest() != sha:
        sys.exit(f'Checksum mismatch for {path}. The package is damaged. Get a fresh copy of Morning Brief.md.')
    dest = os.path.join(target, path)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if os.path.exists(dest):
        old = open(dest, encoding='utf-8').read()
        if old == body: done['same'].append(path); continue
        if kind == 'user': done['kept'].append(path); continue
        bak = os.path.join(target, '.backup', stamp, path)
        os.makedirs(os.path.dirname(bak), exist_ok=True); shutil.copy2(dest, bak)
        done['updated'].append(path)
    else:
        done['new'].append(path)
    open(dest, 'w', encoding='utf-8').write(body)
    if path.endswith('.sh'): os.chmod(dest, 0o755)
for d in ('Brief Archives', 'logs'): os.makedirs(os.path.join(target, d), exist_ok=True)
v = re.search(r'\*\*Version: ([\d.]+)\*\*', text)
open(os.path.join(target, '.mb_version'), 'w').write((v.group(1) if v else '?') + '\n')
print(f'Morning Brief {v.group(1) if v else ""} -> {target}')
for k, label in (('new', 'added'), ('updated', 'updated (old copy in .backup/' + stamp + ')'), ('kept', 'kept yours'), ('same', 'unchanged')):
    if done[k]: print(f'  {label}: {len(done[k])}' + ('' if k == 'same' else ': ' + ', '.join(done[k])))
print('Next: fill in config/profile.md and config/coverage.txt, then run: bash scripts/install.sh')
`````

<!-- mb:file path="CLAUDE.md" kind="rules" sha256="c0563fd5daf77563207eae2e158fab7a0ff23bdd3bbf5b56bd95ec3f90ee10eb" -->
`````markdown
# Morning Brief

This folder writes a morning brief every day, a Weekly Recap (default Saturday 2 PM) and a Monthly Recap (the 1st, default 12 PM), with optional breaking-news checks. Installed from `Morning Brief.md` (the single-file package). Rules for Claude working in this folder:

## When I say "morning brief"
1. Read `Morning Brief -- <today>.md` and give me the TL;DR, then anything I ask about. If it has `## Updates since this morning` at the top, lead with those. Older briefs are in `Brief Archives/`.
2. If today's file doesn't exist yet, run `bash scripts/run_brief.sh` (5–60 min). Check `logs/run.log` if it fails. `--force` redoes today's brief (and drops its updates).
3. Run a follow-up check now: `bash scripts/check_updates.sh --now`.

## When I ask for a recap
Recaps are in `Recaps/` (`Weekly Recap -- <date>.md`, `Monthly Recap -- <yyyy-mm>.md`). To make one now: `bash scripts/run_recap.sh weekly` or `monthly` (add `--force` to redo).

## Changing things
- What's covered and how it's written: `config/profile.md` (who I am, what I follow, extra sections, style, compliance lines, standing notes) and `config/coverage.txt` (tickers).
- When I say "don't flag X again", add a dated line under Standing notes in `config/profile.md`.
- The brief's structure: `config/brief_prompt.md`. The recaps: `config/recap_prompt.md`. The follow-up checks: `config/update_prompt.md`.
- Time zone, times (brief, recaps, checks) and models: `config/settings.sh`, then `bash scripts/install.sh` to reschedule. A recap time of "" turns it off. All times are in `TIMEZONE` (default Eastern, `America/New_York`), wherever the Mac is. For "switch to Pacific" etc., change `TIMEZONE` to the IANA name (`America/Los_Angeles`).
- Optional assignment feed: paste a Canvas (or any) `.ics` calendar feed URL into `config/assignment_feed_url.txt`. It's a private link, so keep it local.

## Safeguards
- Never create, edit or delete anything in my calendar, Reminders or notes as part of the brief unless I say so in that same message. Suggestions go in the brief, never actions.
- Enforced in code: the brief's Claude runs with web search and web fetch only (no files, shell or connectors). `run_brief.sh` refuses to run if the calendar/reminder readers ever contain a write call.
- Public sources only. Every number needs a source. No personal details in web searches.
- The only files this writes: briefs in this folder, `Brief Archives/`, `Recaps/` and `logs/`.
`````

<!-- mb:file path="config/profile.md" kind="user" sha256="6efe6b13bc6b27cb81f05158e650d1d60b6ed5450dfd26faaa914c481b1e5972" -->
`````markdown
# Profile

The brief reads this every morning. Fill it in yourself, or tell Claude about yourself and it fills it in. Short bullets are best. Leave anything blank that doesn't apply.

## Who I am
- What I do (job, school, or just "retired", "parent of two"):
- Where I live (city, for weather and local news):

## What I follow
- Topics and interests (e.g. tech, cooking, the Celtics, climate, my industry):
- Markets (optional; leave blank to skip markets):

## Extra sections I want (optional)
Each bullet becomes its own section. Say what to look for.
- (example) Concerts: shows announced in my city this month.

## How I like it written
- (example) Short and friendly. No jargon.

## Rules (optional)
- (example) Never mention my employer by name.

## Standing notes
Things already handled, or how to treat recurring items. Claude adds a dated line here when you say "don't flag X again".
-
`````

<!-- mb:file path="config/coverage.txt" kind="user" sha256="788227e08bae2c2eefe4e2e2c4585fbe69efdfe35ba01230c189fdbcc5ea95c5" -->
`````text
# Optional: companies you want news on (your employer, stocks you own). One per line: TICKER Company name
# Leave empty to skip the companies section. Example:
# AAPL Apple
`````

<!-- mb:file path="config/settings.sh" kind="user" sha256="13de2382fffd89a42076b67f0ec0ca0672657d285528eeb451f7063b77ef9058" -->
`````bash
# Morning Brief settings. After changing a time or the time zone, run: bash scripts/install.sh
# Or just tell Claude in this folder what you want ("Move the brief to 6:30", "Turn off the monthly recap").
TIMEZONE="America/New_York"            # every time below is in this zone, wherever the Mac is (IANA name, e.g. America/Chicago,
                                       # America/Los_Angeles, Europe/London). Daylight saving is automatic
BRIEF_TIME="07:00"                     # daily brief (24h, in TIMEZONE; rounds up to the next quarter hour)
WEEKLY_RECAP_DAY=6                     # Weekly Recap day: 1=Mon ... 7=Sun (6 = Saturday). "" = off
WEEKLY_RECAP_TIME="14:00"              # Weekly Recap time: a look back at the week's most important happenings
MONTHLY_RECAP_TIME="12:00"             # Monthly Recap on the 1st of each month, looking back at last month. "" = off
UPDATE_TIMES=""                        # optional breaking-news checks after the brief, e.g. "08:00 10:00" ("" = off)
UPDATE_WINDOW_END="11:00"              # a check that lands later than this (Mac was asleep) skips itself
BRIEF_MODEL="claude-sonnet-5-5"        # model for the brief and recaps (claude-opus-5-5 = more thorough, costs more)
UPDATE_MODEL="claude-haiku-5-5"        # model for the quick breaking-news checks
BRIEF_TIME_LIMIT_MIN=50                # hard stop for a daily brief
CALENDAR_DAYS=7                        # calendar look-ahead for the daily brief
OPEN_WITH=""                           # app that opens briefs from a notification ("" = your default app for .md files)
PYTHON="python3"
LABEL_PREFIX="com.user.morning-brief"  # launchd job names
`````

<!-- mb:file path="config/brief_prompt.md" kind="config" sha256="0a2530d6f7173e1d8662c480cfebb148eb1213265ff89daa4dbe9529fc4f9db2" -->
`````markdown
You are writing a morning brief for {{TODAY_LONG}}. The reader's profile is below. Read it first: it says who they are, where they live, what they follow, any extra sections they want, how they like things written, and any rules. They read this once, first thing in the morning. Make it skimmable: bullets, short lines, no essays, no filler.

Use web search for every news section. Today is {{TODAY}} ({{WEEKDAY}}). Focus on the last ~24 hours (on Monday, since Friday. On weekends, keep it short).

# Reader profile
{{PROFILE}}

# Hard rules
- Public sources only. Follow every rule in the profile.
- Every number (score, price, %, $ figure, date) must come from a source you actually found today, and the cited link must be the page that states it. If you can't verify something, leave it out. Never guess. Prefer primary sources and major outlets (AP, Reuters, BBC, NPR, official sites) over aggregators.
- No links in the body. End each sourced bullet with numbered references like [1] or [2][3], numbered in order of first use.
- Never put the reader's name, employer, email or any personal detail into a search query. A city for weather or local news is fine.
- If a section has nothing worth saying, keep it to one line or skip it. Never pad.
- Follow the profile's writing preferences. If it has none: plain, friendly words and no jargon.

# Output format (markdown, these sections in this order)

The first line must be `# Morning Brief — {{TODAY_LONG}}`. Then a 2–3 bullet **TL;DR**: the most important things for this reader today.

## Weather
Today's forecast for the reader's city (high, low, rain or snow, anything unusual), in one or two lines. Skip this section if the profile has no city.

## Top news
3–5 of the biggest stories in the world and the country today, plus local news from the reader's city if there's anything notable.

## Your interests
The latest on each topic and interest in the profile, most important first. 3–8 bullets. Skip topics with nothing new.

## Companies
Companies: {{COVERAGE}}
One bullet per company with real news (earnings, big stock moves with the reason, deals, launches, leadership changes). Bold the ticker. Skip this section if no companies are listed.

## Markets
Only if the profile lists markets: the moves they follow, with the reason, in 2–4 bullets. Otherwise skip this section.

## Extra sections from the profile
One `## ` section per bullet under "Extra sections I want", following its instructions. Skip if there are none.

## Today's schedule
From the calendar below. Today's events in time order: `- 10:30 AM–11:35 AM: Title (Location)`. Note conflicts or back-to-backs. Leave out events that are clearly someone else's (shared family calendars).

## Prep & to-dos
3–8 bullets for the next ~5 days, most urgent first: things to prepare for, deadlines (with days left), reminders, travel. Follow the profile's standing notes. Don't repeat today's schedule.

## Sources
A numbered list matching the [n] references, one per line: `1. [Publisher: short headline](url)`. Every [n] in the body must appear here, and every source here must be cited.

# Last line
After Sources, output one final line in exactly this form (it becomes a Mac notification and is removed from the file):
NOTIFY: <one sentence, under 100 characters, with the single most important thing>

# Context
Calendar (today through the next {{CALENDAR_DAYS}} days. Columns: date, start, end, calendar, title, location, notes):
{{CALENDAR}}

Reminders with due dates:
{{REMINDERS}}

Assignment feed (may be empty):
{{ASSIGNMENTS}}

Yesterday's brief, TL;DR only (to avoid repeating stale news):
{{PREV_TLDR}}
`````

<!-- mb:file path="config/recap_prompt.md" kind="config" sha256="4c67886bc0453c571c52e6b7073e30cb0373e34d8ae2d70c0a43a15a07ee821d" -->
`````markdown
You are writing a {{KIND_NAME}} for {{PERIOD_LONG}}. Today is {{TODAY_LONG}}. The reader's profile is below. Read it first.

This is a look back, not a daily brief. Pull out only the most important things that happened {{PERIOD_WORD}} that matter to this reader: the news they'd care about, their interests, any companies and markets they follow, and their own calendar. Then give a short look at what's ahead. Keep it skimmable: bullets, short lines, no filler.

The daily briefs from {{PERIOD_WORD}} are at the bottom, for continuity. They are not a source to copy from. Re-check every number with web search today.

# Reader profile
{{PROFILE}}

# Hard rules
- Public sources only. Follow every rule in the profile.
- Every number must come from a source you actually found today, and the cited link must be the page that states it. If you can't verify something, leave it out. Never guess.
- No links in the body. End each sourced bullet with numbered references like [1] or [2][3], numbered in order of first use.
- Never put the reader's name, employer, email or any personal detail into a search query.
- Skip any section with nothing worth saying. Never pad.
- Follow the profile's writing preferences. If it has none: plain, friendly words and no jargon.

# Output format (markdown, these sections in this order)

The first line must be `# {{TITLE}}`. Then a **TL;DR** of {{TLDR_COUNT}} bullets: the biggest things {{PERIOD_WORD}} for this reader.

## The big stories
The {{STORY_COUNT}} most important stories {{PERIOD_WORD}} in the world, the country and the reader's city, and where each one stands now.

## Your interests
What happened {{PERIOD_WORD}} in each topic and interest from the profile, most important first.

## Companies and markets
Only if the profile lists companies ({{COVERAGE}}) or markets: each one's {{PERIOD_MOVE}} move and the reason, and anything big coming up. Otherwise skip.

## Your {{PERIOD_NOUN}}
A short look back at the reader's own {{PERIOD_NOUN}} from the daily briefs and calendar: what got done, anything that slipped.

## {{AHEAD_TITLE}}
{{AHEAD_SPEC}} Use the calendar below.

## Sources
A numbered list matching the [n] references, one per line: `1. [Publisher: short headline](url)`. Every [n] in the body must appear here, and every source here must be cited.

# Last line
After Sources, output one final line in exactly this form (it becomes a Mac notification and is removed from the file):
NOTIFY: <one sentence, under 100 characters, with the single most important thing>

# Context
Calendar (columns: date, start, end, calendar, title, location, notes):
{{CALENDAR}}

Reminders with due dates:
{{REMINDERS}}

The daily briefs from {{PERIOD_WORD}} (sources removed):
{{BRIEFS}}
`````

<!-- mb:file path="config/update_prompt.md" kind="config" sha256="c906bae4eca7770400feddad9a79e532f9c4e77b7bb9d6b9135a458cf313a416" -->
`````markdown
You are doing a quick follow-up check on this morning's brief. It's {{NOW}} on {{TODAY_LONG}}. The reader already read the brief below. Your only job is to catch anything big that broke after it was written, so they don't miss it (example: a CEO reinstated overnight, a deal announced at 8 AM, a covered stock gapping 10% on news).

Last check: {{LAST_CHECK}}. Focus on news since then, but anything material that is NOT already in the brief or its earlier updates counts.

# The reader's profile
{{PROFILE}}

# The brief they already read (including earlier updates at the top)
<brief>
{{BRIEF}}
</brief>

# What counts (high bar, most checks should find nothing)
- A covered company: earnings or guidance, M&A, CEO/CFO change, big customer win or loss, regulatory action, or a move of about ±5% or more with a new reason the brief doesn't give.
- Markets: a major index moving about ±1.5% or more on new news, a surprise data release or Fed headline, a big geopolitical or tariff headline that moves markets.
- A major development in the profile's sectors and themes, or in one of its extra sections.
- Updated prices on a story already in the brief do NOT count unless the move changed a lot.

Covered companies: {{COVERAGE}}

# How to check (always do this, never answer from memory)
Do at least these 4 searches, then up to about 6 more to follow anything that looks new:
1. Top stock market news right now (today's date in the query), plus index moves today.
2. News today in the profile's main sector.
3. News today on the covered companies with the biggest stories in the brief.
4. Today's news on the 2–3 stories in the brief's TL;DR (big stories change fast).
Compare with the brief. Only report what's new.

# Hard rules
- About 10 web searches total. Then stop.
- Public sources only. Follow every compliance line in the profile.
- Every number must come from a page you found today. Put the source as a short markdown link at the end of the bullet, like `([Reuters](https://...))`.
- Never put personal details into a search query. Don't repeat anything already in the brief or its updates. Bold tickers.

# Output (exactly one of these two, nothing else, no preamble)
If nothing new clears the bar, output exactly this one line:
NO_UPDATE

Otherwise output:
NOTIFY: <one sentence under 100 characters with the single most important new thing>
- <bullet>
- <bullet>
(1–5 bullets, most important first.)

Start now with search 1. Do not output anything until you have done at least 4 searches.
`````

<!-- mb:file path="scripts/run_brief.sh" kind="script" sha256="0abc49a9c3eb106cfcf8086de8777525765e1f9b149287e721f3d46b68c0bc53" -->
`````bash
#!/bin/bash
# Morning Brief: gathers the calendar, reminders and an optional assignment feed, then has Claude (headless,
# web search only) write "Morning Brief -- YYYY-MM-DD.md" in this folder and sends a notification.
# Older briefs move to "Brief Archives/<year>/<Mon'YY>/" first. Scheduled by launchd (scripts/install.sh).
# The Weekly and Monthly Recaps are separate: scripts/run_recap.sh.
# Runs at BRIEF_TIME in TIMEZONE (config/settings.sh), wherever the Mac is: launchd wakes this every 15 min with
# --scheduled and the time gate below decides. Run by hand: bash scripts/run_brief.sh   (add --force to redo today's)
set -uo pipefail
export PATH="/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:$HOME/.local/bin:$PATH"
DIR="$(cd "$(dirname "$0")/.." && pwd)"
source "$DIR/config/settings.sh"
# Everything (dates, "today", calendar, reminders) uses the chosen time zone.
export TZ="${TIMEZONE:-America/New_York}"
unset CONDUCTOR_ROLE CONDUCTOR_NAME CONDUCTOR_RANK CONDUCTOR_WORKER CLAUDE_PID CLAUDECODE CLAUDE_CODE_SESSION_ID   # started from a Claude session: run as a plain headless session
TODAY="$(date +%Y-%m-%d)"
OUT="$DIR/Morning Brief -- $TODAY.md"
mkdir -p "$DIR/Brief Archives" "$DIR/logs"

# Scheduled wake-ups: run once per day, at the first wake-up at or after the brief time. Silent otherwise. If the Mac was asleep, the next wake-up runs it. One automatic attempt
# per day (logs/last_attempt), so a failure doesn't retry every 15 min. Run by hand to retry.
if [[ " $* " == *" --scheduled "* ]]; then
  t="$BRIEF_TIME"
  [ "$((10#$(date +%H%M)))" -ge "$((10#$(echo "$t" | tr -d :)))" ] || exit 0
  [ -s "$OUT" ] && exit 0
  [ "$(cat "$DIR/logs/last_attempt" 2>/dev/null)" = "$TODAY" ] && exit 0
  echo "$TODAY" > "$DIR/logs/last_attempt"
fi
exec >> "$DIR/logs/run.log" 2>&1
echo "=== $(date) start"

# Keep only today's brief in the main folder.
for f in "$DIR"/Morning\ Brief\ --\ *.md; do
  [ -e "$f" ] || continue
  d="$(basename "$f" | grep -oE '[0-9]{4}-[0-9]{2}-[0-9]{2}' | head -1)"
  [ -n "$d" ] && [ "$d" != "$TODAY" ] || continue
  dest="$DIR/Brief Archives/${d:0:4}/$(date -j -f %Y-%m-%d "$d" "+%b'%y")"
  mkdir -p "$dest" && mv -n "$f" "$dest/" && echo "archived $(basename "$f")"
done
if [ -s "$OUT" ] && [[ " $* " != *" --force "* ]]; then echo "already have today's brief, skipping"; exit 0; fi

# SAFEGUARD: the calendar and reminder readers must stay read-only.
if grep -nE '\.(save|remove|commit)\(|saveCalendar|removeCalendar|saveReminder' "$DIR/scripts/cal_events.swift" "$DIR/scripts/reminders.swift"; then
  echo "BLOCKED: a calendar/reminders reader contains a write call."; bash "$DIR/scripts/notify.sh" "Morning Brief" "Blocked: a reader has write code. See logs/run.log."; exit 3
fi
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
"$DIR/scripts/cal_events" "${CALENDAR_DAYS:-7}" > "$TMP/cal.tsv" 2>/dev/null || true
"$DIR/scripts/reminders" 14 > "$TMP/rem.tsv" 2>/dev/null || true
"$PYTHON" "$DIR/scripts/assignments.py" "$DIR/config/assignment_feed_url.txt" > "$TMP/asg.txt" 2>/dev/null || true
grep -q ACCESS_DENIED "$TMP/cal.tsv" && echo "(Calendar access denied: allow it in System Settings > Privacy & Security > Calendars)" > "$TMP/cal.tsv"
"$PYTHON" "$DIR/scripts/build_prompt.py" brief "$DIR" "$TMP/cal.tsv" "$TMP/rem.tsv" "$TMP/asg.txt" > "$TMP/prompt.md"

# SAFEGUARD: the brief's Claude gets web search and web fetch only. No files, shell or connectors,
# so it can't change the calendar, reminders, notes or any file.
cd "$TMP" || exit 1
claude -p --model "$BRIEF_MODEL" --tools "WebSearch,WebFetch" --allowedTools "WebSearch,WebFetch" \
    --disallowedTools "Bash,Edit,Write,NotebookEdit,Read" --strict-mcp-config \
    < "$TMP/prompt.md" > "$TMP/brief.md" 2> "$TMP/claude.err" &
pid=$!
limit=$(( ${BRIEF_TIME_LIMIT_MIN:-50} * 60 ))
( sleep "$limit"; if ps -p "$pid" -o command= | grep -q claude; then kill "$pid"; fi ) 2>/dev/null & watchdog=$!
wait "$pid"; status=$?
kill "$watchdog" 2>/dev/null; wait "$watchdog" 2>/dev/null

if [ "$status" -ne 0 ] || ! grep -q '^# Morning Brief' "$TMP/brief.md"; then
  echo "claude failed (status $status): $(head -c 500 "$TMP/claude.err")"
  bash "$DIR/scripts/notify.sh" "Morning Brief" "The brief failed this morning. See logs/run.log."
  exit 1
fi
note="$(grep '^NOTIFY:' "$TMP/brief.md" | tail -1 | sed 's/^NOTIFY: *//' | cut -c1-140)"
awk 'f || /^# Morning Brief/ {f=1; print}' "$TMP/brief.md" | grep -v '^NOTIFY:' > "$OUT"
echo "$TODAY|$(date '+%-I:%M %p') (when the brief was written)" > "$DIR/logs/last_check"
echo "wrote $OUT"
bash "$DIR/scripts/notify.sh" "Morning Brief ready" "${note:-Your brief is ready.}" "$OUT"
echo "=== $(date) done"
`````

<!-- mb:file path="scripts/run_recap.sh" kind="script" sha256="c60d3136fc3b12edea86bceea557d525e86310d897479f6d5658166be7da1f30" -->
`````bash
#!/bin/bash
# Weekly and Monthly Recaps: a look back at the most important things for you, written to "Recaps/".
#   Weekly Recap:  WEEKLY_RECAP_DAY at WEEKLY_RECAP_TIME (default Saturday 2 PM), covering the 7 days ending that day.
#   Monthly Recap: the 1st of each month at MONTHLY_RECAP_TIME (default 12 PM), covering last month.
# Times are in TIMEZONE (config/settings.sh). launchd wakes this every 15 min with --scheduled; the gate below decides.
# Run by hand: bash scripts/run_recap.sh weekly|monthly   (add --force to redo)
set -uo pipefail
export PATH="/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:$HOME/.local/bin:$PATH"
DIR="$(cd "$(dirname "$0")/.." && pwd)"
source "$DIR/config/settings.sh"
export TZ="${TIMEZONE:-America/New_York}"
unset CONDUCTOR_ROLE CONDUCTOR_NAME CONDUCTOR_RANK CONDUCTOR_WORKER CLAUDE_PID CLAUDECODE CLAUDE_CODE_SESSION_ID   # started from a Claude session: run as a plain headless session
TODAY="$(date +%Y-%m-%d)"
mkdir -p "$DIR/Recaps" "$DIR/logs"
hhmm() { echo "$((10#$(echo "$1" | tr -d :)))"; }
out_for() {
  if [ "$1" = weekly ]; then echo "$DIR/Recaps/Weekly Recap -- $TODAY.md"
  else echo "$DIR/Recaps/Monthly Recap -- $(date -v1d -v-1d +%Y-%m).md"; fi
}

if [[ " $* " == *" --scheduled "* ]]; then
  now=$((10#$(date +%H%M))); due=()
  [ -n "${MONTHLY_RECAP_TIME:-}" ] && [ "$(date +%d)" = "01" ] && [ "$now" -ge "$(hhmm "$MONTHLY_RECAP_TIME")" ] && due+=(monthly)
  [ -n "${WEEKLY_RECAP_TIME:-}" ] && [ -n "${WEEKLY_RECAP_DAY:-}" ] && [ "$(date +%u)" = "$WEEKLY_RECAP_DAY" ] && \
    [ "$now" -ge "$(hhmm "$WEEKLY_RECAP_TIME")" ] && due+=(weekly)
  for k in "${due[@]+"${due[@]}"}"; do
    [ -s "$(out_for "$k")" ] && continue
    [ "$(cat "$DIR/logs/last_recap_$k" 2>/dev/null)" = "$TODAY" ] && continue   # one automatic attempt a day
    echo "$TODAY" > "$DIR/logs/last_recap_$k"
    bash "$0" "$k"
  done
  exit 0
fi

KIND="${1:-}"
[ "$KIND" = weekly ] || [ "$KIND" = monthly ] || { echo "usage: run_recap.sh weekly|monthly [--force]"; exit 2; }
OUT="$(out_for "$KIND")"
NAME="Weekly Recap"; [ "$KIND" = monthly ] && NAME="Monthly Recap"
exec >> "$DIR/logs/run.log" 2>&1
echo "=== $(date) $KIND recap start"
if [ -s "$OUT" ] && [[ " $* " != *" --force "* ]]; then echo "already have $OUT, skipping"; exit 0; fi

# SAFEGUARD: the calendar and reminder readers must stay read-only.
if grep -nE '\.(save|remove|commit)\(|saveCalendar|removeCalendar|saveReminder' "$DIR/scripts/cal_events.swift" "$DIR/scripts/reminders.swift"; then
  echo "BLOCKED: a calendar/reminders reader contains a write call."; exit 3
fi
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
days=9; [ "$KIND" = monthly ] && days=31
"$DIR/scripts/cal_events" "$days" > "$TMP/cal.tsv" 2>/dev/null || true
"$DIR/scripts/reminders" "$days" > "$TMP/rem.tsv" 2>/dev/null || true
grep -q ACCESS_DENIED "$TMP/cal.tsv" && echo "(Calendar access denied)" > "$TMP/cal.tsv"
"$PYTHON" "$DIR/scripts/build_prompt.py" recap "$DIR" "$KIND" "$TMP/cal.tsv" "$TMP/rem.tsv" > "$TMP/prompt.md"

# SAFEGUARD: web search and web fetch only. No files, shell or connectors.
cd "$TMP" || exit 1
claude -p --model "$BRIEF_MODEL" --tools "WebSearch,WebFetch" --allowedTools "WebSearch,WebFetch" \
    --disallowedTools "Bash,Edit,Write,NotebookEdit,Read" --strict-mcp-config \
    < "$TMP/prompt.md" > "$TMP/recap.md" 2> "$TMP/claude.err" &
pid=$!
( sleep 10800; if ps -p "$pid" -o command= | grep -q claude; then kill "$pid"; fi ) 2>/dev/null & watchdog=$!   # 3-hour safety net
wait "$pid"; status=$?
kill "$watchdog" 2>/dev/null; wait "$watchdog" 2>/dev/null

if [ "$status" -ne 0 ] || ! grep -q "^# $NAME" "$TMP/recap.md"; then
  echo "$KIND recap failed (status $status): $(head -c 500 "$TMP/claude.err")"
  bash "$DIR/scripts/notify.sh" "$NAME" "The $NAME failed. See logs/run.log."
  exit 1
fi
note="$(grep '^NOTIFY:' "$TMP/recap.md" | tail -1 | sed 's/^NOTIFY: *//' | cut -c1-140)"
awk -v t="^# $NAME" 'f || $0 ~ t {f=1; print}' "$TMP/recap.md" | grep -v '^NOTIFY:' > "$OUT"
echo "wrote $OUT"
bash "$DIR/scripts/notify.sh" "$NAME ready" "${note:-Your $NAME is ready.}" "$OUT"
echo "=== $(date) $KIND recap done"
`````

<!-- mb:file path="scripts/check_updates.sh" kind="script" sha256="82dd71f371679715e6aa9f5e20371fb3ad625c5167e018157feb74fedb935885" -->
`````bash
#!/bin/bash
# Follow-up checks after the brief (UPDATE_TIMES in config/settings.sh, in TIMEZONE, wherever the Mac is).
# launchd wakes this every 15 min and the gate below runs each check time once. A quick Claude (web search only)
# looks for big news the brief doesn't have. If it finds any, it goes at the top of today's brief under
# "## Updates since this morning" (newest first) and a notification is sent. Clicking it opens the brief.
# Run by hand: bash scripts/check_updates.sh --now
set -uo pipefail
export PATH="/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:$HOME/.local/bin:$PATH"
DIR="$(cd "$(dirname "$0")/.." && pwd)"
source "$DIR/config/settings.sh"
export TZ="${TIMEZONE:-America/New_York}"
unset CONDUCTOR_ROLE CONDUCTOR_NAME CONDUCTOR_RANK CONDUCTOR_WORKER CLAUDE_PID CLAUDECODE CLAUDE_CODE_SESSION_ID   # started from a Claude session: run as a plain headless session
TODAY="$(date +%Y-%m-%d)"
OUT="$DIR/Morning Brief -- $TODAY.md"
STATE="$DIR/logs/last_check"
mkdir -p "$DIR/logs"

# Gate (skipped with --now): find the latest check time that has passed today. Run it once, unless it's past
# UPDATE_WINDOW_END (the Mac was asleep). Silent otherwise.
if [[ " $* " != *" --now "* ]]; then
  hm=$((10#$(date +%H%M))); end=$((10#$(echo "${UPDATE_WINDOW_END:-10:30}" | tr -d :))); due=""
  for s in ${UPDATE_TIMES:-}; do [ "$((10#$(echo "$s" | tr -d :)))" -le "$hm" ] && due="$s"; done
  [ -n "$due" ] && [ "$hm" -le "$end" ] || exit 0
  [ "$(cat "$DIR/logs/last_slot" 2>/dev/null)" = "$TODAY $due" ] && exit 0
  echo "$TODAY $due" > "$DIR/logs/last_slot"
fi
exec >> "$DIR/logs/updates.log" 2>&1
echo "=== $(date) check"
[ -s "$OUT" ] || { echo "no brief yet, skipping"; exit 0; }
pgrep -f "$DIR/scripts/run_brief.sh" >/dev/null && { echo "brief still running, skipping"; exit 0; }
LOCK="$DIR/logs/.check.lock"
mkdir "$LOCK" 2>/dev/null || { echo "another check is running, skipping"; exit 0; }
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP" "$LOCK"' EXIT

last="when the brief was written this morning"
[ -s "$STATE" ] && [ "$(cut -d'|' -f1 "$STATE")" = "$TODAY" ] && last="$(cut -d'|' -f2 "$STATE")"
"$PYTHON" "$DIR/scripts/build_prompt.py" update "$DIR" "$OUT" "$last" > "$TMP/prompt.md"
stamp="$(date '+%-I:%M %p')"

# SAFEGUARD: web search and web fetch only, same as the brief.
cd "$TMP" || exit 1
claude -p --model "$UPDATE_MODEL" --tools "WebSearch,WebFetch" --allowedTools "WebSearch,WebFetch" \
    --disallowedTools "Bash,Edit,Write,NotebookEdit,Read" --strict-mcp-config \
    < "$TMP/prompt.md" > "$TMP/upd.md" 2> "$TMP/claude.err" &
pid=$!
( sleep 900; if ps -p "$pid" -o command= | grep -q claude; then kill "$pid"; fi ) 2>/dev/null & watchdog=$!
wait "$pid"; status=$?
kill "$watchdog" 2>/dev/null; wait "$watchdog" 2>/dev/null
[ "$status" -eq 0 ] || { echo "claude failed (status $status): $(head -c 300 "$TMP/claude.err")"; exit 1; }
echo "$TODAY|$stamp" > "$STATE"

if grep -q "^NO_UPDATE" "$TMP/upd.md" || ! grep -q "^- " "$TMP/upd.md"; then echo "no update"; exit 0; fi
note="$(grep '^NOTIFY:' "$TMP/upd.md" | tail -1 | sed 's/^NOTIFY: *//' | cut -c1-140)"
awk '/^- /{f=1} f && (/^- / || /^  /)' "$TMP/upd.md" > "$TMP/bullets.md"
"$PYTHON" - "$OUT" "$TMP/bullets.md" "$stamp" <<'PY'
import sys
path, bullets, stamp = sys.argv[1:4]
t = open(path, encoding='utf-8').read()
block = f"### {stamp}\n\n{open(bullets, encoding='utf-8').read().strip()}\n\n"
H = "## Updates since this morning\n\n"
if H in t:
    t = t.replace(H, H + block, 1)
else:
    first, _, rest = t.partition("\n")
    t = f"{first}\n\n{H}{block}{rest.lstrip(chr(10))}"
open(path, 'w', encoding='utf-8').write(t)
PY
echo "added update at $stamp: $note"
bash "$DIR/scripts/notify.sh" "Morning Brief update · $stamp" "${note:-Something new came up.}" "$OUT"
`````

<!-- mb:file path="scripts/build_prompt.py" kind="script" sha256="3e6d592ed949cdd275a8151979657f477c93a85969a37238ef9099d03049adcf" -->
`````python
"""Fills config/brief_prompt.md (or config/update_prompt.md) and prints the finished prompt.
Usage:
  python3 build_prompt.py brief  <folder> <calendar.tsv> <reminders.tsv> <assignments.txt>
  python3 build_prompt.py recap  <folder> <weekly|monthly> <calendar.tsv> <reminders.tsv>
  python3 build_prompt.py update <folder> <brief.md> "<last check>"
"""
import sys, os, re, glob, datetime

mode, folder = sys.argv[1], sys.argv[2]
read = lambda p: open(p, encoding='utf-8').read().strip() if os.path.exists(p) else ''
cfg = lambda name: read(os.path.join(folder, 'config', name))
today = datetime.date.today()

def settings():
    s = {}
    for line in cfg('settings.sh').splitlines():
        m = re.match(r'\s*([A-Z_]+)="?([^"#]*)"?', line)
        if m: s[m.group(1)] = m.group(2).strip()
    return s

coverage = [l.split(None, 1) for l in cfg('coverage.txt').splitlines() if l.strip() and not l.startswith('#')]
cov_txt = ', '.join(f'{c[0]} ({c[1]})' if len(c) > 1 else c[0] for c in coverage) or '(none listed)'
profile = cfg('profile.md') or '(no profile filled in yet)'

def all_briefs():
    out = []
    for p in glob.glob(f'{folder}/Morning Brief -- *.md') + glob.glob(f'{folder}/Brief Archives/**/*.md', recursive=True):
        m = re.search(r'\d{4}-\d{2}-\d{2}', os.path.basename(p))
        if m and '(' not in os.path.basename(p): out.append((m.group(0), p))
    return sorted(out)

if mode == 'brief':
    cal, rem, asg = sys.argv[3:6]
    s = settings()
    earlier = [p for d, p in all_briefs() if d < today.isoformat()]
    prev = ''
    if earlier:
        m = re.search(r'\*\*TL;DR\*\*(.*?)(?=\n## )', read(earlier[-1]), re.S)
        prev = m.group(1).strip() if m else ''
    fill = {'TODAY': today.isoformat(), 'WEEKDAY': today.strftime('%A'), 'TODAY_LONG': today.strftime('%A, %B %-d, %Y'),
            'PROFILE': profile, 'COVERAGE': cov_txt, 'CALENDAR_DAYS': s.get('CALENDAR_DAYS', '7'),
            'CALENDAR': read(cal) or '(no events)', 'REMINDERS': read(rem) or '(none)', 'ASSIGNMENTS': read(asg) or '(none)',
            'PREV_TLDR': prev or '(no earlier brief)'}
    out = cfg('brief_prompt.md')
elif mode == 'recap':
    kind, cal, rem = sys.argv[3:6]
    if kind == 'weekly':   # the 7 days ending today
        start, end = today - datetime.timedelta(days=6), today
        fill = {'KIND_NAME': 'Weekly Recap', 'TITLE': f"Weekly Recap — Week of {start:%b %-d}–{end:%b %-d, %Y}",
                'PERIOD_LONG': f"the week of {start:%b %-d}–{end:%b %-d, %Y}", 'PERIOD_WORD': 'this week', 'PERIOD_NOUN': 'week',
                'PERIOD_MOVE': 'weekly', 'TLDR_COUNT': '3–5', 'STORY_COUNT': '3–5', 'AHEAD_TITLE': 'Next week',
                'AHEAD_SPEC': "A short day-by-day look at next week, then the 3–6 things worth preparing for, most urgent first."}
    else:                  # the previous calendar month
        end = today.replace(day=1) - datetime.timedelta(days=1); start = end.replace(day=1)
        fill = {'KIND_NAME': 'Monthly Recap', 'TITLE': f"Monthly Recap — {start:%B %Y}", 'PERIOD_LONG': f"{start:%B %Y}",
                'PERIOD_WORD': 'this month', 'PERIOD_NOUN': 'month', 'PERIOD_MOVE': 'monthly', 'TLDR_COUNT': '4–6',
                'STORY_COUNT': '5–8', 'AHEAD_TITLE': 'The month ahead',
                'AHEAD_SPEC': "The key dates in the next 30 days in date order, then the 3–6 things most worth preparing for."}
    briefs = []
    for d, p in all_briefs():
        dd = datetime.date.fromisoformat(d)
        if start <= dd <= end:
            body = read(p).split('\n## Sources')[0]
            briefs.append((dd, body))
    # Keep the prompt a sensible size: past ~200k characters, the oldest briefs drop to their TL;DR.
    total = sum(len(b) for _, b in briefs)
    for i, (dd, b) in enumerate(briefs):
        if total <= 200_000: break
        m = re.search(r'\*\*TL;DR\*\*.*?(?=\n## )', b, re.S); short = m.group(0) if m else b[:800]
        total -= len(b) - len(short); briefs[i] = (dd, short)
    fill.update({'TODAY_LONG': today.strftime('%A, %B %-d, %Y'), 'PROFILE': profile, 'COVERAGE': cov_txt,
                 'CALENDAR': read(cal) or '(no events)', 'REMINDERS': read(rem) or '(none)',
                 'BRIEFS': '\n\n'.join(f'===== Brief for {dd:%A %b %-d} =====\n{b}' for dd, b in briefs) or '(no daily briefs found)'})
    out = cfg('recap_prompt.md')
else:
    brief, last = sys.argv[3], sys.argv[4]
    now = datetime.datetime.now()
    fill = {'NOW': now.strftime('%-I:%M %p'), 'TODAY_LONG': now.strftime('%A, %B %-d, %Y'), 'LAST_CHECK': last,
            'PROFILE': profile, 'COVERAGE': cov_txt, 'BRIEF': read(brief)}
    out = cfg('update_prompt.md')
for k, v in fill.items():
    out = out.replace('{{' + k + '}}', v)
print(out)
`````

<!-- mb:file path="scripts/cal_events.swift" kind="script" sha256="275f249a53bf619af465ec4439b477b3a9fae49faea7f03c73648b06fab8861f" -->
`````swift
// Prints Mac Calendar events from today through N days ahead (default 7) as tab-separated lines:
// date, start, end, calendar, title, location, notes(first 150 chars). Expands recurring events.
import EventKit
import Foundation

let days = CommandLine.arguments.count > 1 ? Int(CommandLine.arguments[1]) ?? 7 : 7
let store = EKEventStore()
let sem = DispatchSemaphore(value: 0)
var granted = false
if #available(macOS 14.0, *) {
    store.requestFullAccessToEvents { ok, _ in granted = ok; sem.signal() }
} else {
    store.requestAccess(to: .event) { ok, _ in granted = ok; sem.signal() }
}
sem.wait()
guard granted else { print("CALENDAR_ACCESS_DENIED"); exit(2) }

let cal = Calendar.current
let start = cal.startOfDay(for: Date())
let end = cal.date(byAdding: .day, value: days + 1, to: start)!
let skip: Set<String> = ["Siri Suggestions", "Birthdays"]
let cals = store.calendars(for: .event).filter { !skip.contains($0.title) }
// Sort so that, at the same start time, Google/iCloud copies come before Exchange (Outlook) copies.
let events = store.events(matching: store.predicateForEvents(withStart: start, end: end, calendars: cals))
    .sorted { a, b in
        if a.startDate != b.startDate { return a.startDate < b.startDate }
        return (a.calendar.source.sourceType == .exchange ? 1 : 0) < (b.calendar.source.sourceType == .exchange ? 1 : 0)
    }

let d = DateFormatter(); d.dateFormat = "EEE yyyy-MM-dd"
let t = DateFormatter(); t.dateFormat = "h:mm a"
var seen = Set<String>()
var timedKept: [EKEvent] = []
for e in events {
    let key = "\(e.title ?? "")|\(e.startDate!)"
    if seen.contains(key) { continue }; seen.insert(key)   // same event on two synced calendars
    // Same meeting on two accounts under different names (e.g. a Google invite and an Outlook invite
    // with different titles): same start AND end, different account -> keep the first (non-Exchange) copy.
    if !e.isAllDay {
        if timedKept.contains(where: { $0.startDate == e.startDate && $0.endDate == e.endDate
                                       && $0.calendar.source.sourceIdentifier != e.calendar.source.sourceIdentifier }) { continue }
        timedKept.append(e)
    }
    let s = e.isAllDay ? "all-day" : t.string(from: e.startDate)
    let f = e.isAllDay ? "" : t.string(from: e.endDate)
    let notes = (e.notes ?? "").replacingOccurrences(of: "\n", with: " ").prefix(150)
    let fields = [d.string(from: e.startDate), s, f, e.calendar.title, e.title ?? "", e.location ?? "", String(notes)]
    print(fields.map { $0.replacingOccurrences(of: "\t", with: " ") }.joined(separator: "\t"))
}
`````

<!-- mb:file path="scripts/reminders.swift" kind="script" sha256="a3043b46af85242f580bb6690459fc49e17d2305294e6be99992cdc6e849bd71" -->
`````swift
// Prints incomplete Reminders due within N days (default 14), plus overdue ones, tab-separated:
// due date, list, title, notes(first 150 chars). Reminders with no due date are skipped.
import EventKit
import Foundation
let days = CommandLine.arguments.count > 1 ? Int(CommandLine.arguments[1]) ?? 14 : 14
let store = EKEventStore()
let sem = DispatchSemaphore(value: 0)
var granted = false
if #available(macOS 14.0, *) { store.requestFullAccessToReminders { ok, _ in granted = ok; sem.signal() } }
else { store.requestAccess(to: .reminder) { ok, _ in granted = ok; sem.signal() } }
sem.wait()
guard granted else { print("REMINDERS_ACCESS_DENIED"); exit(2) }
let end = Calendar.current.date(byAdding: .day, value: days, to: Date())!
let pred = store.predicateForIncompleteReminders(withDueDateStarting: nil, ending: end, calendars: nil)
var out: [EKReminder] = []
store.fetchReminders(matching: pred) { r in out = r ?? []; sem.signal() }
sem.wait()
let f = DateFormatter(); f.dateFormat = "EEE yyyy-MM-dd h:mm a"
for r in out.sorted(by: { ($0.dueDateComponents?.date ?? .distantPast) < ($1.dueDateComponents?.date ?? .distantPast) }) {
    guard let due = r.dueDateComponents.flatMap({ Calendar.current.date(from: $0) }) else { continue }
    let notes = (r.notes ?? "").replacingOccurrences(of: "\n", with: " ").prefix(150)
    print([f.string(from: due), r.calendar.title, r.title ?? "", String(notes)].joined(separator: "\t"))
}
`````

<!-- mb:file path="scripts/assignments.py" kind="script" sha256="47411cbf7905e6fed244e62f76290bfa6bc2835fb01c29b19b817d001978dba1" -->
`````python
"""Optional: reads a Canvas (or any) .ics feed URL from config/assignment_feed_url.txt and prints items due
in the next 14 days. The URL is a private link, so it stays in this local folder only. Usage: python -I assignments.py <url file>"""
import sys, os, re, urllib.request, datetime
p = sys.argv[1]
if not os.path.exists(p): sys.exit(0)
url = open(p).read().strip()
if not url: sys.exit(0)
try:
    ics = urllib.request.urlopen(url.replace('webcal://', 'https://'), timeout=30).read().decode('utf-8', 'replace')
except Exception as e:
    print(f'(assignment feed failed: {type(e).__name__})'); sys.exit(0)
ics = re.sub(r'\r?\n[ \t]', '', ics)  # unfold long lines
today = datetime.date.today(); end = today + datetime.timedelta(days=14)
rows = []
for ev in re.findall(r'BEGIN:VEVENT(.*?)END:VEVENT', ics, re.S):
    m = re.search(r'^DTSTART[^:]*:(\d{8})(?:T(\d{6})(Z?))?', ev, re.M)
    s = re.search(r'^SUMMARY[^:]*:(.*)$', ev, re.M)
    if not (m and s): continue
    if m.group(2):
        dt = datetime.datetime.strptime(m.group(1) + m.group(2), '%Y%m%d%H%M%S')
        if m.group(3): dt = dt.replace(tzinfo=datetime.timezone.utc).astimezone().replace(tzinfo=None)  # UTC to local
        label = f'{dt:%a %Y-%m-%d %-I:%M %p}'; d = dt.date()
    else:
        d = datetime.datetime.strptime(m.group(1), '%Y%m%d').date(); label = f'{d:%a %Y-%m-%d} (all day)'
    if today <= d <= end:
        rows.append((d, label, s.group(1).strip().replace('\\,', ',')))
for d, label, s in sorted(rows): print(f'{label}\t{s}')
`````

<!-- mb:file path="scripts/notify.sh" kind="script" sha256="2c86d48f3873ce952d7966dd58422fbca3341af69deb8350f674bb18a54df89e" -->
`````bash
#!/bin/bash
# Sends a notification through Brief Notifier.app. Clicking it opens the file in OPEN_WITH (config/settings.sh).
# Usage: notify.sh "<title>" "<message>" ["<file to open on click>"]
DIR="$(cd "$(dirname "$0")/.." && pwd)"
source "$DIR/config/settings.sh"
APP="$HOME/Applications/Brief Notifier.app"
url="$("$PYTHON" -c 'import sys, urllib.parse as u; print("briefnotifier://notify?" + u.urlencode({"title": sys.argv[1], "body": sys.argv[2], "file": sys.argv[3], "app": sys.argv[4]}, quote_via=u.quote))' "$1" "$2" "${3:-}" "${OPEN_WITH:-}" 2>/dev/null)"
if [ -d "$APP" ] && [ -n "$url" ] && open -g -a "$APP" "$url"; then exit 0; fi
# Fallback if the notifier isn't built (clicking this one won't open the brief).
t="$(printf '%s' "$1" | tr -d '"\\')"; m="$(printf '%s' "$2" | tr -d '"\\')"
osascript -e "display notification \"$m\" with title \"$t\" sound name \"Glass\""
`````

<!-- mb:file path="notifier/BriefNotifier.swift" kind="script" sha256="496cc31b952758ce707b82ae5ed941ab92f5f6aed98ea088333bcb6c6b0aedcf" -->
`````swift
// Brief Notifier.app: shows the Morning Brief's notifications and opens the brief when one is clicked.
// Scripts call: open -g -a "~/Applications/Brief Notifier.app" "briefnotifier://notify?title=..&body=..&file=..&app=.."
// If macOS notifications are off for the app, it shows its own banner in the top-right corner instead
// (it stays until clicked or closed). It reads nothing and writes nothing except opening the file you click.
// Built by scripts/install.sh.
import Cocoa
import UserNotifications

final class Notifier: NSObject, NSApplicationDelegate, UNUserNotificationCenterDelegate {
    var openedByURL = false
    var banners: [NSPanel] = []

    func applicationWillFinishLaunching(_ n: Notification) {
        UNUserNotificationCenter.current().delegate = self
        NSAppleEventManager.shared().setEventHandler(self, andSelector: #selector(handleURL(_:reply:)),
            forEventClass: AEEventClass(kInternetEventClass), andEventID: AEEventID(kAEGetURL))
    }

    func applicationDidFinishLaunching(_ n: Notification) {
        UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound]) { _, _ in }
        // Opened from Finder or Spotlight: open the last brief it notified about.
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
            if !self.openedByURL, let f = UserDefaults.standard.string(forKey: "lastFile") {
                self.open(file: f, app: UserDefaults.standard.string(forKey: "openWith") ?? "")
            }
        }
    }

    @objc func handleURL(_ e: NSAppleEventDescriptor, reply: NSAppleEventDescriptor) {
        openedByURL = true
        guard let s = e.paramDescriptor(forKeyword: keyDirectObject)?.stringValue, let u = URLComponents(string: s) else { return }
        var q: [String: String] = [:]
        for i in u.queryItems ?? [] { q[i.name] = i.value ?? "" }
        let file = q["file"] ?? "", app = q["app"] ?? ""
        if !file.isEmpty { UserDefaults.standard.set(file, forKey: "lastFile") }
        UserDefaults.standard.set(app, forKey: "openWith")
        if u.host == "notify" { post(title: q["title"] ?? "Morning Brief", body: q["body"] ?? "", file: file, app: app) }
        else if !file.isEmpty { open(file: file, app: app) }
    }

    func post(title: String, body: String, file: String, app: String) {
        let c = UNMutableNotificationContent()
        c.title = title; c.body = body; c.sound = UNNotificationSound(named: UNNotificationSoundName("Glass"))
        c.userInfo = ["file": file, "app": app]
        let center = UNUserNotificationCenter.current()
        center.getNotificationSettings { s in
            let allowed = s.authorizationStatus == .authorized || s.authorizationStatus == .provisional
            center.add(UNNotificationRequest(identifier: UUID().uuidString, content: c, trigger: nil)) { err in
                if err != nil || !allowed { DispatchQueue.main.async { self.banner(title: title, body: body, file: file, app: app) } }
            }
        }
    }

    func userNotificationCenter(_ c: UNUserNotificationCenter, willPresent n: UNNotification,
                                withCompletionHandler done: @escaping (UNNotificationPresentationOptions) -> Void) { done([.banner, .list, .sound]) }

    func userNotificationCenter(_ c: UNUserNotificationCenter, didReceive r: UNNotificationResponse, withCompletionHandler done: @escaping () -> Void) {
        let info = r.notification.request.content.userInfo
        openedByURL = true
        open(file: info["file"] as? String ?? "", app: info["app"] as? String ?? "")
        done()
    }

    // Opens the file in the chosen app (e.g. Visual Studio Code), or the default app if that fails.
    func open(file: String, app: String) {
        guard !file.isEmpty else { return }
        let url = URL(fileURLWithPath: file)
        let byName = ["/Applications", NSHomeDirectory() + "/Applications"].map { URL(fileURLWithPath: "\($0)/\(app).app") }
            .first { FileManager.default.fileExists(atPath: $0.path) }
        if !app.isEmpty, let appURL = NSWorkspace.shared.urlForApplication(withBundleIdentifier: app) ?? byName {
            NSWorkspace.shared.open([url], withApplicationAt: appURL, configuration: NSWorkspace.OpenConfiguration()) { _, err in
                if err != nil { NSWorkspace.shared.open(url) }
            }
        } else {
            NSWorkspace.shared.open(url)
        }
    }

    // In-app banner, used when macOS notifications are turned off for this app.
    func banner(title: String, body: String, file: String, app: String) {
        let w: CGFloat = 360, h: CGFloat = 78
        let p = NSPanel(contentRect: NSRect(x: 0, y: 0, width: w, height: h), styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
        p.level = .statusBar; p.isOpaque = false; p.backgroundColor = .clear; p.hasShadow = true
        p.collectionBehavior = [.canJoinAllSpaces, .stationary]
        let fx = NSVisualEffectView(frame: NSRect(x: 0, y: 0, width: w, height: h))
        fx.material = .popover; fx.state = .active; fx.blendingMode = .behindWindow
        fx.wantsLayer = true; fx.layer?.cornerRadius = 16; fx.layer?.masksToBounds = true
        let icon = NSImageView(frame: NSRect(x: 14, y: (h - 36) / 2, width: 36, height: 36))
        icon.image = NSImage(systemSymbolName: "newspaper.fill", accessibilityDescription: nil)
        icon.symbolConfiguration = .init(pointSize: 26, weight: .regular); icon.contentTintColor = .controlAccentColor
        let t = NSTextField(labelWithString: title); t.font = .boldSystemFont(ofSize: 13)
        t.frame = NSRect(x: 60, y: h - 32, width: w - 96, height: 18); t.lineBreakMode = .byTruncatingTail
        let b = NSTextField(wrappingLabelWithString: body); b.font = .systemFont(ofSize: 12.5); b.textColor = .secondaryLabelColor
        b.frame = NSRect(x: 60, y: 8, width: w - 76, height: h - 42); b.maximumNumberOfLines = 2; b.lineBreakMode = .byTruncatingTail
        let close = NSButton(title: "✕", target: self, action: #selector(closeBanner(_:)))
        close.isBordered = false; close.font = .systemFont(ofSize: 11); close.contentTintColor = .tertiaryLabelColor
        close.frame = NSRect(x: w - 30, y: h - 28, width: 20, height: 20)
        let click = Click(frame: fx.bounds) { [weak self, weak p] in
            if let p { self?.dismiss(p) }
            self?.open(file: file, app: app)
        }
        [icon, t, b, click, close].forEach { fx.addSubview($0) }
        p.contentView = fx
        banners.append(p); layout(); p.orderFrontRegardless()
        NSSound(named: "Glass")?.play()
    }
    func layout() {
        guard let s = NSScreen.main?.visibleFrame else { return }
        var y = s.maxY - 12
        for p in banners { y -= p.frame.height; p.setFrameOrigin(NSPoint(x: s.maxX - p.frame.width - 14, y: y)); y -= 10 }
    }
    func dismiss(_ p: NSPanel) { p.orderOut(nil); banners.removeAll { $0 === p }; layout() }
    @objc func closeBanner(_ s: NSButton) { if let p = s.window as? NSPanel { dismiss(p) } }
}

final class Click: NSView {
    let action: () -> Void
    init(frame: NSRect, action: @escaping () -> Void) { self.action = action; super.init(frame: frame) }
    required init?(coder: NSCoder) { fatalError() }
    override func mouseDown(with e: NSEvent) { action() }
    override func resetCursorRects() { addCursorRect(bounds, cursor: .pointingHand) }
}

let app = NSApplication.shared
let delegate = Notifier()
app.delegate = delegate
app.setActivationPolicy(.accessory)
app.run()
`````

<!-- mb:file path="scripts/install.sh" kind="script" sha256="dc6d898c9ee33472006d920d8ca491a0faa6f53f4455d1edddcf87d6a3162e8b" -->
`````bash
#!/bin/bash
# Sets up Morning Brief on this Mac: checks requirements, compiles the calendar/reminder readers, builds
# Brief Notifier.app (in ~/Applications), and schedules the brief + follow-up checks with launchd.
# Run again after changing times or the time zone in config/settings.sh. Options: --no-schedule (skip launchd).
set -euo pipefail
DIR="$(cd "$(dirname "$0")/.." && pwd)"
source "$DIR/config/settings.sh"
NOTIFIER_DIR="${NOTIFIER_DIR:-$HOME/Applications}"
ok() { echo "  ✓ $1"; }; bad() { echo "  ✗ $1"; FAIL=1; }; FAIL=0
echo "Checking this Mac:"
case "$DIR" in "$HOME/Desktop"*|"$HOME/Documents"*|"$HOME/Downloads"*)
  bad "This folder is inside Desktop, Documents or Downloads. macOS blocks scheduled jobs there. Move it (e.g. to ~/Morning Brief) and rerun." ;;
  *) ok "folder location ($DIR)" ;; esac
command -v claude >/dev/null && ok "Claude Code (claude)" || bad "Claude Code not found. Install it, sign in, then rerun."
command -v "$PYTHON" >/dev/null && ok "Python ($PYTHON)" || bad "Python not found. Run: xcode-select --install"
command -v swiftc >/dev/null && ok "Swift compiler" || bad "Swift not found. Run: xcode-select --install"
TIMEZONE="${TIMEZONE:-America/New_York}"
[ -e "/usr/share/zoneinfo/$TIMEZONE" ] && ok "time zone $TIMEZONE (now $(TZ="$TIMEZONE" date '+%-I:%M %p %Z') there)" \
  || bad "Unknown time zone \"$TIMEZONE\" in config/settings.sh. Use a name like America/New_York or America/Los_Angeles."
[ "$FAIL" = 0 ] || { echo "Fix the items above, then run: bash scripts/install.sh"; exit 1; }

ARCH="$(uname -m)-apple-macos13.0"   # -target is needed: newer swiftc defaults can build apps that won't open
echo "Building:"
swiftc -O -target "$ARCH" "$DIR/scripts/cal_events.swift" -o "$DIR/scripts/cal_events" && ok "calendar reader"
swiftc -O -target "$ARCH" "$DIR/scripts/reminders.swift" -o "$DIR/scripts/reminders" && ok "reminders reader"
APP="$NOTIFIER_DIR/Brief Notifier.app"
mkdir -p "$APP/Contents/MacOS"
swiftc -O -target "$ARCH" "$DIR/notifier/BriefNotifier.swift" -framework Cocoa -framework UserNotifications -o "$APP/Contents/MacOS/BriefNotifier"
cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Brief Notifier</string>
  <key>CFBundleIdentifier</key><string>local.morning-brief.notifier</string>
  <key>CFBundleExecutable</key><string>BriefNotifier</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>LSMinimumSystemVersion</key><string>13.0</string>
  <key>LSUIElement</key><true/>
  <key>CFBundleURLTypes</key><array><dict>
    <key>CFBundleURLName</key><string>Brief Notifier</string>
    <key>CFBundleURLSchemes</key><array><string>briefnotifier</string></array>
  </dict></array>
</dict></plist>
PLIST
codesign --force -s - "$APP" >/dev/null 2>&1 || true
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$APP" 2>/dev/null || true
ok "Brief Notifier.app ($APP)"
chmod +x "$DIR"/scripts/*.sh

if [[ " $* " != *" --no-schedule "* ]]; then
  echo "Scheduling:"
  LA="$HOME/Library/LaunchAgents"; mkdir -p "$LA" "$DIR/logs"
  # launchd only knows the Mac's local clock, so both jobs wake every 15 min and the scripts decide using
  # TIMEZONE (config/settings.sh). The brief and checks keep their times even when the Mac changes time zone.
  write_job() {  # label, script, extra argument
    cat > "$LA/$1.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$1</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$DIR/scripts/$2</string>$3</array>
  <key>StartCalendarInterval</key><array>
    <dict><key>Minute</key><integer>0</integer></dict>
    <dict><key>Minute</key><integer>15</integer></dict>
    <dict><key>Minute</key><integer>30</integer></dict>
    <dict><key>Minute</key><integer>45</integer></dict>
  </array>
  <key>StandardOutPath</key><string>$DIR/logs/launchd.log</string>
  <key>StandardErrorPath</key><string>$DIR/logs/launchd.log</string>
</dict></plist>
EOF
    launchctl bootout "gui/$(id -u)/$1" 2>/dev/null || true
    launchctl bootstrap "gui/$(id -u)" "$LA/$1.plist"
  }
  write_job "$LABEL_PREFIX" run_brief.sh "<string>--scheduled</string>"
  ok "brief daily at $BRIEF_TIME ($TIMEZONE)"
  if [ -n "${WEEKLY_RECAP_TIME:-}${MONTHLY_RECAP_TIME:-}" ]; then
    write_job "$LABEL_PREFIX-recaps" run_recap.sh "<string>--scheduled</string>"
    days=(x Monday Tuesday Wednesday Thursday Friday Saturday Sunday)
    [ -n "${WEEKLY_RECAP_TIME:-}" ] && [ -n "${WEEKLY_RECAP_DAY:-}" ] && ok "Weekly Recap ${days[$WEEKLY_RECAP_DAY]}s at $WEEKLY_RECAP_TIME"
    [ -n "${MONTHLY_RECAP_TIME:-}" ] && ok "Monthly Recap on the 1st at $MONTHLY_RECAP_TIME"
  else launchctl bootout "gui/$(id -u)/$LABEL_PREFIX-recaps" 2>/dev/null || true; rm -f "$LA/$LABEL_PREFIX-recaps.plist"; ok "recaps off"; fi
  if [ -n "$UPDATE_TIMES" ]; then write_job "$LABEL_PREFIX-updates" check_updates.sh "" && ok "follow-up checks at $UPDATE_TIMES ($TIMEZONE)"
  else launchctl bootout "gui/$(id -u)/$LABEL_PREFIX-updates" 2>/dev/null || true; rm -f "$LA/$LABEL_PREFIX-updates.plist"; ok "follow-up checks off"; fi
fi

echo "Permissions (one-time):"
"$DIR/scripts/cal_events" 1 >/dev/null 2>&1 && ok "calendar readable (click Allow if macOS asked)" || echo "  ! allow Calendar access when asked, or in System Settings > Privacy & Security > Calendars"
"$DIR/scripts/reminders" 1 >/dev/null 2>&1 || true
echo "Done. Test it now with: bash scripts/run_brief.sh --force"
echo "Notifications: the first one asks to allow 'Brief Notifier'. If you skip that, it shows its own banner instead."
`````

<!-- mb:file path="scripts/uninstall.sh" kind="script" sha256="d6d217a6a0c619a3a329679a2a0b55b3e069cee6f1442b8bf4a600f08081eb95" -->
`````bash
#!/bin/bash
# Stops the scheduled brief, recaps and follow-up checks. Leaves your briefs, config and the notifier app in place.
DIR="$(cd "$(dirname "$0")/.." && pwd)"
source "$DIR/config/settings.sh"
for l in "$LABEL_PREFIX" "$LABEL_PREFIX-updates" "$LABEL_PREFIX-recaps"; do
  launchctl bootout "gui/$(id -u)/$l" 2>/dev/null && echo "stopped $l"
  rm -f "$HOME/Library/LaunchAgents/$l.plist"
done
echo "To remove the notifier too: rm -rf \"$HOME/Applications/Brief Notifier.app\""
`````
