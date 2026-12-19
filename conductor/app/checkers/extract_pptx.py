#!/usr/bin/env python3
"""Prints the text of a .pptx for the AI Check tab: each slide's text in deck order, then its speaker notes.

Python standard library only (a .pptx is a zip of XML); nothing leaves this Mac. Picks up every paragraph
in a slide's shapes, text boxes, grouped shapes and tables. Skips slide-number, date, footer and header
placeholders. Not picked up: text inside charts, SmartArt and images (those live in other parts).
Usage: extract_pptx.py deck.pptx [--no-notes]. Exit 2 with a message on stderr if it can't be read.
"""
import posixpath
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
SKIP_PH = {"sldNum", "dt", "ftr", "hdr", "sldImg"}


def rels(z, part):
    """Relationship id -> (type, target part path) for the given part. A target starting with "/" is from the package
    root; external ones (links) are left out."""
    d, f = posixpath.split(part)
    path = posixpath.join(d, "_rels", f + ".rels")
    if path not in z.namelist():
        return {}
    out = {}
    for r in ET.fromstring(z.read(path)).iter(REL + "Relationship"):
        if r.get("TargetMode") == "External":
            continue
        t = r.get("Target", "")
        out[r.get("Id")] = (r.get("Type", ""), posixpath.normpath(t.lstrip("/") if t.startswith("/") else posixpath.join(d, t)))
    return out


def paragraphs(xml):
    """Text paragraphs of one slide or notes part, in document order, skipping number/date/footer placeholders."""
    root = ET.fromstring(xml)
    lines = []
    for sp in root.iter():
        if sp.tag not in (P + "sp", P + "graphicFrame"):
            continue
        ph = sp.find(".//" + P + "nvPr/" + P + "ph")
        if ph is not None and ph.get("type") in SKIP_PH:
            continue
        for p in sp.iter(A + "p"):
            parts = []
            for c in p:   # runs and fields carry text; a line break inside a paragraph becomes a space
                if c.tag in (A + "r", A + "fld"):
                    parts.append("".join(t.text or "" for t in c.iter(A + "t")))
                elif c.tag == A + "br":
                    parts.append(" ")
            t = " ".join("".join(parts).split())
            if t:
                lines.append(t)
    return lines


def slide_parts(z):
    """Slide part paths in the deck's own order (presentation.xml), falling back to slideN numbering."""
    try:
        pr = rels(z, "ppt/presentation.xml")
        root = ET.fromstring(z.read("ppt/presentation.xml"))
        order = [pr[s.get(R + "id")][1] for s in root.iter(P + "sldId") if s.get(R + "id") in pr]
        if order:
            return order
    except (KeyError, ET.ParseError):
        pass
    names = [n for n in z.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
    return sorted(names, key=lambda n: int(re.search(r"(\d+)\.xml$", n).group(1)))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    notes = "--no-notes" not in sys.argv
    if len(args) != 1:
        sys.stderr.write("usage: extract_pptx.py deck.pptx [--no-notes]\n")
        return 2
    try:
        z = zipfile.ZipFile(args[0])
        out = []
        for part in slide_parts(z):
            block = paragraphs(z.read(part))
            if notes:
                for typ, target in rels(z, part).values():
                    if typ.endswith("/notesSlide") and target in z.namelist():
                        block += paragraphs(z.read(target))
            if block:
                out.append("\n".join(block))
    except Exception as e:   # damaged zip, missing part, bad XML, encrypted member...
        sys.stderr.write("couldn't read this PowerPoint file (%s)\n" % e)
        return 2
    sys.stdout.write("\n\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
