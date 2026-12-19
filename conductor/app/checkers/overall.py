"""AI Check's Overall result: a weighted average of the local checkers, with no model call.

run_checks.py calls overall(results, words, sentence_lengths) and puts the result in its JSON as "overall":
  {"score": 0-100 or None, "verdict": "Low / Some / Strong AI signals" or None, "level": "low"/"some"/"strong"/None,
   "reasons": [up to 3 strings], "weights": [{"id", "name", "score", "base", "coverage", "share"}],
   "coverage": 0-1, "note": str}

Every checker score is already 0-100 "AI-likely" (higher = more AI-like); normalize() only clamps it, and a
future checker that reports "human-likely" needs `"invert": True` in its WEIGHTS row.

Weights (WEIGHTS below) and why:
- avoid-ai-writing, base 0.65, full weight from 150 scored words. A deterministic engine with a ~4,600-line pattern
  library (AI-typical vocabulary in three tiers, stock transitions, fillers, negative parallelism, chatbot artifacts,
  stylometric checks). It is deliberately false-negative biased (its own design note: ambiguity routes to MIXED, never
  AI_ONLY), divides its raw score by a length factor so long texts aren't punished, and names the exact phrases and
  passages it flagged, so its number is the better-grounded one. Under ~150 words its dense-vocabulary corroborator is
  switched off and its sentence statistics have little to work with, so its weight ramps up to 150 words.
- Lynote local analyzer, base 0.35, full weight from 250 scored words. Six coarse heuristics (12 marker regexes,
  transition counting, burstiness, unique-word ratio, list/heading shape, zlib compressibility), averaged with fixed
  weights. Known false positives: it counts transitions as substrings ("first", "second", "however" anywhere, so
  "the first two weeks" counts), "overall" alone is a marker, and plain human prose usually lands around 10-20 rather
  than near 0. It calls itself a risk estimate, not a detector, and reports "low confidence" under 250 words, so its
  weight ramps up to 250 words (and it can't score under 80 at all).
- A checker that couldn't score (too short, too long, error) gets weight 0. A checker missing from WEIGHTS gets
  DEFAULT (base 0.25, full at 200 words) until someone gives it a row.

Effective weight = base * min(1, words the checker scored / full_at). Overall = sum(weight * score) / sum(weight).
"coverage" = sum of effective weights / sum of base weights of all checkers that ran, so a short text, or one only one
checker could score, shows as a rough read.

Verdict thresholds (on the Overall score): under 20 = Low, 20 to under 40 = Some, 40 and up = Strong.
- 20: avoid-ai-writing calls 15 or less "Minimal AI signals", and Lynote's floor on plain human writing is ~10-20;
  the old Synthesis skip rule also treated under 15 as "little to act on".
- 40: avoid-ai-writing's own classifier calls a 40+ score with any corroborating signal AI_ONLY, and stock
  ChatGPT-style prose (delve, testament to, Moreover/Furthermore, "not just X; it is Y") lands in the low 40s on these
  two false-negative-biased checkers, so a higher cut would call obvious AI text "Some".

Reasons: the checkers' own findings, grouped by theme (AI-typical words, stock transitions, even sentence lengths,
repetition, list/heading shape, and each other avoid-ai-writing issue type), ranked by
sum(checker share * strength). avoid-ai-writing strength = severity points / 6, capped at 1 (critical 4, high 3,
medium 2, low 1); Lynote strength = the signal's own 0-1 value, only counted from 0.5 up. The text comes from
avoid-ai-writing's concrete phrases (with counts) when it has them, else from Lynote's own note; the sentence-length
reason uses run_checks' sentence_lengths numbers.
"""

WEIGHTS = {
    "avoid-ai-writing": {"base": 0.65, "full_at": 150, "short": "avoid-ai-writing"},
    "lynote": {"base": 0.35, "full_at": 250, "short": "Lynote"},
}
DEFAULT = {"base": 0.25, "full_at": 200}
LOW_BELOW = 20.0      # Overall under this = Low AI signals
STRONG_FROM = 40.0    # Overall at or over this = Strong AI signals; in between = Some
ROUGH_BELOW = 0.5     # coverage under this adds "rough read" to the note
SEVERITY = {"critical": 4, "high": 3, "medium": 2, "low": 1}
LYNOTE_MIN = 0.5      # Lynote signals weaker than this aren't reasons

# avoid-ai-writing issue types -> theme. Types not listed get their own theme.
AVOID_THEMES = {
    "tier1": "vocab", "tier2": "vocab", "tier3": "vocab", "tier3-phrase": "vocab", "tier3-phrase-cluster": "vocab",
    "transition": "transition",
    "uniformity": "sentence_length", "cross-para-burstiness": "sentence_length",
    "low-ttr": "repetition",
    "formatting": "structure", "bullet-np-list": "structure",
}
LYNOTE_THEMES = {"formulaic_markers": "vocab", "transition_density": "transition", "low_burstiness": "sentence_length",
                 "lexical_smoothness": "repetition", "compressibility": "repetition",
                 "structured_answer_shape": "structure"}
THEME_LABELS = {"vocab": "AI-typical words", "transition": "Stock transitions", "repetition": "Repetitive wording",
                "structure": "List/heading-heavy layout", "sentence_length": "Even sentence lengths"}
TYPE_LABELS = {
    "filler": "Filler phrases", "negative-parallelism": "Negative parallelism (not X, it's Y)",
    "chatbot": "Chatbot phrases", "sycophantic": "Flattering openers", "generic-conclusion": "Generic conclusions",
    "lets-construction": "\"Let's\" constructions", "reasoning-artifact": "Reasoning leftovers",
    "significance-inflation": "Inflated significance", "vague-attribution": "Vague attributions",
    "hollow-intensifier": "Hollow intensifiers", "emotional-flatline": "Flat emotional phrasing",
    "lingering-attention": "Lingering-attention phrases", "novelty-inflation": "Inflated novelty",
    "cutoff-disclaimer": "AI cutoff disclaimers", "em-dash": "Em dashes (fine if they're part of your normal style)",
    "smart-punct-signature": "Curly-quote/punctuation signature", "punct-distribution": "Uniform punctuation pattern",
    "fnword-trigram-entropy": "Predictable function-word patterns", "normalization-flag": "Hidden characters",
    "hashtag-stuff": "Hashtag stuffing", "unnecessary-hyphenation": "Unneeded hyphenation",
    "hard-wrap-artifact": "Hard-wrapped lines",
}


def normalize(score, spec):
    """A checker's score as 0-100 AI-likely."""
    s = max(0.0, min(100.0, float(score)))
    return 100.0 - s if spec.get("invert") else s


def verdict(score):
    if score is None:
        return None, None
    if score < LOW_BELOW:
        return "Low AI signals", "low"
    if score < STRONG_FROM:
        return "Some AI signals", "some"
    return "Strong AI signals", "strong"


def _phrases(issues, limit=4):
    seen, out = set(), []
    for i in issues:
        t = (i.get("text") or "").strip()
        low = t.lower()
        if t and len(t) <= 60 and not any(low in x or x in low for x in seen):   # "delve" and "delve into" count once
            seen.add(low)
            out.append(t)
    shown = ", ".join("\"%s\"" % t if " " in t else t for t in out[:limit])   # multi-word phrases in quotes
    return shown + (", +%d more" % (len(out) - limit) if len(out) > limit else "")


def _avoid_candidates(reasons):
    """Themes from avoid-ai-writing's issues: {theme: (strength 0-1, text)}."""
    issues = reasons.get("issues") or []
    counts = reasons.get("type_counts") or {}
    groups = {}
    for i in issues:
        t = i.get("type") or "other"
        groups.setdefault(AVOID_THEMES.get(t, t), []).append(i)
    out = {}
    for theme, items in groups.items():
        points = sum(SEVERITY.get(i.get("severity"), 1) for i in items)
        types = {i.get("type") for i in items}
        n = sum(counts.get(t, 0) for t in types) or len(items)
        label = THEME_LABELS.get(theme) or TYPE_LABELS.get(theme) or theme.replace("-", " ").capitalize()
        if theme == "sentence_length":
            text = label + ": " + (items[0].get("text") or items[0].get("message") or "low variation")
        else:
            text = "%s (%d): %s" % (label, n, _phrases(items))
        out[theme] = (min(1.0, points / 6.0), text.rstrip(": "))
    return out


def _lynote_candidates(reasons):
    out = {}
    for s in reasons.get("signals") or []:
        v = s.get("strength") or 0
        theme = LYNOTE_THEMES.get(s.get("name"), s.get("name"))
        if v >= LYNOTE_MIN and theme:
            label = THEME_LABELS.get(theme, str(theme).replace("_", " ").capitalize())
            out[theme] = (float(v), "%s: %s" % (label, (s.get("note") or "").rstrip(".")))
    return out


def _sentence_text(sl):
    return ("Even sentence lengths: mean %s words, SD %s; %d of %d sentences differ from the mean by %d+ words"
            % (sl["mean"], sl["sd"], sl["outside"], sl["sentences"], sl["outside_by"]))


def _reasons(scored, sentence_lengths, limit=3):
    themes = {}   # theme -> {"strength", "texts": [(checker share, text)], "by": [short names]}
    for r, spec, share in scored:
        cid = r.get("id")
        reasons = r.get("reasons") or {}
        cands = (_avoid_candidates(reasons) if cid == "avoid-ai-writing" else
                 _lynote_candidates(reasons) if cid == "lynote" else {})
        for theme, (strength, text) in cands.items():
            t = themes.setdefault(theme, {"strength": 0.0, "texts": [], "by": []})
            t["strength"] += share * strength
            t["texts"].append((cid == "avoid-ai-writing", text))
            t["by"].append(spec.get("short", r.get("name", "?")))
    ranked = sorted(themes.items(), key=lambda kv: kv[1]["strength"], reverse=True)
    out = []
    for theme, t in ranked[:limit]:
        if t["strength"] <= 0:
            continue
        if theme == "sentence_length" and sentence_lengths:
            text = _sentence_text(sentence_lengths)
        else:
            text = sorted(t["texts"], key=lambda x: not x[0])[0][1]   # avoid-ai-writing's concrete phrases first
        out.append("%s (%s)" % (text, " + ".join(t["by"])))
    return out


def overall(results, words, sentence_lengths=None):
    rows, scored, total_base, used = [], [], 0.0, 0.0
    for r in results:
        spec = WEIGHTS.get(r.get("id"), DEFAULT)
        base = spec["base"]
        total_base += base
        if r.get("score") is None:
            rows.append({"id": r.get("id"), "name": r.get("name"), "score": None, "base": base, "coverage": 0.0, "weight": 0.0})
            continue
        n = r.get("words_scored") or words or 0
        cov = min(1.0, n / float(spec["full_at"])) if spec["full_at"] else 1.0
        rows.append({"id": r.get("id"), "name": r.get("name"), "score": normalize(r["score"], spec), "base": base,
                     "coverage": round(cov, 3), "weight": base * cov})
        used += base * cov
    for row in rows:
        row["share"] = round(row["weight"] / used, 3) if used else 0.0
    if used <= 0:
        return {"score": None, "verdict": None, "level": None, "reasons": [], "weights": rows, "coverage": 0.0,
                "note": "No checker could score this text."}
    score = sum(row["weight"] * row["score"] for row in rows if row["score"] is not None) / used
    for r, row in zip(results, rows):
        if row["weight"] > 0:
            scored.append((r, WEIGHTS.get(r.get("id"), DEFAULT), row["share"]))
    v, level = verdict(score)
    coverage = used / total_base if total_base else 0.0
    n_scored = len(scored)
    note = "Weighted average of %d checker%s" % (n_scored, "" if n_scored == 1 else "s")
    note += " (" + ", ".join("%s %d%%" % (WEIGHTS.get(r.get("id"), {}).get("short", r.get("name")), round(s * 100))
                             for r, _, s in scored) + ")"
    if coverage < ROUGH_BELOW:
        note += "; short text or few checkers, so this is a rough read"
    return {"score": round(score, 1), "verdict": v, "level": level, "reasons": _reasons(scored, sentence_lengths),
            "weights": [{k: v2 for k, v2 in row.items() if k != "weight"} for row in rows],
            "coverage": round(coverage, 3), "note": note + "."}
