# -*- coding: utf-8 -*-
"""Export the site's content for another CMS: articles, projects, service pages, solution pages,
the FAQ, the glossary, the home and About text, careers, the service groups and the product
catalogue, in English and Arabic.

    python export_content.py OUT_DIR

OUT_DIR must be outside this repository, so an export is never committed or published. It gets
one CSV per table (UTF-8 with a byte order mark, so Excel shows Arabic), content.json with the same
tables for programmers, and README.txt, which describes every file and column. Main tables have one
row per item, with the English and Arabic fields side by side (_en, _ar). Page bodies are clean HTML
using only h2, p, ul and li. Lists (FAQ items, related links, project photos, product specs, videos,
supporting products) are separate tables keyed by slug or part number and position.
Reads only; nothing in the repository changes. Standard library only, like the other build scripts."""
import csv, datetime, glob, html, json, os, sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BUILD = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(BUILD)   # new-live-site-design/: images are under SITE/assets1/images/
REPO = os.path.dirname(SITE)
sys.path.insert(0, BUILD)
import build_products as BP     # loads the catalogue exactly as the site shows it (writes nothing)
from import_products import csv_cell

LANGS = ("en", "ar")
EXCEL_MAX = 32767               # longest text an Excel cell holds


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def folder(name):
    """content/<name>/*.json in the site's order: lower 'order' first, ties by slug."""
    items = [load(f) for f in glob.glob(os.path.join(BUILD, "content", name, "*.json"))]
    return sorted(items, key=lambda e: (e.get("order", 9999), e.get("slug", "")))


def url(base, lang):
    return base + ("-ar" if lang == "ar" else "") + ".html"


def img(path):
    """Image path relative to new-live-site-design/ ('' when there is none)."""
    if not path:
        return ""
    return path if path.startswith(("assets1/", "imgserver/")) else "assets1/images/" + path


def pair(x, a, b):
    """Lists are stored as objects in content/ and as 2-item lists in the older data files."""
    return (x[a], x[b]) if isinstance(x, dict) else (x[0], x[1])


def text(v):
    return "; ".join(str(i) for i in v) if isinstance(v, list) else ("" if v is None else str(v))


def esc(s):
    return html.escape(str(s or ""), quote=False)


def blocks_html(blocks):
    out = []
    for b in blocks:
        t, s = pair(b, "type", "text")
        t = t if t in ("p", "h2") else "p"
        out.append(f"<{t}>{esc(s)}</{t}>")
    return "\n".join(out)


def sections_html(sections):
    out = []
    for s in sections:
        if s.get("h"):
            out.append(f"<h2>{esc(s['h'])}</h2>")
        out += [f"<p>{esc(p)}</p>" for p in s.get("ps", [])]
        if s.get("lis"):
            out.append("<ul>" + "".join(f"<li>{esc(li)}</li>" for li in s["lis"]) + "</ul>")
    return "\n".join(out)


T = {k: [] for k in ("articles", "projects", "project_photos", "showcase", "services",
                     "solution_pages", "site_pages", "site_text", "faq_items", "related_links", "glossary",
                     "categories", "products", "product_specs", "product_videos",
                     "product_links", "images")}
IMAGES = {}   # path -> list of "table:key" that use it


def use(path, where):
    if path:
        IMAGES.setdefault(path, []).append(where)
    return path


def faq(kind, slug, lang, items):
    for i, q in enumerate(items, 1):
        question, answer = pair(q, "q", "a")
        T["faq_items"].append({"page_type": kind, "slug": slug, "lang": lang, "position": i,
                               "question": question, "answer": answer})


def related(kind, slug, lang, items):
    for i, r in enumerate(items, 1):
        target, label = pair(r, "slug", "label")
        T["related_links"].append({"page_type": kind, "slug": slug, "lang": lang, "position": i,
                                   "service_slug": target, "label": label,
                                   "url": url("service-" + target, lang)})


def articles():
    for e in folder("insights"):
        s = e["slug"]
        row = {"slug": s, "order": e.get("order", ""), "published": e.get("iso", ""),
               "image": use(img(e.get("img")), "articles:" + s)}
        for l in LANGS:
            x = e.get(l, {})
            row.update({f"url_{l}": url("insight-" + s, l), f"title_{l}": x.get("title", ""),
                        f"date_text_{l}": x.get("date", ""), f"byline_{l}": x.get("team", ""),
                        f"summary_{l}": x.get("dek", ""), f"meta_description_{l}": x.get("meta", ""),
                        f"body_html_{l}": blocks_html(x.get("blocks", []))})
            faq("article", s, l, x.get("faq", []))
            related("article", s, l, x.get("related", []))
        T["articles"].append(row)


def projects():
    for e in folder("projects"):
        s = e["slug"]
        row = {"slug": s, "order": e.get("order", ""), "image": use(img(e.get("img")), "projects:" + s),
               "date": e["en"].get("date_iso") or e["ar"].get("date_iso", "")}
        for l in LANGS:
            x = e.get(l, {})
            row.update({f"url_{l}": url("project-" + s, l)})
            for k in ("name", "client", "sector", "city", "scope", "completed", "partner", "lede", "desc"):
                row[f"{k}_{l}"] = text(x.get(k))
            row[f"systems_{l}"] = text(x.get("kit", []))
            row[f"body_html_{l}"] = sections_html(x.get("sections", []))
            for i, g in enumerate(x.get("gallery") or [], 1):
                T["project_photos"].append({"slug": s, "lang": l, "position": i,
                                            "image": use(img(g.get("img")), "project_photos:" + s),
                                            "caption": g.get("cap", "")})
        T["projects"].append(row)


def showcase():
    for e in folder("showcase"):
        s = e["slug"]
        row = {"slug": s, "order": e.get("order", ""), "image": use(img(e.get("img")), "showcase:" + s),
               "disciplines": text(e.get("disc", []))}
        for l in LANGS:
            x = e.get(l, {})
            for k in ("name", "client", "sector", "city", "scope", "body"):
                row[f"{k}_{l}"] = text(x.get(k))
            row[f"systems_{l}"] = text(x.get("kit", []))
        T["showcase"].append(row)


def services():
    for i, e in enumerate(folder("services"), 1):
        s = e["slug"]
        row = {"slug": s, "order": i, "group": e.get("group", ""), "photo": use(img(e.get("photo", "")), "services:" + s)}
        for l in LANGS:
            x = e.get(l, {})
            row.update({f"url_{l}": url("service-" + s, l), f"title_{l}": x.get("title", ""),
                        f"meta_description_{l}": x.get("desc", ""), f"h1_{l}": x.get("h1", ""),
                        f"intro_{l}": x.get("intro", ""), f"photo_caption_{l}": x.get("photo_caption", ""),
                        f"body_html_{l}": sections_html(x.get("sections", []))})
        T["services"].append(row)


def solution_pages():
    for i, e in enumerate(folder("solutions"), 1):
        s = e["slug"]
        row = {"slug": s, "order": i}
        for l in LANGS:
            p = e.get(l, {})
            row.update({f"url_{l}": url(s, l), f"menu_label_{l}": p.get("nav", ""), f"title_{l}": p.get("title", ""),
                        f"h1_{l}": p.get("h1", ""), f"summary_{l}": p.get("dek", ""),
                        f"meta_description_{l}": p.get("meta", ""),
                        f"body_html_{l}": blocks_html([pair(b, "type", "text") for b in p.get("blocks", [])])})
            faq("solution_page", s, l, p.get("faq", []))
            related("solution_page", s, l, p.get("related", []))
        T["solution_pages"].append(row)


def faq_and_glossary():
    for key, fname, items in (("faq", "faq.json", "items"), ("glossary", "glossary.json", "terms")):
        d = load(os.path.join(BUILD, "content", "site", fname))
        row = {"page": key}
        for l in LANGS:
            row.update({f"url_{l}": url(key, l), f"title_{l}": d[l].get("title", ""), f"h1_{l}": d[l].get("h1", ""),
                        f"intro_{l}": d[l].get("lede", ""), f"meta_description_{l}": d[l].get("desc", "")})
            if key == "faq":
                faq("faq_page", "faq", l, d[l][items])
            else:
                for i, t in enumerate(d[l][items], 1):
                    term, definition = pair(t, "term", "definition")
                    T["glossary"].append({"lang": l, "position": i, "term": term, "definition": definition})
        T["site_pages"].append(row)


def flat(x, pre=""):
    """{'a': [{'b': 1}]} -> {'a.1.b': 1}: one dotted field name per value, list positions from 1."""
    if isinstance(x, dict):
        return {k: v for key, val in x.items() for k, v in flat(val, f"{pre}{key}.").items()}
    if isinstance(x, list):
        return {k: v for i, val in enumerate(x, 1) for k, v in flat(val, f"{pre}{i}.").items()}
    return {pre[:-1]: x}


def site_text():
    """Home, About, client quotes, careers and the service groups (content/site/): one row per
    field, with the English and Arabic values side by side. An 'en' or 'ar' step in the field name,
    or an _en / _ar ending, says which language a value is; anything else is in value."""
    for page, fname in (("home", "home.json"), ("about-us", "about.json"), ("testimonials", "testimonials.json"),
                        ("careers", "careers.json"), ("service_groups", "service-groups.json")):
        d = load(os.path.join(BUILD, "content", "site", fname))
        if page == "testimonials":       # only quotes the client agreed to
            d["items"] = [q for q in d.get("items", []) if q.get("consent") is True]
        if page == "home":
            for i, sl in enumerate(d.get("slides", []), 1):
                use(img(sl.get("image", "")), f"site_text:home slide {i}")
        if page == "service_groups":     # their questions go with the other FAQ items
            for g in d.get("groups", []):
                for l in LANGS:
                    faq("service_group", g["slug"], l, g.get(l, {}).pop("faq", []))
        rows = {}
        for key, v in flat(d).items():
            parts, lang = key.split("."), ""
            if any(p in LANGS for p in parts):
                lang = next(p for p in parts if p in LANGS)
                parts.remove(lang)
            elif parts[-1][-3:] in ("_en", "_ar"):
                lang, parts[-1] = parts[-1][-2:], parts[-1][:-3]
            row = rows.setdefault(".".join(parts), {"page": page, "field": ".".join(parts)})
            row["value_" + lang if lang else "value"] = ("yes" if v else "no") if isinstance(v, bool) else text(v)
        T["site_text"].extend(rows.values())


def products():
    counts = {}
    for i, p in enumerate(BP.PRODUCTS, 1):
        sku, cat, grp = p["sku"], p["cat"], p["cat"]["grp"]
        counts[grp] = counts.get(grp, 0) + 1
        photo = img(BP._photo(p))
        T["products"].append({
            "part_number": sku, "position": i, "name": p["n"], "brand": p["b"], "model": p.get("model", ""),
            "category_en": cat["en"], "category_ar": cat["ar"], "group": grp,
            "group_en": BP.GROUPS[grp][0], "group_ar": BP.GROUPS[grp][1],
            "availability": p["avail"], "description": p.get("d", ""),
            "photo": use(photo, "products:" + sku),
            "photo_is": "product" if BP._own_photo(p) else ("brand logo" if photo else ""),
            "page_url_en": BP.page_url(p, False), "page_url_ar": BP.page_url(p, True),
            "maker_page": p.get("src", ""), "checked_with_maker_on": p.get("checked", "")})
        for j, (label, value) in enumerate(p.get("specs", []), 1):
            T["product_specs"].append({"part_number": sku, "position": j, "label": label, "value": value})
        for j, v in enumerate(p.get("videos", []), 1):
            T["product_videos"].append({"part_number": sku, "position": j, "youtube_id": v["id"],
                                        "title": v.get("title", ""), "channel": v.get("channel", ""),
                                        "url": "https://www.youtube.com/watch?v=" + v["id"]})
        for j, k in enumerate(p["kids"], 1):
            T["product_links"].append({"part_number": sku, "position": j, "supporting_part_number": k})
    for g, (en, ar) in BP.GROUPS.items():
        if counts.get(g):
            T["categories"].append({"group": g, "name_en": en, "name_ar": ar, "products": counts[g],
                                    "page_url_en": BP.group_url(g, False), "page_url_ar": BP.group_url(g, True)})


def images():
    for path in sorted(IMAGES):
        where = IMAGES[path]
        more = f"; and {len(where) - 5} more" if len(where) > 5 else ""
        T["images"].append({"image": path, "found": "yes" if os.path.isfile(os.path.join(SITE, path)) else "NO",
                            "used_by_count": len(where), "used_by": "; ".join(where[:5]) + more})


README = """Datacore website content export, {date}

Made by new-live-site-design/_build/export_content.py from the repository's content files.
Re-run the script after any content change. Changes made to these files by hand are lost on the next export.

Format
- Every .csv file is UTF-8 with a byte order mark, comma separated, one header row.
- content.json holds the same tables with exact values, for import scripts.
- In the CSV files only, a cell that would start with = + - or @ begins with an apostrophe so that
  Excel shows it as text. Import from content.json, or remove that one apostrophe.
- Main tables have one row per item with English and Arabic side by side (columns ending _en, _ar).
- body_html columns use only <h2>, <p>, <ul> and <li>, with the text HTML-escaped.
- url columns give the page file name on the current build (for example insight-<slug>.html).
  Use them to map old addresses to new ones and to set up redirects.
- image, photo and images.csv paths are relative to the new-live-site-design/ folder.

Tables (rows)
{tables}
Notes
- articles: the Insights articles. published is the ISO date; date_text is the date as shown.
- projects: case studies with their own page. showcase: projects shown only as cards on the
  projects page. disciplines are the filter keys used on that page.
- services: the service pages. The English copy came from the live site; the Arabic copy was
  written separately because the live Arabic service pages are empty.
- solution_pages: pages written for specific searches, at the site root.
- site_pages: the headings and intro text of the FAQ and Glossary pages; their items are in
  faq_items (page_type faq_page) and glossary.
- site_text: the editable text of the home page (slider, figures, section headings), the About page,
  client quotes (only those the client agreed to), the careers page and the service groups, one row
  per field. field names the place, with list positions counted from 1 (slides.2.title is the
  second slide's title). value_en and value_ar hold the two languages; value holds what both share,
  such as a slide's photo or a figure's number. The service groups' questions are in faq_items
  (page_type service_group, slug = the group).
- faq_items and related_links belong to articles, solution pages, service groups and the FAQ page; join on
  page_type + slug + lang. related_links always point to service pages.
- products: the catalogue as the site shows it, in the site's display order. Product names,
  descriptions and specs are English only; category and group names have Arabic.
  availability: "lead" means supplied to order, "stock" means held in stock.
  page_url is empty when the product has no page of its own (only products with a photo or with
  specs checked against the maker get one). checked_with_maker_on is the date the specs were
  compared with maker_page. photo_is says whether the photo shows the product or the brand logo.
- product_specs, product_videos: join on part_number. product_links: supporting products
  (accessories, mounts, licences) for the main product in part_number.
- categories: the product groups that have products, with their category pages.
- images: every image the content uses, the number of rows that use it, and whether the file
  was found in the repository. Copy these files into the new CMS's media library.

Not in this export: the page text written into the generator scripts or the page markup itself
(contact, the services overview page, menus, buttons and the parts of the home and About pages that
are not marked as editable), and the 300 px thumbnail copies of photos, which the new CMS can make
itself.
"""


def main(out):
    out = os.path.abspath(out)
    try:
        inside = os.path.commonpath([out, REPO]) == REPO
    except ValueError:        # another drive on Windows
        inside = False
    if inside:
        sys.exit("Choose a folder outside the repository (from _build/, for example "
                 "../../../content-export), so the export is never committed or published.")
    os.makedirs(out, exist_ok=True)
    for step in (articles, projects, showcase, services, solution_pages, faq_and_glossary, site_text, products,
                 images):
        step()
    long = []
    for name, rows in T.items():
        cols = list(dict.fromkeys(k for r in rows for k in r))
        with open(os.path.join(out, name + ".csv"), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(cols)
            for r in rows:
                cells = [csv_cell(r.get(c, "")) for c in cols]
                long += [f"{name}.{c}" for c, v in zip(cols, cells) if len(v) > EXCEL_MAX]
                w.writerow(cells)
    today = datetime.date.today().isoformat()
    with open(os.path.join(out, "content.json"), "w", encoding="utf-8") as f:
        json.dump({"exported": today, "tables": T}, f, ensure_ascii=False, indent=1)
    tables = "".join(f"- {n}.csv ({len(r):,})\n" for n, r in T.items())
    with open(os.path.join(out, "README.txt"), "w", encoding="utf-8") as f:
        f.write(README.format(date=today, tables=tables))
    print(f"Exported to {out}")
    print(tables, end="")
    missing = [r["image"] for r in T["images"] if r["found"] != "yes"]
    if missing:
        print(f"{len(missing)} image(s) not found in the repository, first: {missing[0]}")
    if long:
        print("Too long for one Excel cell (use content.json): " + ", ".join(sorted(set(long))))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python export_content.py OUT_DIR   (a folder outside the repository)")
    main(sys.argv[1])
