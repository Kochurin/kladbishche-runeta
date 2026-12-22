"""Сборка сайта в dist/: python build.py"""
import datetime as dt
import json
import shutil
import sys
from collections import Counter

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from markupsafe import Markup

import model

sys.stdout.reconfigure(encoding="utf-8")
OUT = model.ROOT / "dist"
HUB_MIN = 2  # страницы из одной записи дублируют саму запись, их не делаем
HUB_TITLES = {
    "closed": ("Закрывшиеся сервисы", "Эти сервисы прекратили работу для всех, не только в России."),
    "left": ("Сервисы, которые ушли из России", "Компании сами прекратили работу в России. В других странах эти сервисы живы."),
    "blocked": ("Сервисы, заблокированные в России", "Доступ к этим сервисам ограничили российские власти."),
    "returned": ("Сервисы, которые вернулись в Россию", "Уходили или были заблокированы, но снова официально работают."),
}


def plural(n, one, few, many):
    if n % 10 == 1 and n % 100 != 11:
        return f"{n} {one}"
    return f"{n} {few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many}"


def happened(name, status, partial, date):
    text = {"closed": "закрылся", "left": "ушёл из России", "blocked": "заблокирован в России", "returned": "вернулся в Россию"}[status]
    return f"{name} {'частично ' if partial else ''}{text}: {model.human(date).replace(' ', chr(160))}"


def prepare(slug, rec, categories):
    e = model.turning_point(rec)
    status, date = e["type"], str(e["date"])
    born = str(rec["born"]["year"])[:4] if rec.get("born") else ""
    return {
        **dict.fromkeys(("epitaph", "born", "notice")), **rec, "slug": slug, "status": status, "status_name": model.STATUS[status], "partial": bool(e.get("partial")),
        "replacements": [{"note": "", **r} for r in rec.get("replacements") or []],
        "date": date, "year": date[:4], "date_human": model.human(date), "born_year": born,
        "category_name": categories[rec["category"]], "headline": happened(rec["name"], status, e.get("partial"), date),
        "years": f"{born} — {date[:4]}" if born and status == "closed" else model.human(date),
        "events": [{"partial": False, **ev, "human": model.human(ev["date"]), "status_name": model.STATUS.get(ev["type"], "")} for ev in rec["events"]],
    }


def main():
    raw, errors = model.load()
    if errors:
        sys.exit("Сборка остановлена, сначала исправьте записи:\n" + "\n".join(errors))
    site = model.read(model.ROOT / "site.yaml")
    base = (site["base_url"] or "").rstrip("/")
    categories = model.read(model.ROOT / "data/categories.yaml")
    items = sorted((prepare(s, r, categories) for s, r in raw.items()), key=lambda i: model.first_day(i["date"]), reverse=True)

    env = Environment(loader=FileSystemLoader(model.ROOT / "templates"), autoescape=True, undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
    env.filters["host"] = lambda u: u.split("/")[2].removeprefix("www.")
    env.filters["human"] = model.human
    # </script> внутри данных не должен закрыть тег
    env.filters["json"] = lambda v: Markup(json.dumps(v, ensure_ascii=False).replace("<", "\\u003c"))

    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(model.ROOT / "static", OUT)
    paths = []

    def page(path, template, **ctx):
        """path: '' для главной, 'service/icq/' для вложенных."""
        root = (base + "/" if base and path == "404.html" else "../" * path.count("/") or "./")
        target = OUT / path / "index.html" if not path.endswith(".html") else OUT / path
        target.parent.mkdir(parents=True, exist_ok=True)
        html = env.get_template(template).render(
            site=site, base=base, path=path, root=root, notices=sorted({i["notice"] for i in items if i.get("notice")}), **ctx)
        target.write_text(html, encoding="utf-8", newline="\n")
        if not path.endswith(".html"):
            paths.append(path)

    count = {k: [i for i in items if i["status"] == k] for k in model.STATUS}
    hubs = []
    for key, group in count.items():
        hubs.append((f"status/{key}/", *HUB_TITLES[key], group, model.STATUS[key]))
    for year in sorted({i["year"] for i in items}, reverse=True):
        group = [i for i in items if i["year"] == year]
        hubs.append((f"year/{year}/", f"Что ушло, закрылось и заблокировано в {year} году", "Сервисы, чей нынешний статус определился в этом году.", group, year))
    for key, name in categories.items():
        group = [i for i in items if i["category"] == key]
        hubs.append((f"category/{key}/", f"{name}: что закрылось, ушло или заблокировано", "Все записи этого раздела, от новых к старым.", group, name))
    hubs = [h for h in hubs if len(h[3]) >= HUB_MIN]
    links = {h[0] for h in hubs}

    page("", "index.html", items=items, counts={k: len(v) for k, v in count.items()}, statuses=model.STATUS, hubs=hubs,
         total=plural(len(items), "запись", "записи", "записей"),
         days=[{"slug": i["slug"], "name": i["name"], "text": e["text"], "date": str(e["date"]), "human": e["human"]}
               for i in items for e in i["events"] if len(str(e["date"])) == 10 and e["type"] in model.STATUS])
    for i in items:
        same = [x for x in items if x is not i and x["category"] == i["category"]]
        near = [x for x in items if x is not i and x not in same and x["status"] == i["status"]]
        page(f"service/{i['slug']}/", "service.html", i=i, related=(same + near)[:4], links=links)
    for path, title, intro, group, _ in hubs:
        page(path, "hub.html", title=title, intro=intro, items=group, hubs=hubs)
    page("about/", "about.html", statuses=model.STATUS)
    page("404.html", "404.html")

    if base:
        urls = "".join(f"<url><loc>{base}/{p}</loc></url>" for p in paths)
        (OUT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>', encoding="utf-8")
        (OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n", encoding="utf-8")
    else:
        (OUT / "robots.txt").write_text("User-agent: *\nDisallow: /\n", encoding="utf-8")
    keep = ("slug", "name", "category", "owner", "status", "partial", "date", "summary", "events", "replacements", "notice", "checked")
    (OUT / "data.json").write_text(json.dumps([{k: i[k] for k in keep if i[k] is not None} for i in items], ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / ".nojekyll").touch()
    if missing := [i["slug"] for i in items if not (model.ROOT / f"static/og/{i['slug']}.png").exists()]:
        print("Нет картинок для репостов (python og.py):", ", ".join(missing))
    print(f"Готово: {len(paths)} страниц,", dict(Counter(i["status_name"] for i in items)))


if __name__ == "__main__":
    main()
