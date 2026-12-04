"""Small SVG charts for printed reports and booklets (no JavaScript, crisp at any size)."""
from decimal import Decimal
from math import cos, pi, sin

from django.utils.html import escape
from django.utils.safestring import mark_safe


def _num(v):
    return float(v or 0)


def donut(parts, size=180, hole=0.62, center="", sub=""):
    """parts: [(value, colour)]. Returns an SVG ring with an optional big number in the middle."""
    total = sum(_num(v) for v, _c in parts) or 1
    r, cx = size / 2, size / 2
    ri = r * hole
    out, a = [], -pi / 2
    for v, colour in parts:
        frac = _num(v) / total
        if frac <= 0:
            continue
        if frac >= 0.9999:
            out.append(f'<circle cx="{cx}" cy="{cx}" r="{(r + ri) / 2:.2f}" fill="none" stroke="{colour}" stroke-width="{r - ri:.2f}"/>')
            break
        b = a + frac * 2 * pi
        large = 1 if b - a > pi else 0
        p = [cx + r * cos(a), cx + r * sin(a), cx + r * cos(b), cx + r * sin(b), cx + ri * cos(b), cx + ri * sin(b), cx + ri * cos(a), cx + ri * sin(a)]
        out.append(f'<path d="M{p[0]:.2f},{p[1]:.2f} A{r},{r} 0 {large} 1 {p[2]:.2f},{p[3]:.2f} L{p[4]:.2f},{p[5]:.2f} '
                   f'A{ri},{ri} 0 {large} 0 {p[6]:.2f},{p[7]:.2f} Z" fill="{colour}"/>')
        a = b
    txt = ""
    if center:
        txt += f'<text x="{cx}" y="{cx + (0 if sub else 8)}" text-anchor="middle" font-size="{size * 0.17:.1f}" font-weight="700" fill="#173436">{escape(center)}</text>'
    if sub:
        txt += f'<text x="{cx}" y="{cx + size * 0.13:.1f}" text-anchor="middle" font-size="{size * 0.075:.1f}" fill="#5b6b6c">{escape(sub)}</text>'
    return mark_safe(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {size} {size}" width="{size}" height="{size}">{"".join(out)}{txt}</svg>')


def _short(v):
    v = _num(v)
    for d, s in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(v) >= d:
            return f"{v / d:.1f}".rstrip("0").rstrip(".") + s
    return f"{v:.0f}"


def columns(rows, width=520, height=200, colours=("#0b6b5c", "#d9a23b"), legend=()):
    """rows: [(label, value_a, value_b)] stacked columns (e.g. paid / still to pay per year)."""
    if not rows:
        return ""
    top = max((_num(a) + _num(b)) for _l, a, b in rows) or 1
    pad_l, pad_b, pad_t = 44, 26, 12
    w, h = width - pad_l - 8, height - pad_b - pad_t
    n = len(rows)
    bw = min(46, w / n * 0.62)
    out = []
    for i in range(5):
        y = pad_t + h - h * i / 4
        out.append(f'<line x1="{pad_l}" x2="{width - 8}" y1="{y:.1f}" y2="{y:.1f}" stroke="#e3e7e8" stroke-width="1"/>'
                   f'<text x="{pad_l - 6}" y="{y + 3:.1f}" text-anchor="end" font-size="9" fill="#7b8a8b">{_short(top * i / 4)}</text>')
    for i, (label, a, b) in enumerate(rows):
        x = pad_l + w * (i + 0.5) / n - bw / 2
        ha, hb = h * _num(a) / top, h * _num(b) / top
        y = pad_t + h
        if ha:
            out.append(f'<rect x="{x:.1f}" y="{y - ha:.1f}" width="{bw:.1f}" height="{ha:.1f}" rx="2" fill="{colours[0]}"/>')
        if hb:
            out.append(f'<rect x="{x:.1f}" y="{y - ha - hb:.1f}" width="{bw:.1f}" height="{hb:.1f}" rx="2" fill="{colours[1]}"/>')
        out.append(f'<text x="{x + bw / 2:.1f}" y="{height - 9}" text-anchor="middle" font-size="9.5" fill="#3d4d4e">{escape(str(label))}</text>')
    lg = ""
    for i, name in enumerate(legend):
        lg += (f'<rect x="{pad_l + i * 130}" y="0" width="10" height="10" rx="2" fill="{colours[i]}"/>'
               f'<text x="{pad_l + 14 + i * 130}" y="9" font-size="9.5" fill="#3d4d4e">{escape(str(name))}</text>')
    return mark_safe(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -14 {width} {height + 14}" width="{width}" height="{height + 14}">{lg}{"".join(out)}</svg>')


def yearly(payments):
    """[(year, paid, still_to_pay)] for a payment plan."""
    by = {}
    for p in payments:
        if not p.due_date:
            continue
        due = p.amount_due or Decimal(0)
        paid = min(p.amount_paid or Decimal(0), due) if due else Decimal(0)
        a, b = by.get(p.due_date.year, (Decimal(0), Decimal(0)))
        by[p.due_date.year] = (a + paid, b + max(Decimal(0), due - paid))
    return [(y, a, b) for y, (a, b) in sorted(by.items())]
