"""Nearby places from OpenStreetMap (Overpass API), cached in the database.

Results are cached per place, category and radius: 14 days when places were found,
6 hours when nothing was found (so a busy or failing map server is retried soon).
"""
import json
import math
import urllib.error
import urllib.parse
import urllib.request
from datetime import timedelta

from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from .models import NearbyCache

CATEGORIES = {
    "schools": (_("Schools"), "🏫", ['["amenity"="school"]']),
    "universities": (_("Universities"), "🎓", ['["amenity"="university"]', '["amenity"="college"]']),
    "nurseries": (_("Nurseries"), "🧸", ['["amenity"="kindergarten"]', '["amenity"="childcare"]']),
    "hospitals": (_("Hospitals & clinics"), "🏥", ['["amenity"="hospital"]', '["amenity"="clinic"]', '["healthcare"="hospital"]',
                                                  '["healthcare"="clinic"]']),
    "pharmacies": (_("Pharmacies"), "💊", ['["amenity"="pharmacy"]', '["healthcare"="pharmacy"]']),
    "supermarkets": (_("Supermarkets"), "🛒", ['["shop"="supermarket"]', '["shop"="convenience"]', '["shop"="grocery"]',
                                              '["shop"="mall"]', '["shop"="department_store"]']),
    "mosques": (_("Mosques"), "🕌", ['["amenity"="place_of_worship"]["religion"="muslim"]']),
    "churches": (_("Churches"), "⛪", ['["amenity"="place_of_worship"]["religion"="christian"]']),
    "gyms": (_("Gyms & sports"), "🏋", ['["leisure"="fitness_centre"]', '["leisure"="sports_centre"]', '["amenity"="gym"]',
                                       '["leisure"="sports_hall"]', '["club"="sport"]']),
    "banks": (_("Banks & ATMs"), "🏦", ['["amenity"="bank"]', '["amenity"="atm"]', '["amenity"="bureau_de_change"]']),
    "restaurants": (_("Restaurants & cafés"), "🍽", ['["amenity"="restaurant"]', '["amenity"="cafe"]', '["amenity"="fast_food"]']),
    "fuel": (_("Petrol stations"), "⛽", ['["amenity"="fuel"]', '["amenity"="charging_station"]']),
}
RADII = [500, 1000, 2000, 3000, 5000, 10000, 15000, 20000]
TTL, TTL_EMPTY = timedelta(days=14), timedelta(hours=6)
MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter",
           "https://overpass.private.coffee/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]


class OverpassError(Exception):
    pass


def _headers(conf):
    from django.conf import settings
    contact = getattr(conf, "support_email", "") or ""
    ua = f"PropertiesManagementSystem/{settings.APP_VERSION} (+{settings.SITE_URL}{'; ' + contact if contact else ''})"
    return {"User-Agent": ua, "Accept": "application/json, */*", "Referer": settings.SITE_URL}


def check(j):
    """Overpass answers HTTP 200 even when the query timed out — the problem is in 'remark'."""
    remark = (j.get("remark") or "").lower()
    if "error" in remark or "timed out" in remark or "out of memory" in remark:
        raise OverpassError(j.get("remark")[:200])
    return j


def mirrors(conf):
    return [conf.overpass_url] + [m for m in MIRRORS if m != conf.overpass_url]


def query(q, conf):
    """Run an Overpass query on the configured server, falling back to the public mirrors."""
    data = urllib.parse.urlencode({"data": q}).encode()
    errors = []
    for url in mirrors(conf):
        try:
            req = urllib.request.Request(url, data=data, headers=_headers(conf))
            with urllib.request.urlopen(req, timeout=20) as r:
                return check(json.loads(r.read()))
        except Exception as e:  # noqa: BLE001
            errors.append(f"{urllib.parse.urlparse(url).netloc}: {getattr(e, 'code', '') or e}")
    raise OverpassError("No map server answered (" + "; ".join(errors) + ")")


def _dist(lat1, lon1, lat2, lon2):
    r = 6371000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return int(2 * r * math.asin(math.sqrt(a)))


def radius_of(value, conf):
    try:
        r = int(value)
    except (TypeError, ValueError):
        r = int(conf.nearby_radius or 3000)
    return min(RADII, key=lambda x: abs(x - r))


def key_for(lat, lon, cat, radius):
    lat, lon = round(float(lat), 4), round(float(lon), 4)
    return lat, lon, f"{cat}:{lat}:{lon}:{radius}"


def build_query(lat, lon, cat, radius):
    sel = "".join(f"nwr(around:{radius},{lat},{lon}){s};" for s in CATEGORIES[cat][2])
    return f"[out:json][timeout:25];({sel});out center tags 300;"


def clean(items, lat, lon, radius):
    out, seen = [], set()
    for p in items[:600]:
        try:
            la, lo = float(p["lat"]), float(p["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        d = _dist(lat, lon, la, lo)
        name = str(p.get("name", ""))[:120]
        sig = (name, round(la, 4), round(lo, 4))
        if d > radius * 1.05 or sig in seen:
            continue
        seen.add(sig)
        out.append({"name": name, "name_ar": str(p.get("name_ar", ""))[:120], "lat": la, "lon": lo, "d": d,
                    "phone": str(p.get("phone", ""))[:40], "web": str(p.get("web", ""))[:200]})
    out.sort(key=lambda x: (not x["name"], x["d"]))     # named places first, then by distance
    out = out[:150]
    out.sort(key=lambda x: x["d"])
    return out


def parse(j):
    out = []
    for e in j.get("elements", []):
        la, lo = e.get("lat") or (e.get("center") or {}).get("lat"), e.get("lon") or (e.get("center") or {}).get("lon")
        if la is None:
            continue
        t = e.get("tags", {})
        out.append({"name": t.get("name:en") or t.get("name") or t.get("brand") or t.get("operator") or t.get("name:ar") or "",
                    "name_ar": t.get("name:ar", ""), "lat": la, "lon": lo,
                    "phone": t.get("phone") or t.get("contact:phone") or "", "web": t.get("website") or t.get("contact:website") or ""})
    return out


def cached(lat, lon, cat, radius):
    lat, lon, key = key_for(lat, lon, cat, radius)
    row = NearbyCache.objects.filter(key=key).first()
    if row is None:
        return None
    ttl = TTL if row.data else TTL_EMPTY
    return row.data if row.fetched > timezone.now() - ttl else None


def store(lat, lon, cat, radius, items):
    lat, lon, key = key_for(lat, lon, cat, radius)
    data = clean(items, lat, lon, radius)
    NearbyCache.objects.update_or_create(key=key, defaults={"data": data})
    return data


def forget(lat, lon):
    lat, lon = round(float(lat), 4), round(float(lon), 4)
    return NearbyCache.objects.filter(key__contains=f":{lat}:{lon}:").delete()[0]


def fetch(lat, lon, cat, radius, conf, refresh=False):
    if not refresh:
        hit = cached(lat, lon, cat, radius)
        if hit is not None:
            return hit
    la, lo, _key = key_for(lat, lon, cat, radius)
    return store(lat, lon, cat, radius, parse(query(build_query(la, lo, cat, radius), conf)))


# ---- Google Places (optional, needs an API key in Site admin -> Site): far more complete than OpenStreetMap in Egypt ----
GOOGLE_TYPES = {
    "schools": ["school", "primary_school", "secondary_school"], "universities": ["university"], "nurseries": ["preschool"],
    "hospitals": ["hospital"], "pharmacies": ["pharmacy", "drugstore"],
    "supermarkets": ["supermarket", "grocery_store", "convenience_store", "shopping_mall"],
    "mosques": ["mosque"], "churches": ["church"], "gyms": ["gym", "fitness_center", "sports_complex"],
    "banks": ["bank", "atm"], "restaurants": ["restaurant", "cafe", "fast_food_restaurant"], "fuel": ["gas_station"],
}
GOOGLE_URL = "https://places.googleapis.com/v1/places:searchNearby"


def google(lat, lon, cat, radius, key, lang="en"):
    """Up to 20 nearest places per type from Google Places (one request per type, 8 s limit each)."""
    out, last = [], None
    for typ in GOOGLE_TYPES.get(cat, []):
        body = json.dumps({"includedTypes": [typ], "maxResultCount": 20, "rankPreference": "DISTANCE", "languageCode": lang,
                           "locationRestriction": {"circle": {"center": {"latitude": float(lat), "longitude": float(lon)},
                                                              "radius": float(min(radius, 50000))}}}).encode()
        req = urllib.request.Request(GOOGLE_URL, data=body, method="POST", headers={
            "Content-Type": "application/json", "X-Goog-Api-Key": key,
            "X-Goog-FieldMask": "places.displayName,places.location,places.formattedAddress"})
        try:
            with urllib.request.urlopen(req, timeout=8) as r:
                j = json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read()).get("error", {}).get("message", "")
            except Exception:  # noqa: BLE001
                msg = ""
            last = OverpassError(f"Google Places: {e.code} {msg}"[:200])
            if e.code in (401, 403):
                raise last from e
            continue
        except Exception as e:  # noqa: BLE001
            last = OverpassError(f"Google Places: {e}"[:200])
            continue
        for p in j.get("places", []):
            loc = p.get("location") or {}
            out.append({"name": (p.get("displayName") or {}).get("text", ""), "lat": loc.get("latitude"), "lon": loc.get("longitude"),
                        "phone": "", "web": "", "name_ar": ""})
    if not out and last:
        raise last
    return out
