#!/usr/bin/env python3
"""Turn a Google Slides / PowerPoint (.pptx) download into a Hugo Journal post.

Usage: python3 slides_to_journal.py deck.pptx --site ~/portfolio [--slug phulhara-ridge-trek]

Slide 1 text becomes the post title (and the date if it contains e.g. "Nov 2022").
Photos are copied into content/journal/<slug>/ in slide order. Title text on a
slide becomes a heading; other text becomes the caption (one photo) or a
paragraph above the photos (several). A slide that only says "The End" is skipped.
The post is written with draft: true. Nothing is overwritten without --force.
"""
import argparse, re, shutil, sys, zipfile, posixpath
import xml.etree.ElementTree as ET
from pathlib import Path

NS = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
REL = "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship"
RID = "{%s}id" % NS["r"]
EMBED = "{%s}embed" % NS["r"]
MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def rels(z, path):
    d, f = posixpath.split(path)
    rp = posixpath.join(d, "_rels", f + ".rels")
    out = {}
    if rp in z.namelist():
        for r in ET.fromstring(z.read(rp)).iter(REL):
            t = r.get("Target")
            out[r.get("Id")] = (posixpath.normpath(posixpath.join(d, t)) if not t.startswith("/") else t[1:], r.get("Type", ""))
    return out


def slide_order(z):
    pres = ET.fromstring(z.read("ppt/presentation.xml"))
    pr = rels(z, "ppt/presentation.xml")
    return [pr[s.get(RID)][0] for s in pres.iter("{%s}sldId" % NS["p"])]


def read_slide(z, path):
    root = ET.fromstring(z.read(path))
    rl = rels(z, path)
    titles, texts, images = [], [], []
    for el in root.find(".//p:spTree", NS).iter():
        tag = el.tag.split("}")[1]
        if tag == "sp":
            ph = el.find(".//p:nvPr/p:ph", NS)
            kind = ph.get("type") if ph is not None else None
            paras = ["".join(t.text or "" for t in p.iter("{%s}t" % NS["a"])).strip()
                     for p in el.iter("{%s}p" % NS["a"])]
            txt = " ".join(x for x in paras if x)
            if txt:
                (titles if kind in ("title", "ctrTitle") else texts).append(txt)
        elif tag == "blip":
            rid = el.get(EMBED)
            if rid in rl and rl[rid][0].startswith("ppt/media/"):
                images.append(rl[rid][0])
    return titles, texts, images


def clean(s):
    return s.replace('"', "'").replace("\x0b", " ").strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pptx"); ap.add_argument("--site", required=True)
    ap.add_argument("--slug", default=None); ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    z = zipfile.ZipFile(a.pptx)
    slides = [read_slide(z, s) for s in slide_order(z)]
    t0, x0, _ = slides[0]
    first = t0 + x0
    title = clean(first[0]) if first else Path(a.pptx).stem
    title = re.sub(r"\s+trek$", "", title, flags=re.I) if False else title
    date = "2022-01-01"
    m = re.search(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+((?:19|20)\d\d)", " ".join(first), re.I)
    if m:
        date = "%s-%02d-01" % (m.group(2), MONTHS[m.group(1).lower()])
    slug = a.slug or re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    dest = Path(a.site).expanduser() / "content" / "journal" / slug
    if dest.exists() and not a.force:
        sys.exit("%s already exists; use --force to overwrite" % dest)
    dest.mkdir(parents=True, exist_ok=True)

    body, n = [], 0
    first_images = slides[0][2]
    for idx, (titles, texts, images) in enumerate(slides):
        if idx == 0 and not images:
            continue
        alltext = " ".join(titles + texts).strip().lower().rstrip(".!")
        if not images and alltext in ("the end", "end", "thank you", "thanks"):
            continue
        if idx == 0:
            titles, texts = [], []
        names = []
        for src in images:
            n += 1
            ext = Path(src).suffix.lower()
            name = "photo-%02d%s" % (n, ext)
            (dest / name).write_bytes(z.read(src)); names.append(name)
        for t in titles:
            body.append("## " + t)
        caption = " — ".join(texts)
        if names:
            if len(names) == 1:
                cap = ' "%s"' % clean(caption) if caption else ""
                body.append("![%s](%s%s)" % (clean(caption), names[0], cap))
            else:
                if caption:
                    body.append(caption)
                body.extend("![](%s)" % nm for nm in names)
        elif texts:
            body.extend(texts)
    fm = '---\ntitle: "%s"\ndate: %s\ndraft: true\ndescription: ""\n---\n\n' % (clean(title), date)
    (dest / "index.md").write_text(fm + "\n\n".join(body) + "\n")
    print("Wrote %s with %d photos (draft: true)." % (dest / "index.md", n))
    print("Preview: cd %s && hugo server -D   then open /journal/%s/" % (a.site, slug))

main()
