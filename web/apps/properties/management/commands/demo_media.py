"""Generated demo images and PDFs for the test account (no external files needed)."""
import io
import random

from PIL import Image, ImageDraw, ImageFont


def _font(size):
    for f in ("DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def _sky(d, w, h, top, bottom):
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)))


def photo(kind, scene, label, seed=1):
    rnd = random.Random(seed)
    w, h = 1200, 800
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    if scene == "interior":
        _sky(d, w, h, (236, 228, 214), (205, 190, 168))
        d.rectangle([0, 560, w, h], fill=(176, 140, 104))
        for x in range(0, w, 80):
            d.line([(x, 560), (x - 120, h)], fill=(160, 125, 92), width=2)
        d.rectangle([760, 140, 1080, 440], fill=(170, 210, 240), outline=(250, 250, 250), width=14)
        d.line([(920, 140), (920, 440)], fill=(250, 250, 250), width=8)
        d.rounded_rectangle([140, 430, 620, 600], 30, fill=(70, 96, 120))
        d.rounded_rectangle([110, 400, 180, 600], 20, fill=(60, 84, 106))
        d.rounded_rectangle([580, 400, 650, 600], 20, fill=(60, 84, 106))
        d.rectangle([290, 620, 520, 650], fill=(120, 85, 55))
        d.ellipse([1040, 470, 1140, 560], fill=(60, 130, 70))
        d.rectangle([1080, 540, 1100, 620], fill=(110, 80, 50))
    else:
        sea = scene == "sea"
        _sky(d, w, h, (120, 180, 235) if not sea else (90, 170, 230), (225, 238, 250))
        d.ellipse([950, 70, 1060, 180], fill=(255, 230, 140))
        if sea:
            d.rectangle([0, 470, w, 600], fill=(40, 140, 200))
            for i in range(14):
                y = 480 + i * 9
                d.line([(rnd.randint(0, 300), y), (rnd.randint(700, w), y)], fill=(90, 175, 225), width=2)
            d.rectangle([0, 600, w, h], fill=(238, 214, 160))
        else:
            d.rectangle([0, 600, w, h], fill=(110, 160, 90))
            d.rectangle([0, 660, w, 700], fill=(150, 150, 150))
        if kind == "apartment":
            for bx, bw_, bh in ((120, 300, 420), (470, 340, 500), (860, 260, 360)):
                d.rectangle([bx, 620 - bh, bx + bw_, 620], fill=(232, 222, 205), outline=(190, 178, 160), width=3)
                for r in range(620 - bh + 30, 600, 52):
                    for c in range(bx + 22, bx + bw_ - 30, 46):
                        d.rectangle([c, r, c + 26, r + 30], fill=(120, 170, 210))
        elif kind == "villa":
            d.rectangle([260, 330, 940, 620], fill=(244, 236, 220), outline=(200, 185, 160), width=3)
            d.polygon([(220, 340), (600, 190), (980, 340)], fill=(170, 90, 60))
            d.rectangle([540, 470, 660, 620], fill=(120, 80, 50))
            for x in (320, 420, 720, 820):
                d.rectangle([x, 400, x + 70, 470], fill=(120, 170, 210))
                d.rectangle([x, 520, x + 70, 590], fill=(120, 170, 210))
            d.rounded_rectangle([700, 650, 1120, 760], 20, fill=(70, 180, 225))
            for x in (120, 1080):
                d.rectangle([x, 470, x + 18, 620], fill=(110, 80, 50))
                d.ellipse([x - 50, 380, x + 70, 500], fill=(50, 120, 60))
        elif kind == "chalet":
            for i, bx in enumerate((150, 470, 790)):
                d.rectangle([bx, 360, bx + 280, 600], fill=(250, 250, 248), outline=(205, 205, 200), width=3)
                d.rectangle([bx + 20, 300, bx + 260, 360], fill=(245, 245, 240))
                d.rectangle([bx + 40, 420, bx + 130, 520], fill=(110, 175, 220))
                d.rectangle([bx + 160, 440, bx + 240, 600], fill=(120, 175, 210))
                d.rectangle([bx, 600, bx + 280, 640], fill=(120, 170, 95))
        else:  # tower
            d.rectangle([450, 90, 750, 620], fill=(150, 175, 200), outline=(110, 130, 150), width=3)
            for r in range(110, 600, 34):
                d.line([(450, r), (750, r)], fill=(120, 145, 170), width=2)
            for c in range(470, 740, 40):
                d.line([(c, 90), (c, 620)], fill=(170, 195, 220), width=2)
            for bx, bh in ((150, 260), (850, 300), (1000, 200)):
                d.rectangle([bx, 620 - bh, bx + 140, 620], fill=(205, 205, 210))
    d.rectangle([0, h - 70, w, h], fill=(0, 0, 0))
    d.text((24, h - 54), label, fill=(255, 255, 255), font=_font(30))
    d.text((w - 250, h - 54), "DEMO PHOTO", fill=(255, 210, 90), font=_font(30))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=82)
    return buf.getvalue()


def plan_image(label):
    w, h = 1200, 850
    im = Image.new("RGB", (w, h), (250, 250, 247))
    d = ImageDraw.Draw(im)
    d.rectangle([80, 80, 1120, 760], outline=(40, 40, 40), width=8)
    d.line([(560, 80), (560, 500)], fill=(40, 40, 40), width=6)
    d.line([(80, 500), (900, 500)], fill=(40, 40, 40), width=6)
    d.line([(900, 500), (900, 760)], fill=(40, 40, 40), width=6)
    f = _font(30)
    for (x, y), t in (((200, 270), "BEDROOM 1"), ((720, 270), "LIVING"), ((300, 610), "BEDROOM 2"), ((960, 610), "BATH")):
        d.text((x, y), t, fill=(90, 90, 90), font=f)
    d.text((80, 785), label + "  ·  demo floor plan, not to scale", fill=(40, 40, 40), font=_font(26))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def pdf(title, lines):
    """A small one-page PDF (Helvetica) — enough for demo contracts and plans."""
    def esc(s):
        return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode("latin-1", "replace").decode("latin-1")
    body = ["BT", "/F2 18 Tf", "56 790 Td", f"({esc(title)}) Tj", "/F1 11 Tf", "0 -30 Td", "15 TL"]
    for ln in lines:
        body.append(f"({esc(ln)}) '")
    body += ["0 -40 Td", "/F2 10 Tf", "(DEMO DOCUMENT - generated for the test account, not a real contract.) Tj", "ET"]
    stream = "\n".join(body).encode("latin-1")
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>",
            b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>",
            b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream"]
    out, offs = io.BytesIO(), []
    out.write(b"%PDF-1.4\n")
    for i, o in enumerate(objs, 1):
        offs.append(out.tell())
        out.write(b"%d 0 obj\n" % i + o + b"\nendobj\n")
    x = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1))
    for o in offs:
        out.write(b"%010d 00000 n \n" % o)
    out.write(b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, x))
    return out.getvalue()
