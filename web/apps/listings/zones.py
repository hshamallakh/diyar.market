"""Map zones (governorates and city districts) — served from the database so admins can edit them."""
from django.core.cache import cache

KEY = "map-zones:{level}"
EGYPT = (24.0, 21.5, 37.5, 32.0)          # lon/lat box the shapes must stay in (with some sea around)


def geojson(level):
    """Visible zones of one level as a GeoJSON FeatureCollection (cached until an admin saves a change)."""
    data = cache.get(KEY.format(level=level))
    if data is None:
        from .models import MapZone
        data = {"type": "FeatureCollection", "features": [z.feature() for z in MapZone.objects.filter(level=level, hidden=False)]}
        cache.set(KEY.format(level=level), data, 3600 * 24)
    return data


def forget():
    for level in ("gov", "zone"):
        cache.delete(KEY.format(level=level))


def clean_geometry(g):
    """Accept a Polygon or MultiPolygon from the editor; return a tidy MultiPolygon or raise ValueError."""
    if not isinstance(g, dict) or g.get("type") not in ("Polygon", "MultiPolygon"):
        raise ValueError("shape must be a polygon")
    polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
    out, total = [], 0
    for poly in polys:
        rings = []
        for ring in poly:
            pts = []
            for pt in ring:
                lon, lat = float(pt[0]), float(pt[1])
                if not (EGYPT[0] <= lon <= EGYPT[2] and EGYPT[1] <= lat <= EGYPT[3]):
                    raise ValueError("the shape goes outside Egypt")
                pts.append([round(lon, 5), round(lat, 5)])
            if len(pts) < 3:
                continue
            if pts[0] != pts[-1]:
                pts.append(pts[0])
            if len(pts) < 4:
                continue
            total += len(pts)
            rings.append(pts)
        if rings:
            out.append(rings)
    if not out:
        raise ValueError("the shape needs at least three corners")
    if total > 30000:
        raise ValueError("the shape has too many corners")
    return {"type": "MultiPolygon", "coordinates": out}
