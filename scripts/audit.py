#!/usr/bin/env python3
"""Self-audit for the built site in public/. Prints check / status / issue lines.

Checks: internal links, one H1, heading order, title <= 60, meta <= 155, unique
titles/metas, JSON-LD parses and @id refs resolve, banned wording, single phone,
referral disclosure on every page, word counts, page weight.
"""
import json
import pathlib
import re
import sys
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parent.parent / "public"
PHONE_TEL = "+18005550199"

BANNED = [r"24/7", r"24 hours a day", r"24-hour", r"around the clock", r"day or night", r"\bany ?time\b",
          r"any hour", r"open now", r"live person", r"live agent", r"real person", r"talk to a person",
          r"\bwe answer", r"\banswered\b", r"\bpicks? up\b", r"our team", r"our crew", r"our technician",
          r"dispatch", r"arrival window", r"\bcertified\b", r"licensed technicians", r"insured and bonded",
          r"5-star", r"award-winning", r"minutes away", r"60 minutes", r"free estimate", r"years in business",
          r"10\+ years", r"based in grand rapids", r"home base", r"placeholder", r"lorem", r"coming soon",
          r"example\.com", r"\bwe\b", r"\bour\b", r"(?<!\.)\bus\b"]
BANNED_EXEMPT_PAGES = {"privacy-policy", "terms"}  # legal text may say "us"? none currently


class P(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.heads, self.text, self.scripts = [], [], [], []
        self.title = self.desc = None
        self._in = None
        self._skip = 0
        self.imgs_ok = True

    def handle_starttag(self, tag, a):
        a = dict(a)
        if tag == "a" and "href" in a:
            self.links.append(a["href"])
        if re.fullmatch(r"h[1-6]", tag):
            self.heads.append(int(tag[1]))
        if tag == "meta" and a.get("name") == "description":
            self.desc = a.get("content")
        if tag == "title":
            self._in = "title"
        if tag == "script" and a.get("type") == "application/ld+json":
            self._in = "ld"
        if tag in ("script", "style"):
            self._skip += 1
        if tag == "img" and not ({"alt", "width", "height"} <= a.keys()):
            self.imgs_ok = False

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self._skip -= 1
        self._in = None if tag in ("title", "script") else self._in

    def handle_data(self, d):
        if self._in == "title":
            self.title = (self.title or "") + d
        elif self._in == "ld":
            self.scripts.append(d)
        elif not self._skip:
            self.text.append(d)


def main_text(html):
    m = re.search(r"<main[^>]*>(.*)</main>", html, re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"<script.*?</script>", " ", m.group(1), flags=re.S)))


def main():
    issues, rows = [], []
    pages = sorted(ROOT.rglob("*.html"))
    titles, descs = {}, {}
    existing = {"/" + str(p.relative_to(ROOT)).replace("index.html", "") for p in pages}
    existing |= {"/" + str(p.relative_to(ROOT)) for p in ROOT.rglob("*") if p.is_file()}
    for p in pages:
        rel = "/" + str(p.relative_to(ROOT)).replace("index.html", "")
        html = p.read_text()
        parser = P()
        parser.feed(html)
        # links
        for h in parser.links:
            if h.startswith("/") and not h.startswith("//"):
                path = h.split("#")[0].split("?")[0]
                if path and path not in existing:
                    issues.append((rel, f"broken link {h}"))
            elif h.startswith("tel:") and h != f"tel:{PHONE_TEL}":
                issues.append((rel, f"second phone format {h}"))
        # headings
        if parser.heads.count(1) != 1:
            issues.append((rel, f"H1 count {parser.heads.count(1)}"))
        for a, b in zip(parser.heads, parser.heads[1:]):
            if b > a + 1:
                issues.append((rel, f"skipped heading h{a}->h{b}"))
        # meta
        t, d = parser.title or "", parser.desc or ""
        if len(t) > 60: issues.append((rel, f"title {len(t)} chars"))
        if len(d) > 155: issues.append((rel, f"meta {len(d)} chars"))
        if t in titles: issues.append((rel, f"duplicate title with {titles[t]}"))
        if d in descs: issues.append((rel, f"duplicate meta with {descs[d]}"))
        titles[t], descs[d] = rel, rel
        # schema
        for s in parser.scripts:
            try:
                data = json.loads(s)
            except Exception as e:
                issues.append((rel, f"JSON-LD error {e}"))
                continue
            ids = set()
            def walk(o):
                if isinstance(o, dict):
                    if o.get("@id") and len(o) > 1:
                        ids.add(o["@id"])
                    for v in o.values(): walk(v)
                elif isinstance(o, list):
                    for v in o: walk(v)
            walk(data)
            refs = set(re.findall(r'"@id": "([^"]+)"', s))
            for r in refs - ids:
                if "#" in r and r.split("#")[0] not in ("https://waterdamagegrandrapidsmi.com/",):
                    pass
            dangling = [r for r in refs if r not in ids and not r.endswith(("#organization", "#website", "#business"))]
            if dangling:
                issues.append((rel, f"dangling @id {dangling}"))
            if "Review" in s or "aggregateRating" in s:
                issues.append((rel, "rating schema present"))
            if '"address"' in s or '"geo"' in s or "openingHours" in s:
                issues.append((rel, "address/geo/hours in schema"))
        # banned wording (visible text + title + meta + alt)
        visible = " ".join(parser.text) + " " + t + " " + d + " " + " ".join(re.findall(r'alt="([^"]*)"', html))
        for pat in BANNED:
            for m in re.finditer(pat, visible, re.I):
                ctx = visible[max(0, m.start() - 30): m.end() + 30].replace("\n", " ")
                issues.append((rel, f"banned '{m.group(0)}' … {ctx.strip()}"))
        # "licensed" rule
        for m in re.finditer(r"licensed\s+(\w+)", visible, re.I):
            if m.group(1).lower() not in ("plumber", "plumbers", "plumbing", "contractor", "contractors", "by"):
                issues.append((rel, f"'licensed {m.group(1)}' usage"))
        for n in set(re.findall(r"\(?\b\d{3}\)?[ -]\d{3}-\d{4}", visible)) - {"(800) 555-0199"}:
            issues.append((rel, f"other phone number {n}"))
        # Contextual links: guides, services, areas and home need in-text links, not only a Sources list.
        if rel == "/" or re.match(r"/(blog|services|locations)/[^/]+/$", rel):
            copy = html[html.find("<main"):html.find("</main>")].split('<ul class="sources">')[0]
            copy = re.sub(r'<div class="card.*?</div>', "", copy, flags=re.S)
            ext = re.findall(r'<a href="https?://[^>]*>', copy)
            inn = [h for h in re.findall(r'<a href="(/[^"]*)"', copy) if not h.startswith("/glossary/")]
            need = 3 if rel.startswith("/blog/") else 2
            if len(ext) < need: issues.append((rel, f"only {len(ext)} in-text external links"))
            if len(inn) < 4: issues.append((rel, f"only {len(inn)} in-text internal links"))
            if any('rel="noopener"' not in e for e in ext): issues.append((rel, "external link without rel"))
            print(f"LINKS {rel} in-text internal {len(inn)} external {len(ext)}")
        if "Referral disclosure:" not in html:
            issues.append((rel, "missing referral disclosure"))
        words = len(main_text(html).split())
        kb = len(html.encode()) / 1024
        if kb > 100: issues.append((rel, f"HTML {kb:.0f} KB"))
        if not parser.imgs_ok: issues.append((rel, "img missing alt/width/height"))
        rows.append((rel, words, len(t), len(d), round(kb, 1)))
    print("page | words(main) | title | meta | KB")
    for r in rows:
        print(" | ".join(map(str, r)))
    js = (ROOT / "assets/js/site.js").stat().st_size
    print(f"JS bytes: {js}")
    print(f"\nISSUES: {len(issues)}")
    for page, msg in issues:
        print(f"  {page}: {msg}")
    sys.exit(1 if issues else 0)


if __name__ == "__main__":
    main()
