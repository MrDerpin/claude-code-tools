# Next Event

**Version: 1.0** (built 2026-12-01). One file that sets up a menu bar app showing your current or next calendar event.

## What it does (plain English)
A small item at the top of your Mac's screen tells you what's next on your calendar: "▌Standup · in 12m", or "▌Standup · 23m left" while you're in it. The colored bar matches the event's calendar color (dotted if you haven't accepted yet). Click it for the rest of today, tomorrow and the day after, with a one-click **Join meeting** for Zoom, Google Meet, Teams and Webex links.

It reads whatever calendars are in Apple Calendar (iCloud, Google, Outlook/Exchange), merges duplicates when the same meeting is on two accounts, and skips all-day and declined events. It only reads your calendar. It never changes anything.

## Set it up (one time)
1. Make a folder for it, e.g. `~/Next Event`. Not inside Desktop, Documents or Downloads.
2. Put this file (`Next Event.md`) in that folder.
3. Open Claude Code in that folder and say: **"Set up Next Event from Next Event.md."**
4. Allow calendar access when macOS asks.

## Things you can say after that (in Claude Code, in that folder)
- "Hide my Holidays calendar from Next Event."
- "Show events up to 24 hours ahead instead of 12."
- "Make titles longer in the menu bar."
- "Start Next Event when I log in."
- "Update Next Event" after you drop a newer `Next Event.md` into the folder.

## What a computer needs
- A Mac on macOS 13 or newer, with your calendars added to Apple Calendar (System Settings → Internet Accounts).
- Claude Code, and the Swift compiler (`xcode-select --install`).

---

## For Claude: install or update
**Install** (folder has `Next Event.md` and no `NextEvent.swift` yet):
1. Check the folder isn't inside `~/Desktop`, `~/Documents` or `~/Downloads`. If it is, ask the user to move it first.
2. Copy the embedded file `tk_install.py` (the first block under "Embedded files") into `tk_install.py` exactly, then run `python3 tk_install.py "Next Event.md"`.
3. Check `swiftc` exists (`xcode-select -p`). If not, give the user `xcode-select --install` and wait.
4. Ask which calendars (if any) to hide, e.g. holidays or a shared family calendar. You can list the names with `osascript -e 'tell application "Calendar" to get name of calendars'`. Put them in `config/hidden_calendars.txt`, one per line, exactly as shown.
5. Run `bash build.sh`. It builds `/Applications/Claude Apps/Next Event.app` and starts it. Tell the user to allow calendar access when macOS asks.
6. Ask if they want it to start at login. Only if they say yes: System Settings → General → Login Items → + → `/Applications/Claude Apps/Next Event.app`, or ask permission to add it with `osascript -e 'tell application "System Events" to make login item at end with properties {path:"/Applications/Claude Apps/Next Event.app", hidden:false}'`.
7. From then on, follow `CLAUDE.md` in the folder.

**Update** (a newer `Next Event.md` is in the folder): run `python3 tk_install.py "Next Event.md"`, then `bash build.sh`. `config/hidden_calendars.txt` is kept. Tell the user what changed, using the Changelog.

## Files
| File | What it does |
|---|---|
| `NextEvent.swift` | The app (one file) |
| `build.sh` | Builds and restarts the app |
| `config/hidden_calendars.txt` | Calendars to ignore (yours, never overwritten) |
| `CLAUDE.md` | Rules for Claude in this folder |
| `tk_install.py` | Unpacks this file |

## Changelog
- (first version)

## Embedded files
Each file below is one block. Don't edit them here. Edit the installed copies, or get a newer version of this file.

<!-- tk:file path="tk_install.py" kind="script" sha256="265dc71f85a7354b3085abd9593a86834b944dbb833846f06247a5ba157fca35" -->
`````python
"""Unpacks a Claude Toolkit single-file tool into a folder.
Usage: python3 tk_install.py "<path to Tool.md>" [<target folder>]
- Writes every embedded file into the target folder (default: the folder the .md is in).
- Your files (kind="user") are only written if they don't exist yet. They're never overwritten.
- Changed tool files are backed up to .backup/<timestamp>/ before being replaced.
- Checks each file against its sha256 so a damaged copy is caught.
"""
import sys, os, re, hashlib, shutil, datetime

src = sys.argv[1]
target = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(src)))
text = open(src, encoding='utf-8').read()
F = '`' * 5
pat = re.compile(r'<!-- tk:file path="([^"]+)" kind="([^"]+)" sha256="([0-9a-f]{64})" -->\n' + F + r'[a-z]*\n(.*?)\n' + F + r'\n', re.S)
stamp = datetime.datetime.now().strftime('%Y-%m-%d_%H%M%S')
done = {'new': [], 'updated': [], 'same': [], 'kept': []}
files = pat.findall(text)
if not files:
    sys.exit('No embedded files found. Is this a Claude Toolkit tool file?')
for path, kind, sha, body in files:
    body += '\n'
    if hashlib.sha256(body.encode()).hexdigest() != sha:
        sys.exit(f'Checksum mismatch for {path}. The file is damaged. Get a fresh copy.')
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
v = re.search(r'\*\*Version: ([\d.]+)\*\*', text)
print(f'Unpacked {os.path.basename(src)} {v.group(1) if v else ""} -> {target}')
for k, label in (('new', 'added'), ('updated', 'updated (old copy in .backup/' + stamp + ')'), ('kept', 'kept yours'), ('same', 'unchanged')):
    if done[k]: print(f'  {label}: {len(done[k])}' + ('' if k == 'same' else ': ' + ', '.join(done[k])))
`````

<!-- tk:file path="NextEvent.swift" kind="script" sha256="608e1a3dd30f5a4b78e8b53cd47f3e86fb1a2ed0e86beff087719875058abc5b" -->
`````swift
// Next Event: a menu bar app that shows your current or next calendar event, like Notion Calendar's menu bar item.
//   In an event:      "Standup · 23m left"
//   Event coming up:  "Interview · in 1h 5m"   (next timed event today, or within 12 hours)
//   Nothing left:     calendar icon only
// Reads (never writes) the Mac calendar through EventKit.
// Skips all-day events, events you declined, the Siri Suggestions / Birthdays calendars, and any calendar
// listed in config/hidden_calendars.txt (copied into the app by build.sh).
// Build: bash build.sh
import Cocoa
import EventKit

// Hidden by calendar name: two built-in ones plus one name per line in config/hidden_calendars.txt (# = comment).
let skipCalendars: Set<String> = {
    var s: Set<String> = ["Siri Suggestions", "Birthdays"]
    if let p = Bundle.main.path(forResource: "hidden_calendars", ofType: "txt"), let t = try? String(contentsOfFile: p, encoding: .utf8) {
        for line in t.split(separator: "\n") {
            let name = line.trimmingCharacters(in: .whitespaces)
            if !name.isEmpty && !name.hasPrefix("#") { s.insert(name) }
        }
    }
    return s
}()
let maxTitle = 20
let lookahead: TimeInterval = 12 * 3600

final class App: NSObject, NSApplicationDelegate, NSMenuDelegate {
    let store = EKEventStore()
    var item: NSStatusItem!
    var granted = false
    var borrowedLinks: [String: URL] = [:]   // eventIdentifier -> meeting link taken from its merged duplicate
    let timeFmt: DateFormatter = { let f = DateFormatter(); f.dateFormat = "h:mm a"; return f }()

    func applicationDidFinishLaunching(_ n: Notification) {
        item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        item.button?.imagePosition = .imageLeading
        let menu = NSMenu(); menu.delegate = self; item.menu = menu
        setTitle(nil, "…")
        let done: (Bool, Error?) -> Void = { ok, _ in DispatchQueue.main.async { self.granted = ok; self.refresh() } }
        if #available(macOS 14.0, *) { store.requestFullAccessToEvents(completion: done) }
        else { store.requestAccess(to: .event, completion: done) }
        let t = Timer(timeInterval: 15, repeats: true) { _ in self.refresh() }
        RunLoop.main.add(t, forMode: .common)
        NotificationCenter.default.addObserver(forName: .EKEventStoreChanged, object: store, queue: .main) { _ in self.refresh() }
        NSWorkspace.shared.notificationCenter.addObserver(forName: NSWorkspace.didWakeNotification, object: nil, queue: .main) { _ in self.refresh() }
    }

    // Timed events in the window, minus skipped calendars, declined events, and duplicates.
    // Duplicates: same title + start (sync copies), or the same start AND end on two different accounts
    // (e.g. a meeting on both Google and Outlook under different names). The non-Exchange (Google/iCloud)
    // copy wins for name and color; if only the Outlook copy has the Zoom/Meet link, it's borrowed.
    func events(from: Date, to: Date) -> [EKEvent] {
        let cals = store.calendars(for: .event).filter { !skipCalendars.contains($0.title) }
        if cals.isEmpty { return [] }
        let all = store.events(matching: store.predicateForEvents(withStart: from, end: to, calendars: cals))
            .filter { e in
                if e.isAllDay { return false }
                if let me = e.attendees?.first(where: { $0.isCurrentUser }), me.participantStatus == .declined { return false }
                return true
            }
            .sorted { a, b in
                if a.startDate != b.startDate { return a.startDate < b.startDate }
                return (a.calendar?.source?.sourceType == .exchange ? 1 : 0) < (b.calendar?.source?.sourceType == .exchange ? 1 : 0)
            }
        var kept: [EKEvent] = []
        var seenTitles = Set<String>()
        for e in all {
            if !seenTitles.insert("\(e.title ?? "")|\(e.startDate!)").inserted { continue }
            if let twin = kept.first(where: { $0.startDate == e.startDate && $0.endDate == e.endDate
                                              && $0.calendar?.source?.sourceIdentifier != e.calendar?.source?.sourceIdentifier }) {
                if ownLink(twin) == nil, let link = ownLink(e), let id = twin.eventIdentifier { borrowedLinks[id] = link }
                continue
            }
            kept.append(e)
        }
        return kept
    }

    func refresh() {
        guard granted else { setTitle("calendar.badge.exclamationmark", "No calendar access"); return }
        let now = Date()
        let evs = events(from: now.addingTimeInterval(-86400), to: now.addingTimeInterval(lookahead))
        let current = evs.filter { $0.startDate <= now && $0.endDate > now }.min { $0.endDate < $1.endDate }
        if let e = current {
            setTitle(nil, "\(short(e.title)) · \(span(e.endDate.timeIntervalSince(now))) left", event: e)
            return
        }
        let endOfDay = Calendar.current.startOfDay(for: now).addingTimeInterval(86400)
        if let e = evs.first(where: { $0.startDate > now }), e.startDate < max(endOfDay, now.addingTimeInterval(lookahead)) {
            let wait = e.startDate.timeIntervalSince(now)
            setTitle(nil, wait < 60 ? "\(short(e.title)) · now" : "\(short(e.title)) · in \(span(wait))", event: e)
        } else {
            setTitle("calendar", "")
        }
    }

    // With an event, the title gets that calendar's color bar in front (like Notion Calendar).
    func setTitle(_ symbol: String?, _ text: String, event: EKEvent? = nil) {
        if let e = event {
            item.button?.image = bar(e)
            item.button?.title = " " + text
        } else {
            item.button?.image = symbol.flatMap { NSImage(systemSymbolName: $0, accessibilityDescription: "Calendar") }
            item.button?.title = text
        }
    }

    // Thin bar in the event's calendar color: solid if you accepted (or it's yours), dotted if you haven't.
    func bar(_ e: EKEvent) -> NSImage {
        let color = e.calendar?.color ?? .systemBlue
        let status = e.attendees?.first(where: { $0.isCurrentUser })?.participantStatus
        let dotted = status == .pending || status == .tentative || status == .unknown
        let img = NSImage(size: NSSize(width: 4, height: 15), flipped: false) { r in
            color.setFill()
            if dotted {
                var y: CGFloat = 0
                while y < r.height { NSBezierPath(roundedRect: NSRect(x: 0.5, y: y, width: 3, height: 2), xRadius: 1, yRadius: 1).fill(); y += 3.25 }
            } else {
                NSBezierPath(roundedRect: r.insetBy(dx: 0.5, dy: 0), xRadius: 1.5, yRadius: 1.5).fill()
            }
            return true
        }
        img.isTemplate = false
        return img
    }

    func header(_ text: String) -> NSMenuItem {
        let h = NSMenuItem(title: text, action: nil, keyEquivalent: ""); h.isEnabled = false; return h
    }

    func row(_ e: EKEvent) -> NSMenuItem {
        var t = (e.title ?? "Busy").trimmingCharacters(in: .whitespacesAndNewlines)
        if t.count > 55 { t = String(t.prefix(54)) + "…" }
        let r = NSMenuItem(title: "\(timeFmt.string(from: e.startDate)) · \(t)", action: #selector(openEvent(_:)), keyEquivalent: "")
        r.target = self; r.image = bar(e); r.representedObject = meetingLink(e)
        r.toolTip = "\(timeFmt.string(from: e.startDate)) – \(timeFmt.string(from: e.endDate))" + (meetingLink(e) != nil ? " · click to join" : "")
        return r
    }

    func short(_ t: String?) -> String {
        let s = (t ?? "Busy").trimmingCharacters(in: .whitespacesAndNewlines)
        return s.count > maxTitle ? String(s.prefix(maxTitle - 1)) + "…" : s
    }

    // Rounds up so "1m left" shows until the event really ends.
    func span(_ secs: TimeInterval) -> String {
        let m = Int((secs / 60).rounded(.up))
        if m < 60 { return "\(m)m" }
        return m % 60 == 0 ? "\(m / 60)h" : "\(m / 60)h \(m % 60)m"
    }

    func meetingLink(_ e: EKEvent) -> URL? {
        ownLink(e) ?? e.eventIdentifier.flatMap { borrowedLinks[$0] }
    }

    func ownLink(_ e: EKEvent) -> URL? {
        let text = [e.url?.absoluteString, e.location, e.notes].compactMap { $0 }.joined(separator: " ")
        let pattern = #"https?://[^\s<>"]*(zoom\.us|meet\.google\.com|teams\.microsoft\.com|teams\.live\.com|webex\.com)[^\s<>"]*"#
        guard let r = text.range(of: pattern, options: [.regularExpression, .caseInsensitive]) else { return nil }
        return URL(string: String(text[r]))
    }

    // The dropdown, laid out like Notion Calendar's: the current/next event up top (with Join),
    // then the rest of today, tomorrow, and the day after.
    func menuNeedsUpdate(_ menu: NSMenu) {
        menu.removeAllItems()
        refresh()
        if !granted {
            menu.addItem(withTitle: "Allow calendar access in System Settings › Privacy & Security › Calendars", action: nil, keyEquivalent: "")
            menu.addItem(.separator())
        } else {
            let now = Date()
            let today = Calendar.current.startOfDay(for: now)
            let evs = events(from: today, to: today.addingTimeInterval(3 * 86400))
            let current = evs.filter { $0.startDate <= now && $0.endDate > now }.min { $0.endDate < $1.endDate }
            let next = evs.first { $0.startDate > now }
            var top: EKEvent? = nil
            if let e = current {
                top = e
                menu.addItem(header("Now · \(span(e.endDate.timeIntervalSince(now))) left"))
            } else if let e = next, e.startDate < now.addingTimeInterval(lookahead) {
                top = e
                let m = Int((e.startDate.timeIntervalSince(now) / 60).rounded(.up))
                menu.addItem(header(m < 60 ? "Upcoming in \(m) min" : "Upcoming in \(span(e.startDate.timeIntervalSince(now)))"))
            }
            if let e = top {
                menu.addItem(row(e))
                if let url = meetingLink(e) {
                    let j = NSMenuItem(title: "Join meeting", action: #selector(openLink(_:)), keyEquivalent: "j")
                    j.target = self; j.representedObject = url
                    j.image = NSImage(systemSymbolName: "video", accessibilityDescription: "Join")
                    menu.addItem(j)
                }
            }
            let dayFmt = DateFormatter(); dayFmt.dateFormat = "EEE MMM d"
            for i in 0..<3 {
                let dayStart = Calendar.current.date(byAdding: .day, value: i, to: today)!
                let dayEnd = Calendar.current.date(byAdding: .day, value: 1, to: dayStart)!
                let day = evs.filter { $0.startDate >= dayStart && $0.startDate < dayEnd && $0.startDate > now && $0 !== top }
                if day.isEmpty { continue }
                menu.addItem(header(i == 0 ? "Today" : i == 1 ? "Tomorrow" : dayFmt.string(from: dayStart)))
                day.forEach { menu.addItem(row($0)) }
            }
            menu.addItem(.separator())
        }
        let cal = NSMenuItem(title: "Open Calendar", action: #selector(openCalendar), keyEquivalent: "1"); cal.target = self
        menu.addItem(cal)
        menu.addItem(.separator())
        menu.addItem(withTitle: "Quit Next Event", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
    }

    @objc func openLink(_ s: NSMenuItem) { if let u = s.representedObject as? URL { NSWorkspace.shared.open(u) } }
    @objc func openEvent(_ s: NSMenuItem) { if let u = s.representedObject as? URL { NSWorkspace.shared.open(u) } else { openCalendar() } }
    @objc func openCalendar() { NSWorkspace.shared.open(URL(fileURLWithPath: "/System/Applications/Calendar.app")) }
}

let app = NSApplication.shared
let delegate = App()
app.delegate = delegate
app.setActivationPolicy(.accessory)
app.run()
`````

<!-- tk:file path="build.sh" kind="script" sha256="ff9bf471f09fbe49f1f0a530d6ff4328bc92104e26e2f247d10c87afdd467a4f" -->
`````bash
#!/bin/bash
# Builds /Applications/Claude Apps/Next Event.app from NextEvent.swift, then restarts it.
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
APP="/Applications/Claude Apps/Next Event.app"
# Safeguard: this app must stay read-only on the calendar.
if grep -nE '\.(save|remove|commit)\(|saveCalendar|removeCalendar' "$DIR/NextEvent.swift"; then echo "BLOCKED: write call found"; exit 1; fi
mkdir -p "$APP/Contents/MacOS"
swiftc -O -target "$(uname -m)-apple-macos13.0" "$DIR/NextEvent.swift" -framework Cocoa -framework EventKit -o "$APP/Contents/MacOS/NextEvent"
cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key><string>Next Event</string>
  <key>CFBundleIdentifier</key><string>com.claudetoolkit.next-event</string>
  <key>CFBundleExecutable</key><string>NextEvent</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>LSUIElement</key><true/>
  <key>NSCalendarsFullAccessUsageDescription</key><string>Next Event shows your current and upcoming events in the menu bar. It only reads your calendar.</string>
  <key>NSCalendarsUsageDescription</key><string>Next Event shows your current and upcoming events in the menu bar. It only reads your calendar.</string>
</dict>
</plist>
PLIST
mkdir -p "$APP/Contents/Resources"
cp "$DIR/config/hidden_calendars.txt" "$APP/Contents/Resources/hidden_calendars.txt" 2>/dev/null || : > "$APP/Contents/Resources/hidden_calendars.txt"
codesign --force -s - "$APP" >/dev/null 2>&1 || true
pkill -x NextEvent 2>/dev/null || true
sleep 1
open "$APP"
echo "Built and started: $APP"
`````

<!-- tk:file path="CLAUDE.md" kind="rules" sha256="2e8ce744629728c98255a7e38f67597c34fc031fdef1fa37dd3debfa20e9968c" -->
`````markdown
# Next Event (menu bar app)

A menu bar app that shows your current or next calendar event, like Notion Calendar's menu bar item.

## Files
- `NextEvent.swift`: the whole app (one file).
- `build.sh`: compiles it to `/Applications/Claude Apps/Next Event.app` and restarts it. Run `bash build.sh` after any change. Keep the `-target <arch>-apple-macos13.0` flag: without it newer compilers target the current macOS only and the app may not open (error -10825).
- `config/hidden_calendars.txt`: calendars to ignore, one name per line (the user's file; build.sh copies it into the app).

## Behavior
- In an event: "▌Title · 23m left" (the soonest-ending one if several overlap). Otherwise the next timed event today or within 12 hours: "▌Title · in 9m". Otherwise just a calendar icon.
- The ▌ bar is the event's calendar color: solid if accepted (or yours), dotted if not yet accepted or tentative.
- Skips all-day events, declined events, Siri Suggestions, Birthdays, and anything in `config/hidden_calendars.txt`.
- Merges duplicates: same title + start, or the same start AND end on two different accounts (e.g. one meeting on both Google and Outlook). The Google/iCloud copy keeps its name and color; a Zoom/Meet/Teams/Webex link is borrowed from the other copy if only it has one.
- Refreshes every 15 s, when the calendar changes, and on wake.
- Dropdown: "Upcoming in N min" (or "Now · Nm left") with that event and a "Join meeting" (⌘J) row if it has a meeting link; then Today / Tomorrow / the day after (click a row to join or open Calendar); then Open Calendar (⌘1) and Quit.

## Rules
- Read-only on the calendar. build.sh refuses to build if the Swift contains a save/remove/commit call. Never remove that check.
- Start at login is opt-in: only add it if the user says yes (System Settings → General → Login Items → + → Next Event).
`````

<!-- tk:file path="config/hidden_calendars.txt" kind="user" sha256="113a0f7a6e96beb85606893f6aab5f319b4b94a686871d68126a3d3000fd9a15" -->
`````text
# Calendars Next Event should ignore, one name per line, exactly as Apple Calendar shows them.
# Siri Suggestions and Birthdays are always hidden. Run `bash build.sh` after editing.
# Examples:
# Holidays in United States
# Family
`````
