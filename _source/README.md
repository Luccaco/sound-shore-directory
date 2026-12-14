# Source files for the Sound Shore Directory

This folder is not published on the website (GitHub Pages skips folders that start with "_").
It holds what the site is built from, so the directory can be updated from any computer or chat.

- `listings.json` — the master list of businesses (name, category, town, address, phone, website, Instagram, badge status, source, optional `featured` details).
- `template.html` — the directory page: design, search, filters, form, pricing. The listing data is inserted at build time.
- `build.py` — builds the site: `python3 build.py` (needs Python, Playwright and Pillow) writes `index.html`, one page per business in `business/`, `site.css`, `sitemap.xml`, `robots.txt`, `404.html`, icons and the share image into `site/`. Upload the changed files to the root of this repository.
- `apps-script-Code.gs` — the Google Apps Script (in soundshoredispatch@gmail.com) that receives the form, emails soundshoredispatch@gmail.com and logs each submission to a Google Sheet.

To add a business: add it to `listings.json`, run `build.py`, then upload `index.html`, `sitemap.xml` and the new `business/<slug>.html`.
