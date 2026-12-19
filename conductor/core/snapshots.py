"""Copies of the files a Worker changes, so its edits can be reviewed, kept or undone (2026-12-18).

Before a Worker's first edit to a file, the file is copied to state/snapshots/<worker id>/ and listed in index.json:
{path (real path), existed, snap (file name in the folder), size, mtime, at} (or skipped: true + skip_reason for files
over 50 MB, and cloud files over 5 MB). Copy names never repeat and no copy is ever overwritten (2026-12-18).
Two places take them: the hook, before an Edit/Write/MultiEdit/NotebookEdit in a Worker session (it has its own copy of
take(), since it doesn't import core/), and spawn, for every file in --files (Workers often change .docx/.xlsx/.pptx
through Bash and python scripts, which the hook never sees). `conductor changes / revert / accept` read them here.
"""
import difflib, hashlib, os, re, shutil, sys, time, zipfile

from .config import STATE, die
from .store import dir_lock, read_json, write_json

MAX_BYTES = 50 * 1024 * 1024   # bigger files are listed (skipped: true) but not copied; the hook uses the same limit
DIFF_LINES = 400               # a longer diff is cut here
TEXT_MAX = 5 * 1024 * 1024     # bigger files get the size line only
BINARY_EXT = {".docx", ".xlsx", ".xlsm", ".pptx", ".pdf", ".doc", ".xls", ".ppt", ".png", ".jpg", ".jpeg", ".gif",
              ".zip", ".key", ".numbers", ".pages", ".heic", ".mp4", ".mov"}


def folder(wid): return os.path.join(STATE, "snapshots", wid)


def _key(p):   # MEMO.md and memo.md are one file on Mac and Windows (same rule as the hook's lock keys)
    return p.lower() if sys.platform in ("darwin", "win32") else p


def real(p, base=None):
    p = os.path.expanduser(p)
    if base and not os.path.isabs(p): p = os.path.join(base, p)
    return os.path.realpath(p)


def entries(wid):
    if not re.fullmatch(r"w\d+", wid or ""): return []
    idx = read_json(os.path.join(folder(wid), "index.json"), [])
    return [e for e in idx if isinstance(e, dict) and e.get("path")]


def _save(wid, idx): write_json(os.path.join(folder(wid), "index.json"), idx)


CLOUD_MAX = 5 * 1024 * 1024    # files in ~/Library/CloudStorage (Drive, OneDrive, Dropbox) bigger than this aren't copied
DIR_FILES, DIR_BYTES = 200, 50 * 1024 * 1024   # a folder in --files: its files are copied up to these caps


def _skip_reason(fp, size):
    """Why a file is listed but not copied, or "" to copy it. A cloud file may not be on disk at all: copying it in the
    hook would wait for the download on every first edit."""
    if size > MAX_BYTES: return "over 50 MB"
    cloud = os.path.join(os.path.expanduser("~"), "Library", "CloudStorage") + os.sep
    if size > CLOUD_MAX and _key(fp).startswith(_key(os.path.realpath(cloud.rstrip(os.sep))) + os.sep): return "a cloud file over 5 MB"
    return ""


def _snap_name(sd, idx, fp):
    """A copy name no other copy has: one more than the highest number in use (in the index or the folder), so names
    never repeat even after entries are accepted one by one."""
    nums = [0]
    for n in [e.get("snap", "") for e in idx] + (os.listdir(sd) if os.path.isdir(sd) else []):
        m = re.match(r"(\d+)-", n or "")
        if m: nums.append(int(m.group(1)))
    n = max(nums) + 1
    while True:
        name = f"{n:03d}-{os.path.basename(fp) or 'file'}"
        if not any(x.startswith(name) for x in os.listdir(sd)): return name
        n += 1


def _copy_new(src, dest):
    """Copy src to dest, refusing to overwrite a file already there (FileExistsError)."""
    with open(src, "rb") as a, open(dest, "xb") as b: shutil.copyfileobj(a, b, 1 << 20)
    shutil.copystat(src, dest)


def take(wid, path):
    """Keep `path` as it is now, once per Worker per file. The hook's snapshot() is a copy of this; keep them in step."""
    if not re.fullmatch(r"w\d+", wid or "") or not path: return None
    fp = real(path)
    if os.path.isdir(fp): return None
    if any(_key(e["path"]) == _key(fp) for e in entries(wid)): return None
    sd = folder(wid); os.makedirs(sd, exist_ok=True)
    with dir_lock(os.path.join(sd, "index.lock")):
        idx = entries(wid)
        if any(_key(e["path"]) == _key(fp) for e in idx): return None
        snap = _snap_name(sd, idx, fp)
        e = {"path": fp, "existed": os.path.isfile(fp), "snap": snap, "size": 0, "mtime": None, "at": time.time()}
        if e["existed"]:
            st = os.stat(fp)
            e["size"], e["mtime"] = st.st_size, st.st_mtime
            why = _skip_reason(fp, st.st_size)
            if why: e["skipped"], e["skip_reason"] = True, why
            else: _copy_new(fp, os.path.join(sd, snap))
        idx.append(e); _save(wid, idx)
        return e


def take_all(wid, paths, base=None):
    """Spawn: snapshot every file in the Worker's --files list (relative paths are read from its folder). A folder's
    files are copied up to 200 files / 50 MB. Returns warnings to print (a folder too big to keep whole)."""
    warnings = []
    for p in paths:
        fp = real(p, base)
        if os.path.isdir(fp):
            n, total, cut = 0, 0, False
            for dp, dns, fns in os.walk(fp):
                dns[:] = sorted(x for x in dns if not x.startswith("."))
                for fn in sorted(fns):
                    if fn.startswith("."): continue
                    f = os.path.join(dp, fn)
                    try: size = os.lstat(f).st_size
                    except OSError: continue
                    if os.path.islink(f): continue
                    if n >= DIR_FILES or total + size > DIR_BYTES: cut = True; break
                    try: take(wid, f); n += 1; total += size
                    except OSError: pass
                if cut: break
            if cut: warnings.append(f"{os.path.basename(fp) or fp} is too big to keep a copy of everything in it (over "
                                    f"{DIR_FILES} files or 50 MB): copies of the first {n} files were kept, so edits to the "
                                    "rest can't be reviewed or reverted. Name the files instead of the folder for that.")
            continue
        try: take(wid, fp)
        except OSError: pass
    return warnings


def _changed(wid, e):
    """Has the file moved on from its snapshot? Size first, then the modified time, then the bytes."""
    fp, exists = e["path"], os.path.isfile(e["path"])
    if not e.get("existed"): return exists
    if not exists: return True
    if e.get("skipped"):
        st = os.stat(fp); return st.st_size != e.get("size") or st.st_mtime != e.get("mtime")
    sp = os.path.join(folder(wid), e["snap"])
    st = os.stat(fp)
    if st.st_size != e.get("size"): return True
    if st.st_mtime == e.get("mtime"): return False
    try:
        with open(fp, "rb") as a, open(sp, "rb") as b:
            while True:
                x, y = a.read(1 << 20), b.read(1 << 20)
                if x != y: return True
                if not x: return False
    except OSError: return True


def changed_count(wid):
    """How many of its snapshotted files a Worker has changed (for `conductor json`; cheap when nothing changed)."""
    n = 0
    for e in entries(wid):
        try: n += _changed(wid, e)
        except OSError: pass
    return n


def worker_copies(wid, e):
    """The Worker's versions kept by reverts (newest last); `revert --undo` puts the newest back."""
    sd = folder(wid)
    return [c for c in e.get("worker_copies") or ([e["snap"] + ".worker"] if e.get("snap") else [])
            if os.path.exists(os.path.join(sd, c))]


def reviewable_count(wid):
    """Files the Changes window still has something to do with: changed, or reverted with the Worker's version kept."""
    n = 0
    for e in entries(wid):
        try: n += bool(_changed(wid, e) or worker_copies(wid, e))
        except OSError: n += 1
    return n


def waiting(skip=()):
    """Snapshot folders with something still to review, {worker id: count}, leaving out the ids in `skip`."""
    root = os.path.join(STATE, "snapshots")
    out = {}
    for wid in sorted(os.listdir(root), key=lambda x: int(x[1:]) if x[1:].isdigit() else 0) if os.path.isdir(root) else []:
        if re.fullmatch(r"w\d+", wid) and wid not in skip:
            n = reviewable_count(wid)
            if n: out[wid] = n
    return out


def kb(n):
    n = n or 0
    return f"{n} bytes" if n < 1024 else f"{round(n / 1024)} KB" if n < 10 * 1048576 else f"{n / 1048576:.1f} MB"


def _text(p):
    """A file's text, or None for binary, Office and very large files."""
    if os.path.splitext(p)[1].lower() in BINARY_EXT: return None
    try:
        if os.path.getsize(p) > TEXT_MAX: return None
        with open(p, "rb") as f: raw = f.read()
    except OSError: return None
    if b"\0" in raw[:8192]: return None
    try: return raw.decode("utf-8")
    except UnicodeDecodeError: return None


def docx_paragraphs(p):
    """A .docx file's paragraphs as plain text (standard library only: reads word/document.xml)."""
    import xml.etree.ElementTree as ET
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(p) as z: root = ET.fromstring(z.read("word/document.xml"))
    out = []
    for para in root.iter(w + "p"):
        out.append("".join("\t" if t.tag == w + "tab" else (t.text or "") for t in para.iter() if t.tag in (w + "t", w + "tab")))
    return [x for x in out if x.strip()]


def _diff(a, b, name):
    lines = list(difflib.unified_diff(a, b, f"before/{name}", f"after/{name}", lineterm="", n=2))
    cut = len(lines) > DIFF_LINES
    return "\n".join(lines[:DIFF_LINES] + ([f"... {len(lines) - DIFF_LINES} more lines not shown"] if cut else [])), cut


def file_report(wid, e, with_diff=True):
    """One snapshotted file: changed or not, a one-line summary, and a diff for text (and .docx paragraphs)."""
    fp, name = e["path"], os.path.basename(e["path"])
    exists = os.path.isfile(fp)
    after = os.path.getsize(fp) if exists else 0
    sp = os.path.join(folder(wid), e["snap"])
    r = {"path": fp, "name": name, "existed": bool(e.get("existed")), "exists": exists, "skipped": bool(e.get("skipped")),
         "before": e.get("size") or 0, "after": after, "kind": "binary", "diff": "", "truncated": False,
         "reverted": bool(e.get("reverted")), "undo": bool(worker_copies(wid, e))}
    try: r["changed"] = bool(_changed(wid, e))
    except OSError: r["changed"] = True
    if not r["changed"]: r["summary"] = "unchanged"
    elif not e.get("existed"): r["summary"] = f"new file, {kb(after)}"
    elif not exists: r["summary"] = f"deleted (was {kb(e.get('size'))})"
    else: r["summary"] = f"changed, {kb(e.get('size'))} → {kb(after)}"
    if e.get("skipped"): r["summary"] += f" ({e.get('skip_reason') or 'over 50 MB'}: no copy was kept, so it can't be reverted)"
    if not (with_diff and r["changed"]) or e.get("skipped"): return r
    old = sp if e.get("existed") else None
    try:
        if name.lower().endswith(".docx"):
            a = docx_paragraphs(old) if old else []
            b = docx_paragraphs(fp) if exists else []
            r["kind"] = "docx"
            r["diff"], r["truncated"] = _diff(a, b, name + " (paragraphs)")
            if not r["diff"]: r["diff"] = "The text is the same; only formatting or other parts of the file changed."
            return r
    except Exception: pass   # a broken .docx: just the size line
    ta = _text(old) if old else ""
    tb = _text(fp) if exists else ""
    if ta is not None and tb is not None:
        r["kind"] = "text"
        r["diff"], r["truncated"] = _diff(ta.splitlines(), tb.splitlines(), name)
    return r


def pick(wid, which=None):
    """Its entries, or just the one matching `which`: a path, or a file name when exactly one file has it (two files
    with the same name in different folders stop the command and list both, so the wrong one is never changed)."""
    es = entries(wid)
    if not which: return es
    k = _key(real(which))
    hit = [e for e in es if _key(e["path"]) == k]
    if hit: return hit
    by_name = [e for e in es if os.path.basename(e["path"]).lower() == os.path.basename(which).lower()]
    if len(by_name) > 1:
        die(f"{wid} changed more than one file called {os.path.basename(which)}. Give the full path:\n"
            + "\n".join(f"  {e['path']}" for e in by_name))
    return by_name


def _state(fp):
    """(exists, size, mtime, sha256) of a file now: what a revert leaves, to tell later whether someone changed it."""
    if not os.path.isfile(fp): return {"exists": False}
    st = os.stat(fp)
    h = hashlib.sha256()
    with open(fp, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""): h.update(chunk)
    return {"exists": True, "size": st.st_size, "mtime": st.st_mtime, "sha256": h.hexdigest()}


def _same_state(fp, was):
    if not was: return True   # reverted before 2026-12-18: nothing recorded
    now_exists = os.path.isfile(fp)
    if now_exists != was.get("exists"): return False
    if not now_exists: return True
    st = os.stat(fp)
    if st.st_size != was.get("size"): return False
    if st.st_mtime == was.get("mtime"): return True
    return _state(fp).get("sha256") == was.get("sha256")


def _next_copy(sd, base):
    """base, then base.2, base.3...: the first name not in use (copies are never overwritten)."""
    name, n = base, 1
    while os.path.exists(os.path.join(sd, name)):
        n += 1; name = f"{base}.{n}"
    return name


def revert(wid, which=None, undo=False, force=False):
    """Put files back as they were before the Worker (a file it created is deleted). The Worker's version is kept first
    (<snap>.worker, then .worker.2...), so `undo=True` can put it back. An undo refuses a file changed since the revert
    unless `force`, and then keeps that version as a copy too. Returns one line per file."""
    out = []
    sd = folder(wid)
    with dir_lock(os.path.join(sd, "index.lock")):
        idx = entries(wid)
        want = {_key(e["path"]) for e in pick(wid, which)} if which else None
        for e in idx:
            if want is not None and _key(e["path"]) not in want: continue
            try: out.append(_revert_one(wid, e, undo, force))
            except OSError as x: out.append(f"{os.path.basename(e['path'])}: couldn't be changed ({x.strerror or x}).")
        _save(wid, idx)
    return [x for x in out if x]


def _revert_one(wid, e, undo, force=False):
    fp, name, sd = e["path"], os.path.basename(e["path"]), folder(wid)
    sp = os.path.join(sd, e["snap"])
    copies = worker_copies(wid, e)
    if undo:
        if not copies: return None
        if not _same_state(fp, e.get("after_revert")):
            if not force:
                return (f"{name}: changed since the revert, so the Worker's version wasn't put back (that would lose those "
                        "changes). Add --force to put it back anyway; the current version is kept as a copy.")
            if os.path.isfile(fp):
                keep = _next_copy(sd, e["snap"] + ".before-undo")
                _copy_new(fp, os.path.join(sd, keep))
                e.setdefault("kept", []).append(keep)
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        last = copies[-1]
        shutil.copy2(os.path.join(sd, last), fp); os.remove(os.path.join(sd, last))
        e["worker_copies"] = copies[:-1]; e.pop("reverted", None); e.pop("after_revert", None)
        return f"{name}: the Worker's version is back."
    if e.get("skipped"): return f"{name}: no copy was kept ({e.get('skip_reason') or 'over 50 MB'}), so it can't be reverted."
    if not _changed(wid, e): return f"{name}: unchanged."
    if os.path.isfile(fp):   # so the revert itself can be undone; an earlier copy is never overwritten
        keep = _next_copy(sd, e["snap"] + ".worker")
        _copy_new(fp, os.path.join(sd, keep))
        e["worker_copies"] = copies + [keep]
    if e.get("existed"):
        os.makedirs(os.path.dirname(fp), exist_ok=True)
        shutil.copyfile(sp, fp)   # a new modified time, so an editor with it open notices
        e["mtime"] = os.stat(fp).st_mtime
        msg = f"{name}: put back as it was."
    else:
        os.remove(fp); msg = f"{name}: deleted (the Worker created it)."
    e["reverted"] = time.time()
    e["after_revert"] = _state(fp)
    return msg


def accept(wid, which=None):
    """Keep the Worker's edits: drop the snapshots (all, or one file's). Returns how many were dropped."""
    sd = folder(wid)
    if not os.path.isdir(sd): return 0
    with dir_lock(os.path.join(sd, "index.lock")):
        want = {_key(e["path"]) for e in pick(wid, which)}
        keep, n = [], 0
        for e in entries(wid):
            if _key(e["path"]) not in want: keep.append(e); continue
            n += 1
            for c in os.listdir(sd):   # the copy and every kept version (.worker, .worker.2, .before-undo...)
                if c == e["snap"] or c.startswith(e["snap"] + "."):
                    try: os.remove(os.path.join(sd, c))
                    except OSError: pass
        _save(wid, keep)
    if not keep: drop(wid)
    return n


def drop(wid):
    """Delete a Worker's snapshot folder."""
    if re.fullmatch(r"w\d+", wid or ""): shutil.rmtree(folder(wid), ignore_errors=True)


def nothing_to_review(wid):
    """True when no snapshotted file differs from its copy and no revert can still be undone."""
    return reviewable_count(wid) == 0


def prune(on_board, cutoff):
    """Delete the snapshot folders of Workers that have left the dashboard, once their last snapshot is older than
    `cutoff` (registry.prune_worker_files: 3 days)."""
    root = os.path.join(STATE, "snapshots")
    if not os.path.isdir(root): return
    for wid in os.listdir(root):
        if wid in on_board or not re.fullmatch(r"w\d+", wid): continue
        p = os.path.join(root, wid)
        try:
            ip = os.path.join(p, "index.json")
            if os.path.getmtime(ip if os.path.exists(ip) else p) < cutoff: shutil.rmtree(p, ignore_errors=True)
        except OSError: pass
