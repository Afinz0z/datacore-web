# -*- coding: utf-8 -*-
"""Generate the mirror's functional pages (contact / projects / insights, EN+AR)
in the live Texta look. Each page loads the developed-site header + dark mode via
dc-overlay.css/js and the live-look content styles via dc-pages.css. Live body
HTML is not touched: these are brand-new pages the header's nav links point to."""
import os, json, html, sys, re, urllib.parse, datetime
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # the site root (parent of _build)
STR = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mirror_strings.json"), encoding="utf-8"))

def esc(s): return html.escape(str(s), quote=True)

def ld_json(obj, **kw):
    """JSON text that is safe inside a <script> element: <, > and & can never close it."""
    return (json.dumps(obj, ensure_ascii=False, **kw)
            .replace('&', '\\u0026').replace('<', '\\u003c').replace('>', '\\u003e'))

# wrap Latin/acronym runs in dir="ltr" for correct rendering inside RTL Arabic.
# run on ALREADY-escaped text; only wraps runs that contain a letter.
def wrap_ltr(t):
    """Wrap Latin / code runs (LED, IPTV, Cat 6A, TIA-568…) in dir="ltr" so they
    read correctly inside Arabic. Takes the RAW string and HTML-escapes each piece
    itself, so it can never split an entity: callers pass the unescaped text."""
    out, i = [], 0
    for m in re.finditer(r'[A-Za-z0-9][A-Za-z0-9/.+\-]*(?:\s[A-Za-z0-9/.+\-]+)*', t):
        out.append(esc(t[i:m.start()]))
        s = m.group(0)
        out.append('<span dir="ltr">' + esc(s) + '</span>' if re.search(r'[A-Za-z]', s) else esc(s))
        i = m.end()
    out.append(esc(t[i:]))
    return ''.join(out)

# ── inline icons (stroke=currentColor) ──────────────────────────────────
def ic(p): return ('<svg viewBox="0 0 24 24" width="22" height="22" fill="none" '
    'stroke="currentColor" stroke-width="1.7" stroke-linecap="round" '
    'stroke-linejoin="round" aria-hidden="true">' + p + '</svg>')
I_ARROW   = ic('<path d="M5 12h14M13 6l6 6-6 6"/>')
I_PIN     = ic('<path d="M12 21s7-5.5 7-11a7 7 0 10-14 0c0 5.5 7 11 7 11z"/><circle cx="12" cy="10" r="2.5"/>')
I_PHONE   = ic('<path d="M22 16.9v3a2 2 0 01-2.2 2 19.8 19.8 0 01-8.6-3.1 19.5 19.5 0 01-6-6A19.8 19.8 0 012.1 4.2 2 2 0 014 2h3a2 2 0 012 1.7c.1.9.3 1.8.6 2.6a2 2 0 01-.4 2.1L8 9.6a16 16 0 006 6l1.2-1.2a2 2 0 012.1-.4c.8.3 1.7.5 2.6.6a2 2 0 011.7 2z"/>')
I_MAIL    = ic('<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>')
I_DIR     = ic('<path d="M12 2l9 9-9 9-9-9 9-9z"/><path d="M9 12h4v3l4-4-4-4v3H9z"/>')
I_DOWN    = ic('<path d="M12 3v13M7 11l5 5 5-5M5 21h14"/>')
FEAT_ICONS = [
  ic('<path d="M12 2a7 7 0 00-4 12.7c.6.5 1 1.2 1 2h6c0-.8.4-1.5 1-2A7 7 0 0012 2zM9 21h6M10 18h4"/>'),
  ic('<path d="M3 7l9-4 9 4-9 4-9-4z"/><path d="M3 12l9 4 9-4M3 17l9 4 9-4"/>'),
  ic('<circle cx="9" cy="8" r="3"/><path d="M15 8a3 3 0 010 6M3 20a6 6 0 0112 0M15 14a6 6 0 016 6"/>'),
  ic('<rect x="9" y="3" width="6" height="5" rx="1"/><rect x="3" y="16" width="6" height="5" rx="1"/><rect x="15" y="16" width="6" height="5" rx="1"/><path d="M12 8v4M12 12H6v4M12 12h6v4"/>'),
  ic('<path d="M12 14l4-4M4 20a8 8 0 1116 0"/><circle cx="12" cy="14" r="1"/>'),
]

BUILD = os.path.dirname(os.path.abspath(__file__))
# The nine service groups, their FAQs and the "How we deliver" band are one CMS file,
# content/site/service-groups.json. DISCIPLINES keeps (services.html?id=, EN, AR) with the
# short names the menus and the projects filter use.
SERVICE_GROUPS = json.load(open(os.path.join(BUILD, "content", "site", "service-groups.json"), encoding="utf-8"))
DISCIPLINES = [(g["slug"], g["en"]["short"], g["ar"]["short"]) for g in SERVICE_GROUPS["groups"]]
# CMS content reaches file names, tags and addresses, so each file is checked as it loads.
# A bad value stops the build with the file name and the field.
SLUG_RE = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
IMG_RE = re.compile(r'assets1/images/(?:[A-Za-z0-9_][A-Za-z0-9._-]*/)*[A-Za-z0-9_][A-Za-z0-9._-]*\.(?i:webp|jpe?g|png)')
DISC_IDS = {d[0] for d in DISCIPLINES}
# page names the generators or the hand-kept core pages already use
RESERVED = {'index', 'about-us', 'services', 'products', 'projects', 'insights', 'contact', 'faq',
            'glossary', 'careers', 'terms', 'privacy', '404'}
GEN_PREFIX = ('insight-', 'project-', 'service-', 'product-', 'products-')

def _bad(f, field, value, why):
    sys.exit(f"{os.path.relpath(f, BUILD)}: {field} {value!r} {why}")

def _slug(f, field, v):
    if not isinstance(v, str) or not SLUG_RE.fullmatch(v):
        _bad(f, field, v, "must be lowercase letters, digits and single hyphens")
    if v.endswith('-ar'):
        _bad(f, field, v, "must not end in -ar, which names an Arabic page")
    return v

def _entry(f, e, seen):
    """slug of a one-file-per-entry content file: well formed, equal to the file name, unique."""
    slug = _slug(f, "slug", e.get("slug"))
    if os.path.splitext(os.path.basename(f))[0] != slug:
        _bad(f, "slug", slug, "must match the file name")
    if slug in seen:
        _bad(f, "slug", slug, "is used by another entry")
    seen.add(slug)
    return slug

def _img(f, field, v):
    if v and (not isinstance(v, str) or '..' in v or not IMG_RE.fullmatch(v)):
        _bad(f, field, v, "must be a webp, jpg, jpeg or png file under assets1/images/")

def _date(f, field, v, partial=False):
    """YYYY-MM-DD (partial=True also takes YYYY and YYYY-MM, as schema.org does)."""
    pat = r'\d{4}(?:-\d{2}(?:-\d{2})?)?' if partial else r'\d{4}-\d{2}-\d{2}'
    ok = isinstance(v, str) and bool(re.fullmatch(pat, v))
    if ok and len(v) == 10:
        try: datetime.date.fromisoformat(v)
        except ValueError: ok = False
    if not ok:
        _bad(f, field, v, "must be a date in YYYY-MM-DD form")

def _blocks(f, field, types):
    for t in types:
        if t not in ('p', 'h2'):
            _bad(f, field, t, "must be p or h2")

def _related(f, field, slugs):
    for sl in slugs:
        if sl not in SERVICE_SLUGS:
            _bad(f, field, sl, "is not a service page")

for _g in SERVICE_GROUPS["groups"]:
    _slug(os.path.join(BUILD, "content", "site", "service-groups.json"), "groups.slug", _g.get("slug"))

def _load_services():
    """Service pages are one file each under content/services/<slug>.json
    ({slug, order, group, photo, en, ar}), listed in order within their group."""
    import glob
    out, seen = [], set()
    for f in glob.glob(os.path.join(BUILD, "content", "services", "*.json")):
        e = json.load(open(f, encoding="utf-8"))
        # Service slugs come from the live site's addresses, and one of them ends in a hyphen
        # (data-centre-migration-services-). The hand-kept services page links to it, so it stays.
        slug = e.get("slug")
        if not isinstance(slug, str) or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*-?', slug) or slug.endswith('-ar'):
            _bad(f, "slug", slug, "must be lowercase letters, digits and single hyphens")
        if os.path.splitext(os.path.basename(f))[0] != slug:
            _bad(f, "slug", slug, "must match the file name")
        if slug in seen:
            _bad(f, "slug", slug, "is used by another entry")
        seen.add(slug)
        if e.get("group") not in DISC_IDS:
            _bad(f, "group", e.get("group"), "is not a known service group")
        _img(f, "photo", e.get("photo", ""))
        out.append(e)
    out.sort(key=lambda e: (e.get("order", 9999), e["slug"]))
    return out
SERVICES = _load_services()
SERVICE_SLUGS = {e["slug"] for e in SERVICES}

# The careers page text (content/site/careers.json). The address also goes into a mailto: link.
CAREERS = json.load(open(os.path.join(BUILD, "content", "site", "careers.json"), encoding="utf-8"))
if not re.fullmatch(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', str(CAREERS.get("email", ""))):
    _bad(os.path.join(BUILD, "content", "site", "careers.json"), "email", CAREERS.get("email"),
         "must be a plain email address")

# The projects hub lists the case studies (content/projects/, in order) and then the showcase
# cards; PROJ_IMG, PROJ_DISC and CASE_SLUG are index-aligned with that list. _load_cases()
# fills them from the case-study files and the showcase cards are appended once SHOWCASE loads.
# "From our sites" gallery — real installation/site photos, (file, en alt, ar alt)
GAL_IMG = [
  ('dc-proj-controlroom.webp', 'A control room we integrated', 'غرفة تحكم من تنفيذنا'),
  ('dc-proj-videowall.webp', 'A video wall we installed', 'شاشة عرض جدارية من تنفيذنا'),
  ('dc-proj-survey.webp', 'An on-site survey', 'مسح ميداني في الموقع'),
  ('dc-proj-airport.webp', 'Terminal fit-out on an airport project', 'تجهيزات في مشروع مطار'),
  ('dc-proj-firealarm.webp', 'Installing and testing a fire-alarm detector on site', 'تركيب واختبار كاشف إنذار حريق في الموقع'),
  ('dc-proj-avmount.webp', 'Mounting a video-wall array on site', 'تركيب حامل شاشة عرض جدارية في الموقع'),
  ('dc-proj-owis-auditorium.webp', 'OWIS Riyadh auditorium: 2.5 mm LED video wall', 'مسرح مدرسة ون وورلد الرياض: جدار فيديو LED بمقاس 2.5 مم'),
  ('dc-proj-owis-rack.webp', 'The communications rack at OWIS Riyadh', 'خزانة الاتصالات في مدرسة ون وورلد الرياض'),
  ('dc-proj-owis-building.webp', 'OWIS Riyadh campus building', 'مبنى حرم مدرسة ون وورلد الرياض'),
]
def _load_cases():
    """Project case studies are one file each under content/projects/<slug>.json
    ({slug, order, img (full assets1/images/ path), en, ar}). Rebuild the
    {slug: {img, en, ar}} dict build_case() expects."""
    import glob
    cases, rows = {}, []
    for f in glob.glob(os.path.join(BUILD, "content", "projects", "*.json")):
        e = json.load(open(f, encoding="utf-8"))
        slug = _entry(f, e, set(cases))
        _img(f, "img", e.get("img", ""))
        for di in e.get("disc", []):
            if di not in DISC_IDS:
                _bad(f, "disc", di, "is not a known discipline id")
        for lang in ("en", "ar"):
            x = e.get(lang, {})
            for g in x.get("gallery") or []:
                _img(f, lang + ".gallery.img", g.get("img"))
            if x.get("date_iso"):
                _date(f, lang + ".date_iso", x["date_iso"], partial=True)
        cases[slug] = {"img": e.get("img", ""), "en": e.get("en", {}), "ar": e.get("ar", {})}
        rows.append((e.get("order", 9999), slug, e.get("img", "")[len("assets1/images/"):], list(e.get("disc", []))))
    rows.sort(key=lambda r: (r[0], r[1]))
    return cases, [r[1] for r in rows], [r[2] for r in rows], [r[3] for r in rows]
CASES, CASE_SLUG, PROJ_IMG, PROJ_DISC = _load_cases()
def _load_showcase():
    """Card-only 'showcase' projects, the ones with no case-study page, are one
    file each under content/showcase/<slug>.json ({slug, order, img, disc, en, ar}),
    editable in Pages CMS. They render on the projects hub after the case studies."""
    import glob
    items, seen = [], set()
    for f in glob.glob(os.path.join(BUILD, "content", "showcase", "*.json")):
        e = json.load(open(f, encoding="utf-8"))
        _entry(f, e, seen)
        _img(f, "img", e.get("img", ""))
        for di in e.get("disc", []):
            if di not in DISC_IDS:
                _bad(f, "disc", di, "is not a known discipline id")
        items.append(e)
    items.sort(key=lambda e: (e["order"], e["slug"]))  # lower order first; ties break by slug
    return items
SHOWCASE = _load_showcase()
# the hub lists the 5 case studies first, then the showcase cards; extend the
# index-aligned arrays so build_projects can treat all of them uniformly.
PROJ_IMG += [s["img"][len("assets1/images/"):] for s in SHOWCASE]
PROJ_DISC += [s["disc"] for s in SHOWCASE]
CASE_SLUG += ["" for _ in SHOWCASE]
def _pairs(name, key, a, b):
    """FAQ and glossary pages: one CMS file each in content/site/, items as {a, b} objects,
    turned into (a, b) pairs for the page builders."""
    d = json.load(open(os.path.join(BUILD, "content", "site", name), encoding="utf-8"))
    for lang in ("en", "ar"):
        d[lang][key] = [(x.get(a, ""), x.get(b, "")) for x in d[lang].get(key, [])]
    return d
FAQ = _pairs("faq.json", "items", "q", "a")
GLOSSARY = _pairs("glossary.json", "terms", "term", "definition")
def _load_insights():
    """Insights are one self-contained file each under content/insights/<slug>.json
    ({slug, order, img, iso, en, ar}; blocks/related/faq as lists of objects): the
    CMS-editable shape. Rebuild the legacy en/ar parallel-array structure the rest of
    this module uses."""
    import glob
    entries, seen = [], set()
    for f in glob.glob(os.path.join(BUILD, "content", "insights", "*.json")):
        e = json.load(open(f, encoding="utf-8"))
        _entry(f, e, seen)
        _img(f, "img", e.get("img", ""))
        if e.get("iso"):
            _date(f, "iso", e["iso"])
        for lang in ("en", "ar"):
            x = e.get(lang, {})
            _blocks(f, lang + ".blocks.type", [b.get("type") for b in x.get("blocks", [])])
            _related(f, lang + ".related.slug", [r.get("slug") for r in x.get("related", [])])
        entries.append(e)
    entries.sort(key=lambda e: (e.get("order", 9999), e.get("slug", "")))
    def _post(e, lang):
        x = e.get(lang, {})
        return {"slug": e["slug"], "img": e.get("img", ""), "iso": e.get("iso", ""),
                "title": x.get("title", ""), "date": x.get("date", ""), "team": x.get("team", ""),
                "dek": x.get("dek", ""), "meta": x.get("meta", ""),
                "blocks": [[b["type"], b["text"]] for b in x.get("blocks", [])],
                "related": [[r["slug"], r["label"]] for r in x.get("related", [])],
                "faq": [[q["q"], q["a"]] for q in x.get("faq", [])]}
    return {"en": {"posts": [_post(e, "en") for e in entries]},
            "ar": {"posts": [_post(e, "ar") for e in entries]}}
INSIGHTS = _load_insights()
def _load_landing():
    """The query-targeted solution pages, one file each under content/solutions/<slug>.json
    ({slug, order, en, ar}). Each slug is a page name at the site root, so it may not take the
    name of another page. Rebuilt into the {lang: {pages: [...]}} shape build_landing() uses."""
    import glob
    entries, seen = [], set()
    for f in glob.glob(os.path.join(BUILD, "content", "solutions", "*.json")):
        e = json.load(open(f, encoding="utf-8"))
        slug = _entry(f, e, seen)
        if slug in RESERVED or slug.startswith(GEN_PREFIX):
            _bad(f, "slug", slug, "is already the name of another page")
        for lang in ("en", "ar"):
            x = e.get(lang, {})
            _blocks(f, lang + ".blocks.type", [b.get("type") for b in x.get("blocks", [])])
            _related(f, lang + ".related.slug", [r.get("slug") for r in x.get("related", [])])
        entries.append(e)
    entries.sort(key=lambda e: (e.get("order", 9999), e["slug"]))
    def page(e, lang):
        x = e.get(lang, {})
        return {"slug": e["slug"], "nav": x.get("nav", ""), "title": x.get("title", ""), "h1": x.get("h1", ""),
                "dek": x.get("dek", ""), "meta": x.get("meta", ""),
                "blocks": [[b.get("type", "p"), b.get("text", "")] for b in x.get("blocks", [])],
                "faq": [[q.get("q", ""), q.get("a", "")] for q in x.get("faq", [])],
                "related": [[r.get("slug", ""), r.get("label", "")] for r in x.get("related", [])]}
    return {lang: {"pages": [page(e, lang) for e in entries]} for lang in ("en", "ar")}
LANDING = _load_landing()
CASE_UI = {
 'en': {'read': 'Read the case study', 'projects': 'Projects', 'at_glance': 'At a glance',
        'client': 'Client', 'sector': 'Sector', 'location': 'Location', 'completed': 'Completed',
        'scope': 'Scope', 'kit': 'Systems delivered', 'gallery': 'On site',
        'get': 'Start a project', 'get_p': 'Tell us the building and the stage you are at.'},
 'ar': {'read': 'اقرأ دراسة الحالة', 'projects': 'مشاريعنا', 'at_glance': 'لمحة سريعة',
        'client': 'العميل', 'sector': 'القطاع', 'location': 'الموقع', 'completed': 'اكتمل',
        'scope': 'النطاق', 'kit': 'الأنظمة المُنفّذة', 'gallery': 'من الموقع',
        'get': 'ابدأ مشروعًا', 'get_p': 'أخبرنا بالمبنى والمرحلة التي أنت فيها.'},
}
POST_SLUG = [p['slug'] for p in INSIGHTS['en']['posts']]   # insights.json is the single source of truth
POST_IMG  = [p['img']  for p in INSIGHTS['en']['posts']]   # card / hero image per post
POST_ISO  = [p['iso']  for p in INSIGHTS['en']['posts']]   # datePublished for BlogPosting schema
# Google Maps "search + embed" (no API key, loads only when the user clicks)
MAP_Q = ['Dabbab+Complex+Dabbab+Street+Riyadh+12626',
         'Um+Hurair+Second+Dubai+UAE',
         'Government+Cyberpark+Kozhikode+Kerala+673016']

# the mirror's about page is about-us.html (live filename), not about.html
PAGE_ALIAS = {'about': 'about-us'}
def loc(base, ar): return PAGE_ALIAS.get(base, base) + ('-ar' if ar else '') + '.html'

# Asset cache-busting version. Bump whenever dc-overlay.* / dc-pages.css /
# dc-products.js change, so browsers refetch instead of serving a stale copy.
# Keep in sync with the value stamped into the 6 live core pages.
VER = "77"
# Calmer styling (dc-calm.css) is piloted on these pages until the client decides.
CALM_PILOT = {'projects'}

# ── SEO / GEO / AEO: canonical, hreflang, Open Graph, JSON-LD entity graph ──
SITE = "https://www.datacore.com.sa"   # canonical production domain (matches build_extra BASE)
OG_IMG = SITE + "/assets1/images/dc-og.jpg"
# per-page-type Open Graph cards (generated branded 1200x630s) so a shared link
# shows the right heading instead of one generic image; falls back to dc-og.jpg.
_OG_TYPES = {"services", "products", "projects", "insights", "contact", "about-us", "careers", "faq", "glossary"}
_OG_LANDING = {"elv-low-current-systems-saudi-arabia", "av-solutions-provider-saudi-arabia",
               "av-network-integrator-saudi-arabia", "network-solutions-provider-riyadh",
               "structured-cabling-company-riyadh"}
def _og_for(active):
    a = active or ""
    if a in _OG_TYPES:                       key = a
    elif a.startswith("service-"):           key = "services"
    elif a.startswith("project-"):           key = "projects"
    elif a.startswith("insight-"):           key = "insights"
    elif a in _OG_LANDING:                   key = "services"
    else:                                    return OG_IMG   # index, terms, privacy, 404
    return SITE + "/assets1/images/og-" + key + ".jpg"

def _abs(base, ar):
    return SITE + "/" + loc(base, ar)

def seo_meta(ar, active, title, desc):
    """Per-page canonical + hreflang alternates + Open Graph + Twitter cards."""
    if active:
        en_url, ar_url = _abs(active, False), _abs(active, True)
        page_url = ar_url if ar else en_url
        alts = (f'<link rel="canonical" href="{esc(page_url)}">'
                f'<link rel="alternate" hreflang="en" href="{esc(en_url)}">'
                f'<link rel="alternate" hreflang="ar" href="{esc(ar_url)}">'
                f'<link rel="alternate" hreflang="x-default" href="{esc(en_url)}">')
    else:
        page_url, alts = SITE + "/", ''
    lc = 'ar_SA' if ar else 'en_US'
    og = _og_for(active)
    return (alts +
        '<meta property="og:type" content="website">'
        '<meta property="og:site_name" content="Datacore Solutions">'
        f'<meta property="og:locale" content="{lc}">'
        f'<meta property="og:title" content="{esc(title)}">'
        f'<meta property="og:description" content="{esc(desc)}">'
        f'<meta property="og:url" content="{esc(page_url)}">'
        f'<meta property="og:image" content="{esc(og)}">'
        '<meta property="og:image:width" content="1200">'
        '<meta property="og:image:height" content="630">'
        '<meta name="twitter:card" content="summary_large_image">'
        f'<meta name="twitter:title" content="{esc(title)}">'
        f'<meta name="twitter:description" content="{esc(desc)}">'
        f'<meta name="twitter:image" content="{esc(og)}">')

# Organization + three regional offices + WebSite — the entity graph that answer
# engines (Google, ChatGPT, Perplexity) read. Facts only; no invented data.
def site_jsonld(ar):
    g = {"@context": "https://schema.org", "@graph": [
        {"@type": "Organization", "@id": SITE + "/#org", "name": "Datacore Solutions",
         "alternateName": "Datacore Technology Integrators", "url": "https://www.datacore.com.sa/",
         "foundingDate": "2007", "taxID": "7002812043", "vatID": "311206394100003",
         "logo": SITE + "/assets1/images/dc-logo-full.png", "image": OG_IMG,
         "email": "info@datacore.com.sa", "telephone": "+966115128888",
         "description": "Low-current (ELV) systems integrator delivering IT network infrastructure, "
                        "audio-visual, data centre, surveillance, IPTV, and public-address & fire-alarm "
                        "solutions across Saudi Arabia, the UAE and India since 2007.",
         "areaServed": [{"@type": "Country", "name": "Saudi Arabia"},
                        {"@type": "Country", "name": "United Arab Emirates"},
                        {"@type": "Country", "name": "India"}],
         "sameAs": ["https://www.linkedin.com/company/datacore-solutions",
                    "https://www.instagram.com/datacore_sa",
                    "https://www.facebook.com/www.datacore.com.sa"]},
        {"@type": "LocalBusiness", "@id": SITE + "/#riyadh", "name": "Datacore Solutions (Riyadh)",
         "parentOrganization": {"@id": SITE + "/#org"}, "telephone": "+966115128888", "email": "sales@datacore.com.sa",
         "address": {"@type": "PostalAddress", "streetAddress": "Office 503, Dabbab Complex, Dabbab St.",
                     "addressLocality": "Riyadh", "postalCode": "12626", "addressCountry": "SA"},
         "geo": {"@type": "GeoCoordinates", "latitude": 24.6675676, "longitude": 46.7045394}},
        {"@type": "LocalBusiness", "@id": SITE + "/#dubai", "name": "Datacore Solutions (Dubai)",
         "parentOrganization": {"@id": SITE + "/#org"}, "telephone": "+971527536070",
         "address": {"@type": "PostalAddress", "addressLocality": "Dubai", "addressCountry": "AE"}},
        {"@type": "LocalBusiness", "@id": SITE + "/#kozhikode", "name": "Datacore Solutions (Kozhikode)",
         "parentOrganization": {"@id": SITE + "/#org"}, "telephone": "+914953501154",
         "address": {"@type": "PostalAddress", "streetAddress": "Government Cyberpark", "addressLocality": "Kozhikode",
                     "addressRegion": "Kerala", "postalCode": "673016", "addressCountry": "IN"}},
        {"@type": "WebSite", "@id": SITE + "/#website", "url": SITE + "/", "name": "Datacore Solutions",
         "publisher": {"@id": SITE + "/#org"}, "inLanguage": ["en", "ar"]}
    ]}
    return '<script type="application/ld+json">' + ld_json(g) + '</script>'

def breadcrumb_jsonld(ar, active, title):
    if not active or active == 'index':
        return ''
    home = STR['ar' if ar else 'en'].get('home', 'Home')
    g = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": home, "item": _abs('index', ar)},
        {"@type": "ListItem", "position": 2, "name": title, "item": _abs(active, ar)}]}
    return '<script type="application/ld+json">' + ld_json(g) + '</script>'

# ── page shell ──────────────────────────────────────────────────────────
def meta_desc(text, limit=160):
    """A meta description that fits search results: whole words, ending cleanly. Pages with a
    longer lede should carry their own `desc`; this only guards the fallback."""
    t = ' '.join(str(text).split())
    if len(t) <= limit:
        return t
    cut = t[:limit]
    end = cut.rfind('. ')
    if end >= limit // 2:
        return cut[:end + 1]
    return cut[:cut.rfind(' ')].rstrip(' ,;:—–-') + '…'


def shell(ar, active, title, desc, body, extra_head='', extra_js='', canon=None):
    lang = 'ar' if ar else 'en'
    dr = 'rtl' if ar else 'ltr'
    c = canon or active   # canonical/hreflang base; service pages override via canon
    calm = f'\n<link rel="stylesheet" href="dc-calm.css?v={VER}">' if c in CALM_PILOT else ''
    return f"""<!DOCTYPE html>
<html lang="{lang}" dir="{dr}">
<head>
<script>(function(){{try{{var t=localStorage.getItem("datacore-web.theme");if(t===null)t=localStorage.getItem("dc-theme");if(t==="dark")document.documentElement.classList.add("dc-dark");}}catch(e){{}}}})();</script>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="object-src 'none'; base-uri 'self'">
<meta name="viewport" content="width=device-width, initial-scale=1">
<script src="dc-consent.js?v={VER}"></script>
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="apple-touch-icon" sizes="180x180" href="assets1/images/apple-touch-icon.png">
<link rel="icon" type="image/png" sizes="32x32" href="assets1/images/favicon-32x32.png">
<link rel="icon" type="image/png" sizes="16x16" href="assets1/images/favicon-16x16.png">
<link rel="preload" as="font" type="font/woff2" href="fonts/TextaHeavy.woff2" crossorigin>
<link rel="preload" as="font" type="font/woff2" href="fonts/TextaRegular.woff2" crossorigin>
<link rel="stylesheet" href="dc-overlay.css?v={VER}">
<link rel="stylesheet" href="dc-pages.css?v={VER}">{calm}
{seo_meta(ar, c, title, desc)}
{site_jsonld(ar)}
{breadcrumb_jsonld(ar, c, title)}
{extra_head}</head>
<body class="dcp">
{body}
<script src="dc-overlay.js?v={VER}"></script>
<script src="dc-forms.js?v={VER}"></script>
{extra_js}<script src="dc-fx.js?v={VER}"></script>
</body>
</html>"""

def hero(ar, ghost, crumb_active, title, lede, btns=''):
    home = STR[('ar' if ar else 'en')]['home']
    crumb = (f'<div class="dcp-crumb"><a href="{loc("index",ar)}">{esc(home)}</a> '
             f'&rsaquo; {esc(crumb_active)}</div>')
    return (f'<section class="dcp-hero"><div class="dcp-ghost" aria-hidden="true">{esc(ghost)}</div>'
            f'<div class="dcp-wrap">{crumb}<h1>{esc(title)}</h1>'
            f'<p class="dcp-lede">{esc(lede)}</p>{btns}</div></section>')

def cta_band(ar):
    s = STR['ar' if ar else 'en']
    return (f'<section class="dcp-cta"><div class="dcp-wrap"><div><h2>{esc(s["cta_h"])}</h2>'
            f'<p>{esc(s["cta_p"])}</p></div><div class="btns">'
            f'<a class="dcp-btn" href="{loc("contact",ar)}">{esc(s["consult"])} {I_ARROW}</a>'
            f'<a class="dcp-btn-o" href="{loc("services",ar)}">{esc(s["f_all_disc"])}</a>'
            f'</div></div></section>')

# Google "preferred sources": readers who add a domain see more of its articles in Top Stories,
# AI Overviews and AI Mode. Google's deeplink rather than its script button: nothing loads from
# Google until the reader clicks, and the link names the real domain wherever the page is hosted.
PREFSRC = 'https://www.google.com/preferences/source?q=datacore.com.sa'
FOOT_PREF_PILOT = {'projects'}   # footer preferred-source link, on these pages until the client approves

def footer(ar, page=None):
    s = STR['ar' if ar else 'en']
    pref = ''
    if page in FOOT_PREF_PILOT:
        lab = ('أضفنا كمصدر مفضّل في <span dir="ltr">Google</span>' if ar
               else 'Add us as a preferred source on Google')
        pref = (f'<p class="dcp-foot-pref" style="margin-top:16px;font-size:.88rem">'
                f'<a href="{PREFSRC}" target="_blank" rel="noopener">{lab}</a></p>')
    disc = ''.join(f'<li><a href="{esc(loc("services",ar) + "?id=" + d[0])}">{esc(d[1] if not ar else d[2])}</a></li>'
                   for d in DISCIPLINES[:4])
    land = ''.join(f'<li><a href="{esc(loc(p["slug"],ar))}">{esc(p["nav"])}</a></li>'
                   for p in LANDING['ar' if ar else 'en']['pages'])
    comp = ''.join(f'<li><a href="{esc(loc(k,ar))}">{esc(lab)}</a></li>' for k,lab in s['f_links'])
    o0 = s['offices'][0]
    cookies = 'إعدادات ملفات تعريف الارتباط' if ar else 'Cookie settings'
    touch = (f'<li><a href="{loc("contact",ar)}">{esc(o0[2])}, {esc(o0[3])}</a></li>'
             f'<li><a href="{esc("tel:" + o0[5])}">{esc(o0[4])}</a></li>'
             f'<li><a href="{loc("careers",ar)}">{esc(s["f_careers"])}</a></li>')
    return f"""<footer class="dcp-foot" role="contentinfo"><div class="dcp-wrap">
<div class="dcp-foot-top">
  <div><a class="logo" href="{loc('index',ar)}"><img src="assets1/images/dc-logo.svg" alt="Datacore Solutions" style="height:40px"></a>
    <p class="dcp-foot-blurb">{esc(s['brand_line'])}</p>
    <div class="dcp-foot-social">
      <a href="https://www.linkedin.com/company/datacore-solutions" target="_blank" rel="noopener" aria-label="LinkedIn"><svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M4.98 3.5a2.5 2.5 0 11-.02 5 2.5 2.5 0 01.02-5zM3 9h4v12H3zM10 9h3.84v1.64h.05c.53-.95 1.84-1.95 3.79-1.95 4.05 0 4.8 2.4 4.8 5.52V21h-4v-4.9c0-1.17-.02-2.68-1.63-2.68-1.64 0-1.89 1.28-1.89 2.6V21h-4z"/></svg></a>
      <a href="https://www.instagram.com/datacore_sa" target="_blank" rel="noopener" aria-label="Instagram"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1.2" fill="currentColor" stroke="none"/></svg></a>
      <a href="https://www.facebook.com/www.datacore.com.sa" target="_blank" rel="noopener" aria-label="Facebook"><svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor"><path d="M22 12a10 10 0 10-11.56 9.88v-6.99H7.9V12h2.54V9.8c0-2.5 1.49-3.89 3.77-3.89 1.09 0 2.24.2 2.24.2v2.46h-1.26c-1.24 0-1.63.77-1.63 1.56V12h2.78l-.44 2.89h-2.34v6.99A10 10 0 0022 12z"/></svg></a>
    </div>{pref}</div>
  <div><h2>{esc(s['f_company'])}</h2><ul>{comp}<li><a href="{loc('products',ar)}">{esc(s['f_catalogue'])}</a></li></ul></div>
  <div><h2>{esc(s['f_services'])}</h2><ul>{land}{disc}<li><a href="{loc('services',ar)}">{esc(s['f_all_disc'])}</a></li></ul></div>
  <div><h2>{esc(s['f_touch'])}</h2><ul>{touch}</ul></div>
</div>
<div class="dcp-foot-btm"><span class="legal">{esc(s['f_rights'])}</span>
  <span class="legal">{esc(s['f_legal'])}</span>
  <a href="{loc('terms',ar)}">{esc(s['f_terms'])}</a>
  <a href="{loc('privacy',ar)}">{esc(s['f_privacy'])}</a>
  <a href="#" data-cookie-settings>{cookies}</a></div>
</div></footer>"""

# real manufacturer partners (from the product catalogue) — text marquee
BRANDS = ['Cisco', 'Aruba', 'Axis', 'Bosch', 'Crestron', 'Extron', 'Biamp', 'Q-SYS',
          'Shure', 'Honeywell', 'Hikvision', 'Samsung', 'LG', 'CommScope', 'Suprema', 'APC']

def stats_marquee(ar):
    # only facts already stated on the site (2026 − 2007 = 19 years)
    stats = ([(16, 'سنة من التكامل'), (3, 'دول'), (9, 'تخصصات'), (38, 'خدمة')] if ar else
             [(16, 'Years integrating'), (3, 'Countries'), (9, 'Disciplines'), (38, 'Services')])
    cells = ''.join(
        f'<div class="dcp-stat"><div class="num" data-count="{n}">{n}</div>'
        f'<div class="lab">{esc(lab)}</div></div>' for n, lab in stats)
    h = 'شركاء موثوقون' if ar else 'Trusted alliances'
    # doubled list so the -50% keyframe loops seamlessly
    row = ''.join(f'<span dir="ltr">{esc(b)}</span>' for b in BRANDS * 2)
    return (f'<section class="dcp-sec alt"><div class="dcp-wrap"><div class="dcp-stats">{cells}</div></div></section>'
            f'<section class="dcp-sec" style="padding-block:44px"><div class="dcp-wrap dcp-center">'
            f'<div class="dcp-head" style="margin-bottom:22px"><h2 style="font-size:1.15rem;'
            f'letter-spacing:.08em;color:var(--dcp-ink3);text-transform:uppercase">{esc(h)}</h2></div></div>'
            f'<div class="dcp-marquee"><div class="track">{row}</div></div></section>')

# ── PROJECTS ────────────────────────────────────────────────────────────
# page-scoped so no shared-asset VER bump is needed; adapts to dark mode via the dcp tokens.
PROJ_FILTER_CSS = """<style>
.dcp-phero{border-bottom:0}
.dcp-phero .dcp-phero-grid{display:grid;grid-template-columns:1.15fr .85fr;gap:40px;align-items:end}
.dcp-pfilter-sec{position:relative;z-index:20;padding-block:0 40px}
.dcp-phero-l h1{margin:.28em 0 0}
.dcp-phero-r p{margin:0;color:var(--dcp-ink2);font-size:1.03rem;line-height:1.75;max-width:52ch}
.dcp-pfilter{display:flex;gap:14px;flex-wrap:wrap;margin-top:-30px;padding:14px;background:var(--dcp-soft);border:1px solid var(--dcp-line);border-radius:16px}
.dcp-pf-search{flex:1 1 300px;display:flex;align-items:center;gap:10px;padding:12px 18px;background:var(--dcp-bg);border:1px solid var(--dcp-line);border-radius:11px;transition:border-color .15s}
.dcp-pf-search svg{flex:0 0 auto;color:var(--dcp-ink3)}
.dcp-pf-search input{flex:1;min-width:0;border:0;outline:0;background:transparent;color:var(--dcp-ink);font:inherit;font-size:1rem}
.dcp-pf-search input::placeholder{color:var(--dcp-ink3)}
.dcp-pf-search:focus-within{border-color:var(--dcp-teal-d)}
.dcp-pf-drop{position:relative;flex:0 0 auto;min-width:236px}
.dcp-pf-btn{width:100%;display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 16px;background:var(--dcp-bg);border:1px solid var(--dcp-line);border-radius:11px;color:var(--dcp-ink);font:inherit;font-size:1rem;cursor:pointer;text-align:start;transition:border-color .15s,box-shadow .15s}
.dcp-pf-btn:hover{border-color:var(--dcp-ink3)}
.dcp-pf-drop[data-open] .dcp-pf-btn,.dcp-pf-btn:focus-visible{border-color:var(--dcp-teal-d);outline:none;box-shadow:0 0 0 3px rgba(0,119,111,.13)}
.dcp-pf-caret{flex:0 0 auto;color:var(--dcp-ink3);transition:transform .2s}
.dcp-pf-drop[data-open] .dcp-pf-caret{transform:rotate(180deg)}
.dcp-pf-menu{position:absolute;z-index:40;top:calc(100% + 8px);inset-inline-start:0;min-width:100%;margin:0;padding:6px;list-style:none;background:var(--dcp-bg);border:1px solid var(--dcp-line);border-radius:13px;box-shadow:0 20px 46px -20px rgba(0,0,0,.4);max-height:340px;overflow:auto}
.dcp-pf-menu li{display:flex;align-items:center;justify-content:space-between;gap:14px;padding:11px 14px;border-radius:8px;color:var(--dcp-ink2);font-size:.97rem;cursor:pointer;white-space:nowrap;outline:none}
.dcp-pf-menu li:hover,.dcp-pf-menu li:focus-visible{background:var(--dcp-soft);color:var(--dcp-ink)}
.dcp-pf-menu li.is-sel{color:var(--dcp-teal-d);font-weight:600;background:var(--dcp-soft)}
.dcp-pf-menu li .tick{opacity:0;color:var(--dcp-teal-d);font-weight:700}
.dcp-pf-menu li.is-sel .tick{opacity:1}
.dcp-proj.is-hidden{display:none}
.dcp-noresult{grid-column:1/-1;width:100%;text-align:center;color:var(--dcp-ink3);padding:44px 0;font-size:1.05rem}
@media(max-width:820px){.dcp-phero .dcp-phero-grid{grid-template-columns:1fr;gap:20px;align-items:start}.dcp-phero-r p{max-width:none}.dcp-pf-search{flex-basis:100%}.dcp-pf-drop{flex:1 1 100%}}
</style>"""
PROJ_FILTER_JS = """<script>
(function(){
  var q=document.getElementById('dcp-psearch'),drop=document.getElementById('dcp-pservice'),
      grid=document.getElementById('dcp-projgrid'),none=document.getElementById('dcp-noresult');
  if(!grid)return;
  var cards=[].slice.call(grid.querySelectorAll('.dcp-proj'));
  var btn=drop&&drop.querySelector('.dcp-pf-btn'),menu=drop&&drop.querySelector('.dcp-pf-menu'),
      cur=drop&&drop.querySelector('.dcp-pf-cur'),opts=menu?[].slice.call(menu.children):[];
  function apply(){
    var term=((q&&q.value)||'').trim().toLowerCase(),svc=(drop&&drop.getAttribute('data-value'))||'',shown=0;
    cards.forEach(function(c){
      var disc=(c.getAttribute('data-disc')||'').split(' ');
      var show=(!svc||disc.indexOf(svc)>-1)&&(!term||(c.textContent||'').toLowerCase().indexOf(term)>-1);
      c.classList.toggle('is-hidden',!show);if(show)shown++;
    });
    if(none)none.hidden=shown!==0;
  }
  function setOpen(o){ if(!menu)return; menu.hidden=!o; o?drop.setAttribute('data-open',''):drop.removeAttribute('data-open'); btn.setAttribute('aria-expanded',o?'true':'false'); }
  function choose(li){
    drop.setAttribute('data-value',li.getAttribute('data-value'));
    cur.textContent=li.getAttribute('data-label')||li.textContent.trim();
    opts.forEach(function(x){var s=x===li;x.classList.toggle('is-sel',s);x.setAttribute('aria-selected',s?'true':'false');});
    setOpen(false); btn.focus(); apply();
  }
  if(btn&&menu){
    opts.forEach(function(x){x.tabIndex=-1;});
    btn.addEventListener('click',function(e){e.stopPropagation();var willOpen=menu.hidden;setOpen(willOpen);if(willOpen)(menu.querySelector('.is-sel')||opts[0]||btn).focus();});
    menu.addEventListener('click',function(e){var li=e.target.closest('[role=option]');if(li)choose(li);});
    document.addEventListener('click',function(e){if(!drop.contains(e.target))setOpen(false);});
    drop.addEventListener('keydown',function(e){
      var i=opts.indexOf(document.activeElement);
      if(e.key==='Escape'){setOpen(false);btn.focus();}
      else if(e.key==='ArrowDown'){e.preventDefault();if(menu.hidden){setOpen(true);(menu.querySelector('.is-sel')||opts[0]).focus();}else if(i<opts.length-1)opts[i+1].focus();}
      else if(e.key==='ArrowUp'){e.preventDefault();if(!menu.hidden&&i>0)opts[i-1].focus();}
      else if((e.key==='Enter'||e.key===' ')&&i>-1){e.preventDefault();choose(opts[i]);}
    });
  }
  if(q)q.addEventListener('input',apply);
})();
</script>"""

# Real, named delivered work from the company presentation + AV/network reference decks.
# (client, sector_en, sector_ar, scope_en, scope_ar)
SELECTED = [
 ("Qiddiya Entertainment City","Giga-project","مشروع عملاق",
  "ICT, structured cabling, access control, CCTV, video walls and AV for the Speed Park Formula 1 circuit, and a park-wide public-address and fire-alarm system for Six Flags.",
  "أنظمة تقنية المعلومات والتمديدات الهيكلية والتحكم في الدخول وكاميرات المراقبة وشاشات الفيديو الجدارية والصوتيات لحلبة الفورمولا 1 في سبيد بارك، ونظام نداء عام وإنذار حريق على مستوى المدينة الترفيهية لـ Six Flags."),
 ("NEOM","Giga-project","مشروع عملاق",
  "CEO meeting room with Cisco Telepresence; passive systems and video walls at NEOM Bay Airport; camp offices (NC1/NC2); complete passive scope at NEOM Hospital; CCTV and access control at NEOM International Airport.",
  "قاعة اجتماعات الرئيس التنفيذي بنظام Cisco Telepresence؛ أنظمة سلبية وشاشات فيديو جدارية في مطار نيوم باي؛ مكاتب المخيمات (NC1/NC2)؛ الحلول السلبية الكاملة لمستشفى نيوم؛ كاميرات المراقبة والتحكم في الدخول في مطار نيوم الدولي."),
 ("KAFD HQ","Corporate","مقر مؤسسي",
  "IT infrastructure and audio-visual for the King Abdullah Financial District HQ: meeting rooms, board rooms and a command centre.",
  "البنية التحتية لتقنية المعلومات والحلول السمعية والبصرية لمقر مركز الملك عبدالله المالي: قاعات اجتماعات ومجالس إدارة وغرفة عمليات."),
 ("SAMA: KAFD","Data centre","مركز بيانات",
  "Complete data-centre passive scope: 118 Panduit network cabinets, six containment systems, and SYSTIMAX imVision intelligent patch panels.",
  "النطاق السلبي الكامل لمركز البيانات: 118 خزانة شبكات Panduit، وستة أنظمة احتواء، ولوحات توصيل ذكية SYSTIMAX imVision."),
 ("Bank Al Bilad","Data centre","مركز بيانات",
  "Complete active and passive ELV systems for the bank's data centre, plus public address and CCTV.",
  "أنظمة التيار الخفيف الفعّالة والسلبية الكاملة لمركز بيانات البنك، بالإضافة إلى النداء العام وكاميرات المراقبة."),
 ("SABB","Data centre","مركز بيانات",
  "SYSTIMAX imVision intelligent patch-panel installation and configuration for the HQ data centre.",
  "تركيب وتهيئة لوحات التوصيل الذكية SYSTIMAX imVision لمركز بيانات المقر الرئيسي."),
 ("Prince Sattam bin Abdulaziz University","University","جامعة",
  "Campus-wide audio-visual (smart classrooms, board rooms and auditoriums) at Al-Kharj.",
  "حلول سمعية وبصرية على مستوى الحرم الجامعي، فصول ذكية وقاعات مجالس إدارة ومسارح، في الخرج."),
 ("Arab Open University","University","جامعة",
  "Audio-visual for classrooms, board rooms, the council room and auditorium at the Riyadh campus.",
  "حلول سمعية وبصرية للفصول وقاعات مجالس الإدارة وقاعة المجلس والمسرح في حرم الرياض."),
 ("TAQEEM HQ","Government","جهة حكومية",
  "IT infrastructure and audio-visual for the Riyadh HQ: multipurpose room, board rooms and training rooms.",
  "البنية التحتية لتقنية المعلومات والحلول السمعية والبصرية للمقر في الرياض: قاعة متعددة الأغراض وقاعات مجالس إدارة وقاعات تدريب."),
 ("King Abdulaziz International Airport","Airport","مطار",
  "Fire-alarm and public-address systems for the new south terminal, Jeddah.",
  "أنظمة إنذار الحريق والنداء العام للصالة الجنوبية الجديدة، جدة."),
 ("Maaden PCS Testing Center","Command centre","غرفة عمليات",
  "A large-format video wall for real-time process visualisation, integrated control and monitoring, and ergonomic 24/7 operator consoles: installed, tested and commissioned end-to-end.",
  "شاشة فيديو جدارية كبيرة لعرض العمليات في الوقت الفعلي، وأنظمة تحكم ومراقبة متكاملة، ووحدات تشغيل مريحة على مدار الساعة: بالتركيب والاختبار والتشغيل الكامل."),
 ("S15 MOI Border Guards Housing","Residential","إسكان",
  "Complete ICT solutions for 300 villas, 1,000 apartments and a data centre, Jazan.",
  "حلول تقنية معلومات كاملة لـ 300 فيلا و1000 شقة ومركز بيانات، جازان."),
]
CLIENT_ROSTER = ["NEOM","Qiddiya","KAFD","SAMA","SABB","Bank Al Bilad","Riyad Bank","STC","Mobily",
  "Zain","Prince Sattam University","Arab Open University","MCIT","Mawhiba","Ma'aden","Marafiq",
  "National Housing Company","Dimension Data","Deloitte","Almarai","Landmark"]
SELECTED_CSS = """<style>
.dcp-spgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px;margin-top:30px}
.dcp-sp{border:1px solid var(--dcp-line);border-radius:14px;padding:22px 22px 24px;background:var(--dcp-bg);transition:border-color .2s,transform .2s}
.dcp-sp:hover{border-color:var(--dcp-teal-d);transform:translateY(-3px)}
.dcp-sp-sec{display:inline-block;font-size:.7rem;font-weight:700;letter-spacing:.07em;text-transform:uppercase;color:var(--dcp-teal-d);background:var(--dcp-soft);padding:5px 11px;border-radius:999px}
.dcp-sp h3{margin:14px 0 8px;font-size:1.07rem;line-height:1.25}
.dcp-sp p{margin:0;color:var(--dcp-ink2);font-size:.91rem;line-height:1.6}
.dcp-roster{margin-top:44px;text-align:center}
.dcp-roster h3{font-size:.78rem;letter-spacing:.1em;text-transform:uppercase;color:var(--dcp-ink3);margin:0 0 18px}
.dcp-roster-names{display:flex;flex-wrap:wrap;justify-content:center;gap:10px 12px;max-width:920px;margin:0 auto}
.dcp-roster-names span{font-size:.9rem;font-weight:600;color:var(--dcp-ink2);background:var(--dcp-bg);border:1px solid var(--dcp-line);border-radius:999px;padding:8px 16px}
</style>"""

def selected_section(ar):
    ltr = (lambda x: '<span dir="ltr">' + esc(x) + '</span>') if ar else (lambda x: esc(x))
    head = 'مشاريع مختارة في أنحاء المملكة' if ar else 'Selected projects across the Kingdom'
    sub = ('من المشاريع العملاقة والبنوك الوطنية والجامعات إلى مراكز البيانات الحيوية: عيّنة من أعمالنا المُنجزة.'
           if ar else 'From giga-projects and national banks to universities and mission-critical data centres: a sample of delivered work.')
    cards = ''.join(
        f'<article class="dcp-sp"><span class="dcp-sp-sec">{esc(se_a if ar else se_e)}</span>'
        f'<h3>{ltr(cl)}</h3><p>{esc(sc_a if ar else sc_e)}</p></article>'
        for cl, se_e, se_a, sc_e, sc_a in SELECTED)
    roster = ''.join(f'<span>{ltr(c)}</span>' for c in CLIENT_ROSTER)
    rhead = 'يثقون بنا' if ar else 'Trusted by'
    return (f'<section class="dcp-sec alt"><div class="dcp-wrap"><div class="dcp-head dcp-center">'
          f'<h2>{esc(head)}</h2><p>{esc(sub)}</p></div>'
          f'<div class="dcp-spgrid">{cards}</div>'
          f'<div class="dcp-roster"><h3>{esc(rhead)}</h3><div class="dcp-roster-names">{roster}</div></div>'
          f'</div></section>')

# Broader project reference list from the decks (client, year) by discipline. Client names
# are proper nouns (same in EN/AR, wrapped dir=ltr on the Arabic page); years are neutral.
REFERENCES = [
 ("Public address & voice alarm", "النداء العام والإنذار الصوتي", [
   ("General Directorate of Passports","2018"), ("General Directorate of Defence","2018"),
   ("General Directorate of Narcotics Control","2018"), ("General Directorate of Prisons","2019"),
   ("General Directorate of Technical Affairs","2019"), ("General Directorate of Border Guard","2019"),
   ("Sports Training Centres: Abha, Jazan, Makkah, Najran","2019"), ("Jawwy (STC)","2020"),
   ("Mövenpick Hotel, Dammam","2021"), ("Mansard Hotels (Radisson)","2022"),
   ("Danabay Resorts","2022"), ("Bank Al Bilad","2023"),
   ("KAP 4: Ateis PA/VA",""), ("UCIC Factory: Ateis PA/VA",""), ("SDCC / SEC: Dammam, Qassim, Jubail",""),
 ]),
 ("Access control", "التحكم في الدخول", [
   ("STC Jawwy","2016"), ("Mansard Hotel & Residences","2018"), ("Al Tayyar Travels Group","2018"),
   ("Prince Naif Arab Academy","2018"), ("Madaen Star Group","2019"), ("AXA Insurance","2019"),
   ("Landmark Group","2019"), ("UCIC","2019"), ("Yousuf Naghi Motors","2020"),
   ("Mövenpick Hotel, Dammam","2021"), ("Danabay Resorts","2022"), ("SRA: Bay Airport","2023"),
   ("Red Sea Coastal Village","2023"), ("Red Sea Airport","2023"), ("NEOM Hospital","2024"),
   ("NEOM International Airport Services","2024"), ("Deloitte, Dammam","2024"), ("Deloitte, Riyadh","2024"),
 ]),
 ("CCTV & surveillance", "المراقبة بالكاميرات والأمن", [
   ("STC Jawwy","2016"), ("Riyadh Pharma","2017"), ("Arab Open University","2019"),
   ("King Khalid International Airport, Riyadh","2019"), ("Almarai","2018"), ("LAWASEQ","2018"),
   ("Mansard Hotels (Radisson)","2018"), ("The Red Sea","2023"), ("Red Sea Airport","2023"),
   ("Coastal Village","2023"), ("Saudi Royal Aviation: Jeddah, NEOM, Riyadh","2023"),
   ("NEOM Bay Airport","2023"), ("NEOM Hospital","2024"), ("NEOM International Airport","2024"),
   ("Bank Al Bilad","2024"), ("Deloitte: Dammam & Riyadh","2024"),
 ]),
 ("Networks, cabling & data centres", "الشبكات والتمديدات ومراكز البيانات", [
   ("SAMA: data centre (118 cabinets, SYSTIMAX imVision)",""), ("SABB: data-centre passive","2024"),
   ("Bank Al Bilad: passive","2024"), ("Zain Telecom: DC revamp (Cisco), Riyadh & Jeddah",""),
   ("Mobily: security DC upgrade",""), ("Landmark Arabia: complete data centre",""),
   ("Al Tayyar Travels: Tier-3 data centre",""), ("Mansard Hotel & Residence: Tier-3 data centre",""),
   ("Prince Naif Arab Academy: passive","2019"), ("KAP-2A: passive cabling","2018"),
   ("King Saud University: fibre optic","2018"), ("Tatweer: active & passive","2019"),
   ("NEOM: NIC camp Wi-Fi","2021"), ("NEOM: racking NC1/NC2 & P2P","2022"),
   ("NEOM: North Palaces fibre/UTP","2023"), ("Coastal Village: passive, security, UPS","2023"),
   ("NEOM Hospital: passive","2023"), ("National Housing Company: switches","2024"),
   ("STC Jawwy: passive","2016"), ("Dimension Data: passive","2017"),
 ]),
 ("Audio-visual & command centres", "الحلول السمعية والبصرية وغرف العمليات", [
   ("KAFD HQ: meeting & command rooms",""), ("Riyad Bank: control room & video wall",""),
   ("STC: command centres",""), ("Dimension Data: OCC & meeting rooms",""),
   ("Prince Sattam University (PSAU), Al-Kharj",""), ("Arab Open University: classrooms & council room",""),
   ("Mawhiba: auditorium & board rooms",""), ("NEOM: CEO meeting room",""),
   ("Marafiq: board & meeting rooms",""), ("MCIT: auditorium & board rooms",""),
   ("NUPCO: council room",""), ("Taqeem: meeting & board rooms",""),
   ("Landmark: meeting rooms",""), ("Wipro: office AV",""), ("Google Cloud: meeting room",""),
   ("Ma'aden PCS: video wall & command centre",""), ("NHC Sales Center: LED & interactive displays",""),
 ]),
]
# 5-phase delivery model from the company deck.
APPROACH = [
 ("Plan","التخطيط","Needs analysis, site surveys and a costed solution roadmap.","تحليل الاحتياجات والمسح الميداني وخارطة حل مُسعّرة."),
 ("Design","التصميم","Vendor-agnostic engineering to standard, validated at every stage.","هندسة محايدة تجاه المورّدين وفق المعايير، مُتحقَّق منها في كل مرحلة."),
 ("Build","التنفيذ","Certified installation teams delivering on time, on spec.","فرق تركيب معتمدة تُسلّم في الوقت وبالمواصفات."),
 ("Commission","التشغيل","Testing, configuration and warranty-backed sign-off.","اختبار وتهيئة وتسليم مدعوم بالضمان."),
 ("Support","الدعم","Ongoing maintenance, monitoring and lifecycle management.","صيانة ومراقبة وإدارة دورة حياة مستمرة."),
]
REF_CSS = """<style>
.dcp-approach{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:16px;margin-top:30px}
.dcp-apx{border:1px solid var(--dcp-line);border-radius:13px;padding:20px;background:var(--dcp-bg)}
.dcp-apx .n{font-family:inherit;font-weight:800;font-size:1.05rem;color:var(--dcp-teal-d)}
.dcp-apx h3{margin:8px 0 7px;font-size:1rem}
.dcp-apx p{margin:0;color:var(--dcp-ink2);font-size:.88rem;line-height:1.55}
.dcp-refgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:24px 30px;margin-top:30px}
.dcp-refcat h3{font-size:.8rem;letter-spacing:.06em;text-transform:uppercase;color:var(--dcp-teal-d);margin:0 0 10px;padding-bottom:9px;border-bottom:1px solid var(--dcp-line)}
.dcp-refcat ul{list-style:none;margin:0;padding:0}
.dcp-refcat li{display:flex;justify-content:space-between;gap:14px;padding:7px 0;border-bottom:1px dashed var(--dcp-line);font-size:.88rem}
.dcp-refcat li:last-child{border-bottom:0}
.dcp-refcat .rc{color:var(--dcp-ink)}
.dcp-refcat .ry{color:var(--dcp-ink3);flex:none;font-variant-numeric:tabular-nums}
</style>"""

def approach_section(ar):
    head = 'كيف نُسلّم' if ar else 'How we deliver'
    sub = ('فريق واحد مسؤول عبر دورة الحياة الكاملة، من التخطيط إلى الدعم.'
           if ar else 'One accountable team across the full lifecycle, from planning to support.')
    cells = ''.join(
        f'<div class="dcp-apx"><div class="n">0{i+1}</div><h3>{esc(pa if ar else pe)}</h3>'
        f'<p>{esc(da if ar else de)}</p></div>'
        for i,(pe,pa,de,da) in enumerate(APPROACH))
    return (f'<section class="dcp-sec"><div class="dcp-wrap"><div class="dcp-head dcp-center">'
            f'<h2>{esc(head)}</h2><p>{esc(sub)}</p></div><div class="dcp-approach">{cells}</div></div></section>')

def references_section(ar):
    ltr = (lambda x: '<span dir="ltr">' + esc(x) + '</span>') if ar else (lambda x: esc(x))
    head = 'مرجع المشاريع' if ar else 'Project reference list'
    sub = ('عيّنة أوسع من الأعمال المُنجَزة عبر التخصصات والسنوات: تُظهر عمق سجلّنا.'
           if ar else 'A broader sample of delivered work across disciplines and years: the depth behind the highlights.')
    blocks = ''
    for ce, ca, items in REFERENCES:
        rows = ''.join(f'<li><span class="rc">{ltr(cl)}</span>'
                       + (f'<span class="ry">{esc(yr)}</span>' if yr else '') + '</li>' for cl, yr in items)
        blocks += f'<div class="dcp-refcat"><h3>{esc(ca if ar else ce)}</h3><ul>{rows}</ul></div>'
    return (f'<section class="dcp-sec"><div class="dcp-wrap"><div class="dcp-head dcp-center">'
            f'<h2>{esc(head)}</h2><p>{esc(sub)}</p></div><div class="dcp-refgrid">{blocks}</div></div></section>')

def photo_attrs(path, sizes):
    """src/srcset/sizes for a project photo: browsers pick the 720px copy unless the slot
    (or the screen density) needs the full-size file."""
    small = path[:-5] + '-720.webp' if path.endswith('.webp') else None
    # only a checked site path is looked up on disk (a UNC path would reach another machine)
    if small and IMG_RE.fullmatch(small) and '..' not in small and os.path.exists(os.path.join(ROOT, small)):
        return f'src="{esc(small)}" srcset="{esc(small)} 720w, {esc(path)} 1200w" sizes="{esc(sizes)}"'
    return f'src="{esc(path)}"'


def build_projects(ar):
    s = STR['ar' if ar else 'en']
    U = CASE_UI['ar' if ar else 'en']
    cards = ''
    lang = 'ar' if ar else 'en'
    E = wrap_ltr if ar else esc   # wrap Latin runs in Arabic card copy (text content only, never alt="")
    # 5 case-study cards (from mirror_strings) then the showcase cards (from files)
    show = [(sc[lang]['sector'], sc[lang]['city'], sc[lang]['name'], sc[lang]['body'],
             sc[lang]['kit'], sc[lang]['client'], sc[lang]['scope']) for sc in SHOWCASE]
    for i, p in enumerate(list(s['proj']) + show):
        sector, city, name, body, kit, client, scope = p
        kits = ''.join(f'<span>{E(k)}</span>' for k in kit)
        # only the five projects with a dedicated case-study page get a "read more" link;
        # the portfolio-deck showcase cards (CASE_SLUG[i] == '') show image + detail only.
        read_link = (f'<a class="dcp-dir" href="{esc(loc("project-"+CASE_SLUG[i], ar))}">{esc(U["read"])} {I_ARROW}</a>'
                     if CASE_SLUG[i] else '')
        # Eager (not native lazy, which can fail to trigger for lower cards) with
        # priority tiering: first card is the LCP, the tail loads low-priority.
        _pia = ('fetchpriority="high" decoding="async"' if i == 0
                else 'decoding="async"' if i < 3
                else 'fetchpriority="low" decoding="async"')
        cards += f"""<article class="dcp-proj" data-disc="{esc(' '.join(PROJ_DISC[i]))}">
  <div class="ph"><img {photo_attrs('assets1/images/' + PROJ_IMG[i], '(max-width: 760px) 94vw, 420px')} alt="{esc(name)}" {_pia} width="1200" height="750"></div>
  <div class="band"><span class="c">{E(sector)}</span><span>{E(city)}</span></div>
  <div class="in"><h3>{E(name)}</h3><p class="body">{E(body)}</p>
    <div class="dcp-kit">{kits}</div>
    <dl><dt>{esc(s['p_client'])}</dt><dd>{E(client)}</dd>
        <dt>{esc(s['p_scope'])}</dt><dd>{E(scope)}</dd></dl>
    {read_link}
  </div></article>"""
    feat = ''.join(f'<div class="dcp-featcell"><span class="dcp-featic">{FEAT_ICONS[i]}</span>'
                   f'<h3>{E(t)}</h3><p>{E(d)}</p></div>'
                   for i,(t,d) in enumerate(s['pj_feat']))
    gal = ''.join(f'<figure><img src="assets1/images/{g[0]}" alt="{esc(g[2] if ar else g[1])}" '
                  f'fetchpriority="low" decoding="async" width="900" height="600">'
                  f'<figcaption>{esc(g[2] if ar else g[1])}</figcaption></figure>' for g in GAL_IMG)
    # ── two-column hero + working filter bar (matches the live projects hero layout,
    #    but with our own engineer-voice copy instead of the generic blurb) ──
    ghost = 'PROJECT' if not ar else 'مشاريع'
    crumb = (f'<div class="dcp-crumb"><a href="{loc("index",ar)}">{esc(s["home"])}</a> '
             f'&rsaquo; {esc(s["pj_title"])}</div>')
    sub = ('استكشف أمثلة واقعية من حلولنا وهي قيد التشغيل، من خلال دراسات الحالة.'
           if ar else 'Explore real-world examples of our solutions in action, through our case studies.')
    rpar = ('كل مشروع هنا نظام صمّمناه وورّدناه وركّبناه وسلّمناه بأنفسنا: عملاء محدّدون، والمعدات '
            'الفعلية التي رُكّبت، والمعايير التي بُني عليها: من التمديدات الهيكلية وشبكات الواي فاي إلى '
            'جدران فيديو LED والإخلاء الصوتي والتحكم في الدخول، عبر مدارس وحُرم جامعية وقاعات مجالس في '
            'المملكة.' if ar else
            'Every project here is a system we designed, supplied, installed and handed over ourselves, '
            'with named clients, the exact equipment deployed, and the standards it was built to. From '
            'structured cabling and Wi-Fi networks to LED video walls, voice evacuation and access '
            'control, across schools, campuses and boardrooms in Saudi Arabia.')
    present = [d for d in DISCIPLINES if any(d[0] in dd for dd in PROJ_DISC)]
    alllbl = 'كل الخدمات' if ar else 'All Services'
    optl = (f'<li role="option" data-value="" data-label="{esc(alllbl)}" class="is-sel" aria-selected="true"><span>{esc(alllbl)}</span><span class="tick" aria-hidden="true">✓</span></li>'
            + ''.join(f'<li role="option" data-value="{esc(d[0])}" data-label="{esc(d[2] if ar else d[1])}" aria-selected="false"><span>{esc(d[2] if ar else d[1])}</span><span class="tick" aria-hidden="true">✓</span></li>' for d in present))
    ph = 'ابحث في المشاريع…' if ar else 'Search projects…'
    noresult = 'لا توجد مشاريع مطابقة.' if ar else 'No projects match your search.'
    search_svg = ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" '
                  'stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/>'
                  '<path d="M21 21l-4.3-4.3"/></svg>')
    phero = (f'<section class="dcp-hero dcp-phero"><div class="dcp-ghost" aria-hidden="true">{esc(ghost)}</div>'
             f'<div class="dcp-wrap"><div class="dcp-phero-grid">'
             f'<div class="dcp-phero-l">{crumb}<h1>{esc(s["pj_title"])}</h1>'
             f'<p class="dcp-lede">{esc(sub)}</p></div>'
             f'<div class="dcp-phero-r"><p>{esc(rpar)}</p></div></div></div></section>'
             f'<section class="dcp-pfilter-sec"><div class="dcp-wrap">'
             f'<div class="dcp-pfilter"><div class="dcp-pf-search">{search_svg}'
             f'<input type="search" id="dcp-psearch" placeholder="{esc(ph)}" aria-label="{esc(ph)}"></div>'
             f'<div class="dcp-pf-drop" id="dcp-pservice" data-value="">'
             f'<button type="button" class="dcp-pf-btn" aria-haspopup="listbox" aria-expanded="false" aria-label="{esc(alllbl)}">'
             f'<span class="dcp-pf-cur">{esc(alllbl)}</span>'
             f'<svg class="dcp-pf-caret" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>'
             f'</button>'
             f'<ul class="dcp-pf-menu" role="listbox" hidden>{optl}</ul>'
             f'</div>'
             f'</div></div></section>')
    body = (
      phero
      + stats_marquee(ar)
      + approach_section(ar)
      + f'<section class="dcp-sec"><div class="dcp-wrap"><div class="dcp-projs" id="dcp-projgrid">{cards}'
        f'<p class="dcp-noresult" id="dcp-noresult" hidden>{esc(noresult)}</p></div></div></section>'
      + selected_section(ar)
      + references_section(ar)
      + f'<section class="dcp-sec alt"><div class="dcp-wrap"><div class="dcp-head dcp-center">'
        f'<h2>{esc(s["pj_gal_h"])}</h2><p>{esc(s["pj_gal_p"])}</p></div>'
        f'<div class="dcp-gal">{gal}</div></div></section>'
      + f'<section class="dcp-sec"><div class="dcp-wrap"><div class="dcp-head dcp-center">'
        f'<h2>{esc(s["pj_feat_h"])}</h2></div><div class="dcp-featgrid">{feat}</div></div></section>'
      + cta_band(ar) + footer(ar, 'projects') + PROJ_FILTER_JS)
    title = ('مشاريعنا | داتاكور للحلول' if ar else 'Projects | Datacore Solutions')
    return shell(ar, 'projects', title, s.get('pj_desc', s['pj_lede']), body,
                 extra_head=PROJ_FILTER_CSS + SELECTED_CSS + REF_CSS)

# ── CASE-STUDY DETAIL PAGES ───────────────────────────────────────────────
_CAT_BRANDS = []
def catalogue_brands():
    """Brand names in the product catalogue (content/products/*.json), longest first."""
    if not _CAT_BRANDS:
        import glob
        names = {json.load(open(f, encoding="utf-8")).get("b") or ""
                 for f in glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "content", "products", "*.json"))}
        _CAT_BRANDS.extend(sorted((n for n in names if n), key=lambda n: (-len(n), n)))
    return _CAT_BRANDS


def build_case(slug, ar):
    lang = 'ar' if ar else 'en'
    C = CASES[slug]; c = C[lang]; U = CASE_UI[lang]; s = STR[lang]
    E = wrap_ltr if ar else esc
    crumb = (f'<div class="dcp-crumb"><a href="{loc("index",ar)}">{esc(s["home"])}</a> &rsaquo; '
             f'<a href="{loc("projects",ar)}">{esc(U["projects"])}</a> &rsaquo; {E(c["name"])}</div>')
    hero = (f'<section class="dcp-hero"><div class="dcp-wrap">{crumb}'
            f'<h1>{E(c["name"])}</h1><p class="dcp-lede">{E(c["lede"])}</p></div></section>')
    photo = (f'<section class="dcp-sec"><div class="dcp-wrap"><figure class="dcp-svc-shot">'
             f'<img {photo_attrs(C["img"], "(max-width: 800px) 94vw, 760px")} alt="{esc(c["name"])}" fetchpriority="high" decoding="async" width="1200" height="750">'
             f'</figure></div></section>')
    # "At a glance" facts — styled inline so no new CSS / VER bump is needed
    facts = [(U['client'], c.get('client')), (U['sector'], c.get('sector')), (U['location'], c.get('city'))]
    if c.get('completed'): facts.append((U['completed'], c['completed']))
    facts.append((U['scope'], c.get('scope')))
    frows = ''.join(
        '<div style="display:flex;justify-content:space-between;gap:14px;padding:8px 0;'
        'border-block-start:1px solid rgba(128,128,128,.18)">'
        f'<dt style="color:var(--dcp-ink3);font-size:.82rem">{esc(k)}</dt>'
        f'<dd style="margin:0;text-align:end;font-weight:600">{E(v)}</dd></div>'
        for k, v in facts if v)
    kit = ''.join(f'<span>{E(k)}</span>' for k in c.get('kit', []))
    kit_block = f'<h3 style="margin-top:18px">{esc(U["kit"])}</h3><div class="dcp-kit">{kit}</div>' if kit else ''
    glance = (f'<div class="box"><h3>{esc(U["at_glance"])}</h3>'
              f'<dl style="margin:.4rem 0 0">{frows}</dl>{kit_block}</div>'
              f'<div class="box cta"><h3>{esc(U["get"])}</h3><p>{esc(U["get_p"])}</p>'
              f'<a class="dcp-btn" href="{loc("contact",ar)}">{esc(s["consult"])} {I_ARROW}</a></div>')
    secs = ''
    for sec in c.get('sections', []):
        ps = ''.join(f'<p>{E(p)}</p>' for p in sec.get('ps', []))
        secs += f'<section><h2>{E(sec["h"])}</h2>{ps}</section>'
    body_sec = (f'<section class="dcp-sec"><div class="dcp-wrap"><div class="dcp-svc-grid">'
                f'<div class="dcp-svc-body">{secs}</div>'
                f'<aside class="dcp-aside">{glance}</aside></div></div></section>')
    gal = ''
    if c.get('gallery'):
        figs = ''.join(f'<figure><img {photo_attrs(g["img"], "(max-width: 760px) 94vw, 360px")} alt="{esc(g["cap"])}" '
                       f'loading="lazy" decoding="async" width="1100" height="700"><figcaption>{E(g["cap"])}</figcaption></figure>'
                       for g in c['gallery'])
        gal = (f'<section class="dcp-sec alt"><div class="dcp-wrap"><div class="dcp-head dcp-center">'
               f'<h2>{esc(U["gallery"])}</h2></div><div class="dcp-gal">{figs}</div></div></section>')
    # related services + projects — crawl depth + topical association (reuses existing CSS, no VER bump)
    _idx = CASE_SLUG.index(slug) if slug in CASE_SLUG else -1
    _svc = ''.join(f'<a class="dcp-dir" href="{esc(loc("services",ar) + "?id=" + ds)}">'
                   f'{esc(next((d[2] if ar else d[1] for d in DISCIPLINES if d[0]==ds), ds))} {I_ARROW}</a>'
                   for ds in (PROJ_DISC[_idx] if _idx >= 0 else []))
    _oth = ''.join(f'<a class="dcp-dir" href="{esc(loc("project-"+sl, ar))}">{E(CASES[sl][lang]["name"])} {I_ARROW}</a>'
                   for sl in CASE_SLUG if sl and sl != slug and CASES.get(sl, {}).get(lang, {}).get("name"))
    # makers the case study names, each linked to its products in the catalogue
    _txt = json.dumps(c, ensure_ascii=False)
    _brands = [b for b in catalogue_brands()
               if re.search(r'(?<![A-Za-z0-9])' + re.escape(b) + r'(?![A-Za-z0-9])', _txt)]
    _br = ''.join(f'<a class="dcp-dir" href="{esc(loc("products", ar) + "?brand=" + urllib.parse.quote(b))}" dir="ltr">{esc(b)} {I_ARROW}</a>'
                  for b in _brands)
    _related = ''
    if _svc or _oth or _br:
        _rh_s = 'خدمات ذات صلة' if ar else 'Related services'
        _rh_p = 'مشاريع أخرى' if ar else 'More projects'
        _rh_b = 'العلامات التجارية في هذا المشروع' if ar else 'Brands on this project'
        _related = ('<section class="dcp-sec alt"><div class="dcp-wrap" style="max-width:820px">'
                    + (f'<div class="dcp-head"><h2>{esc(_rh_s)}</h2></div>'
                       f'<div style="display:flex;flex-wrap:wrap;gap:12px">{_svc}</div>' if _svc else '')
                    + (f'<div class="dcp-head" style="margin-top:22px"><h2>{esc(_rh_b)}</h2></div>'
                       f'<div style="display:flex;flex-wrap:wrap;gap:12px">{_br}</div>' if _br else '')
                    + (f'<div class="dcp-head" style="margin-top:22px"><h2>{esc(_rh_p)}</h2></div>'
                       f'<div style="display:flex;flex-direction:column;gap:13px">{_oth}</div>' if _oth else '')
                    + '</div></section>')
    body = hero + photo + body_sec + gal + _related + cta_band(ar) + footer(ar)
    schema = {"@context": "https://schema.org", "@type": "CreativeWork", "name": c["name"],
              "about": c.get("client"), "creator": {"@id": SITE + "/#org"}, "author": {"@id": SITE + "/#org"},
              "publisher": {"@id": SITE + "/#org"},
              "image": SITE + "/" + C["img"], "inLanguage": lang}
    if c.get("date_iso"): schema["datePublished"] = c["date_iso"]
    head = '<script type="application/ld+json">' + ld_json(schema) + '</script>'
    title = c["name"] + (" | داتاكور للحلول" if ar else " | Datacore Solutions")
    return shell(ar, "projects", title, meta_desc(c.get("desc") or c["lede"]), body, extra_head=head, canon="project-" + slug)

# ── FAQ ───────────────────────────────────────────────────────────────────
FAQ_CSS = ('<style>'
  '.dcp-faq{border-block-end:1px solid var(--dcp-line,#e6ebea)}'
  '.dcp-faq summary{cursor:pointer;padding:20px 2px;font-weight:700;font-size:1.06rem;'
  'list-style:none;display:flex;justify-content:space-between;gap:18px;align-items:center}'
  '.dcp-faq summary::-webkit-details-marker{display:none}'
  '.dcp-faq summary::after{content:"+";color:var(--dcp-teal-d,#00776f);font-weight:400;'
  'font-size:1.6rem;line-height:1;flex:none;transition:transform .2s}'
  '.dcp-faq[open] summary::after{content:"\\2013"}'
  '.dcp-faq-a{padding:0 2px 22px;color:var(--dcp-ink2,#555);max-width:70ch;line-height:1.75}'
  '.dcp-faq-a p{margin:0}'
  '</style>')

def build_faq(ar):
    lang = 'ar' if ar else 'en'; F = FAQ[lang]
    E = wrap_ltr if ar else esc
    ghost = 'أسئلة' if ar else 'FAQ'
    items = ''.join(
        f'<details class="dcp-faq"><summary><span>{E(q)}</span></summary>'
        f'<div class="dcp-faq-a"><p>{E(a)}</p></div></details>'
        for q, a in F['items'])
    body = (hero(ar, ghost, F['h1'], F['h1'], F['lede'])
            + f'<section class="dcp-sec"><div class="dcp-wrap" style="max-width:840px">{items}</div></section>'
            + cta_band(ar) + footer(ar))
    schema = {"@context": "https://schema.org", "@type": "FAQPage",
              "mainEntity": [{"@type": "Question", "name": q,
                              "acceptedAnswer": {"@type": "Answer", "text": a}}
                             for q, a in F['items']]}
    head = '<script type="application/ld+json">' + ld_json(schema) + '</script>' + FAQ_CSS
    return shell(ar, 'faq', F['title'], F.get('desc', F['lede']), body, extra_head=head, canon='faq')

# ── GLOSSARY ────────────────────────────────────────────────────────────────
GLOSSARY_CSS = ('<style>'
  '.dcp-gloss{margin:0}'
  '.dcp-gloss>div{padding:18px 2px;border-block-end:1px solid var(--dcp-line,#e6ebea);'
  'display:grid;grid-template-columns:minmax(190px,1fr) 2fr;gap:8px 30px;align-items:start}'
  '.dcp-gloss dt{margin:0;font-weight:700;font-size:1.02rem;color:var(--dcp-teal-d,#00776f)}'
  '.dcp-gloss dd{margin:0;color:var(--dcp-ink2,#555);line-height:1.72;max-width:70ch}'
  '@media(max-width:640px){.dcp-gloss>div{grid-template-columns:1fr;gap:5px}}'
  '</style>')

def build_glossary(ar):
    lang = 'ar' if ar else 'en'; G = GLOSSARY[lang]
    E = wrap_ltr if ar else esc
    ghost = 'مسرد' if ar else 'Glossary'
    rows = ''.join(
        f'<div id="gloss-{i}"><dt>{E(t)}</dt><dd>{E(d)}</dd></div>'
        for i, (t, d) in enumerate(G['terms']))
    body = (hero(ar, ghost, G['h1'], G['h1'], G['lede'])
            + f'<section class="dcp-sec"><div class="dcp-wrap" style="max-width:900px">'
              f'<dl class="dcp-gloss">{rows}</dl></div></section>'
            + cta_band(ar) + footer(ar))
    setid = SITE + '/' + loc('glossary', ar) + '#set'
    schema = {"@context": "https://schema.org", "@type": "DefinedTermSet", "@id": setid,
              "name": G['title'], "inLanguage": lang,
              "hasDefinedTerm": [{"@type": "DefinedTerm", "name": t, "description": d,
                                  "inDefinedTermSet": {"@id": setid}} for t, d in G['terms']]}
    head = '<script type="application/ld+json">' + ld_json(schema) + '</script>' + GLOSSARY_CSS
    return shell(ar, 'glossary', G['title'], G['lede'], body, extra_head=head, canon='glossary')

# ── INSIGHTS ────────────────────────────────────────────────────────────
def build_insights(ar):
    lang = 'ar' if ar else 'en'
    s = STR[lang]
    E = wrap_ltr if ar else esc
    read = 'اقرأ المقال' if ar else 'Read the article'
    cards = ''
    for i, p in enumerate(INSIGHTS[lang]['posts']):
        # Thumbnails are the hub's primary content and small (~18KB). Load them
        # eagerly rather than via native loading=lazy, which can silently fail to
        # trigger for lower cards (blank cards). First card is the LCP; the tail
        # stays eager but low-priority so it never competes above the fold.
        _ia = ('fetchpriority="high" decoding="async"' if i == 0
               else 'decoding="async"' if i < 6
               else 'fetchpriority="low" decoding="async"')
        cards += f"""<article class="dcp-post">
  <div class="ph"><a href="{esc(loc('insight-'+p['slug'],ar))}"><img src="{esc(POST_IMG[i])}?v={VER}" alt="{esc(p['title'])}" {_ia} width="561" height="306"></a></div>
  <div class="in"><span class="by">{E(p['date'])} &middot; {E(p['team'])}</span>
    <h3><a href="{esc(loc('insight-'+p['slug'],ar))}">{E(p['title'])}</a></h3><p>{E(p['dek'])}</p>
    <a class="dcp-dir" href="{esc(loc('insight-'+p['slug'],ar))}">{esc(read)} {I_ARROW}</a></div></article>"""
    body = (hero(ar, 'NOTES' if not ar else 'ملاحظات', s['i_title'], s['i_title'], s['i_lede'])
      + f'<section class="dcp-sec"><div class="dcp-wrap"><div class="dcp-posts">{cards}</div></div></section>'
      + cta_band(ar) + footer(ar))
    title = ('ملاحظات تقنية | داتاكور للحلول' if ar else 'Technical notes | Datacore Solutions')
    return shell(ar, 'insights', title, s.get('i_desc', s['i_lede']), body)

# ── INSIGHT ARTICLE (per-post detail page) ──────────────────────────────────

POST_CSS = ('<style>'
  '.dcp-author{max-width:720px;margin:34px auto 0;padding-top:16px;border-top:1px solid var(--dcp-line,#e6ebea);'
  'font-size:.95rem;line-height:1.6;color:var(--dcp-ink2,#4a5358)}'
  '.dcp-author p{margin:0}'
  '.dcp-author .dcp-author-h{font-weight:700;color:var(--dcp-ink,#1a1b1f);margin-bottom:4px}'
  '.dcp-author a{color:var(--dcp-teal-d,#00776f);font-weight:600}'
  '.dcp-author .dcp-prefsrc{margin-top:10px}'
  '.dcp-art-fig{max-width:760px;margin:0 auto 30px;border:1px solid var(--dcp-line,#e6ebea);'
  'border-radius:8px;overflow:hidden}'
  '.dcp-art-fig img{width:100%;height:auto;display:block}'
  '.dcp-article{max-width:720px;margin:0 auto}'
  '.dcp-article p{color:var(--dcp-ink2,#444);line-height:1.8;font-size:1.05rem;margin:0 0 20px}'
  '.dcp-article h2{font-size:1.4rem;line-height:1.3;margin:36px 0 12px;color:var(--dcp-ink,#1a202c)}'
  '.dcp-hero .byline{color:var(--dcp-ink3,#8a949a);font-size:.9rem;margin:0 0 4px;font-weight:600;'
  'letter-spacing:.02em}'
  '.dcp-related{max-width:720px;margin:34px auto 0;padding:22px 24px;border:1px solid var(--dcp-line,#e6ebea);'
  'border-radius:8px;background:var(--dcp-soft,#f5f9f8)}'
  '.dcp-related h2{font-size:1.02rem;margin:0 0 12px;color:var(--dcp-ink,#1a202c)}'
  '.dcp-related a{display:inline-flex;align-items:center;gap:5px;margin:0 16px 8px 0;'
  'color:var(--dcp-teal-d,#00776f);font-weight:600;text-decoration:none}'
  '.dcp-related a:hover{text-decoration:underline}'
  '</style>')

# Who writes the insights: one short, factual note per team (shown under each article and
# used as the article author in structured data). Keyed by the English team name.
TEAM_BIO = {
    "AV team": (
        "Datacore's AV team designs, installs and commissions meeting rooms, auditoriums, LED video walls, "
        "digital signage and control systems for clients across Saudi Arabia.",
        "يصمّم فريق الصوتيات والمرئيات في داتاكور قاعات الاجتماعات والمسارح وجدران الفيديو LED واللافتات الرقمية "
        "وأنظمة التحكم، ويركّبها ويشغّلها لعملائنا في أنحاء السعودية."),
    "Network team": (
        "Datacore's network team designs and installs structured cabling, fibre, Wi-Fi, IPTV and network "
        "equipment, and tests every link before handover.",
        "يصمّم فريق الشبكات في داتاكور الكابلات المهيكلة والألياف وشبكات الواي فاي وIPTV ومعدات الشبكات ويركّبها، "
        "ويختبر كل وصلة قبل التسليم."),
    "Systems team": (
        "Datacore's systems team plans and delivers multi-discipline low-current projects, from public address and "
        "voice evacuation to cabling backbones, data centres and maintenance contracts.",
        "يخطّط فريق الأنظمة في داتاكور لمشاريع التيار المنخفض متعددة التخصصات وينفّذها، من النداء العام والإخلاء "
        "الصوتي إلى الكابلات الرئيسية ومراكز البيانات وعقود الصيانة."),
    "Security team": (
        "Datacore's security team designs and installs CCTV, access control and related security systems, from "
        "camera layouts to video management and credentials.",
        "يصمّم فريق الأمن في داتاكور أنظمة كاميرات المراقبة والتحكّم في الدخول وأنظمة الأمن المرتبطة بها ويركّبها، "
        "من توزيع الكاميرات إلى إدارة الفيديو وبطاقات الدخول."),
    "Data-centre team": (
        "Datacore's data-centre team designs, builds and migrates data centres and server rooms, covering power, "
        "cooling, cabling and redundancy.",
        "يصمّم فريق مراكز البيانات في داتاكور مراكز البيانات وغرف الخوادم ويبنيها وينقلها، بما يشمل الطاقة والتبريد "
        "والكابلات والتكرار."),
}

def build_post(i, ar):
    lang = 'ar' if ar else 'en'
    P = INSIGHTS[lang]['posts'][i]; s = STR[lang]
    E = wrap_ltr if ar else esc
    ins_lbl = 'ملاحظات تقنية' if ar else 'Insights'
    ghost = 'ملاحظات' if ar else 'NOTES'
    _wc = sum(len(t.split()) for _, t in P['blocks'])
    _rt = max(1, round(_wc / 200))   # ~200 wpm
    _rt_lbl = f"{_rt} دقيقة قراءة" if ar else f"{_rt} min read"
    crumb = (f'<div class="dcp-crumb"><a href="{loc("index",ar)}">{esc(s["home"])}</a> '
             f'&rsaquo; <a href="{loc("insights",ar)}">{esc(ins_lbl)}</a> '
             f'&rsaquo; {E(P["title"])}</div>')
    hero_html = (f'<section class="dcp-hero"><div class="dcp-ghost" aria-hidden="true">{esc(ghost)}</div>'
                 f'<div class="dcp-wrap">{crumb}'
                 f'<p class="byline">{E(P["date"])} &middot; {E(P["team"])} &middot; {esc(_rt_lbl)}</p>'
                 f'<h1>{E(P["title"])}</h1><p class="dcp-lede">{E(P["dek"])}</p></div></section>')
    # Hero image = LCP element (text hero above it carries no image); prioritise it
    # instead of lazy-loading, which Lighthouse flags as an LCP anti-pattern.
    fig = (f'<figure class="dcp-art-fig"><img src="{esc(POST_IMG[i])}?v={VER}" '
           f'alt="{esc(P["title"])}" width="561" height="306" fetchpriority="high" decoding="async"></figure>')
    blocks = ''.join(f'<{typ}>{E(txt)}</{typ}>' for typ, txt in P['blocks'])
    faq = P.get('faq', [])
    faq_html = ''
    if faq:
        items = ''.join(f'<details class="dcp-faq"><summary><span>{E(q)}</span></summary>'
                        f'<div class="dcp-faq-a"><p>{E(a)}</p></div></details>' for q, a in faq)
        faq_h = 'أسئلة شائعة' if ar else 'Frequently asked'
        faq_html = (f'<div class="dcp-faqwrap" style="max-width:720px;margin:36px auto 0">'
                    f'<h2 style="font-size:1.4rem;margin:0 0 6px">{esc(faq_h)}</h2>{items}</div>')
    rel = ''.join(f'<a href="{esc(loc("service-"+slug,ar))}">{E(anchor)} {I_ARROW}</a>'
                  for slug, anchor in P['related'])
    rel_h = 'خدمات ذات صلة' if ar else 'Related services'
    # related insights — other articles that share a service with this one (auto topic cluster)
    _mine = {sl for sl, _ in P['related']}
    _scored = sorted(((len(_mine & {sl for sl, _ in q['related']}), j)
                      for j, q in enumerate(INSIGHTS['en']['posts'])
                      if j != i and (_mine & {sl for sl, _ in q['related']})), reverse=True)
    _relins = ''.join(f'<a href="{esc(loc("insight-"+INSIGHTS["en"]["posts"][j]["slug"], ar))}">'
                      f'{E(INSIGHTS[lang]["posts"][j]["title"])} {I_ARROW}</a>' for _, j in _scored[:3])
    relins_block = (f'<div class="dcp-related"><h2>{esc("مقالات ذات صلة" if ar else "Related insights")}</h2>{_relins}</div>'
                    if _relins else '')
    team_en = INSIGHTS['en']['posts'][i]['team']
    bio = TEAM_BIO.get(team_en)
    author_html = ''
    if bio:
        name_en = team_en.replace(' team', '')
        name_en = name_en if name_en.isupper() else name_en.lower()   # "AV team", "network team"
        who = (f'كتبه {E(P["team"])} في داتاكور' if ar else f"Written by Datacore's {esc(name_en)} team")
        more = ('عن داتاكور' if ar else 'About Datacore')
        lead = ('لترى مزيداً من مقالاتنا في بحث <span dir="ltr">Google</span>،' if ar
                else 'To see more of our articles in Google Search,')
        act = 'أضف داتاكور كمصدر مفضّل' if ar else 'add Datacore as a preferred source'
        pref = f'<p class="dcp-prefsrc">{lead} <a href="{PREFSRC}" target="_blank" rel="noopener">{act}</a>.</p>'
        author_html = (f'<aside class="dcp-author" aria-label="{esc("عن الكاتب" if ar else "About the author")}">'
                       f'<p class="dcp-author-h">{who}</p><p>{E(bio[1] if ar else bio[0])} '
                       f'<a href="{loc("about-us", ar)}">{esc(more)}</a></p>{pref}</aside>')
    body = (hero_html
            + f'<section class="dcp-sec"><div class="dcp-wrap">{fig}'
              f'<div class="dcp-article">{blocks}</div>{author_html}{faq_html}'
              f'<div class="dcp-related"><h2>{esc(rel_h)}</h2>{rel}</div>{relins_block}</div></section>'
            + cta_band(ar) + footer(ar))
    url = SITE + '/' + loc('insight-' + P['slug'], ar)
    schema = [{"@context": "https://schema.org", "@type": "BlogPosting",
               "headline": P['title'], "description": P['meta'],
               "datePublished": POST_ISO[i], "dateModified": POST_ISO[i], "inLanguage": lang,
               "wordCount": _wc,
               "image": SITE + '/' + POST_IMG[i],
               "author": ({"@type": "Organization", "name": "Datacore " + INSIGHTS['en']['posts'][i]['team'],
                           "url": SITE + '/' + loc('about-us', ar), "parentOrganization": {"@id": SITE + '/#org'}}
                          if INSIGHTS['en']['posts'][i]['team'] in TEAM_BIO
                          else {"@type": "Organization", "name": "Datacore Solutions", "@id": SITE + '/#org'}),
               "publisher": {"@id": SITE + '/#org'},
               "mainEntityOfPage": {"@type": "WebPage", "@id": url}}]
    if faq:
        schema.append({"@context": "https://schema.org", "@type": "FAQPage",
                       "mainEntity": [{"@type": "Question", "name": q,
                                       "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]})
    head = '<script type="application/ld+json">' + ld_json(schema) + '</script>' + FAQ_CSS + POST_CSS
    title = P['title'] + (' | داتاكور للحلول' if ar else ' | Datacore Solutions')
    return shell(ar, 'insights', title, P['meta'], body, extra_head=head, canon='insight-' + P['slug'])

# ── SEO LANDING PAGES (query-targeted solution pages) ───────────────────────
LANDING_KEYS = [p['slug'] for p in LANDING['en']['pages']]
LANDING_CSS = ('<style>'
  '.dcp-facts{display:flex;flex-wrap:wrap;gap:16px 44px;margin:22px 0 4px;padding:18px 0;'
  'border-block:1px solid var(--dcp-line,#e6ebea)}'
  '.dcp-facts>div{display:flex;flex-direction:column}'
  '.dcp-facts b{font-size:1.55rem;line-height:1;color:var(--dcp-teal-d,#00776f);font-weight:700}'
  '.dcp-facts span{font-size:.82rem;color:var(--dcp-ink3,#8a949a);margin-top:4px}'
  '.dcp-land h2{font-size:1.42rem;margin:34px 0 12px;color:var(--dcp-ink,#1a202c)}'
  '.dcp-land p{color:var(--dcp-ink2,#444);line-height:1.8;font-size:1.04rem;margin:0 0 18px;max-width:70ch}'
  '.dcp-land .dcp-faqwrap{margin-top:30px}'
  '.dcp-land .dcp-faqwrap>h2{margin-bottom:6px}'
  '</style>')
FACTS = {'en': [('16+', 'years, since 2007'), ('150+', 'specialists'), ('38', 'services'), ('1,500+', 'clients')],
         'ar': [('16+', 'سنة، منذ 2007'), ('150+', 'مختص'), ('38', 'خدمة'), ('1,500+', 'عميل')]}

def build_landing(idx, ar):
    lang = 'ar' if ar else 'en'
    Pg = LANDING[lang]['pages'][idx]; s = STR[lang]
    E = wrap_ltr if ar else esc
    svc_lbl = 'خدماتنا' if ar else 'Services'
    ghost = 'حلول' if ar else 'SOLUTIONS'
    crumb = (f'<div class="dcp-crumb"><a href="{loc("index",ar)}">{esc(s["home"])}</a> '
             f'&rsaquo; <a href="{loc("services",ar)}">{esc(svc_lbl)}</a> '
             f'&rsaquo; {E(Pg["nav"])}</div>')
    hero_html = (f'<section class="dcp-hero"><div class="dcp-ghost" aria-hidden="true">{esc(ghost)}</div>'
                 f'<div class="dcp-wrap">{crumb}<h1>{E(Pg["h1"])}</h1>'
                 f'<p class="dcp-lede">{E(Pg["dek"])}</p></div></section>')
    facts = '<div class="dcp-facts">' + ''.join(
        f'<div><b dir="ltr">{esc(n)}</b><span>{E(l)}</span></div>' for n, l in FACTS[lang]) + '</div>'
    blocks = ''.join(f'<{t}>{E(x)}</{t}>' for t, x in Pg['blocks'])
    faq_items = ''.join(
        f'<details class="dcp-faq"><summary><span>{E(q)}</span></summary>'
        f'<div class="dcp-faq-a"><p>{E(a)}</p></div></details>' for q, a in Pg['faq'])
    faq_h = 'أسئلة شائعة' if ar else 'Frequently asked'
    rel = ''.join(f'<a href="{esc(loc("service-"+sl,ar))}">{E(an)} {I_ARROW}</a>' for sl, an in Pg['related'])
    rel_h = 'خدمات ذات صلة' if ar else 'Related services'
    body = (hero_html
            + f'<section class="dcp-sec"><div class="dcp-wrap" style="max-width:820px"><div class="dcp-land">'
              f'{facts}{blocks}'
              f'<div class="dcp-faqwrap"><h2>{esc(faq_h)}</h2>{faq_items}</div>'
              f'<div class="dcp-related"><h2>{esc(rel_h)}</h2>{rel}</div>'
              f'</div></div></section>'
            + cta_band(ar) + footer(ar))
    url = SITE + '/' + loc('' + Pg['slug'], ar)
    schema = [
        {"@context": "https://schema.org", "@type": "Service", "name": Pg['h1'],
         "serviceType": Pg['nav'], "description": Pg['meta'], "inLanguage": lang,
         "areaServed": {"@type": "Country", "name": "Saudi Arabia"},
         "provider": {"@id": SITE + '/#org'}, "url": url},
        {"@context": "https://schema.org", "@type": "FAQPage",
         "mainEntity": [{"@type": "Question", "name": q,
                         "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in Pg['faq']]}]
    head = ('<script type="application/ld+json">' + ld_json(schema) + '</script>'
            + FAQ_CSS + POST_CSS + LANDING_CSS)
    return shell(ar, 'services', Pg['title'], Pg['meta'], body, extra_head=head, canon=Pg['slug'])

# ── CONTACT ─────────────────────────────────────────────────────────────
def build_contact(ar):
    s = STR['ar' if ar else 'en']; f = s['c_f']
    offices = ''
    for i, o in enumerate(s['offices']):
        head, org, addr1, addr2, phone, phone_raw = o
        on = ' on' if i == 0 else ''
        offices += f"""<div class="dcp-office{on}" data-i="{i}" role="button" tabindex="0" aria-pressed="{'true' if i==0 else 'false'}">
  <h3>{esc(head)}</h3>
  <p>{esc(org)}<br>{esc(addr1)}<br>{esc(addr2)}</p>
  <div class="rows"><span>{I_PHONE} <a href="tel:{esc(phone_raw)}" dir="ltr">{esc(phone)}</a></span></div>
  <a class="dcp-dir" href="https://www.google.com/maps/search/?api=1&amp;query={MAP_Q[i]}" target="_blank" rel="noopener">{I_DIR} {esc(s['directions'])}</a>
</div>"""
    tabs = ''.join(f'<button type="button" class="{"on" if i==0 else ""}" data-i="{i}" '
                   f'aria-pressed="{"true" if i==0 else "false"}">{esc(t)}</button>'
                   for i,t in enumerate(s['map_tabs']))
    types = ''.join(f'<option>{esc(t)}</option>' for t in s['c_types'])
    # Riyadh gets verified coordinates for a precise pin; the others use an
    # address query. The Google embed is added once the page itself has loaded and the
    # map is near the screen, so its ~600 KB never holds up the page, then follows the
    # selected office.
    map_val = ['24.6675676,46.7045394', MAP_Q[1], MAP_Q[2]]
    map_src = ['https://www.google.com/maps?q=' + v + '&output=embed' for v in map_val]
    map_dir = ['https://www.google.com/maps/search/?api=1&query=' + q for q in MAP_Q]
    map_cap = [f'{o[2]}, {o[3]}' for o in s['offices']]
    geo = (f'<section class="dcp-sec"><div class="dcp-wrap">'
           f'<div class="dcp-head"><h2>{esc(s["c_offices_h"])}</h2></div>'
           f'<div class="dcp-geo"><div class="dcp-offices-list" id="dcp-offices">{offices}</div>'
           f'<div class="dcp-map-col"><div class="dcp-tabs" id="dcp-mtabs">{tabs}</div>'
           f'<div class="dcp-map" id="dcp-map"><div class="dcp-map-off"><p>{esc(s["map_loading"])}</p></div></div>'
           f'<p class="dcp-mapcap"><span id="dcp-mapcap">{esc(map_cap[0])}</span> &middot; '
           f'<a id="dcp-mapdir" href="{esc(map_dir[0])}" target="_blank" rel="noopener">{esc(s["directions"])}</a></p>'
           f'</div></div></div></section>')
    form = f"""<form class="dcp-form" id="dcp-enq" novalidate>
  <div class="dcp-head"><h2>{esc(s['c_form_h'])}</h2></div>
  <div class="dcp-two">
    <div class="dcp-field"><label for="q-name">{esc(f['name'])}</label><input id="q-name" name="name" required></div>
    <div class="dcp-field"><label for="q-co">{esc(f['company'])}</label><input id="q-co" name="company"></div>
  </div>
  <div class="dcp-two">
    <div class="dcp-field"><label for="q-mail">{esc(f['email'])}</label><input id="q-mail" name="email" type="email" dir="ltr" required></div>
    <div class="dcp-field"><label for="q-tel">{esc(f['phone'])}</label><input id="q-tel" name="phone" type="tel" dir="ltr"></div>
  </div>
  <div class="dcp-field"><label for="q-type">{esc(f['type'])}</label><select id="q-type" name="type">{types}</select></div>
  <div class="dcp-field"><label for="q-proj">{esc(f['project'])}</label><input id="q-proj" name="project" placeholder="{esc(f['project_hint'])}"></div>
  <div class="dcp-field"><label for="q-msg">{esc(f['msg'])}</label><textarea id="q-msg" name="message" rows="5" required></textarea></div>
  <input type="text" name="botcheck" tabindex="-1" autocomplete="off" aria-hidden="true" hidden>
  <button class="dcp-btn" type="submit">{esc(f['send'])} {I_ARROW}</button>
  <p class="dcp-note">{esc(f['note'])}</p>
</form>"""
    other = (f'<div><div class="dcp-head"><h2>{esc(s["c_other_h"])}</h2></div>'
             f'<div class="dcp-office"><div class="rows">'
             f'<a href="mailto:sales@datacore.com.sa" dir="ltr">sales@datacore.com.sa</a>'
             f'<a href="mailto:info@datacore.com.sa" dir="ltr">info@datacore.com.sa</a>'
             f'<a href="mailto:careers@datacore.com.sa" dir="ltr">careers@datacore.com.sa</a>'
             f'<a href="https://wa.me/966115128888" target="_blank" rel="noopener">{esc(s["f_whatsapp"])}</a>'
             f'</div></div>'
             f'<div class="dcp-head" style="margin-top:32px"><h2>{esc(s["follow_h"])}</h2></div>'
             f'<p style="color:var(--dcp-ink2);margin-bottom:14px">{esc(s["follow_p"])}</p>'
             f'<div class="dcp-socials">'
             f'<a href="https://www.linkedin.com/company/datacore-solutions" target="_blank" rel="noopener">LinkedIn</a>'
             f'<a href="https://www.instagram.com/datacore_sa" target="_blank" rel="noopener">Instagram</a>'
             f'</div></div>')
    formsec = (f'<section class="dcp-sec alt"><div class="dcp-wrap"><div class="dcp-cgrid">'
               f'<div>{form}</div>{other}</div></div></section>')
    body = (hero(ar, 'TALK' if not ar else 'تواصل', s['c_title'], s['c_title'], s['c_lede'])
            + geo + formsec + footer(ar))
    js = f"""<script>
(function(){{
  var SRC={ld_json(map_src)}, CAP={ld_json(map_cap)}, DIR={ld_json(map_dir)};
  var TITLE={ld_json(s['map_h'])};
  var FAIL={ld_json("تعذّر إرسال رسالتك. حاول مرة أخرى أو راسلنا على sales@datacore.com.sa." if ar else "We could not send your message. Please try again, or email sales@datacore.com.sa.")};
  var offs=document.querySelectorAll('#dcp-offices .dcp-office');
  var tabs=document.querySelectorAll('#dcp-mtabs button');
  var map=document.getElementById('dcp-map'), cur=0;
  function showMap(){{
    if(map.querySelector('iframe'))return;
    var fr=document.createElement('iframe');
    fr.title=TITLE;fr.src=SRC[cur];fr.referrerPolicy='strict-origin-when-cross-origin';fr.allowFullscreen=true;
    map.innerHTML='';map.appendChild(fr);
  }}
  // after the page has loaded, once the map is on or near the screen (a prerendered page waits
  // until the visitor actually opens it): Google's map code never competes with the page itself
  function watch(){{
    if(!('IntersectionObserver' in window)){{showMap();return;}}
    var io=new IntersectionObserver(function(es){{
      if(es.some(function(e){{return e.isIntersecting;}})){{io.disconnect();showMap();}}
    }},{{rootMargin:'200px 0px'}});
    io.observe(map);
  }}
  function whenShown(){{
    if(document.prerendering)document.addEventListener('prerenderingchange',watch,{{once:true}});
    else watch();
  }}
  if(document.readyState==='complete')whenShown();
  else window.addEventListener('load',whenShown);
  function pick(i){{
    cur=i;
    offs.forEach(function(o,j){{var on=j===i;o.classList.toggle('on',on);o.setAttribute('aria-pressed',String(on));}});
    tabs.forEach(function(t,j){{var on=j===i;t.classList.toggle('on',on);t.setAttribute('aria-pressed',String(on));}});
    document.getElementById('dcp-mapcap').textContent=CAP[i];
    document.getElementById('dcp-mapdir').href=DIR[i];
    var fr=map.querySelector('iframe');
    if(fr&&fr.src!==SRC[i])fr.src=SRC[i];
  }}
  tabs.forEach(function(t){{t.addEventListener('click',function(){{pick(+t.dataset.i);}});}});
  offs.forEach(function(o){{
    o.addEventListener('click',function(ev){{if(ev.target.closest('a'))return;pick(+o.dataset.i);}});
    o.addEventListener('keydown',function(ev){{if(ev.key==='Enter'||ev.key===' '){{ev.preventDefault();pick(+o.dataset.i);}}}});
  }});
  var form=document.getElementById('dcp-enq');
  form.addEventListener('submit',function(e){{
    e.preventDefault();
    if(!form.checkValidity()){{form.reportValidity();return;}}
    var ref='DC-'+Date.now().toString(36).toUpperCase().slice(-6);
    var g=function(id){{var el=form.querySelector(id);return el?el.value:'';}};
    var fd={{name:g('#q-name'),company:g('#q-co'),email:g('#q-mail'),phone:g('#q-tel'),
             type:g('#q-type'),project:g('#q-proj'),message:g('#q-msg'),reference:ref,botcheck:g('[name=botcheck]')}};
    var btn=form.querySelector('button[type=submit]');
    // nothing was sent: say so, and leave the form filled in so the visitor can try again
    var fail=function(){{
      if(btn)btn.disabled=false;
      var p=form.querySelector('.dcp-form-err');
      if(!p){{p=document.createElement('p');p.className='dcp-note dcp-form-err';p.setAttribute('role','alert');form.insertBefore(p,btn?btn.nextSibling:null);}}
      p.textContent=FAIL;
    }};
    if(typeof window.dcpDeliver!=='function'){{fail();return;}}
    if(btn){{btn.disabled=true;}}
    window.dcpDeliver(fd,'{("استفسار من الموقع" if ar else "Website enquiry")}: '+(fd.name||'')).then(function(mode){{
      var ok=document.createElement('div');
      ok.className='dcp-form';ok.setAttribute('role','status');
      var msg=(mode==='sent')
        ?'{("رقمك المرجعي" if ar else "Your reference number is")} <strong>'+ref+'</strong>. {("سنرد خلال يوم عمل واحد." if ar else "We will reply within one working day.")}'
        :'{("فتحنا رسالتك في تطبيق البريد لديك، أرسلها وسنرد خلال يوم عمل واحد." if ar else "Your message is ready in your email app. Send it and we will reply within one working day.")} {("المرجع" if ar else "Ref")} <strong>'+ref+'</strong>.';
      ok.innerHTML='<h2>{("تم استلام استفسارك" if ar else "Enquiry received")}</h2>'
        +'<p style="color:var(--dcp-ink2)">'+msg+'</p>';
      form.replaceWith(ok);
    }},fail);
  }});
}})();
</script>"""
    schema = ('<script type="application/ld+json">' + ld_json({
        "@context":"https://schema.org","@type":"LocalBusiness",
        "name":"Datacore Solutions",
        "description":s['brand_line'],
        "url":"https://www.datacore.com.sa/",
        "telephone":s['offices'][0][5],
        "address":{"@type":"PostalAddress","streetAddress":s['offices'][0][2],
                   "addressLocality":"Riyadh","postalCode":"12626","addressCountry":"SA"},
        "areaServed":["SA","AE","IN"]
      }) + '</script>')
    title = ('تواصل معنا | داتاكور للحلول' if ar else 'Contact | Datacore Solutions')
    return shell(ar, 'contact', title, s['c_lede'], body, extra_head=schema, extra_js=js)

# ── write all ───────────────────────────────────────────────────────────
CORE_PAGES = {'index.html', 'index-ar.html', 'about-us.html', 'about-us-ar.html', 'services.html', 'services-ar.html'}

def site_path(name):
    """Full path of a generated page. Anything that is not a file directly in the site
    folder, or is one of the hand-kept core pages, stops the build."""
    p = os.path.realpath(os.path.join(ROOT, name))
    if (os.path.normcase(os.path.dirname(p)) != os.path.normcase(os.path.realpath(ROOT))
            or os.path.normcase(os.path.basename(p)) in CORE_PAGES):
        sys.exit(f"refusing to write {name!r}: not a generated page in the site folder")
    return p

WROTE = set()
def w(name, s):
    open(site_path(name), "w", encoding="utf-8").write(s)
    WROTE.add(name)
    print("wrote", name, len(s), "chars")

def prune(pattern, keep):
    """Delete generated pages matching pattern that this run did not produce."""
    for f in sorted(os.listdir(ROOT)):
        if re.fullmatch(pattern, f) and f not in keep:
            os.remove(site_path(f))
            print("removed", f)

if __name__ == "__main__":
    for ar in (False, True):
        w(loc('projects', ar), build_projects(ar))
        w(loc('insights', ar), build_insights(ar))
        w(loc('contact', ar), build_contact(ar))
        w(loc('faq', ar), build_faq(ar))
        w(loc('glossary', ar), build_glossary(ar))
        for i in range(len(POST_SLUG)):
            w(loc('insight-' + POST_SLUG[i], ar), build_post(i, ar))
        for i in range(len(LANDING_KEYS)):
            w(loc(LANDING_KEYS[i], ar), build_landing(i, ar))
        for slug in CASE_SLUG:
            if not slug: continue   # showcase-only cards have no dedicated case page
            w(loc('project-' + slug, ar), build_case(slug, ar))
    prune(r'insight-[a-z0-9-]+\.html', WROTE)   # articles whose entry was deleted
    print("done")
