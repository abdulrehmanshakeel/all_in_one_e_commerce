"""
Platform Adapters for the Combined Multi-Platform Scraper.
Supports all 8 platforms cleanly without touching the standalone scrapers:
  1. amazon     (Amazon.com — US ZIP 10001 unlock + s-pagination-next)
  2. walmart    (Walmart.com — __NEXT_DATA__ JSON + DOM fallback + Marketplace sellers)
  3. aliexpress (AliExpress.com — .comet-pagination-next + DOM card extraction)
  4. daraz      (Daraz.pk — AJAX catalog JSON + DOM + ant-pagination-next)
  5. flipkart   (Flipkart.com — List & Grid views + ?page= pagination)
  6. olx        (OLX.com.pk — DOM listings + _msearch enrichment)
  7. alibaba    (Alibaba.com — Dynamic SPA Next-button pagination + BS4)
  8. etsy       (Etsy.com — BS4 card extraction + DataDome verification pause)
"""

import re
import time
import urllib.parse
from bs4 import BeautifulSoup

from exporter import make_unified_record


PLATFORM_ORDER = [
    "amazon",
    "walmart",
    "aliexpress",
    "daraz",
    "flipkart",
    "olx",
    "alibaba",
    "etsy",
]

PLATFORM_META = {
    "amazon": {"label": "Amazon", "domain": "amazon.com"},
    "walmart": {"label": "Walmart", "domain": "walmart.com"},
    "aliexpress": {"label": "AliExpress", "domain": "aliexpress.com"},
    "daraz": {"label": "Daraz", "domain": "daraz.pk"},
    "flipkart": {"label": "Flipkart", "domain": "flipkart.com"},
    "olx": {"label": "OLX", "domain": "olx.com.pk"},
    "alibaba": {"label": "Alibaba", "domain": "alibaba.com"},
    "etsy": {"label": "Etsy", "domain": "etsy.com"},
}


def detect_platform_from_url(url):
    """Detects platform key from a direct URL, or returns None."""
    low = (url or "").lower()
    for key, meta in PLATFORM_META.items():
        if meta["domain"].split(".")[0] in low:
            return key
    return None


def smooth_scroll(page, fractions=(0.4, 0.8, 1.0), wait_ms=700):
    """Scrolls page incrementally to trigger lazy-loaded cards and images."""
    try:
        for frac in fractions:
            page.evaluate(f"window.scrollTo(0, document.body.scrollHeight * {frac});")
            page.wait_for_timeout(wait_ms)
    except Exception:
        pass


def safe_click_next(page, selector):
    """Clicks a pagination Next button if present and visible."""
    try:
        btn = page.locator(selector).first
        if btn.count() > 0:
            btn.scroll_into_view_if_needed()
            btn.click(timeout=5000)
            page.wait_for_timeout(3500)
            page.evaluate("window.scrollTo(0, 0);")
            page.wait_for_timeout(700)
            return True
    except Exception:
        pass
    return False


def wait_if_blocked(page, check_fn, label, log_fn):
    """Safely pauses for user verification if a platform presents a CAPTCHA/verification gate."""
    try:
        title = page.title()
        url = page.url
        content = page.content()
    except Exception:
        time.sleep(2)
        try:
            title = page.title()
            url = page.url
            content = page.content()
        except Exception:
            return

    if not check_fn(url, title, content):
        return

    log_fn(f"⚠️ [{label}] Verification / CAPTCHA detected! Please complete it in the opened Chrome window...", style="bold red")
    for _ in range(90):
        time.sleep(2)
        try:
            u = page.url
            t = page.title()
            c = page.content()
            if not check_fn(u, t, c):
                log_fn(f"✔ [{label}] Verification completed! Continuing...", style="bold green")
                time.sleep(2)
                break
        except Exception:
            continue


# ======================================================================
# 1. AMAZON
# ======================================================================
def scrape_amazon_pages(page, config, page_callback, log_fn):
    zip_code = config.get("zip_code", "10001")
    log_fn("⏳ [Amazon] Initializing session & delivery ZIP...", style="cyan")
    try:
        page.goto("https://www.amazon.com/", wait_until="domcontentloaded", timeout=35000)
        page.wait_for_timeout(2500)
        if zip_code:
            loc_el = page.locator("#glow-ingress-line2").first
            cur_loc = loc_el.inner_text().strip() if loc_el.count() > 0 else ""
            if zip_code not in cur_loc:
                loc_btn = page.locator("#nav-global-location-popover-link").first
                if loc_btn.count() > 0:
                    loc_btn.click(timeout=5000)
                    page.wait_for_timeout(1500)
                    zip_inp = page.locator("#GLUXZipUpdateInput").first
                    if zip_inp.count() > 0:
                        zip_inp.fill(zip_code)
                        page.wait_for_timeout(400)
                        page.locator("#GLUXZipUpdate input[type='submit'], #GLUXZipUpdate button, span#GLUXZipUpdate").first.click(timeout=5000)
                        page.wait_for_timeout(1500)
                        done_btn = page.locator("button[name='glowDoneButton'], #GLUXConfirmClose").first
                        if done_btn.count() > 0 and done_btn.is_visible():
                            done_btn.click(timeout=3000)
                        else:
                            page.reload(wait_until="domcontentloaded")
                        page.wait_for_timeout(1500)
    except Exception:
        pass

    base_url = config.get("base_url") or f"https://www.amazon.com/s?k={urllib.parse.quote_plus(config['keyword'])}"
    page.goto(base_url, wait_until="domcontentloaded", timeout=40000)
    page.wait_for_timeout(3000)
    if "something went wrong" in (page.title() or "").lower():
        page.wait_for_timeout(2000)
        page.reload(wait_until="domcontentloaded")
        page.wait_for_timeout(3000)

    seen = set()
    for pnum in range(1, config["max_pages"] + 1):
        wait_if_blocked(page, lambda u, t, c: "robot check" in t.lower() or "validatecaptcha" in c.lower(), "Amazon", log_fn)
        try:
            page.wait_for_selector("div[data-component-type='s-search-result'][data-asin]", timeout=12000)
        except Exception:
            pass
        smooth_scroll(page)

        payload = page.evaluate("""() => {
            const cards = Array.from(document.querySelectorAll('div[data-component-type="s-search-result"][data-asin]'));
            const items = cards.map(c => {
                const asin = (c.getAttribute('data-asin') || '').trim();
                const titleEl = c.querySelector('h2 a span, h2 span, [data-cy="title-recipe"] h2');
                const priceOff = c.querySelector('.a-price:not(.a-text-price) .a-offscreen');
                const origOff = c.querySelector('.a-price.a-text-price .a-offscreen');
                const ratingEl = c.querySelector('i[class*="a-star"] span, .a-icon-alt');
                const revLink = c.querySelector('a[aria-label*="ratings" i], [data-cy="reviews-block"] a[href*="#customerReviews"]');
                const primeEl = c.querySelector('i.a-icon-prime, i[aria-label*="Prime" i]');
                const badgeEl = c.querySelector('.a-badge-text');
                const imgEl = c.querySelector('img.s-image');
                return {
                    asin,
                    title: titleEl ? titleEl.innerText.trim() : '',
                    price: priceOff ? priceOff.innerText.trim() : '',
                    orig: origOff ? origOff.innerText.trim() : '',
                    rating_raw: ratingEl ? ratingEl.innerText.trim() : '',
                    rev_aria: revLink ? (revLink.getAttribute('aria-label') || revLink.innerText || '').trim() : '',
                    prime: !!primeEl,
                    badge: badgeEl ? badgeEl.innerText.trim() : '',
                    img: imgEl ? (imgEl.getAttribute('src') || '') : '',
                    lines: (c.innerText || '').split('\\n').map(x => x.trim()).filter(Boolean)
                };
            });
            return { items, has_next: !!document.querySelector('a.s-pagination-next:not(.s-pagination-disabled)') };
        }""")

        items = []
        for it in payload.get("items") or []:
            asin = it.get("asin") or ""
            title = it.get("title") or ""
            if not asin or not title or asin in seen:
                continue
            seen.add(asin)

            rm = re.search(r'([1-5](?:\.\d)?)', it.get("rating_raw") or "")
            rating = rm.group(1) if rm else "N/A"
            reviews = "0"
            rev_aria = it.get("rev_aria") or ""
            rm_rev = re.search(r'([\d,\.]+[KkMm]?)', rev_aria)
            if rm_rev and "out of" not in rev_aria.lower():
                reviews = rm_rev.group(1)

            bought = "N/A"
            delivery = []
            for ln in it.get("lines") or []:
                low = ln.lower()
                if reviews == "0":
                    mp = re.match(r'^\(([\d,\.]+[KkMm]?)\)$', ln)
                    if mp:
                        reviews = mp.group(1)
                if "bought in past month" in low:
                    bought = ln
                elif ("delivery" in low or "ships to" in low) and len(ln) <= 55 and ln not in delivery:
                    delivery.append(ln)

            badges = []
            if it.get("prime"):
                badges.append("Prime")
            if it.get("badge"):
                badges.append(it["badge"])
            badges.extend(delivery[:1])

            items.append(make_unified_record(
                platform="Amazon",
                item_id=asin,
                title=title,
                price=it.get("price") or "See options",
                original_price=it.get("orig") or "N/A",
                rating=rating,
                reviews=reviews,
                sales_or_moq=bought,
                badges_or_specs=" | ".join(badges) if badges else "Standard",
                url=f"https://www.amazon.com/dp/{asin}",
                image=it.get("img") or "N/A",
            ))

        if not page_callback("Amazon", items, pnum):
            break
        if pnum >= config["max_pages"] or not payload.get("has_next"):
            break
        if not safe_click_next(page, "a.s-pagination-next:not(.s-pagination-disabled)"):
            sep = "&" if "?" in base_url else "?"
            next_u = re.sub(r'page=\d+', f'page={pnum + 1}', base_url) if "page=" in base_url else f"{base_url}{sep}page={pnum + 1}"
            page.goto(next_u, wait_until="domcontentloaded", timeout=40000)
            page.wait_for_timeout(3000)


# ======================================================================
# 2. WALMART
# ======================================================================
def _fmt_usd(val, currency="USD"):
    if val is None or val == "":
        return ""
    s = str(val).strip()
    if s.startswith(("$", "USD", "£", "€")):
        return s
    sym = "$" if currency == "USD" else f"{currency} "
    try:
        return f"{sym}{float(s.replace(',', '')):,.2f}"
    except ValueError:
        return f"{sym}{s}"


def scrape_walmart_pages(page, config, page_callback, log_fn):
    base_url = config.get("base_url") or f"https://www.walmart.com/search?q={urllib.parse.quote_plus(config['keyword'])}"
    seen = set()

    for pnum in range(1, config["max_pages"] + 1):
        sep = "&" if "?" in base_url else "?"
        url = re.sub(r'page=\d+', f'page={pnum}', base_url) if "page=" in base_url else (base_url if pnum == 1 else f"{base_url}{sep}page={pnum}")
        page.goto(url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_timeout(3000)

        wait_if_blocked(page, lambda u, t, c: "/blocked" in u or "robot or human" in t.lower(), "Walmart", log_fn)
        try:
            page.wait_for_selector("#__NEXT_DATA__, a[href*='/ip/']", timeout=12000)
        except Exception:
            pass
        smooth_scroll(page, (0.5, 1.0), 700)

        payload = page.evaluate("""() => {
            const nd = document.getElementById('__NEXT_DATA__');
            if (nd && nd.textContent) {
                try {
                    const sr = JSON.parse(nd.textContent).props.pageProps.initialData.searchResult;
                    if (sr && Array.isArray(sr.itemStacks)) {
                        return {
                            items: sr.itemStacks.flatMap(st => st.items || []),
                            max_page: sr.paginationV2 ? sr.paginationV2.maxPage : null
                        };
                    }
                } catch (e) {}
            }
            return { items: [], max_page: null };
        }""")

        items = []
        for raw in payload.get("items") or []:
            if not isinstance(raw, dict):
                continue
            title = (raw.get("name") or "").strip()
            canon = (raw.get("canonicalUrl") or "").strip()
            if not title or not canon:
                continue
            iid = str(raw.get("usItemId") or raw.get("id") or canon)
            if iid in seen:
                continue
            seen.add(iid)

            pinfo = raw.get("priceInfo") if isinstance(raw.get("priceInfo"), dict) else {}
            pdet = pinfo.get("priceDetails") if isinstance(pinfo.get("priceDetails"), dict) else {}
            curr = pdet.get("currency") or "USD"
            cur_p = ""
            was_p = ""
            for pl in pdet.get("priceLines") or []:
                vals = {v.get("key"): v.get("value") for v in (pl.get("values") or []) if isinstance(v, dict)}
                if vals.get("PRICE") and not cur_p:
                    cur_p = _fmt_usd(vals["PRICE"], curr)
                if vals.get("WAS_PRICE") and not was_p:
                    was_p = _fmt_usd(vals["WAS_PRICE"], curr)
            if not cur_p:
                cur_p = str(pinfo.get("linePriceDisplay") or _fmt_usd(raw.get("price"), curr) or "N/A")
            was_p = was_p or _fmt_usd(pinfo.get("wasPrice"), curr) or "N/A"

            seller = (raw.get("sellerName") or "").strip() or "Walmart.com"
            if config.get("marketplace_only") and seller.lower() == "walmart.com":
                continue

            badges = []
            b_obj = raw.get("badges")
            if isinstance(b_obj, dict):
                for grp in b_obj.get("groupsV2") or []:
                    for mem in grp.get("members") or []:
                        txt = " ".join(c.get("value", "").strip() for c in (mem.get("content") or []) if isinstance(c, dict) and c.get("value")).strip()
                        if txt and txt not in badges:
                            badges.append(txt)

            img_info = raw.get("imageInfo") if isinstance(raw.get("imageInfo"), dict) else {}
            img_u = (img_info.get("thumbnailUrl") or raw.get("image") or "N/A").split("?")[0]
            clean_u = f"https://www.walmart.com{canon.split('?')[0]}" if canon.startswith("/") else canon.split("?")[0]

            items.append(make_unified_record(
                platform="Walmart",
                item_id=iid,
                title=title,
                price=cur_p,
                original_price=was_p,
                rating=str(raw.get("averageRating")) if raw.get("averageRating") is not None else "N/A",
                reviews=f"{raw['numberOfReviews']:,}" if isinstance(raw.get("numberOfReviews"), int) else "0",
                seller_or_brand=seller,
                badges_or_specs=" | ".join(badges[:3]) if badges else "Standard",
                url=clean_u,
                image=img_u,
            ))

        if not page_callback("Walmart", items, pnum):
            break
        max_p = payload.get("max_page")
        if pnum >= config["max_pages"] or (max_p and pnum >= max_p):
            break


# ======================================================================
# 3. ALIEXPRESS
# ======================================================================
def scrape_aliexpress_pages(page, config, page_callback, log_fn):
    kw = (config.get("keyword") or "").strip()
    slug = re.sub(r'[^a-zA-Z0-9]+', '-', kw).strip('-').lower() or "products"
    base_url = config.get("base_url") or f"https://www.aliexpress.com/w/wholesale-{slug}.html?SearchText={urllib.parse.quote_plus(kw)}"

    page.goto(base_url, wait_until="domcontentloaded", timeout=40000)
    page.wait_for_timeout(3500)
    seen = set()

    price_re = re.compile(r'^(?:Rs\.?|PKR|US\s*\$|\$|€|£|AED|SAR|USD)\s*[\d,]+(?:\.\d+)?$', re.IGNORECASE)
    disc_re = re.compile(r'^-\d{1,2}%$')
    rat_re = re.compile(r'^[1-5]\.\d$')

    for pnum in range(1, config["max_pages"] + 1):
        wait_if_blocked(page, lambda u, t, c: "punish" in c.lower() or "captcha" in t.lower(), "AliExpress", log_fn)
        try:
            page.wait_for_selector("a[href*='/item/']", timeout=12000)
        except Exception:
            pass
        smooth_scroll(page, (0.35, 0.70, 1.0), 800)

        payload = page.evaluate("""() => {
            const links = Array.from(document.querySelectorAll('a[href*="/item/"]'));
            const seen = new Set();
            const out = [];
            for (const a of links) {
                const href = a.getAttribute('href') || '';
                const m = href.match(/\\/item\\/(\\d+)\\.html/);
                const id = m ? m[1] : href.split('?')[0];
                if (!id || seen.has(id)) continue;
                seen.add(id);

                let box = a;
                for (let i = 0; i < 6 && box.parentElement; i++) {
                    const pLinks = box.parentElement.querySelectorAll('a[href*="/item/"]');
                    const uniq = new Set(Array.from(pLinks).map(x => (x.getAttribute('href')||'').match(/\\/item\\/(\\d+)\\.html/)?.[1] || x.getAttribute('href')));
                    if (uniq.size > 1) break;
                    box = box.parentElement;
                }
                const h3 = box.querySelector('h3, h2, h1, [class*="title" i]');
                const img = box.querySelector('img');
                const store = box.querySelector('a[href*="/store/"], [class*="store" i]');
                out.push({
                    id, href,
                    title: h3 ? h3.innerText.trim() : (a.getAttribute('title') || a.innerText || '').trim(),
                    store: store ? store.innerText.trim() : '',
                    img: img ? (img.getAttribute('src') || img.getAttribute('data-src') || '') : '',
                    lines: (box.innerText || '').split('\\n').map(x => x.trim()).filter(Boolean)
                });
            }
            const nextBtn = document.querySelector('.comet-pagination-next, li.comet-pagination-next');
            const hasNext = !!(nextBtn && !nextBtn.className.includes('disabled') && nextBtn.getAttribute('aria-disabled') !== 'true');
            return { cards: out, has_next: hasNext || out.length >= 20 };
        }""")

        items = []
        for c in payload.get("cards") or []:
            iid = c.get("id") or ""
            url = f"https://www.aliexpress.com/item/{iid}.html" if iid.isdigit() else (c.get("href") or "N/A").split("?")[0]
            if url in seen:
                continue
            seen.add(url)

            title = (c.get("title") or "").strip()
            prices, disc, rat, sold, promos = [], "N/A", "N/A", "N/A", []
            for ln in c.get("lines") or []:
                low = ln.lower()
                if ln == title or low == "ad":
                    continue
                if price_re.match(ln) and ln not in prices:
                    prices.append(ln)
                elif disc_re.match(ln):
                    disc = ln
                elif rat_re.match(ln) and rat == "N/A":
                    rat = ln
                elif "sold" in low and len(ln) <= 25:
                    sold = ln
                elif not title and len(ln) >= 15:
                    title = ln
                elif len(ln) <= 45 and ln not in promos:
                    promos.append(ln)

            if not title or len(title) < 4:
                continue
            img_u = c.get("img") or "N/A"
            if img_u.startswith("//"):
                img_u = "https:" + img_u

            items.append(make_unified_record(
                platform="AliExpress",
                item_id=iid,
                title=title,
                price=prices[0] if prices else "N/A",
                original_price=prices[1] if len(prices) > 1 else "N/A",
                discount=disc,
                rating=rat,
                sales_or_moq=sold,
                seller_or_brand=c.get("store") or "N/A",
                badges_or_specs=" | ".join(promos[:3]) if promos else "Standard",
                url=url,
                image=img_u,
            ))

        if not page_callback("AliExpress", items, pnum):
            break
        if pnum >= config["max_pages"] or not payload.get("has_next"):
            break
        if not safe_click_next(page, ".comet-pagination-next:not(.comet-pagination-disabled)"):
            sep = "&" if "?" in base_url else "?"
            page.goto(f"{base_url}{sep}page={pnum + 1}", wait_until="domcontentloaded", timeout=40000)
            page.wait_for_timeout(3000)


# ======================================================================
# 4. DARAZ
# ======================================================================
def scrape_daraz_pages(page, config, page_callback, log_fn):
    json_buf = []

    def on_resp(r):
        if r.status == 200 and ("ajax=true" in r.url or "catalog" in r.url):
            try:
                if "json" in r.headers.get("content-type", ""):
                    lst = (r.json().get("mods") or {}).get("listItems") or []
                    if isinstance(lst, list) and lst:
                        json_buf.extend(lst)
            except Exception:
                pass

    page.on("response", on_resp)
    base_url = config.get("base_url") or f"https://www.daraz.pk/catalog/?q={urllib.parse.quote_plus(config['keyword'])}"
    page.goto(base_url, wait_until="domcontentloaded", timeout=40000)
    page.wait_for_timeout(3500)
    seen = set()

    for pnum in range(1, config["max_pages"] + 1):
        try:
            page.wait_for_selector("div[data-qa-locator='product-item'], div[data-item-id]", timeout=12000)
        except Exception:
            pass
        smooth_scroll(page)

        dom_data = page.evaluate("""() => {
            const cards = Array.from(document.querySelectorAll('div[data-qa-locator="product-item"], div[data-item-id]'));
            const out = cards.map(c => {
                const iid = (c.getAttribute('data-item-id') || '').trim();
                const a = c.querySelector('a[href*="/products/"], a');
                const img = c.querySelector('img');
                return {
                    iid,
                    href: a ? (a.getAttribute('href') || '') : '',
                    img: img ? (img.getAttribute('src') || '') : '',
                    lines: (c.innerText || '').split('\\n').map(x => x.trim()).filter(Boolean)
                };
            });
            return { cards: out, has_next: !!document.querySelector('li.ant-pagination-next:not(.ant-pagination-disabled)') };
        }""")

        dom_urls = {}
        for c in dom_data.get("cards") or []:
            h = c.get("href") or ""
            if h.startswith("//"):
                h = "https:" + h
            elif h.startswith("/"):
                h = "https://www.daraz.pk" + h
            if c.get("iid") and h:
                dom_urls[c["iid"]] = h.split("?")[0]

        items = []
        while json_buf:
            raw = json_buf.pop(0)
            iid = str(raw.get("itemId") or raw.get("nid") or "").strip()
            title = (raw.get("name") or "").strip()
            if not iid or not title or iid in seen:
                continue
            seen.add(iid)

            orig = (raw.get("originalPriceShow") or "").strip()
            if not orig and raw.get("originalPrice"):
                try:
                    orig = f"Rs. {int(float(str(raw['originalPrice']).replace(',', ''))):,}"
                except ValueError:
                    orig = str(raw["originalPrice"])

            try:
                rat = f"{float(raw.get('ratingScore')):.1f}" if raw.get("ratingScore") else "N/A"
            except (ValueError, TypeError):
                rat = "N/A"

            u = dom_urls.get(iid) or raw.get("itemUrl") or f"https://www.daraz.pk/products/-i{iid}.html"
            if u.startswith("//"):
                u = "https:" + u
            elif u.startswith("/"):
                u = "https://www.daraz.pk" + u

            img_u = raw.get("image") or "N/A"
            if img_u.startswith("//"):
                img_u = "https:" + img_u

            items.append(make_unified_record(
                platform="Daraz",
                item_id=iid,
                title=title,
                price=(raw.get("priceShow") or "").strip() or f"Rs. {raw.get('price', 'N/A')}",
                original_price=orig or "N/A",
                discount=(raw.get("discount") or "").strip() or "N/A",
                rating=rat,
                reviews=str(raw.get("review") or "0"),
                sales_or_moq=(raw.get("itemSoldCntShow") or "").strip() or "N/A",
                seller_or_brand=(raw.get("sellerName") or raw.get("brandName") or "N/A").strip(),
                location=(raw.get("location") or "N/A").strip(),
                badges_or_specs="In Stock" if raw.get("inStock", True) else "Out of Stock",
                url=u.split("?")[0],
                image=img_u,
            ))

        # DOM fallback if AJAX JSON didn't fire
        if not items:
            for c in dom_data.get("cards") or []:
                iid = c.get("iid") or ""
                lines = c.get("lines") or []
                if not lines or iid in seen:
                    continue
                if iid:
                    seen.add(iid)
                price = next((ln for ln in lines[1:] if ln.startswith("Rs")), "N/A")
                sold = next((ln for ln in lines[1:] if "sold" in ln.lower()), "N/A")
                items.append(make_unified_record(
                    platform="Daraz",
                    item_id=iid,
                    title=lines[0],
                    price=price,
                    sales_or_moq=sold,
                    url=dom_urls.get(iid, f"https://www.daraz.pk/products/-i{iid}.html"),
                    image=c.get("img") or "N/A",
                ))

        if not page_callback("Daraz", items, pnum):
            break
        if pnum >= config["max_pages"] or not dom_data.get("has_next"):
            break
        json_buf.clear()
        if not safe_click_next(page, "li.ant-pagination-next:not(.ant-pagination-disabled)"):
            break


# ======================================================================
# 5. FLIPKART
# ======================================================================
def scrape_flipkart_pages(page, config, page_callback, log_fn):
    base_url = config.get("base_url") or f"https://www.flipkart.com/search?q={urllib.parse.quote_plus(config['keyword'])}"
    seen = set()
    price_re = re.compile(r'^₹[\d,]+$')

    for pnum in range(1, config["max_pages"] + 1):
        sep = "&" if "?" in base_url else "?"
        url = re.sub(r'page=\d+', f'page={pnum}', base_url) if "page=" in base_url else (base_url if pnum == 1 else f"{base_url}{sep}page={pnum}")
        page.goto(url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_timeout(3500)

        try:
            cb = page.locator("button:has-text('✕'), span[role='button']:has-text('✕')").first
            if cb.count() > 0 and cb.is_visible():
                cb.click(timeout=2000)
        except Exception:
            pass
        try:
            page.wait_for_selector("div[data-id], a[href*='/p/']", timeout=12000)
        except Exception:
            pass
        smooth_scroll(page)

        payload = page.evaluate("""() => {
            const cards = Array.from(document.querySelectorAll('div[data-id]'));
            const out = [];
            for (const c of cards) {
                const pid = (c.getAttribute('data-id') || '').trim();
                const linkEl = c.querySelector('a[href*="/p/"]');
                if (!linkEl) continue;
                const img = c.querySelector('img');
                const rat = c.querySelector('[id*="productRating"], div[class*="XQDdHH"]');
                const lis = Array.from(c.querySelectorAll('ul li')).map(li => li.innerText.trim()).filter(Boolean);
                const priceNodes = Array.from(c.querySelectorAll('div, span')).filter(d => d.children.length === 0 && d.innerText && d.innerText.includes('₹')).map(d => d.innerText.trim());
                const discNodes = Array.from(c.querySelectorAll('div, span')).filter(d => d.children.length === 0 && /%\\s*off/i.test(d.innerText || '')).map(d => d.innerText.trim());
                const atitle = (c.querySelector('a[title]') || {}).getAttribute ? c.querySelector('a[title]').getAttribute('title') : '';
                out.push({
                    pid,
                    href: linkEl.getAttribute('href') || '',
                    img: img ? (img.getAttribute('src') || '') : '',
                    img_alt: img ? (img.getAttribute('alt') || '') : '',
                    anchor_title: atitle || '',
                    rating_text: rat ? rat.innerText.trim() : '',
                    lis, price_nodes: priceNodes, disc_nodes: discNodes,
                    lines: (c.innerText || '').split('\\n').map(x => x.trim()).filter(Boolean)
                });
            }
            const nextEl = Array.from(document.querySelectorAll('a')).find(a => /^next$/i.test((a.innerText || '').trim()));
            return { cards: out, has_next: !!nextEl };
        }""")

        items = []
        for c in payload.get("cards") or []:
            pid = c.get("pid") or ""
            if not pid or pid in seen:
                continue
            seen.add(pid)

            lines = c.get("lines") or []
            prices = [p for p in (c.get("price_nodes") or []) if price_re.match(p)]
            rat = (c.get("rating_text") or "").strip() or "N/A"
            revs = "0"
            for ln in lines:
                if "ratings" in ln.lower() or "reviews" in ln.lower():
                    cln = ln[len(rat):].strip() if rat != "N/A" and ln.startswith(rat) else ln
                    mr = re.search(r'([\d,]+)\s*Reviews?', cln, re.IGNORECASE)
                    if mr:
                        revs = mr.group(1)
                    break

            title = (c.get("anchor_title") or c.get("img_alt") or "").strip()
            if not title:
                title = next((ln for ln in lines if len(ln) >= 6 and "₹" not in ln and "ratings" not in ln.lower()), "")
            elif lines and lines[0] != title and len(lines[0]) <= 30 and "₹" not in lines[0] and lines[0].lower() not in ("add to compare", "coming soon", "sponsored"):
                if not title.lower().startswith(lines[0].lower()):
                    title = f"{lines[0]} {title}"
            if not title:
                continue

            raw_h = c.get("href") or ""
            full_u = f"https://www.flipkart.com{raw_h}" if raw_h.startswith("/") else raw_h
            pid_m = re.search(r'[?&]pid=([A-Z0-9]+)', full_u)
            clean_u = f"{full_u.split('?')[0]}?pid={pid_m.group(1)}" if pid_m else full_u.split("?")[0]

            items.append(make_unified_record(
                platform="Flipkart",
                item_id=pid,
                title=title,
                price=prices[0] if prices else "N/A",
                original_price=prices[1] if len(prices) > 1 else "N/A",
                discount=(c.get("disc_nodes") or ["N/A"])[0],
                rating=rat,
                reviews=revs,
                badges_or_specs=" | ".join((c.get("lis") or [])[:4]) or "Standard",
                url=clean_u,
                image=c.get("img") or "N/A",
            ))

        if not page_callback("Flipkart", items, pnum):
            break
        if pnum >= config["max_pages"] or not payload.get("has_next"):
            break


# ======================================================================
# 6. OLX PAKISTAN
# ======================================================================
def scrape_olx_pages(page, config, page_callback, log_fn):
    kw = (config.get("keyword") or "").strip()
    slug = urllib.parse.quote(re.sub(r'\s+', '-', kw.lower()))
    base_url = config.get("base_url") or f"https://www.olx.com.pk/items/q-{slug}"
    seen = set()
    price_re = re.compile(r'^(?:Rs\.?|PKR|\$|USD|AED)\s*[\d,\.]+(?:\s*(?:Lac|Crore|K|M))?$', re.IGNORECASE)

    for pnum in range(1, config["max_pages"] + 1):
        sep = "&" if "?" in base_url else "?"
        url = re.sub(r'page=\d+', f'page={pnum}', base_url) if "page=" in base_url else (base_url if pnum == 1 else f"{base_url}{sep}page={pnum}")
        page.goto(url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_timeout(3000)

        try:
            page.wait_for_selector("li[aria-label='Listing'], a[href*='-iid-']", timeout=12000)
        except Exception:
            pass
        smooth_scroll(page)

        raw_cards = page.evaluate("""() => {
            const cards = Array.from(document.querySelectorAll('li[aria-label="Listing"]'));
            const out = [];
            const seen = new Set();
            for (const c of cards) {
                const a = c.querySelector('a[href*="/item/"]');
                if (!a) continue;
                const href = a.getAttribute('href') || '';
                if (!href || seen.has(href)) continue;
                seen.add(href);
                const img = c.querySelector('img');
                out.push({
                    href,
                    aria_title: (a.getAttribute('aria-label') || a.getAttribute('title') || '').trim(),
                    img: img ? (img.getAttribute('src') || '') : '',
                    lines: (c.innerText || '').split('\\n').map(x => x.trim()).filter(Boolean)
                });
            }
            return out;
        }""")

        items = []
        for c in raw_cards:
            raw_h = c.get("href") or ""
            url_c = (f"https://www.olx.com.pk{raw_h}" if raw_h.startswith("/") else raw_h).split("?")[0]
            m = re.search(r'-iid-(\d+)', url_c)
            ad_id = m.group(1) if m else url_c
            if ad_id in seen:
                continue
            seen.add(ad_id)

            lines = c.get("lines") or []
            featured = "Featured" if any(ln.lower() == "featured" for ln in lines) else "Standard"
            price, loc, posted, title = "Contact Seller", "N/A", "N/A", ""
            for ln in lines:
                low = ln.lower()
                if low in ("call", "chat", "sms", "featured"):
                    continue
                if price == "Contact Seller" and price_re.match(ln):
                    price = ln
                elif "•" in ln and any(w in low for w in ("ago", "today", "yesterday", "day", "week", "hour", "minute")):
                    parts = [p.strip() for p in ln.split("•", 1)]
                    loc = parts[0] or "N/A"
                    posted = parts[1] if len(parts) > 1 else "N/A"
                elif not title and len(ln) >= 4:
                    title = ln
            title = title or c.get("aria_title") or ""
            if not title:
                continue

            items.append(make_unified_record(
                platform="OLX",
                item_id=ad_id,
                title=title,
                price=price,
                location=loc,
                sales_or_moq=posted,
                badges_or_specs=featured,
                url=url_c,
                image=c.get("img") or "N/A",
            ))

        if not page_callback("OLX", items, pnum):
            break
        if pnum >= config["max_pages"]:
            break


# ======================================================================
# 7. ALIBABA
# ======================================================================
def scrape_alibaba_pages(page, config, page_callback, log_fn):
    base_url = config.get("base_url") or f"https://www.alibaba.com/trade/search?tab=all&searchText={urllib.parse.quote_plus(config['keyword'])}"
    page.goto(base_url, wait_until="domcontentloaded", timeout=40000)
    page.wait_for_timeout(3000)
    seen = set()

    for pnum in range(1, config["max_pages"] + 1):
        wait_if_blocked(page, lambda u, t, c: "CAPTCHA" in t or "punish" in c or "sufei" in c, "Alibaba", log_fn)
        smooth_scroll(page, (0.33, 0.66, 1.0), 900)
        soup = BeautifulSoup(page.content(), "html.parser")

        cards = []
        for sel in (".search-card-e-wrapper", "div[data-content='ab-card']", "div[class*='search-card']", ".app-organic-search__list > div"):
            found = soup.select(sel)
            if len(found) >= 3:
                cards = found
                break

        items = []
        for c in cards:
            t_el = c.select_one(".search-card-e-title") or c.select_one("h2") or c.select_one("a[class*='title']")
            title = t_el.get_text(" ", strip=True) if t_el else ""
            if not title or len(title) < 4:
                continue

            l_el = c.select_one("a.search-card-e-slider__link") or c.select_one("h2 a") or c.select_one("a[href*='/product-detail/']")
            raw_u = l_el.get("href") if l_el else ""
            if raw_u.startswith("//"):
                raw_u = "https:" + raw_u
            elif raw_u.startswith("/"):
                raw_u = "https://www.alibaba.com" + raw_u
            url = raw_u.split("?")[0] if raw_u else "N/A"
            if url != "N/A" and url in seen:
                continue
            if url != "N/A":
                seen.add(url)

            p_el = c.select_one(".search-card-e-price-main, div[class*='price-main'], div[class*='price']")
            m_el = c.select_one(".search-card-e-moq, div[class*='moq'], [class*='min-order']")
            s_el = c.select_one(".search-card-e-company, div[class*='company'] a, [class*='supplier-name']")
            r_el = c.select_one("[class*='review-score'], [class*='rating']")
            i_el = c.select_one("img")
            img_u = (i_el.get("src") or i_el.get("data-src") or "") if i_el else ""
            if img_u.startswith("//"):
                img_u = "https:" + img_u

            items.append(make_unified_record(
                platform="Alibaba",
                title=title,
                price=re.sub(r'\s+', ' ', p_el.get_text(" ", strip=True)) if p_el else "Contact Supplier",
                sales_or_moq=re.sub(r'\s+', ' ', m_el.get_text(" ", strip=True)) if m_el else "N/A",
                seller_or_brand=re.sub(r'\s+', ' ', s_el.get_text(" ", strip=True)) if s_el else "N/A",
                rating=r_el.get_text(" ", strip=True) if r_el else "N/A",
                badges_or_specs="Verified" if c.select_one("[class*='verified'], [class*='Verified']") else "Standard",
                url=url,
                image=img_u.split("?")[0] if img_u else "N/A",
            ))

        if not page_callback("Alibaba", items, pnum):
            break
        if pnum >= config["max_pages"]:
            break
        if not safe_click_next(page, ".searchx-pagination .pagination-item.next:not(.disabled), [data-params*='floorName=next']:not([aria-disabled='true'])"):
            break


# ======================================================================
# 8. ETSY
# ======================================================================
def scrape_etsy_pages(page, config, page_callback, log_fn):
    base_url = config.get("base_url") or f"https://www.etsy.com/search?q={urllib.parse.quote_plus(config['keyword'])}"
    seen = set()

    for pnum in range(1, config["max_pages"] + 1):
        sep = "&" if "?" in base_url else "?"
        url = re.sub(r'page=\d+', f'page={pnum}', base_url) if "page=" in base_url else (base_url if pnum == 1 else f"{base_url}{sep}ref=pagination&page={pnum}")
        page.goto(url, wait_until="domcontentloaded", timeout=40000)
        page.wait_for_timeout(3000)

        wait_if_blocked(page, lambda u, t, c: "captcha-delivery" in c or "datadome" in c.lower() or t.strip().lower() == "etsy.com", "Etsy", log_fn)
        smooth_scroll(page)

        try:
            soup = BeautifulSoup(page.content(), "html.parser")
        except Exception:
            soup = BeautifulSoup("", "html.parser")

        cards = []
        for sel in ("div.wt-listing-card", "div.v2-listing-card", "div[data-component='listing-card']", "li.wt-list-unstyled"):
            found = soup.select(sel)
            if len(found) >= 5:
                cards = found
                break

        items = []
        for c in cards:
            l_el = c.select_one("a.listing-link, a[href*='/listing/']")
            raw_u = l_el.get("href") if l_el else ""
            if raw_u.startswith("/"):
                raw_u = "https://www.etsy.com" + raw_u
            url_c = raw_u.split("?")[0] if raw_u else "N/A"
            if url_c != "N/A" and url_c in seen:
                continue
            if url_c != "N/A":
                seen.add(url_c)

            t_el = c.select_one("h2, h3, .v2-listing-card__title, a.listing-link")
            title = t_el.get_text(" ", strip=True) if t_el else ""
            if not title or len(title) < 3:
                continue

            pv = c.select_one(".currency-value")
            ps = c.select_one(".currency-symbol")
            price = f"{ps.get_text(strip=True) if ps else '$'}{pv.get_text(strip=True)}" if pv else "N/A"
            orig_el = c.select_one(".wt-text-strikethrough, del")
            shop_el = c.select_one("p.wt-text-caption, span.shop-name")
            img_el = c.select_one("img")
            img_u = (img_el.get("src") or img_el.get("data-src") or "N/A") if img_el else "N/A"

            items.append(make_unified_record(
                platform="Etsy",
                title=title,
                price=price,
                original_price=orig_el.get_text(strip=True) if orig_el else "N/A",
                seller_or_brand=re.sub(r'Ad by\s*', '', shop_el.get_text(" ", strip=True), flags=re.IGNORECASE).strip() if shop_el else "N/A",
                url=url_c,
                image=img_u.split("?")[0] if img_u != "N/A" else "N/A",
            ))

        if not page_callback("Etsy", items, pnum):
            break
        if pnum >= config["max_pages"]:
            break


PLATFORM_SCRAPERS = {
    "amazon": scrape_amazon_pages,
    "walmart": scrape_walmart_pages,
    "aliexpress": scrape_aliexpress_pages,
    "daraz": scrape_daraz_pages,
    "flipkart": scrape_flipkart_pages,
    "olx": scrape_olx_pages,
    "alibaba": scrape_alibaba_pages,
    "etsy": scrape_etsy_pages,
}
