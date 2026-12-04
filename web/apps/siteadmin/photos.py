"""Real photos for the site, from Wikimedia Commons (free licences only).

The admin searches per place in Site admin -> Appearance and picks a photo, or `manage.py fetch_photos`
fills every empty place. Only CC0 / public domain / CC BY / CC BY-SA files are accepted, and the
photographer, licence and source page are stored so the site can show the required credit.
"""
import html
import io
import json
import re
import urllib.error
import urllib.parse
import urllib.request

API = "https://commons.wikimedia.org/w/api.php"
HOSTS = {"upload.wikimedia.org", "images.pexels.com"}
PEXELS = "https://api.pexels.com/v1/"
MAX_BYTES = 12 * 1024 * 1024
WIDTH = 2000

# what to look for in each place (first wording that gives a usable photo wins)
QUERIES = {
    "hero": ["El Gouna lagoon", "Giza pyramids panorama", "Cairo Nile skyline"],
    "east_cairo": ["New Cairo villas", "Madinaty Egypt", "New Cairo Fifth Settlement"],
    "new_capital": ["New Administrative Capital Egypt", "Iconic Tower Egypt"],
    "west_cairo": ["Sheikh Zayed City Egypt", "6th of October City", "Giza pyramids view"],
    "north_coast": ["North Coast Egypt beach", "Marsa Matruh beach", "Sidi Abdel Rahman beach"],
    "red_sea": ["El Gouna marina", "Hurghada marina", "Sahl Hasheesh"],
    "sokhna": ["Ain Sokhna", "Ain Sukhna beach"],
    "alexandria": ["Stanley Bridge Alexandria", "Alexandria corniche"],
    "sinai": ["Sharm El Sheikh Naama Bay", "Dahab seafront"],
    "auth": ["Cairo Nile skyline", "Zamalek Nile view"],
    "footer": ["Cairo skyline night", "Cairo Nile night"],
    "luxor": ["Luxor Nile view", "Aswan Nile view"],
    "villa": ["Egypt resort swimming pool villa", "El Gouna villa", "Hurghada resort pool"],
    "apartments": ["New Alamein towers", "Maadi Cairo buildings", "Cairo residential towers"],
    "interior": ["hotel suite interior Egypt", "living room interior modern", "Egypt hotel room interior"],
}
OK_LICENSE = re.compile(r"^(cc0|public domain|pd\b|cc[ -]by([ -]sa)?[ -]\d)", re.I)


class PhotoError(Exception):
    pass


NO_KEY = "add your free Pexels API key (pexels.com/api) in the box above and press Save"


def _ua():
    from .models import SiteSettings
    s = SiteSettings.get()
    return f"PropertiesManagementSystem/3.8 ({s.support_email or 'self-hosted site'})"


def _get(url, limit=2 * 1024 * 1024, timeout=15, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": _ua(), "Accept": "*/*", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310 (fixed https hosts only)
        data = r.read(limit + 1)
    if len(data) > limit:
        raise PhotoError("file too large")
    return data


def _text(v):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", v or ""))).strip()


def _candidate(page):
    ii = (page.get("imageinfo") or [{}])[0]
    meta = ii.get("extmetadata") or {}
    lic = _text((meta.get("LicenseShortName") or {}).get("value"))
    w, h = ii.get("width") or 0, ii.get("height") or 0
    thumb = ii.get("thumburl") or ""
    if ii.get("mime") != "image/jpeg" or w < 1600 or h <= 0 or w / h < 1.25 or w / h > 2.6:
        return None
    if not OK_LICENSE.match(lic) or urllib.parse.urlparse(thumb).hostname not in HOSTS:
        return None
    return {"title": page.get("title", ""), "width": w, "height": h, "license": lic,
            "credit": _text((meta.get("Artist") or {}).get("value"))[:200] or "Wikimedia Commons",
            "thumb": thumb, "page": ii.get("descriptionurl") or "", "index": page.get("index", 999)}


def _query(params, width):
    q = {"action": "query", "format": "json", "prop": "imageinfo", "iiprop": "size|mime|url|extmetadata",
         "iiextmetadatafilter": "LicenseShortName|Artist", "iiurlwidth": str(width), **params}
    data = json.loads(_get(API + "?" + urllib.parse.urlencode(q)).decode("utf-8"))
    pages = (data.get("query") or {}).get("pages") or {}
    out = [c for c in (_candidate(p) for p in pages.values()) if c]
    return sorted(out, key=lambda c: c["index"])


def search(text, limit=24, width=480, quality=False):
    """Usable photos on Commons for these words (small previews)."""
    text = re.sub(r"[^\w\s'-]", " ", text or "").strip()[:80]
    if not text:
        return []
    s = text + " filetype:bitmap" + (' incategory:"Quality images"' if quality else "")
    return _query({"generator": "search", "gsrnamespace": "6", "gsrlimit": str(limit), "gsrsearch": s}, width)


# modern, newly built homes only: every wording asks for contemporary architecture
PEXELS_QUERIES = {
    "hero": ["modern luxury villa exterior", "contemporary white villa pool", "new modern house exterior"],
    "east_cairo": ["modern villa compound", "new modern townhouses", "contemporary house garden"],
    "new_capital": ["modern skyscrapers new city", "new glass towers skyline", "modern business district"],
    "west_cairo": ["modern villa garden", "new residential compound", "contemporary house exterior"],
    "north_coast": ["modern beach house", "white modern villa sea", "new beachfront resort"],
    "red_sea": ["modern resort pool sea", "new marina apartments", "contemporary beach villa"],
    "sokhna": ["modern seaside villa pool", "new resort infinity pool", "contemporary chalet sea view"],
    "alexandria": ["modern seafront apartments", "new waterfront towers", "modern corniche buildings"],
    "sinai": ["modern resort red sea", "new beach resort villas", "contemporary seaside hotel"],
    "auth": ["modern apartment building exterior", "new residential building", "contemporary apartments facade"],
    "footer": ["modern city skyline night", "new towers night lights", "modern buildings dusk"],
    "luxor": ["modern nile view hotel", "new riverside villa", "contemporary riverfront house"],
    "villa": ["modern villa swimming pool", "new luxury villa exterior", "contemporary house pool"],
    "apartments": ["modern apartment building", "new residential towers", "contemporary apartment complex"],
    "interior": ["modern living room interior", "new apartment interior design", "contemporary kitchen interior"],
}


def _pexels_key():
    from .models import SiteSettings
    return SiteSettings.get().pexels_key or ""


def parse_pexels(text):
    """What the admin typed or pasted: ("photo", id) for a pexels.com photo link, otherwise ("query", words).
    Accepts plain words or a search link such as https://www.pexels.com/search/egyptian%20real%20estate/."""
    t = (text or "").strip()
    if "pexels.com" in t.lower():
        u = urllib.parse.urlparse(t if "://" in t else "https://" + t)
        parts = [urllib.parse.unquote(x) for x in u.path.split("/") if x]
        if len(parts) >= 2 and parts[0] not in ("search", "photo") and parts[1] in ("search", "photo"):
            parts = parts[1:]                                          # language prefix, e.g. /ar-ar/search/…
        if len(parts) >= 2 and parts[0] == "photo":
            m = re.search(r"(\d{3,12})$", parts[1])
            if m:
                return "photo", m.group(1)
        if len(parts) >= 2 and parts[0] == "search":
            return "query", parts[1].replace("-", " ")
        q = urllib.parse.parse_qs(u.query).get("query")
        if q:
            return "query", q[0]
        return "query", ""
    return "query", t


def _pexels_candidate(p):
    w, h = p.get("width") or 0, p.get("height") or 0
    src = p.get("src") or {}
    big, small = src.get("large2x") or src.get("large") or "", src.get("medium") or src.get("large") or ""
    if w < 1400 or h <= 0 or w / h < 1.15 or w / h > 2.8:          # wide enough for page banners
        return None
    if urllib.parse.urlparse(big).hostname not in HOSTS or urllib.parse.urlparse(small).hostname not in HOSTS:
        return None
    return {"title": f"pexels:{p.get('id')}", "width": w, "height": h, "license": "Pexels License",
            "credit": (p.get("photographer") or "Pexels")[:200], "thumb": small, "big": big, "page": p.get("url") or "",
            "name": (p.get("alt") or f"Pexels photo {p.get('id')}")[:120], "index": 0}


def pexels_search(text, limit=30):
    """Landscape photos from Pexels for these words, a pexels.com search link, or a pexels.com photo link."""
    key = _pexels_key()
    if not key:
        raise PhotoError(NO_KEY)
    kind, value = parse_pexels(text)
    if kind == "photo":
        try:
            c = _pexels_candidate(json.loads(_get(PEXELS + f"photos/{value}", headers={"Authorization": key}).decode("utf-8")))
        except urllib.error.HTTPError as e:
            raise PhotoError(f"Pexels: {e.code}") from e
        if not c:
            raise PhotoError("that photo is too small or not wide enough for a page banner")
        return [c]
    text = re.sub(r"[^\w\s'-]", " ", value or "", flags=re.U).strip()[:80]
    if not text:
        return []
    q = urllib.parse.urlencode({"query": text, "orientation": "landscape", "per_page": str(limit)})
    try:
        data = json.loads(_get(PEXELS + "search?" + q, headers={"Authorization": key}).decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise PhotoError(f"Pexels: {e.code} {'(check the API key)' if e.code in (401, 403) else ''}".strip()) from e
    return [c for c in (_pexels_candidate(p) for p in data.get("photos", [])) if c]


def suggestions(slot, source="commons"):
    """Photos to offer for one place: quality-reviewed ones first."""
    seen, out = set(), []
    if source == "pexels":
        from .models import SiteSettings
        main = (SiteSettings.get().pexels_query or "").strip()
        for q in ([main] if main else []) + PEXELS_QUERIES.get(slot, ["egypt property"]):
            for c in pexels_search(q):
                if c["title"] not in seen:
                    seen.add(c["title"])
                    out.append(c)
            if len(out) >= 18:
                break
        return out[:30]
    for q in QUERIES.get(slot, []):
        for quality in (True, False):
            try:
                found = search(q, quality=quality)
            except PhotoError:
                raise
            except Exception as e:  # noqa: BLE001
                raise PhotoError(str(e)) from e
            for c in found:
                if c["title"] not in seen:
                    seen.add(c["title"])
                    out.append(c)
        if len(out) >= 18:
            break
    return out[:30]


def save(slot, title):
    """Download one Commons file (re-checked for licence) into this place. Returns the SiteImage."""
    from django.core.cache import cache
    from django.core.files.base import ContentFile
    from PIL import Image

    from .models import SiteImage
    if slot not in dict(SiteImage.SLOTS):
        raise PhotoError("unknown place")
    if re.fullmatch(r"pexels:\d{1,12}", title):
        key = _pexels_key()
        if not key:
            raise PhotoError(NO_KEY)
        try:
            c = _pexels_candidate(json.loads(_get(PEXELS + "photos/" + title[7:], headers={"Authorization": key}).decode("utf-8")))
        except Exception as e:  # noqa: BLE001
            raise PhotoError(str(e)) from e
        if not c:
            raise PhotoError("this photo is too small or not landscape")
        c["thumb"], title = c["big"], "File:" + c["name"] + ".jpg"
    elif not title.startswith("File:"):
        raise PhotoError("not a Commons file")
    else:
        try:
            found = _query({"titles": title[:250]}, WIDTH)
        except PhotoError:
            raise
        except Exception as e:  # noqa: BLE001
            raise PhotoError(str(e)) from e
        if not found:
            raise PhotoError("this photo is not available under a free licence, or is too small")
        c = found[0]
    try:
        raw = _get(c["thumb"], limit=MAX_BYTES, timeout=40)
        im = Image.open(io.BytesIO(raw))
        im.verify()
    except PhotoError:
        raise
    except Exception as e:  # noqa: BLE001
        raise PhotoError(str(e)) from e
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    name = re.sub(r"[^A-Za-z0-9]+", "-", title[5:].rsplit(".", 1)[0])[:60].strip("-") or "photo"
    img = SiteImage(slot=slot, caption=title[5:].rsplit(".", 1)[0][:120], credit=c["credit"], license=c["license"][:60],
                    source_url=c["page"][:500])
    img.original.save(f"{slot}-{name}-orig.jpg", ContentFile(_jpeg(im, ORIGINAL_MAX, 90)), save=False)
    img.file.save(f"{slot}-{name}.jpg", ContentFile(_jpeg(im)), save=True)
    cache.delete("pms-site-images")
    return img


def fill(replace=False, log=print, source="commons"):
    """Give every place a real photo. Returns (done, failed)."""
    from .models import SiteImage
    have = set(SiteImage.objects.values_list("slot", flat=True))
    done = failed = 0
    used = set(SiteImage.objects.exclude(source_url="").values_list("caption", flat=True))
    for slot, label in SiteImage.SLOTS:
        if slot in have and not replace:
            continue
        try:
            pick = next((c for c in suggestions(slot, source) if c.get("name", c["title"][5:].rsplit(".", 1)[0])[:120] not in used), None)
            if not pick:
                raise PhotoError("nothing suitable found")
            img = save(slot, pick["title"])
            used.add(img.caption)
            done += 1
            log(f"  ✓ {label}: {img.caption} ({img.license}, {img.credit})")
        except Exception as e:  # noqa: BLE001
            failed += 1
            log(f"  ✗ {label}: {e}")
    return done, failed


# ---------------------------------------------------------------- Pexels photos for a member's own property gallery
def _pexels_item(p):
    """One Pexels search result for the property-photo picker (any orientation, at least 1000 px wide)."""
    w, h = p.get("width") or 0, p.get("height") or 0
    src = p.get("src") or {}
    big, thumb = src.get("large2x") or src.get("original") or "", src.get("medium") or src.get("small") or ""
    if w < 1000 or h <= 0:
        return None
    if urllib.parse.urlparse(big).hostname not in HOSTS or urllib.parse.urlparse(thumb).hostname not in HOSTS:
        return None
    return {"id": int(p.get("id")), "thumb": thumb, "big": big, "w": w, "h": h, "alt": (p.get("alt") or "")[:120],
            "credit": (p.get("photographer") or "Pexels")[:120], "page": (p.get("url") or "")[:500]}


def pexels_find(text, page=1, per_page=24):
    """Search Pexels for a member's property photos. Returns (items, has_more)."""
    key = _pexels_key()
    if not key:
        raise PhotoError(NO_KEY)
    text = re.sub(r"[^\w\s'-]", " ", text or "", flags=re.U).strip()[:80]
    if not text:
        return [], False
    q = urllib.parse.urlencode({"query": text, "per_page": str(per_page), "page": str(max(1, min(int(page), 20)))})
    try:
        data = json.loads(_get(PEXELS + "search?" + q, headers={"Authorization": key}).decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise PhotoError(f"Pexels: {e.code} {'(check the API key)' if e.code in (401, 403) else ''}".strip()) from e
    items = [c for c in (_pexels_item(p) for p in data.get("photos", [])) if c]
    return items, bool(data.get("next_page"))


def pexels_download(pid, width=1800):
    """Fetch one Pexels photo by id (looked up again through the API, never from a URL the browser sent).
    Returns (jpeg_bytes, meta)."""
    from PIL import Image
    key = _pexels_key()
    if not key:
        raise PhotoError(NO_KEY)
    try:
        c = _pexels_item(json.loads(_get(PEXELS + f"photos/{int(pid)}", headers={"Authorization": key}).decode("utf-8")))
    except (ValueError, urllib.error.URLError) as e:
        raise PhotoError(str(e)) from e
    if not c:
        raise PhotoError("this photo is too small")
    raw = _get(c["big"], limit=MAX_BYTES, timeout=40)
    try:
        Image.open(io.BytesIO(raw)).verify()
        im = Image.open(io.BytesIO(raw)).convert("RGB")
    except Exception as e:  # noqa: BLE001
        raise PhotoError("not a picture") from e
    im.thumbnail((width, width))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=84, optimize=True, progressive=True)
    return buf.getvalue(), c


# ---------------------------------------------------------------- crop: uploads and picked photos can be re-framed later
ORIGINAL_MAX = 3200


def _jpeg(im, width=WIDTH, quality=84):
    im = im.copy()
    im.thumbnail((width, width))
    buf = io.BytesIO()
    im.convert("RGB").save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
    return buf.getvalue()


def _open(data):
    from PIL import Image, ImageOps
    try:
        Image.open(io.BytesIO(data)).verify()
        im = Image.open(io.BytesIO(data))
        im = ImageOps.exif_transpose(im)          # phone photos: honour the camera's rotation
        return im.convert("RGB")
    except Exception as e:  # noqa: BLE001
        raise PhotoError("not a picture we can read") from e


def clean_crop(raw, size):
    """{"x","y","w","h"} from the crop tool, clamped to the picture; None for 'no crop'."""
    if not raw:
        return None
    try:
        x, y, w, h = (int(round(float(raw[k]))) for k in ("x", "y", "w", "h"))
    except (KeyError, TypeError, ValueError):
        return None
    W, H = size
    x, y = max(0, min(x, W - 1)), max(0, min(y, H - 1))
    w, h = max(1, min(w, W - x)), max(1, min(h, H - y))
    if w < 200 or h < 120:
        raise PhotoError("the cropped area is too small — make the box bigger")
    return {"x": x, "y": y, "w": w, "h": h}


def apply_crop(img, crop):
    """Cut the shown picture of a SiteImage out of its original again."""
    from django.core.cache import cache
    from django.core.files.base import ContentFile
    src = img.original if img.original else img.file
    with src.open("rb") as fh:
        im = _open(fh.read())
    if not img.original:                       # first re-crop of an older photo: keep what we had as the original
        img.original.save(f"{img.slot}-orig.jpg", ContentFile(_jpeg(im, ORIGINAL_MAX, 90)), save=False)
    c = clean_crop(crop, im.size)
    out = im.crop((c["x"], c["y"], c["x"] + c["w"], c["y"] + c["h"])) if c else im
    old = img.file.name
    img.crop = c
    img.file.save(f"{img.slot}-crop.jpg", ContentFile(_jpeg(out)), save=False)
    img.save()
    if old and old != img.file.name:
        img.file.storage.delete(old)
    cache.delete("pms-site-images")
    return img


def store_upload(slot, f, crop=None, caption=""):
    """An admin's own photo for a place: the original is kept, the crop is applied for the page."""
    from django.core.cache import cache
    from django.core.files.base import ContentFile

    from .models import SiteImage
    if slot not in dict(SiteImage.SLOTS):
        raise PhotoError("unknown place")
    im = _open(f.read())
    img = SiteImage(slot=slot, caption=(caption or "")[:120])
    img.original.save(f"{slot}-orig.jpg", ContentFile(_jpeg(im, ORIGINAL_MAX, 90)), save=False)
    # the crop box was drawn on the picture as the browser showed it; the stored original may be smaller
    with img.original.open("rb") as fh:
        stored = _open(fh.read())
    if crop and im.size != stored.size:
        r = stored.size[0] / im.size[0]
        crop = {k: float(crop.get(k, 0)) * r for k in ("x", "y", "w", "h")}
    c = clean_crop(crop, stored.size)
    out = stored.crop((c["x"], c["y"], c["x"] + c["w"], c["y"] + c["h"])) if c else stored
    img.crop = c
    img.file.save(f"{slot}-upload.jpg", ContentFile(_jpeg(out)), save=False)
    img.save()
    cache.delete("pms-site-images")
    return img
