#!/usr/bin/env python3
"""Static site builder for Rapids Water Cleanup.

Reads page fragments from scripts/content/*.html (each starts with a JSON
meta block inside <!--META ... -->) and writes clean-folder HTML to the repo
root. Run from anywhere:  python3 scripts/build.py

Every brand, phone and domain value lives in SITE below, so swapping the
phone number is a one-line change followed by a rebuild.
"""
import json
import re
import pathlib
import datetime

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONTENT = ROOT / "scripts" / "content"
STATIC = ROOT / "static"
OUT = ROOT / "public"

SITE = {
    "brand": "Rapids Water Cleanup",
    "domain": "https://waterdamagegrandrapidsmi.com",
    # TODO before launch: replace with the LeadSmart tracking number.
    "phone_display": "(800) 555-0199",
    "phone_tel": "+18005550199",
    "owner": "Anjam Javed",
    "city": "Grand Rapids",
    "state": "MI",
    "state_full": "Michigan",
    "county": "Kent County",
    "updated": "2026-12-22",
    "updated_human": "December 22, 2026",
}

# Navigation and footer. Service and location links are added to NAV once
# those pages exist (Build 2 onward), so no link ever points at a missing page.
NAV = [
    ("/", "Home"),
    ("/services/", "Services"),
    ("/locations/", "Locations"),
    ("/blog/", "Guides"),
    ("/about/", "About"),
    ("/contact/", "Contact"),
]

# All planned services. A card links only when its page has been built.
SERVICES = [
    ("sump-pump-failure-cleanup", "Sump pump failure cleanup", "Water removal and drying after a pump quits, loses power or falls behind."),
    ("flooded-basement-cleanup", "Flooded basement cleanup", "Pumping, sorting, cleaning and drying a basement that has taken on water."),
    ("emergency-water-removal", "Emergency water removal", "Extraction of standing water from floors, carpet and lower levels, then drying."),
    ("burst-pipe-water-damage", "Burst pipe water damage", "Cleanup after a frozen or split pipe soaks ceilings, walls and floors."),
    ("sewage-backup-cleanup", "Sewage backup cleanup", "Safe removal of contaminated water and materials after a drain or sewer backup."),
    ("water-damage-repair", "Water damage repair", "Drywall, ceiling, floor and trim repair once the structure is dry."),
]
# Location pages: (slug, label, short description). "grand-rapids" is the home page.
LOCATIONS = [
    ("grand-rapids", "Grand Rapids", "The home page covers the city itself."),
    ("wyoming", "Wyoming", "Buck Creek, postwar basements and a city that checks its side of a backup at no charge."),
    ("kentwood", "Kentwood", "Finished basements, condos and businesses, with sewer service split at Breton Avenue."),
    ("walker", "Walker", "Flash floods, walkout basements and the Turner Avenue riverfront."),
    ("grandville", "Grandville", "Where Buck Creek meets the Grand River and groundwater pushes up."),
    ("east-grand-rapids", "East Grand Rapids", "Plaster, hardwood and clay sewer lines around Reeds Lake."),
    ("hudsonville-jenison", "Hudsonville and Jenison", "Hard-working sump pumps in Georgetown Township, Ottawa County."),
]


def loc_href(slug):
    return "/" if slug == "grand-rapids" else f"/locations/{slug}/"


BUILT = set()  # filled in main() with every built path
POSTS = []     # list of post meta dicts, filled in main()
GLOSSARY = json.loads((ROOT / "scripts" / "glossary.json").read_text()) if (ROOT / "scripts" / "glossary.json").exists() else []


def slugify(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def post_cards(paths):
    out = []
    for pth in paths:
        m = next((x for x in POSTS if x["path"] == pth), None)
        if not m:
            continue
        out.append(f'<div class="card post-card"><img src="{m["path"]}cover.webp" alt="{m["post"]["alt"]}" width="1200" height="630" loading="lazy">'
                   f'<p class="post-cat">{m["post"]["category"]}</p><h3><a href="{m["path"]}">{m["h1"]}</a></h3><p>{m["post"]["card"]}</p></div>')
    return '<div class="cards">' + "".join(out) + "</div>" if out else ""


def guides_for(path):
    """Posts that support this money page, listed first, max 3."""
    own = [m["path"] for m in POSTS if m["post"].get("supports") == path]
    extra = [m["path"] for m in POSTS if path in m["post"].get("alsoSupports", []) and m["path"] not in own]
    return (own + extra)[:3]


def page_label(href):
    for slug, name, _ in SERVICES:
        if href == f"/services/{slug}/":
            return name
    for slug, name, _ in LOCATIONS:
        if href == f"/locations/{slug}/":
            return re.sub(r"\s*\(.*?\)", "", name)
    for m in POSTS:
        if m["path"] == href:
            return m["h1"]
    return {"/about/": "About Rapids Water Cleanup", "/": "Water damage restoration in Grand Rapids"}.get(href, href)


def glossary_link(html, limit=4):
    """Link the first mention of up to `limit` glossary terms inside <p> text (not in links or headings)."""
    if not GLOSSARY:
        return html
    terms = sorted(GLOSSARY, key=lambda g: -len(g["term"]))
    done = len(re.findall(r'href="/glossary/#', html))
    used = set()
    parts = re.split(r"(<[^>]+>)", html)
    in_p = in_a = in_box = in_list = 0
    for i, part in enumerate(parts):
        if part.startswith("<"):
            tag = part.lower()
            # Plain <p> and body lists only: skip hero leads, notes, cards and call boxes.
            if tag == "<p>": in_p = 1
            elif tag == "</p>": in_p = 0
            elif tag in ('<ul class="checks">', '<ol class="steps">'): in_list = 1
            elif tag in ("</ul>", "</ol>"): in_list = 0
            elif tag == "<li>" and in_list: in_p = 1
            elif tag == "</li>": in_p = 0
            elif tag == '<div class="cta-box">' or tag.startswith('<div class="card'): in_box = 1
            elif tag == "</div>": in_box = 0
            elif tag.startswith("<a "): in_a += 1
            elif tag.startswith("</a"): in_a -= 1
            continue
        if not in_p or in_a or in_box or done >= limit:
            continue
        for g in terms:
            if done >= limit:
                break
            if g["term"] in used:
                continue
            m = re.search(r"\b(" + re.escape(g["term"]) + r")\b", part, re.I)
            if m:
                a = f'<a href="/glossary/#{slugify(g["term"])}">{m.group(1)}</a>'
                part = part[:m.start()] + a + part[m.end():]
                used.add(g["term"]); done += 1
                # stop scanning this text chunk to avoid linking inside the new anchor
                break
        parts[i] = part
    return "".join(parts)
FOOTER_LINKS = [
    ("/services/", "Services"),
    ("/locations/", "Locations"),
    ("/blog/", "Guides"),
    ("/glossary/", "Glossary"),
    ("/about/", "About"),
    ("/contact/", "Contact"),
    ("/disclaimer/", "Disclaimer"),
    ("/editorial-policy/", "Editorial policy"),
    ("/privacy-policy/", "Privacy policy"),
    ("/terms/", "Terms of use"),
    ("/accessibility/", "Accessibility"),
]

PHONE_ICON = ('<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="currentColor">'
              '<path d="M6.6 10.8a15.1 15.1 0 0 0 6.6 6.6l2.2-2.2a1 1 0 0 1 1-.25 11.4 11.4 0 0 0 3.6.57 1 1 0 0 1 1 1V20a1 1 0 0 1-1 1A17 17 0 0 1 3 4a1 1 0 0 1 1-1h3.5a1 1 0 0 1 1 1c0 1.25.2 2.45.57 3.57a1 1 0 0 1-.25 1z"/></svg>')

LOGO_SVG = ('<svg aria-hidden="true" width="34" height="34" viewBox="0 0 40 40">'
            '<rect width="40" height="40" rx="9" fill="#232a5c"/>'
            '<path d="M20 6c5 6.5 8 10.6 8 14.6a8 8 0 0 1-16 0C12 16.6 15 12.500 20 6z" fill="#8fd0f2"/>'
            '<path d="M6 31c3.500-3 6-3 9.300 0s6 3 9.400 0 6-3 9.300 0" fill="none" stroke="#ff9a6b" stroke-width="3.200" stroke-linecap="round"/></svg>')


def call_button(cls="btn btn-call", label=None):
    label = label or f"Call {SITE['phone_display']}"
    return f'<a class="{cls}" href="tel:{SITE["phone_tel"]}">{PHONE_ICON}<span>{label}</span></a>'


def expand(text):
    """Replace {{tokens}} in fragments."""
    tokens = {
        "BRAND": SITE["brand"],
        "PHONE": SITE["phone_display"],
        "TEL": SITE["phone_tel"],
        "DOMAIN": SITE["domain"],
        "OWNER": SITE["owner"],
        "UPDATED": SITE["updated_human"],
        "CALL_BUTTON": call_button(),
        "CALL_BUTTON_LIGHT": call_button("btn btn-light"),
    }
    for k, v in tokens.items():
        text = text.replace("{{" + k + "}}", v)
    text = text.replace("{{SERVICE_CARDS}}", service_cards([s[0] for s in SERVICES]))
    text = text.replace("{{AREA_PILLS}}", area_pills())
    text = text.replace("{{LOCATION_CARDS}}", location_cards([l[0] for l in LOCATIONS]))
    text = re.sub(r"\{\{POSTS:([a-z0-9,/-]+)\}\}", lambda m: post_cards(m.group(1).split(",")), text)
    text = text.replace("{{ALL_POSTS}}", post_cards([m["path"] for m in POSTS]))
    text = re.sub(r"\{\{NEARBY:([a-z0-9,-]+)\}\}", lambda m: location_cards(m.group(1).split(",")), text)
    text = re.sub(r"\{\{RELATED:([a-z0-9,-]+)\}\}", lambda m: service_cards(m.group(1).split(",")), text)
    return text


def unlink_unbuilt(html):
    """Turn links to planned-but-unbuilt pages into plain text."""
    def fix(m):
        href = m.group(1)
        if href.startswith(("/services/", "/locations/", "/blog/")) and href not in BUILT:
            return m.group(2)
        return m.group(0)
    return re.sub(r'<a href="(/[^"#]*)">(.*?)</a>', fix, html)


def area_pills():
    items = []
    for slug, label, _ in LOCATIONS:
        href = loc_href(slug)
        items.append(f'<li><a href="{href}">{label}</a></li>' if href in BUILT else f"<li>{label}</li>")
    return '<ul class="pill-list">' + "".join(items) + "</ul>"


def location_cards(slugs):
    out = []
    for slug in slugs:
        s = next(x for x in LOCATIONS if x[0] == slug)
        href = loc_href(slug)
        title = f'<a href="{href}">{s[1]}</a>' if href in BUILT else s[1]
        out.append(f'<div class="card"><h3>{title}</h3><p>{s[2]}</p></div>')
    return '<div class="cards">' + "".join(out) + "</div>"


def service_cards(slugs):
    out = []
    for slug in slugs:
        s = next(x for x in SERVICES if x[0] == slug)
        href = f"/services/{slug}/"
        title = f'<a href="{href}">{s[1]}</a>' if href in BUILT else s[1]
        out.append(f'<div class="card"><h3>{title}</h3><p>{s[2]}</p></div>')
    return '<div class="cards">' + "".join(out) + "</div>"


def disclosure():
    return (f'<p class="disclosure"><strong>Referral disclosure:</strong> {SITE["brand"]} is a referral service '
            'and does not perform restoration, mold or repair work. Calls may be connected to independent, '
            'participating local service providers and may be recorded for quality and training. Providers are '
            'responsible for their own licenses, insurance, pricing and work. '
            f'{SITE["brand"]} may be compensated when calls are connected. '
            '<a href="/disclaimer/">Read the full disclaimer</a>.</p>')


def header(path):
    links = "".join(
        f'<li><a href="{href}"{" aria-current=\"page\"" if href == path else ""}>{label}</a></li>'
        for href, label in NAV)
    return f'''<a class="skip" href="#main">Skip to content</a>
<header class="site-header">
  <div class="wrap head-row">
    <a class="logo" href="/" aria-label="{SITE['brand']} home">{LOGO_SVG}<span>Rapids <b>Water</b> Cleanup</span></a>
    <nav aria-label="Main"><ul class="nav">{links}</ul></nav>
    {call_button("btn btn-call head-call")}
  </div>
</header>'''


def breadcrumb_html(crumbs):
    if not crumbs:
        return ""
    items = ['<li><a href="/">Home</a></li>']
    for i, (href, label) in enumerate(crumbs):
        if i == len(crumbs) - 1:
            items.append(f'<li aria-current="page">{label}</li>')
        else:
            items.append(f'<li><a href="{href}">{label}</a></li>')
    return f'<nav class="crumbs wrap" aria-label="Breadcrumb"><ol>{"".join(items)}</ol></nav>'


def breadcrumb_schema(path, crumbs):
    if not crumbs:
        return None
    elems = [{"@type": "ListItem", "position": 1, "name": "Home", "item": SITE["domain"] + "/"}]
    for i, (href, label) in enumerate(crumbs, start=2):
        elems.append({"@type": "ListItem", "position": i, "name": label, "item": SITE["domain"] + href})
    return {"@type": "BreadcrumbList", "@id": SITE["domain"] + path + "#breadcrumb", "itemListElement": elems}


def footer():
    links = "".join(f'<li><a href="{h}">{l}</a></li>' for h, l in FOOTER_LINKS)
    year = datetime.date.fromisoformat(SITE["updated"]).year
    return f'''<section class="call-band" aria-label="Call {SITE['brand']}">
  <div class="wrap band-row">
    <div><h2 class="band-title">Water where it should not be?</h2>
    <p>Call to be connected with an independent water damage provider serving Grand Rapids.</p></div>
    {call_button("btn btn-light")}
  </div>
</section>
<footer class="site-footer">
  <div class="wrap foot-grid">
    <div>
      <a class="logo logo-foot" href="/">{LOGO_SVG}<span>Rapids <b>Water</b> Cleanup</span></a>
      <p>A referral service connecting Grand Rapids, Michigan property owners with independent local water damage restoration providers.</p>
      <p><a class="foot-phone" href="tel:{SITE['phone_tel']}">{SITE['phone_display']}</a></p>
    </div>
    <nav aria-label="Footer"><h2 class="foot-h">Company</h2><ul class="foot-links">{links}</ul></nav>
    <div><h2 class="foot-h">Service area</h2>
      <p>Grand Rapids, Michigan, plus Wyoming, Kentwood, Walker, Grandville, East Grand Rapids, Hudsonville and Jenison. See <a href="/locations/">all areas</a>.</p>
    </div>
  </div>
  <div class="wrap">{disclosure()}
    <p class="copy">&copy; {year} {SITE['brand']}. All rights reserved.</p>
  </div>
</footer>
<div class="mobile-call">{call_button("btn btn-call", "Call now: " + SITE['phone_display'])}</div>'''


def org_nodes():
    d = SITE["domain"]
    return [
        {
            "@type": "Organization",
            "@id": d + "/#organization",
            "name": SITE["brand"],
            "url": d + "/",
            "logo": d + "/assets/img/logo.svg",
            "telephone": SITE["phone_tel"],
            "publishingPrinciples": d + "/editorial-policy/",
        },
        {
            "@type": "WebSite",
            "@id": d + "/#website",
            "url": d + "/",
            "name": SITE["brand"],
            "publisher": {"@id": d + "/#organization"},
            "inLanguage": "en-US",
        },
    ]


def render(meta, body):
    path = meta["path"]
    d = SITE["domain"]
    url = d + path
    crumbs = meta.get("crumbs", [])
    graph = []
    if meta.get("org", True):
        graph += org_nodes()
    webpage = {
        "@type": meta.get("pageType", "WebPage"),
        "@id": url + "#webpage",
        "url": url,
        "name": meta["title"],
        "description": meta["description"],
        "isPartOf": {"@id": d + "/#website"},
        "inLanguage": "en-US",
        "dateModified": SITE["updated"],
    }
    if crumbs:
        webpage["breadcrumb"] = {"@id": url + "#breadcrumb"}
    for k in ("about", "mentions", "citation"):
        if k in meta:
            webpage[k] = meta[k]
    graph.append(webpage)
    bc = breadcrumb_schema(path, crumbs)
    if bc:
        graph.append(bc)
    graph += meta.get("extraSchema", [])
    if meta.get("glossary"):
        graph.append({
            "@type": "DefinedTermSet",
            "@id": url + "#terms",
            "name": "Water damage glossary",
            "hasDefinedTerm": [{"@type": "DefinedTerm", "@id": url + "#" + slugify(g["term"]), "name": g["term"], "description": g["def"],
                                "inDefinedTermSet": {"@id": url + "#terms"}} for g in GLOSSARY],
        })
        letters = sorted({g["term"][0].upper() for g in GLOSSARY})
        nav = '<ul class="letters" aria-label="Jump to letter">' + "".join(f'<li><a href="#letter-{l}">{l}</a></li>' for l in letters) + "</ul>"
        blocks = []
        for l in letters:
            items = "".join(f'<dt id="{slugify(g["term"])}">{g["term"]}</dt><dd>{g["def"]} See: <a href="{g["link"]}">{page_label(g["link"])}</a>.</dd>'
                            for g in sorted(GLOSSARY, key=lambda g: g["term"].lower()) if g["term"][0].upper() == l)
            blocks.append(f'<h2 id="letter-{l}">{l}</h2><dl class="glossary">{items}</dl>')
        body = body.replace("{{GLOSSARY}}", nav + "".join(blocks))
    if "{{GUIDES}}" in body:
        g = guides_for(path)
        body = body.replace("{{GUIDES}}", (f'<h2>Helpful guides</h2>{post_cards(g)}<div style="height:34px"></div>' if g else ""))
    if meta.get("service"):
        sv = meta["service"]
        graph.append({
            "@type": "Service",
            "@id": url + "#service",
            "name": sv["name"],
            "serviceType": sv.get("serviceType", sv["name"]),
            "description": meta["description"],
            "url": url,
            "provider": {"@id": d + "/#business"},
            "areaServed": {"@type": "City", "name": "Grand Rapids", "sameAs": "https://en.wikipedia.org/wiki/Grand_Rapids,_Michigan",
                           "containedInPlace": {"@type": "AdministrativeArea", "name": "Kent County"}},
            "availableChannel": {"@type": "ServiceChannel", "servicePhone": {"@type": "ContactPoint", "telephone": SITE["phone_tel"], "contactType": "customer service"}},
        })
    if meta.get("place"):
        pl = meta["place"]
        graph.append({
            "@type": "Service",
            "@id": url + "#service",
            "name": f"Water damage restoration in {pl['name']}",
            "serviceType": "Water damage restoration",
            "description": meta["description"],
            "url": url,
            "provider": {"@id": d + "/#business"},
            "areaServed": {k: v for k, v in {"@type": pl.get("type", "Place"), "name": pl["name"], "sameAs": pl.get("sameAs"),
                           "containedInPlace": {"@type": "AdministrativeArea", "name": pl.get("county", "Kent County")}}.items() if v},
            "availableChannel": {"@type": "ServiceChannel", "servicePhone": {"@type": "ContactPoint", "telephone": SITE["phone_tel"], "contactType": "customer service"}},
        })
    if meta.get("sources"):
        webpage["citation"] = [{"@type": "CreativeWork", "name": n, "url": u} for n, u in meta["sources"]]
        src = "".join(f'<li><a href="{u}" target="_blank" rel="noopener">{n}</a></li>' for n, u in meta["sources"])
        note = "" if meta.get("post") else f'<p class="note">Last reviewed {SITE["updated_human"]}. This page is general information, not professional, insurance or legal advice. See the <a href="/editorial-policy/">editorial policy</a>.</p>'
        body = body.replace("{{SOURCES}}", f'<h2>Sources</h2><ul class="sources">{src}</ul>{note}')
    if meta.get("post"):
        pm = meta["post"]
        words = len(re.sub(r"<[^>]+>", " ", expand(body)).split())
        img = d + path + "cover.jpg"
        graph.append({
            "@type": "BlogPosting",
            "@id": url + "#article",
            "headline": meta["h1"],
            "description": meta["description"],
            "image": {"@type": "ImageObject", "url": img, "width": 1200, "height": 630},
            "datePublished": pm["published"],
            "dateModified": pm.get("updated", pm["published"]),
            "author": {"@type": "Organization", "name": SITE["brand"] + " Editorial", "url": d + "/editorial-policy/"},
            "publisher": {"@id": d + "/#organization"},
            "mainEntityOfPage": {"@id": url + "#webpage"},
            "inLanguage": "en-US",
            "wordCount": words,
            "articleSection": pm["category"],
            "citation": [{"@type": "CreativeWork", "name": n, "url": u} for n, u in meta.get("sources", [])],
        })
        mins = max(1, round(words / 200))
        pub_h = datetime.date.fromisoformat(pm["published"]).strftime("%B %-d, %Y")
        upd_h = datetime.date.fromisoformat(pm.get("updated", pm["published"])).strftime("%B %-d, %Y")
        head = (f'<section class="post-head"><div class="wrap narrow"><p class="post-cat">{pm["category"]}</p><h1>{meta["h1"]}</h1>'
                f'<p class="byline">By {SITE["brand"]} Editorial · Published {pub_h} · Updated {upd_h} · {mins} min read</p>'
                f'<picture><source srcset="{path}cover.webp" type="image/webp"><img class="post-img" src="{path}cover.jpg" alt="{pm["alt"]}" width="1200" height="630" fetchpriority="high"></picture></div></section>')
        author = (f'<div class="author-box"><p><strong>About this article.</strong> Written by {SITE["brand"]} Editorial and checked against the sources listed above. '
                  f'Last updated {upd_h}. General information, not legal, insurance or professional advice. '
                  f'See the <a href="/editorial-policy/">editorial policy</a> and <a href="/disclaimer/">disclaimer</a>.</p></div>')
        body = head + body.replace("{{AUTHOR}}", author)
        body = body.replace("{{RELATED_POSTS}}", post_cards(pm.get("related", [])))
        body = glossary_link(body)
    elif meta.get("service") or meta.get("place") or path == "/":
        body = glossary_link(body, 3)
    if meta.get("faq"):
        graph.append({
            "@type": "FAQPage",
            "@id": url + "#faq",
            "mainEntity": [
                {"@type": "Question", "name": q,
                 "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", expand(a))}}
                for q, a in meta["faq"]
            ],
        })
        faq_html = "".join(f"<details><summary>{q}</summary><p>{expand(a)}</p></details>" for q, a in meta["faq"])
        body = body.replace("{{FAQ}}", f'<div class="faq">{faq_html}</div>')
    schema = json.dumps({"@context": "https://schema.org", "@graph": graph}, indent=1, ensure_ascii=False)

    robots = meta.get("robots", "index,follow")
    canonical = "" if robots.startswith("noindex") else f'<link rel="canonical" href="{url}">'
    og_image = d + (path + "cover.jpg" if meta.get("post") else "/assets/img/og-default.png")
    html = f'''<!DOCTYPE html>
<html lang="en-US">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{meta["title"]}</title>
<meta name="description" content="{meta["description"]}">
<meta name="robots" content="{robots}">
{canonical}
<meta property="og:type" content="{"article" if meta.get("post") else "website"}">{f'<meta property="article:published_time" content="{meta["post"]["published"]}">' if meta.get("post") else ""}
<meta property="og:site_name" content="{SITE["brand"]}">
<meta property="og:title" content="{meta["title"]}">
<meta property="og:description" content="{meta["description"]}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{og_image}">
<meta property="og:locale" content="en_US">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{meta["title"]}">
<meta name="twitter:description" content="{meta["description"]}">
<meta name="twitter:image" content="{og_image}">
<meta name="theme-color" content="#232a5c">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon.ico" sizes="any">
<link rel="apple-touch-icon" href="/assets/img/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
<style>{CRITICAL_CSS}</style>
<link rel="preload" href="/assets/css/site.css?v={ASSET_V}" as="style" onload="this.onload=null;this.rel='stylesheet'">
<noscript><link rel="stylesheet" href="/assets/css/site.css?v={ASSET_V}"></noscript>
<script type="application/ld+json">
{schema}
</script>
</head>
<body>
{header(path)}
{breadcrumb_html(crumbs)}
<main id="main">
{unlink_unbuilt(expand(body))}
</main>
{footer()}
<script src="/assets/js/site.js?v={ASSET_V}" defer></script>
</body>
</html>
'''
    return html


import hashlib
ASSET_V = hashlib.sha1((STATIC / "assets/css/site.css").read_bytes() + (STATIC / "assets/js/site.js").read_bytes()).hexdigest()[:8]
CRITICAL_CSS = (ROOT / "scripts" / "critical.css").read_text().strip() if (ROOT / "scripts" / "critical.css").exists() else ""


def parse(fragment_path):
    raw = fragment_path.read_text()
    m = re.match(r"\s*<!--META\s*(\{.*?\})\s*-->\s*(.*)", raw, re.S)
    if not m:
        raise SystemExit(f"Missing META block in {fragment_path}")
    meta = json.loads(m.group(1))
    return meta, m.group(2)


def make_cover(m):
    """1200x630 branded cover with H1 and category: cover.jpg + cover.webp in the post folder."""
    import subprocess, textwrap, html as _h
    from PIL import Image
    out = OUT / m["path"].strip("/")
    out.mkdir(parents=True, exist_ok=True)
    lines = textwrap.wrap(_h.unescape(m["h1"]), 27)[:4]
    tspans = "".join(f'<tspan x="80" dy="{0 if i == 0 else 70}">{_h.escape(l)}</tspan>' for i, l in enumerate(lines))
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630">
<rect width="1200" height="630" fill="#232a5c"/><path d="M0 560c100-50 200-50 300 0s200 50 300 0 200-50 300 0 200 50 300 0v70H0z" fill="#34409a"/>
<path d="M0 585c100-40 200-40 300 0s200 40 300 0 200-40 300 0 200 40 300 0" fill="none" stroke="#ff9a6b" stroke-width="7"/>
<path transform="translate(0 340)" d="M1070 60c30 39 48 64 48 88a48 48 0 0 1-96 0c0-24 18-49 48-88z" fill="#8fd0f2"/>
<rect x="80" y="70" width="{44 + 16*len(_h.unescape(m["post"]["category"]))}" height="46" rx="23" fill="#ff9a6b"/>
<text x="100" y="101" font-family="DejaVu Sans" font-size="24" font-weight="bold" fill="#232a5c">{m["post"]["category"]}</text>
<text x="80" y="220" font-family="DejaVu Sans" font-size="58" font-weight="bold" fill="#ffffff">{tspans}</text>
<text x="80" y="490" font-family="DejaVu Sans" font-size="28" fill="#ff9a6b" font-weight="bold">Rapids Water Cleanup · Guides</text>
</svg>'''
    svg_path = out / "cover.svg"
    svg_path.write_text(svg)
    png = out / "cover.png"
    subprocess.run(["rsvg-convert", "-w", "1200", "-h", "630", str(svg_path), "-o", str(png)], check=True)
    im = Image.open(png).convert("RGB")
    im.save(out / "cover.jpg", quality=82, optimize=False)
    im.save(out / "cover.webp", quality=80)
    png.unlink(); svg_path.unlink()


def main():
    import shutil
    if OUT.exists():
        shutil.rmtree(OUT)
    shutil.copytree(STATIC, OUT)
    built = []
    frags = [(f, *parse(f)) for f in sorted(CONTENT.glob("*.html"))]
    BUILT.update(m["path"] for _, m, _ in frags)
    POSTS.extend(sorted([m for _, m, _ in frags if m.get("post")], key=lambda m: m["post"]["published"], reverse=True))
    for m in POSTS:
        make_cover(m)
    for frag, meta, body in frags:
        meta["description"] = expand(meta["description"])
        meta["title"] = expand(meta["title"])
        # Allow {{TEL}} etc. inside schema blocks.
        if "extraSchema" in meta:
            meta["extraSchema"] = json.loads(expand(json.dumps(meta["extraSchema"])))
        out_path = meta.get("file") or (meta["path"].strip("/") + "/index.html" if meta["path"] != "/" else "index.html")
        dest = OUT / out_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(render(meta, body))
        built.append((meta["path"], meta.get("robots", "index,follow"), meta.get("priority", "0.5")))
    # sitemap.xml
    urls = []
    for path, robots, prio in built:
        if robots.startswith("noindex"):
            continue
        urls.append(f"  <url><loc>{SITE['domain']}{path}</loc><lastmod>{SITE['updated']}</lastmod><priority>{prio}</priority></url>")
    (OUT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls) + "\n</urlset>\n")
    print(f"Built {len(built)} pages; sitemap has {len(urls)} URLs.")


if __name__ == "__main__":
    main()
