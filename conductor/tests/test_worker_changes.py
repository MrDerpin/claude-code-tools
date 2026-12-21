"""Reviewing a Worker's edits (2026-12-18): snapshots from the hook and from spawn, `conductor changes / revert /
accept`, the change count in `conductor json`, and when the copies are deleted."""
import os, time, zipfile
from helpers import ConductorTest, dead_pid


def make_docx(path, paragraphs):
    """A minimal .docx (enough for the paragraph reader)."""
    w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paragraphs)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", f'<w:document xmlns:w="{w}"><w:body>{body}</w:body></w:document>')


class Snapshots(ConductorTest):
    def setUp(self):
        super().setUp()
        self.doc = os.path.join(self.tmp, "memo.md")
        self.put(self.doc, "one\ntwo\nthree\n")
        self.make_worker("w3", status="working", session_id="s-w3")
        self.start_session("s-w3", role="worker", rank=2, worker="w3", pid=dead_pid())
        self.wid = "w3"

    def edit(self, path, sid="s-w3", tool="Edit"):
        return self.hook("PreToolUse", sid, tool_name=tool, tool_input={"file_path": path})

    def index(self, wid="w3"):
        p = self.path("snapshots", wid, "index.json")
        return self.jload(p) if os.path.exists(p) else []

    def finish(self):
        w = self.read("workers", "w3"); w.update({"status": "done", "pid": None}); self.write("workers", "w3", w)

    def test_first_edit_keeps_the_original_once(self):
        self.edit(self.doc)
        idx = self.index()
        self.assertEqual(len(idx), 1)
        e = idx[0]
        self.assertEqual((e["path"], e["existed"], e["size"]), (os.path.realpath(self.doc), True, 14))
        self.assertEqual(self.text(self.path("snapshots", "w3", e["snap"])), "one\ntwo\nthree\n")
        self.put(self.doc, "one\nTWO\nthree\n")
        self.edit(self.doc)   # a second edit keeps the first copy
        self.assertEqual(len(self.index()), 1)
        self.assertEqual(self.text(self.path("snapshots", "w3", e["snap"])), "one\ntwo\nthree\n")

    def test_only_workers_and_only_edit_tools(self):
        self.start_session("s-solo")
        self.edit(self.doc, sid="s-solo")
        self.hook("PreToolUse", "s-w3", tool_name="Read", tool_input={"file_path": self.doc})
        self.assertFalse(os.path.exists(self.path("snapshots")))

    def test_new_file_is_recorded_as_not_existing(self):
        new = os.path.join(self.tmp, "new.md")
        self.edit(new, tool="Write")
        e = self.index()[0]
        self.assertEqual((e["existed"], e["path"]), (False, os.path.realpath(new)))

    def test_refused_edit_takes_no_snapshot(self):
        self.start_session("s-main", role="main")
        self.hook("PreToolUse", "s-main", tool_name="Edit", tool_input={"file_path": self.doc})   # Bob holds the lock
        out, _ = self.edit(self.doc)
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertEqual(self.index(), [])

    def test_big_files_are_listed_but_not_copied(self):
        big = os.path.join(self.tmp, "big.bin")
        with open(big, "wb") as f: f.truncate(50 * 1024 * 1024 + 1)
        self.edit(big)
        e = self.index()[0]
        self.assertTrue(e["skipped"])
        self.assertFalse(os.path.exists(self.path("snapshots", "w3", e["snap"])))

    def test_changes_diff_count_revert_and_undo(self):
        self.edit(self.doc)
        self.put(self.doc, "one\nTWO\nthree\nfour\n")
        new = os.path.join(self.tmp, "added.md")
        self.edit(new, tool="Write"); self.put(new, "hello\n")
        rows = {w["id"]: w for w in self.cli_json("json")["workers"]}
        self.assertEqual(rows["w3"]["changes"], 2)
        ch = self.cli_json("changes", "w3", "--json")
        files = {os.path.basename(f["path"]): f for f in ch["files"]}
        self.assertIn("-two", files["memo.md"]["diff"]); self.assertIn("+TWO", files["memo.md"]["diff"])
        self.assertEqual(files["memo.md"]["kind"], "text")
        self.assertTrue(files["added.md"]["summary"].startswith("new file"))
        self.assertIn("memo.md: changed", self.cli("changes", "w3").stdout.replace(os.path.realpath(self.tmp) + "/", "").replace(self.tmp + "/", ""))
        # still running: refused without --force
        w = self.read("workers", "w3"); w["pid"] = self.live_pid(); self.write("workers", "w3", w)
        r = self.cli("revert", "w3", check=False)
        self.assertNotEqual(r.returncode, 0); self.assertIn("still running", r.stderr)
        self.finish()
        out = self.cli("revert", "w3").stdout
        self.assertIn("memo.md: put back", out); self.assertIn("added.md: deleted", out)
        self.assertEqual(self.text(self.doc), "one\ntwo\nthree\n")
        self.assertFalse(os.path.exists(new))
        self.assertEqual({w["id"]: w for w in self.cli_json("json")["workers"]}["w3"]["changes"], 0)
        self.cli("revert", "w3", "--undo")   # the Worker's versions come back
        self.assertEqual(self.text(self.doc), "one\nTWO\nthree\nfour\n")
        self.assertEqual(self.text(new), "hello\n")

    def test_revert_and_accept_one_file(self):
        other = os.path.join(self.tmp, "other.md"); self.put(other, "a\n")
        self.edit(self.doc); self.edit(other)
        self.put(self.doc, "changed\n"); self.put(other, "b\n")
        self.finish()
        self.cli("revert", "w3", "memo.md")
        self.assertEqual(self.text(self.doc), "one\ntwo\nthree\n")
        self.assertEqual(self.text(other), "b\n")
        self.assertIn("Kept w3's edits to 1", self.cli("accept", "w3", other).stdout)
        self.assertEqual([os.path.basename(e["path"]) for e in self.index()], ["memo.md"])
        self.cli("accept", "w3")
        self.assertFalse(os.path.exists(self.path("snapshots", "w3")))
        r = self.cli("changes", "w3", check=False)
        self.assertNotEqual(r.returncode, 0); self.assertIn("Nothing saved for w3", r.stderr)

    def test_unknown_file_is_refused(self):
        self.edit(self.doc)
        r = self.cli("revert", "w3", "nope.md", "--force", check=False)
        self.assertNotEqual(r.returncode, 0); self.assertIn("didn't change a file called nope.md", r.stderr)

    def test_docx_gets_a_paragraph_diff(self):
        doc = os.path.join(self.tmp, "Report.docx")
        make_docx(doc, ["Intro", "Old middle", "End"])
        self.edit(doc)
        time.sleep(0.01); make_docx(doc, ["Intro", "New middle", "End", "Extra"])
        f = self.cli_json("changes", "w3", "--json")["files"][0]
        self.assertEqual(f["kind"], "docx")
        self.assertIn("-Old middle", f["diff"]); self.assertIn("+New middle", f["diff"])
        self.assertRegex(f["summary"], r"^changed, \d+ bytes → \d+ bytes$")

    def test_binary_files_get_a_size_line(self):
        x = os.path.join(self.tmp, "model.xlsx")
        with open(x, "wb") as fh: fh.write(b"PK" + b"\0" * 4000)
        self.edit(x)
        with open(x, "wb") as fh: fh.write(b"PK" + b"\1" * 9000)
        f = self.cli_json("changes", "w3", "--json")["files"][0]
        self.assertEqual((f["kind"], f["diff"]), ("binary", ""))
        self.assertEqual(f["summary"], "changed, 4 KB → 9 KB")


class SpawnSnapshots(ConductorTest):
    def test_spawn_snapshots_its_files(self):
        a = os.path.join(self.tmp, "deck.pptx"); self.put(a, "pretend deck")
        missing = os.path.join(self.tmp, "out.md")
        self.cli("spawn", "proofread", "check it", "--files", f"{a},out.md", "--dir", self.tmp, env={"FAKE_CLAUDE_SLEEP": "20"})
        idx = self.jload(self.path("snapshots", "w1", "index.json"))
        self.assertEqual([(e["path"], e["existed"]) for e in idx],
                         [(os.path.realpath(a), True), (os.path.realpath(missing), False)])   # relative = from --dir
        # a script changes the deck (no Edit the hook could see): it still shows up
        self.put(a, "pretend deck, edited")
        self.assertEqual({w["id"]: w for w in self.cli_json("json")["workers"]}["w1"]["changes"], 1)


class Cleanup(ConductorTest):
    def setUp(self):
        super().setUp()
        self.doc = os.path.join(self.tmp, "memo.md"); self.put(self.doc, "x\n")

    def snap(self, wid, change):
        self.make_worker(wid, status="done", session_id="s-" + wid, ended_at=time.time())
        self.start_session("s-" + wid, role="worker", rank=2, worker=wid, pid=dead_pid())
        f = os.path.join(self.tmp, wid + ".md"); self.put(f, "x\n")
        self.hook("PreToolUse", "s-" + wid, tool_name="Edit", tool_input={"file_path": f})
        if change: self.put(f, "changed\n")
        w = self.read("workers", wid); w.update({"status": "done", "pid": None}); self.write("workers", wid, w)

    def test_clear_keeps_unreviewed_changes_only(self):
        self.snap("w1", change=True); self.snap("w2", change=False)
        self.cli("clear")
        self.assertTrue(os.path.isdir(self.path("snapshots", "w1")))      # still reviewable with `conductor changes w1`
        self.assertFalse(os.path.exists(self.path("snapshots", "w2")))    # nothing to review

    def test_old_snapshots_go_after_three_days_off_the_board(self):
        self.snap("w1", change=True); self.snap("w2", change=True)
        os.remove(self.path("workers", "w1.json"))
        old = time.time() - 4 * 86400
        for wid in ("w1", "w2"): os.utime(self.path("snapshots", wid, "index.json"), (old, old))
        self.cli("list")
        self.assertFalse(os.path.exists(self.path("snapshots", "w1")))
        self.assertTrue(os.path.isdir(self.path("snapshots", "w2")))      # still on the dashboard


class SnapshotSafety(Snapshots):
    """Audit fixes (2026-12-18): copy names never collide, undo never loses later edits, ambiguous names, cloud files,
    folders in --files, accept while running, and what the app reads (reviewable, review_waiting)."""

    def test_copy_names_never_repeat_after_accepting_one(self):
        a = os.path.join(self.tmp, "a", "memo.md"); b = os.path.join(self.tmp, "b", "memo.md"); c = os.path.join(self.tmp, "c", "memo.md")
        for p in (a, b, c): self.put(p, p + "\n")
        self.edit(a); self.edit(b)
        self.finish(); self.cli("accept", "w3", a)
        self.start_session("s-w3b", role="worker", rank=2, worker="w3", pid=dead_pid())   # (the old session record has ended)
        self.edit(c, sid="s-w3b")
        snaps = [e["snap"] for e in self.index()]
        self.assertEqual(len(snaps), 2); self.assertEqual(len(set(snaps)), 2)
        self.assertEqual(self.text(self.path("snapshots", "w3", self.index()[-1]["snap"])), c + "\n")
        self.assertEqual(self.text(self.path("snapshots", "w3", self.index()[0]["snap"])), b + "\n")

    def test_undo_never_loses_edits_made_after_the_revert(self):
        self.edit(self.doc); self.put(self.doc, "worker\n"); self.finish()
        self.cli("revert", "w3")
        self.put(self.doc, "mine after the revert, longer\n")
        out = self.cli("revert", "w3", "--undo").stdout
        self.assertIn("changed since the revert", out)
        self.assertEqual(self.text(self.doc), "mine after the revert, longer\n")
        self.cli("revert", "w3", "--undo", "--force")
        self.assertEqual(self.text(self.doc), "worker\n")
        kept = [n for n in os.listdir(self.path("snapshots", "w3")) if ".before-undo" in n]
        self.assertEqual(self.text(self.path("snapshots", "w3", kept[0])), "mine after the revert, longer\n")

    def test_a_second_revert_keeps_every_worker_copy(self):
        self.edit(self.doc); self.put(self.doc, "worker v1\n"); self.finish()
        self.cli("revert", "w3")
        self.put(self.doc, "edited again\n")
        self.cli("revert", "w3")   # the file moved on again: its new version is kept too, the first copy isn't overwritten
        copies = sorted(n for n in os.listdir(self.path("snapshots", "w3")) if ".worker" in n)
        self.assertEqual(len(copies), 2)
        self.assertEqual({self.text(self.path("snapshots", "w3", n)) for n in copies}, {"worker v1\n", "edited again\n"})
        self.cli("revert", "w3", "--undo")
        self.assertEqual(self.text(self.doc), "edited again\n")

    def test_a_file_name_two_files_share_is_refused(self):
        a = os.path.join(self.tmp, "a", "notes.md"); b = os.path.join(self.tmp, "b", "notes.md")
        for p in (a, b): self.put(p, "x\n")
        self.edit(a); self.edit(b); self.put(a, "y\n"); self.put(b, "z\n"); self.finish()
        r = self.cli("revert", "w3", "notes.md", check=False)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("more than one file called notes.md", r.stderr)
        self.assertIn(os.path.realpath(a), r.stderr); self.assertIn(os.path.realpath(b), r.stderr)
        self.assertEqual((self.text(a), self.text(b)), ("y\n", "z\n"))
        self.cli("revert", "w3", a)
        self.assertEqual((self.text(a), self.text(b)), ("x\n", "z\n"))

    def test_big_cloud_files_are_not_copied_by_the_hook(self):
        cloud = os.path.join(self.fakehome, "Library", "CloudStorage", "GoogleDrive-me", "deck.pptx")
        os.makedirs(os.path.dirname(cloud))
        with open(cloud, "wb") as f: f.truncate(6 * 1024 * 1024)
        small = os.path.join(os.path.dirname(cloud), "small.md"); self.put(small, "s\n")
        self.edit(cloud); self.edit(small)
        idx = {os.path.basename(e["path"]): e for e in self.index()}
        self.assertTrue(idx["deck.pptx"]["skipped"]); self.assertIn("cloud", idx["deck.pptx"]["skip_reason"])
        self.assertFalse(os.path.exists(self.path("snapshots", "w3", idx["deck.pptx"]["snap"])))
        self.assertTrue(os.path.exists(self.path("snapshots", "w3", idx["small.md"]["snap"])))

    def test_accept_is_refused_while_running(self):
        self.edit(self.doc); self.put(self.doc, "changed\n")
        w = self.read("workers", "w3"); w["pid"] = self.live_pid(); self.write("workers", "w3", w)
        r = self.cli("accept", "w3", check=False)
        self.assertNotEqual(r.returncode, 0); self.assertIn("still running", r.stderr)
        self.assertIn("Kept w3's edits to 1 file.", self.cli("accept", "w3", "--force").stdout)

    def test_reviewable_counts_undo_and_cleared_workers_wait_for_review(self):
        self.edit(self.doc); self.put(self.doc, "worker\n"); self.finish()
        self.cli("revert", "w3")
        row = {w["id"]: w for w in self.cli_json("json")["workers"]}["w3"]
        self.assertEqual((row["changes"], row["reviewable"]), (0, 1))   # nothing changed now, but Undo is still possible
        w = self.read("workers", "w3"); w.update({"parent_name": "Bob"}); self.write("workers", "w3", w)
        self.cli("clear")
        j = self.cli_json("json")
        self.assertNotIn("w3", {w["id"] for w in j["workers"]})
        self.assertEqual(j["review_waiting"], [{"id": "w3", "role": "Proofreader", "parent_name": "Bob", "reviewable": 1}])
        self.assertIn("w3", self.cli("changes").stdout)
        self.cli("accept", "w3")
        self.assertEqual(self.cli_json("json")["review_waiting"], [])
        self.assertIn("No Worker has changes waiting", self.cli("changes").stdout)

    def test_unknown_worker_and_plurals(self):
        r = self.cli("changes", "w99", check=False)
        self.assertNotEqual(r.returncode, 0); self.assertIn("No Worker w99", r.stderr)
        self.edit(self.doc); self.put(self.doc, "changed\n")
        self.assertIn("1 of 1 file changed", self.cli("changes", "w3").stdout)


class FolderInFiles(ConductorTest):
    def test_a_folder_is_snapshotted_up_to_a_cap(self):
        small = os.path.join(self.tmp, "proj")
        for i in range(3): self.put(os.path.join(small, f"f{i}.md"), "x\n")
        out = self.cli("spawn", "proofread", "go", "--files", small, "--dir", self.tmp, env={"FAKE_CLAUDE_SLEEP": "20"}).stdout
        self.assertEqual(len(self.jload(self.path("snapshots", "w1", "index.json"))), 3)
        self.assertNotIn("too big", out)
        big = os.path.join(self.tmp, "big")
        for i in range(205): self.put(os.path.join(big, f"f{i:03d}.md"), "x\n")
        out = self.cli("spawn", "proofread", "go", "--files", big, "--dir", self.tmp, "--force", env={"FAKE_CLAUDE_SLEEP": "20"}).stdout
        self.assertEqual(len(self.jload(self.path("snapshots", "w2", "index.json"))), 200)
        self.assertIn("too big to keep a copy of everything", out)
