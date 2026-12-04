import csv
import io
import re
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

MON = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
       "يناير": 1, "فبراير": 2, "مارس": 3, "أبريل": 4, "ابريل": 4, "مايو": 5, "يونيو": 6, "يوليو": 7, "أغسطس": 8, "اغسطس": 8,
       "سبتمبر": 9, "أكتوبر": 10, "اكتوبر": 10, "نوفمبر": 11, "ديسمبر": 12}
AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def parse_coords(s):
    if not s:
        return None
    for pat in (r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)", r"@(-?\d+\.\d+),(-?\d+\.\d+)",
                r"[?&](?:q|query|ll|destination)=(-?\d+\.\d+)(?:,|%2C)\s*(-?\d+\.\d+)",
                r"^\s*(-?\d{1,2}\.\d+)\s*[, ]\s*(-?\d{1,3}\.\d+)\s*$"):
        m = re.search(pat, s, re.I)
        if m:
            return Decimal(m.group(1)).quantize(Decimal("0.000001")), Decimal(m.group(2)).quantize(Decimal("0.000001"))
    return None


def add_months(d, n):
    y, m = divmod(d.month - 1 + n, 12)
    y += d.year
    m += 1
    for day in (d.day, 30, 29, 28):
        try:
            return date(y, m, day)
        except ValueError:
            continue


def plan_label(d, freq, ptype):
    if ptype == "Yearly payment":
        return f"Yearly payment {d.year}"
    if freq == 3:
        return f"Q{(d.month - 1) // 3 + 1} {d.year}"
    return d.strftime("%b %Y")


def _ymd(y, m, d):
    y, m, d = int(y), int(m), int(d)
    if y < 100:
        y += 2000
    try:
        dt = date(y, m, d)
    except ValueError:
        return None
    return dt if 1990 < y < 2100 else None


def parse_date_any(v):
    if v is None or v == "":
        return None
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    if isinstance(v, (int, float)):
        return None
    s = str(v).translate(AR_DIGITS).strip()
    m = re.match(r"^(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", s)
    if m:
        return _ymd(*m.groups())
    m = re.match(r"^(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})$", s)
    if m:
        return _ymd(m.group(3), m.group(2), m.group(1))
    m = re.match(r"^(\d{1,2})[\s\-]+([^\s\d\-,]+)[\s\-,]+(\d{4})$", s)
    if m and MON.get(m.group(2).lower()[:3]) or (m and MON.get(m.group(2).lower())):
        return _ymd(m.group(3), MON.get(m.group(2).lower()) or MON.get(m.group(2).lower()[:3]), m.group(1))
    m = re.match(r"^([^\s\d\-,]+)[\s\-]+(\d{1,2}),?\s+(\d{4})$", s)
    if m and (MON.get(m.group(1).lower()) or MON.get(m.group(1).lower()[:3])):
        return _ymd(m.group(3), MON.get(m.group(1).lower()) or MON.get(m.group(1).lower()[:3]), m.group(2))
    m = re.match(r"^([^\s\d\-,]+)[\s\-]+(\d{4})$", s)
    if m and (MON.get(m.group(1).lower()) or MON.get(m.group(1).lower()[:3])):
        return _ymd(m.group(2), MON.get(m.group(1).lower()) or MON.get(m.group(1).lower()[:3]), 1)
    return None


def parse_amount(v):
    if isinstance(v, (int, float, Decimal)) and not isinstance(v, bool):
        return Decimal(str(v))
    if v is None:
        return None
    s = re.sub(r"[,\s£$€]|E£|EGP|LE|ج\.?م\.?|جنيه", "", str(v).translate(AR_DIGITS), flags=re.I)
    if re.fullmatch(r"-?\d+(\.\d+)?", s):
        try:
            return Decimal(s)
        except InvalidOperation:
            return None
    return None


def guess_type(label):
    s = (label or "").lower()
    if re.search(r"maint|service|صيان|خدمات", s):
        return "Maintenance & Services"
    if re.search(r"yearly|annual|سنوي", s):
        return "Yearly payment"
    if re.search(r"deposit|down|booking|reserv|مقدم|حجز|تعاقد", s):
        return "Deposit"
    if re.search(r"club|parking|garage|نادي|جراج", s):
        return "Club / Parking"
    if re.search(r"commission|fee|عمول|رسوم", s):
        return "Fees / Commission"
    return "Installment"


PAID_WORDS = re.compile(r"^(y|yes|paid|✓|✔|true|x|مدفوع|تم|نعم)$", re.I)
UNPAID_WORDS = re.compile(r"^(n|no|unpaid|false|غير مدفوع|لا)$", re.I)


def grid_to_rows(grid):
    """Turn spreadsheet rows into payment dicts. Each row needs a date and an amount."""
    out = []
    for row in grid:
        due = paid_date = amt = paid_amt = None
        label, paid = "", False
        for c in row:
            if c is None or c == "":
                continue
            d = parse_date_any(c)
            if d:
                if not due:
                    due = d
                elif not paid_date:
                    paid_date = d
                continue
            a = parse_amount(c)
            if a is not None:
                if amt is None:
                    amt = a
                elif paid_amt is None:
                    paid_amt = a
                continue
            s = str(c).strip()
            if PAID_WORDS.match(s):
                paid = True
            elif UNPAID_WORDS.match(s):
                pass
            elif not label:
                label = s
        if amt is None or amt <= 0:
            continue
        is_paid = paid or bool(paid_amt) or bool(paid_date)
        out.append({"due_date": due, "amount_due": amt, "label": label or (due.strftime("%b %Y") if due else "Payment"),
                    "payment_type": guess_type(label), "amount_paid": (paid_amt or amt) if is_paid else None,
                    "paid_date": paid_date if is_paid else None})
    return out


def read_upload(f):
    name = (f.name or "").lower()
    if name.endswith(".xlsx"):
        from openpyxl import load_workbook
        wb = load_workbook(f, read_only=True, data_only=True)
        ws = wb.worksheets[0]
        return [list(r) for r in ws.iter_rows(values_only=True)]
    text = f.read().decode("utf-8-sig", errors="replace")
    return parse_delimited(text)


def parse_delimited(text):
    lines = [ln for ln in text.replace("\r", "").split("\n") if ln.strip()]
    if not lines:
        return []
    first = lines[0]
    delim = "\t" if "\t" in first else (";" if first.count(";") > first.count(",") else ",")
    return list(csv.reader(io.StringIO("\n".join(lines)), delimiter=delim))
