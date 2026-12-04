"""Egyptian cities and resort areas, used to fill in a property's region and city from its map location."""
import math

# (city, region, lat, lon)
CITIES = [
    ("New Cairo", "east_cairo", 30.03, 31.47), ("Madinaty", "east_cairo", 30.10, 31.64), ("Mostakbal City", "east_cairo", 30.15, 31.66),
    ("El Shorouk", "east_cairo", 30.13, 31.61), ("Al Rehab", "east_cairo", 30.06, 31.49), ("Nasr City", "central_cairo", 30.06, 31.33),
    ("New Administrative Capital", "new_capital", 30.02, 31.75), ("Sheikh Zayed", "west_cairo", 30.04, 30.98),
    ("6th of October", "west_cairo", 29.94, 30.92), ("Downtown Cairo", "central_cairo", 30.05, 31.24), ("Maadi", "central_cairo", 29.96, 31.26),
    ("Zamalek", "central_cairo", 30.06, 31.22), ("Giza", "central_cairo", 30.01, 31.21), ("Heliopolis", "central_cairo", 30.09, 31.32),
    ("Alexandria", "alexandria", 31.20, 29.92), ("Borg El Arab", "alexandria", 30.92, 29.55),
    ("Sidi Abdel Rahman", "north_coast", 30.96, 28.70), ("New Alamein", "north_coast", 30.83, 28.95), ("El Dabaa", "north_coast", 31.03, 28.43),
    ("Ras El Hekma", "north_coast", 31.15, 27.85), ("Fouka", "north_coast", 31.07, 28.20), ("Marsa Matrouh", "north_coast", 31.35, 27.24),
    ("Sidi Heneish", "north_coast", 31.10, 28.05), ("El Hammam", "north_coast", 30.85, 29.39),
    ("Ain Sokhna", "sokhna", 29.60, 32.32), ("Galala City", "sokhna", 29.42, 32.37),
    ("Hurghada", "red_sea", 27.26, 33.81), ("El Gouna", "red_sea", 27.39, 33.68), ("Sahl Hasheesh", "red_sea", 27.04, 33.89),
    ("Makadi Bay", "red_sea", 26.99, 33.89), ("Soma Bay", "red_sea", 26.85, 33.98), ("Marsa Alam", "red_sea", 25.07, 34.89),
    ("Sharm El Sheikh", "sinai", 27.91, 34.33), ("Dahab", "sinai", 28.50, 34.51),
    ("New Mansoura", "delta", 31.50, 31.30), ("Mansoura", "delta", 31.04, 31.38), ("Ismailia", "delta", 30.60, 32.27),
    ("Port Said", "delta", 31.26, 32.30), ("Tanta", "delta", 30.79, 31.00),
    ("Luxor", "upper_egypt", 25.69, 32.64), ("Aswan", "upper_egypt", 24.09, 32.90), ("Assiut", "upper_egypt", 27.18, 31.18),
]


def _km(a, b, c, d):
    p1, p2 = math.radians(a), math.radians(c)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(d - b) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def nearest(lat, lon, max_km=45):
    """(city, region) closest to the point, or (None, None) when nothing is near."""
    if lat is None or lon is None:
        return None, None
    best = min(CITIES, key=lambda c: _km(float(lat), float(lon), c[2], c[3]))
    return (best[0], best[1]) if _km(float(lat), float(lon), best[2], best[3]) <= max_km else (None, None)
