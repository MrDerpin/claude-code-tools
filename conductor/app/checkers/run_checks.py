#!/usr/bin/env python3
"""AI Check tab runner: reads plain text on stdin, runs each local AI-writing checker on it, prints JSON.

Every checker here runs on this Mac only (no network, no API keys). The app extracts text from
.docx/.pdf itself and pipes plain text in. Output:
  {"words": n, "results": [{"id", "name", "score" (0-100 float or null), "note", "words_scored", "reasons"}],
   "average", "median", "overall": {...},
   "sentence_lengths": {"label", "sentences", "mean", "sd", "outside_by", "outside", "shorter", "longer", "min", "max"}}
"reasons" is what the checker itself reports (issues, flagged passages, signals); "words_scored" is how many words
the checker says it scored. A checker that can't score the text (too short, too long, error) gets score null and a
note; it is left out of the average, median and overall. Scores are the checkers' own numbers, never estimated here.
"overall" (overall.py) is the window's summary: a weighted average of the checkers that scored, a Low/Some/Strong
verdict and the top 3 reasons from the checkers' own findings. No model is called. "average"/"median" stay for the
optional Deeper look (ai-synthesis Worker), which reads this JSON.
"sentence_lengths" is not a checker and never enters any average: it is a style signal (how much sentence
length varies, in words), shown next to the scores and used as the wording of the even-sentence-length reason.
"""
import json
import os
import re
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)   # python3 -I leaves the script's folder off sys.path; overall.py lives here
from overall import overall  # noqa: E402
LIB = os.path.join(HERE, "lib")
ENV = dict(os.environ, PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:" + os.environ.get("PATH", ""))


def run(cmd, text):
    p = subprocess.run(cmd, input=text.encode("utf-8"), capture_output=True, env=ENV, timeout=120, cwd=HERE)
    if p.returncode != 0:
        raise RuntimeError((p.stderr.decode("utf-8", "replace").strip().splitlines() or ["exit %d" % p.returncode])[-1])
    return json.loads(p.stdout)


def avoid_ai_writing(text):
    # Deterministic pattern + stylometric engine; `score` is its documented 0-100 AI-pattern score.
    d = run(["node", os.path.join(LIB, "avoid-ai-writing", "bin", "avoid-ai-writing.js")], text)
    if d.get("document_classification") == "UNSCORED" or d.get("tooShort") or d.get("unsupportedScript"):
        return None, "not scored: %s" % d.get("label", "unscored"), {}
    counts = {}
    for i in d.get("issues", []):
        counts[i.get("type") or "other"] = counts.get(i.get("type") or "other", 0) + 1
    keep = ("type", "text", "severity", "suggestion", "message", "category", "pattern")
    issues = [{k: i[k] for k in keep if i.get(k) not in (None, "")} for i in d.get("issues", [])[:40]]
    passages = [text[r["start"]:r["end"]].strip()[:400] for r in d.get("highlight_sentence_for_ai", [])[:8]
                if isinstance(r.get("start"), int) and isinstance(r.get("end"), int)]
    return float(d["score"]), d.get("label", ""), {"issues": issues, "issue_count": len(d.get("issues", [])), "type_counts": counts,
                                                   "flagged_passages": passages, "words_scored": (d.get("stats") or {}).get("wordCount")}


def lynote(text):
    # Lynote's lightweight local analyzer (not their production model, which isn't shipped with weights).
    d = run([sys.executable, "-I", os.path.join(LIB, "ai-text-detector", "scripts", "detect.py"), "--json"], text)
    if d.get("verdict") == "insufficient_text":
        return None, "not scored: needs at least 80 words (got %s)" % d.get("word_count", "?"), {}
    sig = sorted(d.get("signals", []), key=lambda x: x.get("value", 0) * x.get("weight", 0), reverse=True)
    details = {"conclusion": d.get("conclusion", ""), "signals": [{"name": x.get("name"), "strength": round(x.get("value", 0), 2),
               "note": x.get("note", "")} for x in sig], "flagged_passages": None,
               "passages_note": "This checker scores the whole document; it doesn't point to specific sentences.",
               "words_scored": d.get("word_count")}
    return float(d["score"]), "%s, %s confidence" % (d.get("verdict", "").replace("_", " "), d.get("confidence", "")), details


OUTSIDE_BY = 10   # a sentence counts as "outside" when it is this many words or more from the mean
ABBREV = re.compile(r"(?:\b(?:p|pp|e\.g|i\.e|vs|etc|fig|bros|approx|inc|corp|co|ltd|mr|mrs|ms|dr|st|jr|sr|u\.s|est|ch|vol)\.|\b[A-Z]\.)$", re.I)


def sentences(text):
    """Word counts per sentence. Paragraphs split on line breaks; a short line with no end punctuation
    (a heading, label or table cell) is skipped; sentences end at . ! ? (plus closing quotes or brackets) before a space."""
    out = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if not re.search(r"[.!?][\"'\u201d\u2019)\]]*$", line) and len(line.split()) < 8:
            continue
        cur = ""
        for piece in re.split(r"(?<=[.!?])([\"'\u201d\u2019)\]]*)\s+", line + " "):
            if piece is None:
                continue
            cur += piece
            if re.search(r"[.!?][\"'\u201d\u2019)\]]*$", cur) and not ABBREV.search(cur.rstrip("\"'\u201d\u2019)]")):
                n = len(re.findall(r"[A-Za-z0-9$%][^\s]*", cur))
                if n:
                    out.append(n)
                cur = ""
            elif cur and not cur.endswith(" "):
                cur += " "
        n = len(re.findall(r"[A-Za-z0-9$%][^\s]*", cur))
        if n:
            out.append(n)
    return out


def sentence_lengths(text):
    lens = sentences(text)
    if len(lens) < 2:
        return None
    m = statistics.mean(lens)
    sd = statistics.stdev(lens)
    return {"label": "Style signal, not a verdict", "sentences": len(lens), "mean": round(m, 1), "sd": round(sd, 1),
            "outside_by": OUTSIDE_BY, "outside": sum(abs(x - m) >= OUTSIDE_BY for x in lens),
            "shorter": sum(m - x >= OUTSIDE_BY for x in lens), "longer": sum(x - m >= OUTSIDE_BY for x in lens),
            "min": min(lens), "max": max(lens)}


CHECKERS = [   # (id, name, function); the id picks the checker's weight in overall.WEIGHTS
    ("avoid-ai-writing", "AI Writing Detector (avoid-ai-writing)", avoid_ai_writing),
    ("lynote", "Lynote AI Text Detector (local)", lynote),
]


def check(text, checkers=None):
    """The runner's whole output for `text` as a dict (main() prints it). `checkers` defaults to CHECKERS (tests pass fakes)."""
    results = []
    for cid, name, fn in (CHECKERS if checkers is None else checkers):
        try:
            score, note, details = fn(text)
        except Exception as e:  # a broken checker shouldn't hide the others
            score, note, details = None, "error: %s" % e, {}
        details = dict(details or {})
        results.append({"id": cid, "name": name, "score": score, "note": note,
                        "words_scored": details.pop("words_scored", None), "reasons": details})
    scores = [r["score"] for r in results if r["score"] is not None]
    words = len(re.findall(r"\S+", text))
    lengths = sentence_lengths(text)
    return {
        "words": words,
        "results": results,
        "average": statistics.mean(scores) if scores else None,
        "median": statistics.median(scores) if scores else None,
        "overall": overall(results, words, lengths),
        "sentence_lengths": lengths,
    }


def main():
    print(json.dumps(check(sys.stdin.read())))


if __name__ == "__main__":
    main()
