# -*- coding: utf-8 -*-
"""Generate the service-detail pages (EN and AR) in the live look. Each service is one
file under content/services/<slug>.json; the nine groups, their FAQs and the "How we
deliver" band are content/site/service-groups.json. Flat filenames service-<slug>.html at
the site root; the overlay rewrites the live services.html 'service-details/<slug>' links
to these at runtime, so the hand-kept services page stays untouched."""
import os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_pages import shell, cta_band, footer, esc, loc, STR, ROOT, I_ARROW, SITE, INSIGHTS, FAQ_CSS, wrap_ltr, meta_desc, ld_json, site_path, prune, SERVICES, SERVICE_GROUPS

GROUPS = SERVICE_GROUPS["groups"]
# slug -> (EN title, AR title) so service pages can link the matching guides
_ITITLE = {e["slug"]: (e["title"], a.get("title", e["title"]))
           for e, a in zip(INSIGHTS["en"]["posts"], INSIGHTS["ar"]["posts"])}
# group index -> related insight slugs. Internal links from the money pages (services)
# to the guides deepen topical authority and keep readers on site.
DISC_INSIGHTS = {di: list(g.get("insights", [])) for di, g in enumerate(GROUPS)}
_missing = sorted({sl for v in DISC_INSIGHTS.values() for sl in v} - set(_ITITLE))
if _missing:
    sys.exit("DISC_INSIGHTS links insights with no file in content/insights/: " + ", ".join(_missing))
def related_reading(di, ar):
    slugs = DISC_INSIGHTS.get(di, [])
    if not slugs:
        return ""
    E = wrap_ltr if ar else esc
    head = "قراءة ذات صلة" if ar else "Related reading"
    links = "".join(
        f'<a class="dcp-dir" href="{loc("insight-"+sl, ar)}">{E(_ITITLE.get(sl,(sl,sl))[1 if ar else 0])} {I_ARROW}</a>'
        for sl in slugs)
    return (f'<section class="dcp-sec alt"><div class="dcp-wrap" style="max-width:820px">'
            f'<div class="dcp-head"><h2>{esc(head)}</h2></div>'
            f'<div style="display:flex;flex-direction:column;gap:13px">{links}</div></div></section>')

# Group-level FAQs, from content/site/service-groups.json. Rendered visibly and as FAQPage
# schema so AI assistants and search can lift the answers. Arabic is first-draft.
DISC_FAQ = [[(x.get("q", ""), x.get("a", "")) for x in g["en"].get("faq", [])] for g in GROUPS]
DISC_FAQ_AR = [[(x.get("q", ""), x.get("a", "")) for x in g["ar"].get("faq", [])] for g in GROUPS]
def faq_section(di, ar):
    qa = (DISC_FAQ_AR if ar else DISC_FAQ)[di]
    if not qa:
        return ""
    E = wrap_ltr if ar else esc
    head = "أسئلة شائعة" if ar else "Frequently asked"
    items = "".join(
        f'<details class="dcp-faq"><summary><span>{E(q)}</span></summary>'
        f'<div class="dcp-faq-a"><p>{E(a)}</p></div></details>' for q, a in qa)
    return (f'<section class="dcp-sec"><div class="dcp-wrap" style="max-width:820px">'
            f'<div class="dcp-head"><h2>{esc(head)}</h2></div>{items}</div></section>')
def faq_schema(di, ar):
    qa = (DISC_FAQ_AR if ar else DISC_FAQ)[di]
    return {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q,
                            "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in qa]} if qa else None

# Services in order. The copy is plain text; esc() runs once at render time.
SVC = {e["slug"]: {"en": e.get("en", {})} for e in SERVICES}
SVC_AR = {e["slug"]: e.get("ar", {}) for e in SERVICES}
SLUGS = [e["slug"] for e in SERVICES]

def copy_of(slug, ar):
    return (SVC_AR.get(slug) or {}) if ar else SVC[slug]["en"]

# The groups in header order: (id, EN name, AR name, EN standards, AR standards)
DISC = [(g["slug"], g["en"]["name"], g["ar"]["name"],
         " · ".join(g["en"].get("standards", [])), " · ".join(g["ar"].get("standards", [])))
        for g in GROUPS]
_DI = {d[0]: di for di, d in enumerate(DISC)}
SLUG_DISC = {e["slug"]: _DI[e["group"]] for e in SERVICES}   # slug -> group index

_M = SERVICE_GROUPS["method"]
METHOD = {lang: (_M[lang]["heading"], [(x.get("title", ""), x.get("text", "")) for x in _M[lang].get("steps", [])])
          for lang in ("en", "ar")}
UI = {
 "en": {"home": "Home", "services": "Services", "in_disc": "In this discipline",
        "get": "Talk to an engineer", "get_p": "Tell us the building and the stage you are at.",
        "ask": "Request a consultation", "sections_more": "What this covers"},
 "ar": {"home": "الرئيسية", "services": "خدماتنا", "in_disc": "ضمن هذا التخصص",
        "get": "تحدّث إلى مهندس", "get_p": "أخبرنا بالمبنى والمرحلة التي أنت فيها.",
        "ask": "اطلب استشارة", "sections_more": "ما يشمله هذا"},
}

def svc_file(slug, ar): return "service-" + slug + ("-ar" if ar else "") + ".html"

# Optional photo per service: "photo" in content/services/<slug>.json, caption per language
SVC_PHOTO = {e["slug"]: (e["photo"], e.get("en", {}).get("photo_caption", ""), e.get("ar", {}).get("photo_caption", ""))
             for e in SERVICES if e.get("photo")}

def sections_html(sec, ar=False):
    E = wrap_ltr if ar else esc
    out = ""
    for s in sec:
        ps = "".join("<p>" + E(p) + "</p>" for p in s.get("ps", []))
        h = E(s.get("h", "")).strip()
        out += "<section>" + (("<h2>" + h + "</h2>") if h else "") + ps + "</section>"
    return out

def build(slug, ar):
    lang = "ar" if ar else "en"
    c = copy_of(slug, ar); di = SLUG_DISC[slug]; d = DISC[di]
    U = UI[lang]; s = STR[lang]
    E = wrap_ltr if ar else esc   # wrap Latin/code runs in Arabic body copy
    disc_name = d[2] if ar else d[1]; std = d[4] if ar else d[3]
    h1 = c.get("h1") or c.get("title") or slug
    intro = c.get("intro", "")
    # standards chips (codes stay LTR)
    chips = "".join('<span dir="ltr">' + esc(x.strip()) + "</span>" for x in std.split("·") if x.strip())
    # breadcrumb + hero
    crumb = (f'<div class="dcp-crumb"><a href="{loc("index",ar)}">{esc(U["home"])}</a> &rsaquo; '
             f'<a href="{loc("services",ar)}">{esc(U["services"])}</a> &rsaquo; '
             f'<a href="{loc("services",ar)}?id={d[0]}">{esc(disc_name)}</a></div>')
    hero = (f'<section class="dcp-hero"><div class="dcp-wrap">{crumb}'
            f'<h1>{E(h1)}</h1><p class="dcp-lede">{E(intro)}</p>'
            f'<div class="dcp-chips">{chips}</div></div></section>')
    # methodology band (#4)
    mh, steps = METHOD[lang]
    msteps = "".join(f'<div class="dcp-method-step"><h3>{esc(t)}</h3><p>{esc(p)}</p></div>'
                     for t, p in steps)
    method = (f'<section class="dcp-sec dcp-method"><div class="dcp-wrap">'
              f'<div class="dcp-head"><h2>{esc(mh)}</h2></div>'
              f'<div class="dcp-method-grid">{msteps}</div></div></section>')
    # sibling services in the same discipline
    sibs = [sl for sl, dj in SLUG_DISC.items() if dj == di]
    sib_li = ""
    for sl in sibs:
        sc = copy_of(sl, ar)
        name = sc.get("h1") or sc.get("title") or sl
        cur = ' aria-current="page"' if sl == slug else ''
        sib_li += f'<li><a href="{svc_file(sl,ar)}"{cur}>{E(name)}</a></li>'
    aside = (f'<aside class="dcp-aside"><div class="box"><h3>{esc(U["in_disc"])}</h3>'
             f'<ul class="siblings">{sib_li}</ul></div>'
             f'<div class="box cta"><h3>{esc(U["get"])}</h3><p>{esc(U["get_p"])}</p>'
             f'<a class="dcp-btn" href="{loc("contact",ar)}">{esc(U["ask"])} {I_ARROW}</a></div></aside>')
    body_sec = (f'<section class="dcp-sec"><div class="dcp-wrap"><div class="dcp-svc-grid">'
                f'<div class="dcp-svc-body">{sections_html(c.get("sections", []), ar)}</div>'
                f'{aside}</div></div></section>')
    ph = SVC_PHOTO.get(slug); photo = ''
    if ph:
        cap = ph[2] if ar else ph[1]
        photo = (f'<section class="dcp-sec"><div class="dcp-wrap"><figure class="dcp-svc-shot">'
                 f'<img src="{esc(ph[0])}" alt="{esc(cap)}" fetchpriority="high" decoding="async" width="1100" height="700">'
                 f'<figcaption>{esc(cap)}</figcaption></figure></div></section>')
    body = hero + photo + method + body_sec + related_reading(di, ar) + faq_section(di, ar) + cta_band(ar) + footer(ar)
    # schema: Service + BreadcrumbList
    schema = {"@context": "https://schema.org", "@type": "Service", "name": h1,
              "serviceType": disc_name, "provider": {"@id": SITE + "/#org"},
              "areaServed": ["SA", "AE", "IN"], "description": (c.get("desc") or intro)[:300]}
    _schemas = [schema]
    _fq = faq_schema(di, ar)
    if _fq:
        _schemas.append(_fq)
    head = "".join('<script type="application/ld+json">' + ld_json(x) + '</script>'
                   for x in _schemas) + FAQ_CSS
    title = c.get("title") or (h1 + (" | داتاكور للحلول" if ar else " | Datacore Solutions"))
    _loc = ("السعودية", "الرياض") if ar else ("Saudi Arabia", "Riyadh")
    if not any(w.lower() in title.lower() for w in _loc):   # GEO: every service title carries a country signal (case-insensitive so a lowercase location isn't doubled)
        _ins = " في السعودية" if ar else " in Saudi Arabia"
        title = title.replace(" | ", _ins + " | ", 1) if " | " in title else title + _ins
    return shell(ar, "services", title, meta_desc(c.get("desc") or intro), body, extra_head=head, canon="service-" + slug)

n, made = 0, set()
for slug in SLUGS:
    for ar in (False, True):
        open(site_path(svc_file(slug, ar)), "w", encoding="utf-8").write(build(slug, ar))
        made.add(svc_file(slug, ar))
        n += 1
print("wrote", n, "service pages")
prune(r'service-[a-z0-9-]+\.html', made)   # services whose file was deleted from content/services/
