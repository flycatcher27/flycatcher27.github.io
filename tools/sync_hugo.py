#!/usr/bin/env python3
"""
sync_hugo.py - mirror a folder of exported photographs into a Hugo "content"
tree for the nicokaiser/hugo-theme-gallery theme.

Typical use: Capture One exports a smart album (rated 5 stars, tagged Trees,
2012) into  C:\\Photo\\site-source\\Trees\\2012\\  and this script turns that
folder into albums on your Hugo site.

  python3 sync_hugo.py /mnt/c/Photo/site-source --site ~/hugo-trial

WHAT THE SOURCE FOLDER LOOKS LIKE
    site-source/
        01 - Trees/                       <- a GROUP (a folder holding folders)
            2012/                         <- a SERIES (a folder holding photos)
            Beech Hollow - Paris - 2012/  <- title "Beech Hollow", line "Paris, 2012"
        02 - Cityscape/
        Standalone Piece - Bengaluru/     <- a series with no group
        loose.jpg                         <- loose photos become "Selected work"

  * A leading "01 - " only sets the order and is not shown.
  * Only photographs with at least --min-rating stars (default 5) are used.
    The star rating must be embedded in the files: in Capture One tick
    "Include Rating and Color Tag" in the process recipe.
  * Optional captions.txt in a series folder:   filename | caption
  * Check what is embedded first:   sync_hugo.py <folder> --list-tags
  * A four-digit keyword (2011, 2012...) in a JPEG becomes that photo's year (shown on hover).
    Every other keyword is listed in the viewer when the photo is opened.

WHAT IT WRITES (only inside <site>/content)
    content/<group>/_index.md, feature.jpg
    content/<group>/<series>/index.md + the photographs
    content/_index.md                     only if it does not exist yet
It keeps a manifest (content/.sync-manifest.json) of what it generated, so
re-running updates those folders, removes ones you dropped, and never touches
other content you wrote by hand (about.md and so on).
"""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

IMG_EXT = {".jpg", ".jpeg"}  # the theme warns against WebP; export JPEG
MANIFEST = ".sync-manifest.json"
XMP_RATING = re.compile(rb"(?:xmp|xap):Rating\s*(?:=\s*[\"']|>\s*)(-?\d)")
XMP_SUBJECT = re.compile(rb"<dc:subject>(.*?)</dc:subject>", re.S | re.I)
XMP_LI = re.compile(rb"<rdf:li[^>]*>(.*?)</rdf:li>", re.S | re.I)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def natural_key(p):
    s = p.name if isinstance(p, Path) else str(p)
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def slugify(text, fallback):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return text or fallback


def unique(slug, taken):
    base, n = slug, 2
    while slug in taken:
        slug = f"{base}-{n}"
        n += 1
    taken.add(slug)
    return slug


def parse_name(name):
    """'01 - Beech Hollow - Paris - 2012' -> ('Beech Hollow', 'Paris, 2012', 2012)"""
    name = re.sub(r"^\d{1,2}[\s._\-]+", "", name).strip()
    parts = [p.strip() for p in re.split(r"\s+[-\u2013\u2014]\s+", name) if p.strip()]
    title = parts[0] if parts else name
    sub = ", ".join(parts[1:])
    m = re.search(r"\b(19|20)\d{2}\b", name)
    return title, sub, int(m.group(0)) if m else None


def read_rating(path):
    """Star rating embedded in a JPEG's XMP (or a sidecar .xmp); None if absent."""
    try:
        with open(path, "rb") as fh:
            m = XMP_RATING.search(fh.read(8 * 1024 * 1024))
        if m:
            return int(m.group(1))
    except OSError:
        return None
    for sc in (path.with_suffix(".xmp"), path.with_name(path.name + ".xmp")):
        try:
            if sc.is_file():
                m = XMP_RATING.search(sc.read_bytes())
                if m:
                    return int(m.group(1))
        except OSError:
            pass
    try:  # EXIF "Rating" tag, if Pillow is installed
        from PIL import Image
        with Image.open(path) as im:
            v = im.getexif().get(0x4746)
        if v is not None:
            return int(v)
    except Exception:
        pass
    return None


def read_tags(path):
    """Keywords embedded in a JPEG's XMP (dc:subject), or in a sidecar .xmp."""
    blobs = []
    try:
        with open(path, "rb") as fh:
            blobs.append(fh.read(8 * 1024 * 1024))
    except OSError:
        return set()
    for sc in (path.with_suffix(".xmp"), path.with_name(path.name + ".xmp")):
        try:
            if sc.is_file():
                blobs.append(sc.read_bytes())
        except OSError:
            pass
    tags = set()
    for blob in blobs:
        for m in XMP_SUBJECT.finditer(blob):
            for li in XMP_LI.findall(m.group(1)):
                t = html.unescape(li.decode("utf-8", "replace")).strip()
                if t:
                    tags.add(t)
    return tags


def list_tags(src):
    """Print rating + keywords of every JPEG under src, then a keyword summary."""
    files = sorted((p for p in src.rglob("*")
                    if p.is_file() and p.suffix.lower() in IMG_EXT
                    and not any(part.startswith((".", "$")) for part in p.relative_to(src).parts)),
                   key=lambda q: [natural_key(part) for part in q.relative_to(src).parts])
    if not files:
        print("No JPEGs found.")
        return 1
    freq, n_tagged, n_rated = {}, 0, 0
    for f in files:
        tags, rating = read_tags(f), read_rating(f)
        n_tagged += bool(tags)
        n_rated += rating is not None
        for t in tags:
            freq[t] = freq.get(t, 0) + 1
        stars = "-" if rating is None else str(rating)
        print(f"{stars} stars  {f.relative_to(src)}  |  "
              f"{', '.join(sorted(tags, key=str.lower)) or '(no keywords)'}")
    print(f"\n{len(files)} files: {n_rated} with a star rating, {n_tagged} with keywords.")
    if freq:
        print("\nKeywords found (count):")
        for t, n in sorted(freq.items(), key=lambda kv: (-kv[1], kv[0].lower())):
            print(f"  {n:>4}  {t}")
    else:
        print("\nNo keywords are embedded. In the Capture One recipe, open the Metadata section and "
              "set Keywords to All (or tick 'Include keywords'), then export again.")
    return 0


YEAR_TAG = re.compile(r"(?:19|20)\d{2}")


def year_of(path):
    """The shooting year from a four-digit keyword (2011, 2012...) embedded in the JPEG, or None."""
    years = sorted(t for t in read_tags(path) if YEAR_TAG.fullmatch(t))
    return years


def images_in(folder):
    return sorted((p for p in folder.iterdir()
                   if p.is_file() and p.suffix.lower() in IMG_EXT and not p.name.startswith(".")),
                  key=natural_key)


def subfolders(folder):
    return sorted((p for p in folder.iterdir()
                   if p.is_dir() and not p.name.startswith((".", "$"))), key=natural_key)


def read_text(path):
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    return raw.decode("utf-8", errors="replace")


def read_captions(folder):
    caps, p = {}, folder / "captions.txt"
    if p.is_file():
        for line in read_text(p).splitlines():
            if "|" in line and not line.strip().startswith("#"):
                k, v = (s.strip() for s in line.split("|", 1))
                caps[k.lower()] = v
                caps[Path(k).stem.lower()] = v
    return caps


def front_matter(**kv):
    """YAML front matter; json.dumps gives safely quoted YAML scalars."""
    lines = ["---"]
    for k, v in kv.items():
        if v is None or v == "":
            continue
        if k == "resources":
            lines.append("resources:")
            for src, title, params in v:
                lines.append(f"  - src: {json.dumps(src)}")
                if title:
                    lines.append(f"    title: {json.dumps(title, ensure_ascii=False)}")
                if params:
                    lines.append("    params:")
                    for pk, pv in params.items():
                        lines.append(f"      {pk}: {json.dumps(pv, ensure_ascii=False)}")
        else:
            lines.append(f"{k}: {json.dumps(v, ensure_ascii=False)}")
    lines.append("---\n")
    return "\n".join(lines)


def write_if_changed(path, text):
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return True


def copy_if_changed(src, dst):
    st = src.stat()
    if dst.exists():
        dt = dst.stat()
        if dt.st_size == st.st_size and int(dt.st_mtime) == int(st.st_mtime):
            return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return True


# --------------------------------------------------------------------------
# planning: what should exist in content/
# --------------------------------------------------------------------------
ALWAYS = set()   # keywords (lower case) whose photographs are published whatever their rating


def pick(files, minimum, warnings, label):
    kept, unrated = [], 0
    for f in files:
        if ALWAYS and ALWAYS & {t.lower() for t in read_tags(f)}:
            kept.append(f)
            continue
        if minimum:
            r = read_rating(f)
            if r is None:
                unrated += 1
                continue
            if r < minimum:
                continue
        kept.append(f)
    if unrated:
        warnings.append(f"{label}: {unrated} photo(s) have no embedded star rating and were skipped "
                        "(Capture One: tick 'Include Rating and Color Tag' in the recipe).")
    return kept


def plan(src, minimum, root_series, warnings):
    """Return list of nodes: {'kind':'group'|'series', ...} in display order."""
    nodes = []
    loose = images_in(src)
    loose = [p for p in loose if p.stem.lower() != "cover"]
    if loose:
        nodes.append({"kind": "series", "folder": src, "title": root_series, "sub": "", "year": None,
                      "files": pick(loose, minimum, warnings, root_series), "caps": read_captions(src)})
    for d in subfolders(src):
        own = images_in(d)
        if own:
            t, s, y = parse_name(d.name)
            nodes.append({"kind": "series", "folder": d, "title": t, "sub": s, "year": y,
                          "files": pick(own, minimum, warnings, d.name), "caps": read_captions(d)})
            continue
        kids = []
        for c in subfolders(d):
            if images_in(c):
                t, s, y = parse_name(c.name)
                kids.append({"kind": "series", "folder": c, "title": t, "sub": s, "year": y,
                             "files": pick(images_in(c), minimum, warnings, f"{d.name}/{c.name}"),
                             "caps": read_captions(c)})
        if kids:
            t, s, _ = parse_name(d.name)
            nodes.append({"kind": "group", "folder": d, "title": t, "sub": s, "children": kids})
    # drop series (and groups) that ended up with no photographs
    out = []
    for n in nodes:
        if n["kind"] == "series":
            if n["files"]:
                out.append(n)
        else:
            n["children"] = [c for c in n["children"] if c["files"]]
            if n["children"]:
                out.append(n)
    return out


# --------------------------------------------------------------------------
# applying the plan
# --------------------------------------------------------------------------
def build_series(node, dest, weight, dry, stats):
    """Write one series folder; return the set of files it should contain."""
    wanted, resources, used = {"index.md"}, [], set()
    for f in node["files"]:
        name = unique(slugify(f.stem, "image"), used) + ".jpg"
        wanted.add(name)
        cap = node["caps"].get(f.name.lower()) or node["caps"].get(f.stem.lower())
        all_tags = read_tags(f)
        years = sorted(t for t in all_tags if YEAR_TAG.fullmatch(t))
        tags = sorted((t for t in all_tags if t not in years), key=str.lower)
        if not years:
            stats["no_year"].append(f.name)
        elif len(years) > 1:
            stats["many_years"].append(f"{f.name} ({', '.join(years)})")
        extra = {}
        if years:
            extra["year"] = years[0]
        if tags:
            extra["tags"] = tags
        extra["rating"] = read_rating(f) or 0
        if cap or extra:
            resources.append((name, cap, extra or None))
        if not dry:
            copy_if_changed(f, dest / name)
    date = f"{node['year']}-01-01" if node["year"] else None
    fm = front_matter(title=node["title"], description=node["sub"], date=date,
                      weight=weight, resources=resources or None)
    if not dry:
        write_if_changed(dest / "index.md", fm)
        for stray in dest.iterdir():
            if stray.is_file() and stray.name not in wanted:
                stray.unlink()
    return wanted


def sync(args):
    src = Path(args.source).expanduser()
    site = Path(args.site).expanduser()
    content = site / "content"
    if not src.is_dir():
        print(f"Source folder not found: {src}")
        return 1
    if not (site / "hugo.toml").exists() and not (site / "config").exists() \
            and not (site / "hugo.yaml").exists() and not (site / "config.toml").exists():
        print(f"{site} does not look like a Hugo site (no hugo.toml). Create one with: hugo new site <dir>")
        return 1

    warnings = []
    nodes = plan(src, args.min_rating, args.root_series, warnings)
    if not nodes:
        print("No photographs to publish." + (
            f" (Looking for {args.min_rating}+ stars embedded in the JPEGs.)" if args.min_rating else ""))
        for w in warnings:
            print("  - " + w)
        return 1

    manifest_path = content / MANIFEST
    old = set(json.loads(manifest_path.read_text())) if manifest_path.exists() else set()
    taken, managed, n_photos, n_series = set(), set(), 0, 0
    stats = {"no_year": [], "many_years": []}

    for i, node in enumerate(nodes, 1):
        slug = unique(slugify(node["title"], "album"), taken)
        managed.add(slug)
        top = content / slug
        weight = i * 10
        if node["kind"] == "series":
            files = build_series(node, top, weight, args.dry_run, stats)
            n_series += 1
            n_photos += len(node["files"])
            print(f"  series  {slug:<28} {len(node['files']):>3} photos")
            continue
        # group: _index.md + a feature image so the theme lists it
        first = node["children"][0]["files"][0]
        if not args.dry_run:
            top.mkdir(parents=True, exist_ok=True)
            write_if_changed(top / "_index.md",
                             front_matter(title=node["title"], description=node["sub"], weight=weight))
            copy_if_changed(first, top / "feature.jpg")
        kid_slugs, wanted_kids = set(), set()
        for j, kid in enumerate(node["children"], 1):
            kslug = unique(slugify(kid["title"], "series"), kid_slugs)
            wanted_kids.add(kslug)
            build_series(kid, top / kslug, j * 10, args.dry_run, stats)
            n_series += 1
            n_photos += len(kid["files"])
            print(f"  group   {slug}/{kslug:<20} {len(kid['files']):>3} photos")
        if not args.dry_run and top.exists():       # remove series folders that no longer qualify
            for d in top.iterdir():
                if d.is_dir() and d.name not in wanted_kids:
                    shutil.rmtree(d)

    # remove top-level folders we generated earlier that are gone now
    for gone in sorted(old - managed):
        print(f"  removed {gone}")
        if not args.dry_run:
            shutil.rmtree(content / gone, ignore_errors=True)

    if not args.dry_run:
        content.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(sorted(managed), indent=1), encoding="utf-8")
        home = content / "_index.md"
        if not home.exists():
            home.write_text(
                "---\ntitle: " + json.dumps(args.title, ensure_ascii=False) + "\n"
                "cascade:\n  build:\n    publishResources: false\n---\n", encoding="utf-8")
            print("  wrote content/_index.md (originals are not published, no Download button)")

    print(f"\n{'Would sync' if args.dry_run else 'Synced'}: {n_series} series, {n_photos} photographs "
          f"-> {content}")
    for w in warnings:
        print("  - " + w)
    if stats["no_year"]:
        shown = ", ".join(stats["no_year"][:5]) + (" ..." if len(stats["no_year"]) > 5 else "")
        print(f"  - {len(stats['no_year'])} photo(s) have no year keyword (2011, 2012...) and will show no year: {shown}")
        if len(stats["no_year"]) == n_photos:
            print("    None has one. In the Capture One recipe, set Metadata > Keywords to All, then export again.")
    if stats["many_years"]:
        print(f"  - {len(stats['many_years'])} photo(s) have more than one year keyword; the earliest is used: "
              + ", ".join(stats["many_years"][:5]))

    if args.build and not args.dry_run:
        print("\nRunning: hugo --minify")
        return subprocess.call(["hugo", "--minify"], cwd=site)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Mirror exported photos into a Hugo gallery content tree.")
    ap.add_argument("source", help="folder with exported JPEGs (groups/series as sub-folders)")
    ap.add_argument("--site", default=".", help="Hugo site folder (default: current folder)")
    ap.add_argument("--min-rating", type=int, default=5, choices=range(0, 6), metavar="0-5",
                    help="publish only photos with at least this many embedded stars (default 5; 0 = all)")
    ap.add_argument("--title", default="Photographs", help="site title written to a new content/_index.md")
    ap.add_argument("--root-series", default="Selected work",
                    help="album name for loose photos placed directly in the source folder")
    ap.add_argument("--always-include", action="append", default=[], metavar="KEYWORD",
                    help="publish photos carrying this keyword whatever their star rating (repeatable)")
    ap.add_argument("--list-tags", action="store_true",
                    help="only list the star rating and keywords embedded in the exported JPEGs; write nothing")
    ap.add_argument("--dry-run", action="store_true", help="show what would change without writing")
    ap.add_argument("--build", action="store_true", help="run `hugo --minify` afterwards")
    args = ap.parse_args(argv)
    ALWAYS.update(k.lower() for k in args.always_include)
    if args.list_tags:
        src = Path(args.source).expanduser()
        return list_tags(src) if src.is_dir() else (print(f"Source folder not found: {src}") or 1)
    return sync(args)


if __name__ == "__main__":
    sys.exit(main())
