"""Build the Sound Shore Directory site into ./site
   index.html (main directory app), business/<slug>.html (one real page per business),
   site.css, sitemap.xml, robots.txt, 404.html, favicons, og.jpg
   Usage: python3 build.py [--sample-featured]   (sample flag = local preview only, never upload)
"""
import json, re, sys, html, shutil, datetime, pathlib
from playwright.sync_api import sync_playwright
from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).parent
OUT = ROOT / "site"
SITE = "https://directory.soundshoredispatch.com"
GA_ID = "G-EF2R58MVLN"
SAMPLE = "--sample-featured" in sys.argv

tpl = (ROOT / "template.html").read_text()
data = json.loads((ROOT / "listings.json").read_text())
if SAMPLE:  # fake featured business, for local screenshots only
    for d in data:
        if d["name"] == "914 Pizza":
            d["featured"] = {"plan": "monthly", "photos": ["/sample/p1.jpg", "/sample/p2.jpg", "/sample/p3.jpg"],
                             "hours": "Mon–Thu 11am–10pm\nFri–Sat 11am–11pm\nSun 12pm–9pm", "hours_short": "Open daily from 11am",
                             "deal": "Two large pies for $30 every Tuesday.",
                             "description": "Family-run pizzeria on Halstead Avenue since 2014. Thin-crust pies, grandma squares and fresh salads, with delivery across Harrison and Rye.\n\nCatering trays available for parties and offices."}

OUT.mkdir(exist_ok=True)
(OUT / "business").mkdir(exist_ok=True)
for old in (OUT / "business").glob("*.html"):
    old.unlink()

# ---------- index.html ----------
index = tpl.replace("/*DATA*/[]", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")).replace("/*PHOTOS*/{}", "{}")
(OUT / "index.html").write_text(index)

# ---------- shared css + chrome for static pages ----------
css = "\n".join(re.findall(r"<style>(.*?)</style>", tpl, re.S))
(OUT / "site.css").write_text(css)
symbol = re.search(r'<svg width="0" height="0".*?</svg>', tpl, re.S).group(0)
header = re.search(r'<header class="mast">.*?</header>', tpl, re.S).group(0)
header = header.replace('href="#top" id="top"', 'href="/"').replace('<a href="#', '<a href="/#').replace(' data-intent="new"', "")
footer = re.search(r'<footer class="band">.*?</footer>', tpl, re.S).group(0).replace('<a href="#', '<a href="/#')

GA = f"""<script async src="https://www.googletagmanager.com/gtag/js?id={GA_ID}"></script>
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments)}}gtag("js",new Date());gtag("config","{GA_ID}");
function track(n,p){{gtag("event",n,p||{{}})}}</script>"""
CLICKS = """<script>{const w=document.querySelector("[data-biz]");if(w)track("view_business",{business_name:w.dataset.biz,business_category:w.dataset.cat,business_town:w.dataset.town});
document.addEventListener("click",e=>{const a=e.target.closest("a[href]");if(!a)return;const h=a.getAttribute("href");
let ev=h.startsWith("tel:")?"call_click":h.includes("google.com/maps")?"directions_click":h.includes("instagram.com")?"instagram_click":h.includes("soundshoredispatch.com/subscribe")?"subscribe_click":/^https?:/.test(h)?"website_click":h.includes("kind=feature")?"featured_cta_click":h.includes("kind=claim")?"claim_click":"";if(!ev)return;
const c=a.closest(".card[data-biz]"),b=c||w,p={link_url:a.href,placement:c?"listing_card":"business_page"};if(b){p.business_name=b.dataset.biz;p.business_category=b.dataset.cat;p.business_town=b.dataset.town}track(ev,p)},true)}</script>"""

def page(title, desc, canonical, body, extra_head=""):
    e = html.escape
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}"><link rel="canonical" href="{canonical}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml"><link rel="icon" href="/favicon-32.png" sizes="32x32" type="image/png"><link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta property="og:type" content="website"><meta property="og:site_name" content="Sound Shore Dispatch"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{canonical}"><meta property="og:image" content="{SITE}/og.jpg"><meta name="twitter:card" content="summary_large_image"><meta name="theme-color" content="#FFE295">
<link rel="stylesheet" href="/site.css">{extra_head}
{GA}
</head><body>
{symbol}
{header}
{body}
{footer}
{CLICKS}
</body></html>"""

# ---------- render each business page with the app's own bizPage() ----------
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page()
    pg.route("**/*", lambda r: r.abort() if r.request.url.startswith("http") else r.continue_())
    pg.goto((OUT / "index.html").as_uri())
    items = pg.evaluate("""()=>SSD.DATA.map(d=>({slug:d.slug,name:d.name,category:d.category,town:d.town,address:d.address,phone:d.phone,website:d.website,instagram:d.instagram,featured:d.featured||null,where:SSD.where(d),html:SSD.bizPage(d)}))""")
    b.close()

e = html.escape
for it in items:
    url = f"{SITE}/business/{it['slug']}"
    f = it["featured"]
    title = f"{it['name']} – {it['category']} in {it['where']} | Sound Shore Directory"
    desc = (f["description"].split("\n")[0][:155] if f and f.get("description") else
            f"{it['name']}: {it['category'].lower()} in {it['where']}. Address{', phone' if it['phone'] else ''} and directions — Sound Shore Dispatch local directory.")
    ld = {"@context": "https://schema.org", "@type": "LocalBusiness", "name": it["name"], "url": url,
          "address": {"@type": "PostalAddress", "streetAddress": it["address"].split(",")[0], "addressLocality": it["town"],
                      "addressRegion": "CT" if it["town"] in ("Greenwich", "Glenville") else "NY", "addressCountry": "US"}}
    if it["phone"]: ld["telephone"] = it["phone"]
    same = [x for x in [it["website"], f"https://www.instagram.com/{it['instagram']}/" if it["instagram"] else ""] if x]
    if same: ld["sameAs"] = same
    if f and f.get("photos"): ld["image"] = [SITE + u for u in f["photos"]]
    head = '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False).replace("</", "<\\/") + "</script>"
    body = f'<main class="band biz"><div class="wrap" data-biz="{e(it["name"])}" data-cat="{e(it["category"])}" data-town="{e(it["town"])}">{it["html"]}</div></main>'
    (OUT / "business" / f"{it['slug']}.html").write_text(page(title, desc, url, body, head))

# ---------- 404 ----------
body404 = '<main class="band"><div class="wrap" style="max-width:720px;padding:40px 0"><h1 style="font-size:44px;margin-bottom:12px">Page not found</h1><p>This page may have moved, or the business is no longer listed.</p><p><a class="btn" href="/">Search the directory</a></p></div></main>'
(OUT / "404.html").write_text(page("Page not found | Sound Shore Directory", "Page not found.", SITE + "/", body404).replace('<link rel="stylesheet" href="/site.css">', '<link rel="stylesheet" href="/site.css"><meta name="robots" content="noindex">'))

# ---------- sitemap + robots ----------
today = datetime.date.today().isoformat()
urls = [f"{SITE}/"] + [f"{SITE}/business/{it['slug']}" for it in items]
(OUT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' +
    "".join(f"  <url><loc>{u}</loc><lastmod>{today}</lastmod></url>\n" for u in urls) + "</urlset>\n")
(OUT / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n")

# ---------- icons ----------
MARK = '<path d="M6 1l5 5-5 5-5-5zM24 1l5 5-5 5-5-5zM6 19l5 5-5 5-5-5zM24 19l5 5-5 5-5-5z"/><rect x="11.5" y="11.5" width="7" height="7"/>'
(OUT / "favicon.svg").write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-3 -3 36 36"><rect x="-3" y="-3" width="36" height="36" rx="7" fill="#FFE295"/><g fill="#111827">{MARK}</g></svg>')
def mark_png(size, pad, radius):
    S = size * 4; im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
    dr.rounded_rectangle([0, 0, S - 1, S - 1], radius=radius * 4, fill="#FFE295")
    k = (S - 2 * pad * 4) / 30; o = pad * 4; ink = "#111827"
    for cx, cy in [(6, 6), (24, 6), (6, 24), (24, 24)]:
        dr.polygon([(o + (cx) * k, o + (cy - 5) * k), (o + (cx + 5) * k, o + cy * k), (o + cx * k, o + (cy + 5) * k), (o + (cx - 5) * k, o + cy * k)], fill=ink)
    dr.rectangle([o + 11.5 * k, o + 11.5 * k, o + 18.5 * k, o + 18.5 * k], fill=ink)
    return im.resize((size, size), Image.LANCZOS)
mark_png(32, 3, 6).save(OUT / "favicon-32.png")
mark_png(180, 30, 0).save(OUT / "apple-touch-icon.png")

# ---------- og.jpg (share preview) ----------
ban = Image.open(ROOT / "banner.jpg").convert("RGB")
W, H = 1200, 630; r = max(W / ban.width, H / ban.height)
ban = ban.resize((int(ban.width * r) + 1, int(ban.height * r) + 1), Image.LANCZOS)
x = (ban.width - W) // 2; y = int((ban.height - H) * 0.6)
og = ban.crop((x, y, x + W, y + H)); shade = Image.new("RGB", (W, H), "#111827")
og = Image.blend(og, shade, 0.55); d = ImageDraw.Draw(og)
fb = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
F1, F2, F3 = ImageFont.truetype(fb, 76), ImageFont.truetype(fb, 34), ImageFont.truetype(fb, 30)
d.rectangle([0, 0, W, 96], fill="#FFE295")
k = 2.0; o = (40, 18)
for cx, cy in [(6, 6), (24, 6), (6, 24), (24, 24)]:
    d.polygon([(o[0] + cx * k, o[1] + (cy - 5) * k), (o[0] + (cx + 5) * k, o[1] + cy * k), (o[0] + cx * k, o[1] + (cy + 5) * k), (o[0] + (cx - 5) * k, o[1] + cy * k)], fill="#111827")
d.rectangle([o[0] + 11.5 * k, o[1] + 11.5 * k, o[0] + 18.5 * k, o[1] + 18.5 * k], fill="#111827")
d.text((116, 30), "Sound Shore Dispatch", font=F2, fill="#111827")
d.text((60, 220), "Find a local business", font=F1, fill="#ffffff")
d.text((60, 310), "on the Sound Shore", font=F1, fill="#FFE295")
d.text((60, 440), "Rye · Rye Brook · Port Chester · Harrison", font=F3, fill="#e5e7eb")
d.text((60, 484), "Purchase · Glenville · Greenwich", font=F3, fill="#e5e7eb")
og.save(OUT / "og.jpg", quality=86)

shutil.copy(ROOT / "banner.jpg", OUT / "banner.jpg")
(ROOT / "index.html").write_text(index)
print(f"built {len(items)} business pages, sample_featured={SAMPLE}")
