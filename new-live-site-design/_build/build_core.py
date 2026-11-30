# -*- coding: utf-8 -*-
"""Fill the editable parts of the hand-kept home and About pages (EN and AR) from
content/site/home.json, about.json and testimonials.json, which Pages CMS edits.

The core pages keep their live-site markup. Only two kinds of places change:
  - elements carrying data-cms="name": their text is replaced with the value of that
    field (data-target on the home-page figures follows the figure);
  - blocks between <!-- cms:name --> and <!-- /cms:name -->: rebuilt from a list
    (the home slider and its dots, testimonials, the About story).
Everything else in these pages is left exactly as it is."""
import html, json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BUILD = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BUILD)
SITE_DIR = os.path.join(BUILD, "content", "site")
LANGS = (("en", ""), ("ar", "-ar"))

IMG_RE = re.compile(r'(?:assets1/images|imgserver/uploads/attachments)/(?:[A-Za-z0-9_][A-Za-z0-9._ -]*/)*'
                    r'[A-Za-z0-9_][A-Za-z0-9._ -]*\.(?i:webp|jpe?g|png)')
# a page of this site (optionally with ?query or #anchor), an https address, mailto: or tel:
LINK_RE = re.compile(r'(?:[a-z0-9][a-z0-9-]*\.html(?:[?#][A-Za-z0-9=&._%-]*)?'
                     r'|https://[^\s"\'<>]+|mailto:[^\s"\'<>]+|tel:\+?[0-9 ]+)')


def esc(s):
    return html.escape(str(s if s is not None else ""), quote=False)


def attr(s):
    return html.escape(str(s if s is not None else ""), quote=True)


def bad(name, field, value, why):
    sys.exit(f"content/site/{name}: {field} {value!r} {why}")


def load(name):
    with open(os.path.join(SITE_DIR, name), encoding="utf-8") as f:
        return json.load(f)


def resolve(data, lang, path):
    """Value of a dotted field path. 'figures.N.label' reads label_<lang> from the shared
    figures list; anything else is looked up in the language's own section."""
    parts = path.split(".")
    if parts[0] == "figures":
        node = data.get("figures", [])
        parts = parts[1:-1] + [parts[-1] if parts[-1] == "value" else parts[-1] + "_" + lang]
    else:
        node = data.get(lang, {})
    for p in parts:
        if isinstance(node, list) and p.isdigit() and int(p) < len(node):
            node = node[int(p)]
        elif isinstance(node, dict) and p in node:
            node = node[p]
        else:
            return None
    return node


# ── home page ─────────────────────────────────────────────────────────────
def slides_html(data, lang, name):
    slides = data.get("slides", [])
    if not slides:
        bad(name, "slides", slides, "must hold at least one slide")
    out = []
    for i, sl in enumerate(slides):
        x = sl.get(lang, {})
        img = sl.get("image", "")
        if not isinstance(img, str) or ".." in img or not IMG_RE.fullmatch(img):
            bad(name, f"slides.{i}.image", img, "must be a webp, jpg or png under assets1/images/")
        link, label = x.get("link", ""), x.get("button", "")
        if link and not LINK_RE.fullmatch(link):
            bad(name, f"slides.{i}.{lang}.link", link, "must be a page such as contact.html, or an https:// address")
        load_attrs = 'fetchpriority="high" decoding="sync"' if i == 0 else 'loading="lazy" decoding="async"'
        title = (f'<h1>{esc(x.get("title"))}</h1>' if i == 0
                 else f'<h2 class="h1 dc-h1">{esc(x.get("title"))}</h2>')
        button = (f'                <a href="{attr(link)}" class="get-btn">{esc(label)}</a>\n'
                  if link and label else "")
        out.append(
            f'\n          <div class="carousel-item{" active" if i == 0 else ""}">\n'
            f'            <img src="{attr(img)}" class="d-block w-100" alt="{attr(x.get("alt"))}" {load_attrs}>\n'
            f'            <div class="banner"></div>\n\n'
            f'            <div class="carousel-caption d-flex flex-column justify-content-center align-items-center">\n'
            f'              <div class="carousel-box" data-aos="fade-up">\n\n'
            f'                <h3>{esc(x.get("kicker"))}</h3>\n'
            f'                {title}\n\n'
            f'                <div class="paragraph-box">\n'
            f'                  <p>{esc(x.get("text"))}</p>\n'
            f'                </div>\n\n'
            f'{button}'
            f'              </div>\n'
            f'            </div>\n'
            f'          </div>')
    return "".join(out) + "\n"


def dots_html(data, lang, name):
    word = "الشريحة" if lang == "ar" else "Slide"
    return "\n      " + "".join(
        f'<button type="button" data-bs-target="#customCarousel" data-bs-slide-to="{i}"'
        f'{" class=" + chr(34) + "active" + chr(34) + " aria-current=" + chr(34) + "true" + chr(34) if i == 0 else ""}'
        f' aria-label="{word} {i + 1}"></button>'
        for i in range(len(data.get("slides", [])))) + "\n    "


QUOTES_CSS = ('<style>'
  '.dcx-quotes{padding-block:3rem}'
  '.dcx-quotes-list{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:2rem 3rem;margin-top:1.5rem}'
  '.dcx-quotes figure{margin:0;padding-inline-start:1.25rem;border-inline-start:3px solid #00776f}'
  '.dcx-quotes blockquote{margin:0 0 .9rem;font-size:1.08rem;line-height:1.75}'
  '.dcx-quotes figcaption{font-size:.92rem;line-height:1.5}'
  '.dcx-quotes figcaption b{display:block}'
  '</style>')


def testimonials_html(_home, lang, _name):
    """Only quotes marked as agreed by the client are shown; with none, nothing is shown."""
    t = load("testimonials.json")
    items = [q for q in t.get("items", []) if q.get("consent") is True and q.get(lang, {}).get("quote")]
    if not items:
        return ""
    head = t.get(lang, {})
    figs = "".join(
        f'<figure><blockquote><p>{esc(q[lang]["quote"])}</p></blockquote>'
        f'<figcaption><b>{esc(q[lang].get("name"))}</b>{esc(q[lang].get("role"))}</figcaption></figure>'
        for q in items)
    return (f'<section class="dcx-quotes mxy" aria-label="{attr(head.get("title"))}">{QUOTES_CSS}'
            f'<div class="heading-column"><p class="section-label">{esc(head.get("label"))}</p>'
            f'<h2 class="main-heading">{esc(head.get("title"))}</h2></div>'
            f'<div class="dcx-quotes-list">{figs}</div></section>')


# ── About page ────────────────────────────────────────────────────────────
def story_html(data, lang, name):
    out = []
    for i, p in enumerate(data.get(lang, {}).get("story", [])):
        if p.get("lead"):
            out.append("<h4>" + ("<br />\n" if out else "") + esc(p.get("text")) + "</h4>")
        else:
            out.append("<p> </p>\n<p>" + esc(p.get("text")) + "</p>")
    return "\n" + "\n".join(out)


TEMPLATES = {
    # "How we help <span>you succeed</span>": the accent words sit in their own span
    "help": lambda d: f'{esc(d.get("help_title"))} <span>{esc(d.get("help_accent"))}</span>',
    # "At Datacore, <span>we deliver ...</span>"
    "statement": lambda d: (f'\n         {esc(d.get("statement_lead"))}        <span class="about-span">\n'
                            f'          {esc(d.get("statement"))}        </span>\n      '),
}

ELEMENT_RE = re.compile(r'<(?P<tag>[a-zA-Z][a-zA-Z0-9]*)(?P<attrs>\s[^>]*?\bdata-cms="(?P<name>[^"]+)"[^>]*)>'
                        r'(?P<inner>.*?)</(?P=tag)>', re.S)
BLOCK_RE = re.compile(r'(<!-- cms:(?P<name>[a-z-]+) -->)(?P<inner>.*?)(<!-- /cms:(?P=name) -->)', re.S)


def fill(page_html, data, lang, name, blocks):
    def element(m):
        key, inner, attrs = m.group("name"), m.group("inner"), m.group("attrs")
        if key in TEMPLATES:
            new = TEMPLATES[key](data.get(lang, {}))
        else:
            val = resolve(data, lang, key)
            if not isinstance(val, (str, int, float)):
                bad(name, f"{lang}.{key}", val, "is missing: the page has a place for it")
            core = inner.strip()
            lead = inner[:len(inner) - len(inner.lstrip())]
            trail = inner[len(inner.rstrip()):]
            new = lead + esc(val) + trail if core else esc(val)
            if 'data-target="' in attrs:
                attrs = re.sub(r'data-target="[^"]*"', f'data-target="{attr(val)}"', attrs)
        return f'<{m.group("tag")}{attrs}>{new}</{m.group("tag")}>'

    def block(m):
        fn = blocks.get(m.group("name"))
        if fn is None:
            sys.exit(f"{name}: unknown block <!-- cms:{m.group('name')} -->")
        return m.group(1) + fn(data, lang, name) + m.group(4)

    page_html = ELEMENT_RE.sub(element, page_html)
    return BLOCK_RE.sub(block, page_html)


PAGES = [
    ("index", "home.json", {"slides": slides_html, "slide-dots": dots_html, "testimonials": testimonials_html}),
    ("about-us", "about.json", {"story": story_html}),
]

if __name__ == "__main__":
    for base, name, blocks in PAGES:
        data = load(name)
        for lang, suffix in LANGS:
            path = os.path.join(ROOT, base + suffix + ".html")
            with open(path, encoding="utf-8", newline="") as f:
                old = f.read()
            new = fill(old, data, lang, name, blocks)
            if new != old:
                with open(path, "w", encoding="utf-8", newline="") as f:
                    f.write(new)
                print("wrote", base + suffix + ".html")
            else:
                print("unchanged", base + suffix + ".html")
