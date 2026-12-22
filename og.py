"""Картинки 1200x630 для репостов в static/og/: python og.py [slug ...]
Нужны Playwright и установленный Google Chrome. Запускать после build.py, потом собрать сайт ещё раз."""
import sys

from playwright.sync_api import sync_playwright

import model

sys.stdout.reconfigure(encoding="utf-8")

CSS = """header.top,footer,.alleys,.near,.tools,.today,h2,.line,.swap,.meta,.share,.lead{display:none!important}
html,body{width:1200px;height:630px;overflow:hidden}main{max-width:none;padding:0 70px}
.grave{padding-top:66px;grid-template-columns:350px 1fr;gap:70px;align-items:center}.grave-stone .stone{position:relative;top:0;zoom:1.28}
.grave-text h1{font-size:68px}.verdict{font-size:34px;line-height:1.3}.notice{font-size:20px}
.grave-text::after{content:'Кладбище рунета';font:28px var(--serif);display:block;margin-top:44px;color:var(--soft)}
.hero{padding:44px 0 26px;max-width:none}.hero h1{font-size:92px;margin-bottom:12px}.hero p{font-size:26px;max-width:none}.yard{grid-template-columns:repeat(5,1fr)}"""

out = model.ROOT / "static/og"
out.mkdir(exist_ok=True)
slugs = sys.argv[1:] or ["index", *model.load()[0]]
with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    page = browser.new_page(viewport={"width": 1200, "height": 630})
    for slug in slugs:
        path = "index.html" if slug == "index" else f"service/{slug}/index.html"
        page.goto((model.ROOT / "dist" / path).as_uri())
        page.add_style_tag(content=CSS)
        page.screenshot(path=out / f"{slug}.png")
    browser.close()
print(f"Готово: {len(slugs)}")
