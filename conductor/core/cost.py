"""What Claude Code replies cost, read from session transcripts (incrementally, cached in state/reply_cache.json).
List-price estimates, the same table as the Claude Usage tool."""
import glob, json, os, time

from .config import cfg
from .store import d, read_json, write_json


# Public API list prices, $ per 1M tokens (input, output, cache read); cache writes 1.25x input (5 min) / 2x (1 h).
# Same table as the Claude Usage tool, so the numbers match. Estimates at list price, not what a plan actually costs.
PRICES = {"opus": (4.00, 20.00, 0.20), "sonnet": (2.00, 10.00, 0.10), "haiku": (0.10, 0.50, 0.01), "fable": (4.00, 20.00, 0.20)}


def _price(model, u, as_model=None):
    i, o, cr = PRICES[next((k for k in PRICES if k in (as_model or model or "")), "opus")]
    cc = u.get("cache_creation") or {}
    w5 = cc.get("ephemeral_5m_input_tokens", 0) if cc else u.get("cache_creation_input_tokens", 0)
    w1 = cc.get("ephemeral_1h_input_tokens", 0)
    return (u.get("input_tokens", 0) * i + u.get("output_tokens", 0) * o + u.get("cache_read_input_tokens", 0) * cr
            + w5 * i * 1.25 + w1 * i * 2.0) / 1e6


def _iso(ts):
    import datetime as dt
    try: return dt.datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except Exception: return 0


def scan_logs(paths):
    """Incrementally parse Claude Code logs. Returns {path: {"offset", "replies": {key: [ts, $, opus $, tokens]}}}."""
    cache_p = os.path.join(d(), "reply_cache.json")
    cache = read_json(cache_p, {}) or {}
    changed = False
    for path in set(paths):
        try: size = os.path.getsize(path)
        except OSError: continue
        c = cache.get(path)
        if c and c["offset"] == size: continue
        if not c or size < c["offset"]: c = {"offset": 0, "replies": {}}
        try:
            with open(path, "rb") as f: f.seek(c["offset"]); chunk = f.read()
        except OSError: continue
        end = chunk.rfind(b"\n") + 1
        for line in chunk[:end].split(b"\n"):
            if b'"usage"' not in line: continue
            try: e = json.loads(line)
            except Exception: continue
            m = e.get("message") or {}
            u = m.get("usage") if isinstance(m, dict) else None
            if not u or str(m.get("model", "")).startswith("<"): continue
            mo = m.get("model", "")
            c["replies"][f"{m.get('id')}|{e.get('requestId', '')}"] = [
                _iso(e.get("timestamp", "")), round(_price(mo, u), 6), round(_price(mo, u, "opus"), 6),
                u.get("input_tokens", 0) + u.get("output_tokens", 0) + u.get("cache_creation_input_tokens", 0)]
        c["offset"] += end; cache[path] = c; changed = True
    if changed:
        cutoff = time.time() - 2 * 86400
        cache = {p: c for p, c in cache.items() if p in paths or any(r[0] >= cutoff for r in c["replies"].values())}
        write_json(cache_p, cache)
    return cache


def cost_of(cache, paths, since=0):
    seen = {}
    for p in set(paths):
        for k, r in (cache.get(p) or {}).get("replies", {}).items():
            if r[0] >= since: seen[k] = r
    return {"cost": round(sum(r[1] for r in seen.values()), 4), "opus_cost": round(sum(r[2] for r in seen.values()), 4),
            "tokens": sum(r[3] for r in seen.values())}


def group_paths(transcript):
    """A session's log plus its subagents' logs."""
    if not transcript: return []
    import glob
    return [transcript] + glob.glob(transcript[:-6] + "/**/*.jsonl", recursive=True)


def transcript_cost(path):
    paths = group_paths(path)
    return cost_of(scan_logs(paths), paths)


def window_logs(since):
    """Every log on this Mac written to since `since` (the current 5-hour window)."""
    root, out = os.path.expanduser("~/.claude/projects"), []
    for dp, _, fns in os.walk(root):
        for fn in fns:
            if fn.endswith(".jsonl"):
                p = os.path.join(dp, fn)
                try:
                    if os.path.getmtime(p) >= since: out.append(p)
                except OSError: pass
    return out


def worker_cost(w):
    s = read_json(os.path.join(d("sessions"), (w.get("session_id") or "x") + ".json")) or {}
    tp = s.get("transcript") or w.get("transcript")
    if not tp and w.get("session_id"):   # session record already cleaned up: find the transcript by its session id
        import glob
        hits = glob.glob(os.path.join(os.path.expanduser("~/.claude/projects"), "*", w["session_id"] + ".jsonl"))
        tp = hits[0] if hits else None
    return transcript_cost(tp)
