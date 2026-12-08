"""
USMLE Pulsi: Sketchy uslubidagi mnemonik sahnalar (rangli obrazlar + raqamlar).
Sahnalar usmle_mnemonika.json da: {"<dars raqami>": [{"fayl", "sarlavha", "sahna": {...}, "raqamlar": [...]}, ...]}.

  python usmle_sketch.py            # hamma sahnalarni chizadi
  python usmle_sketch.py 15         # faqat 15-dars sahnalari

"sahna": {
  "ufq": 0.55,                       # osmon/yer chegarasi (0-1); "osmon", "yer" - ranglar (ixtiyoriy)
  "shakllar": [                      # fon shakllari, tartib bo'yicha chiziladi (koordinatalar 0-1)
     {"rect": [x0,y0,x1,y1], "rang": "#ccc", "r": 20, "chet": "#555"},
     {"ellipse": [x0,y0,x1,y1], "rang": "#ccc"},
     {"poly": [[x,y],...], "rang": "#ccc"},
     {"chiziq": [[x,y],...], "rang": "#333", "en": 8, "strelka": true, "uzuk": true},
     {"matn": "C5-T1", "xy": [x,y], "olcham": 30, "rang": "#000"}],
  "obrazlar": [{"e": "🐍", "xy": [x,y], "s": 150, "n": 1, "aks": false}]   # n - raqam belgisi
}
"""

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
DATA = BASE / "usmle_mnemonika.json"
W, H, TOP, BOTTOM = 1280, 1000, 96, 44
EMOJI = "C:/Windows/Fonts/seguiemj.ttf"
BOLD = "C:/Windows/Fonts/segoeuib.ttf"
MANBA = "Mnemonik sahna: USMLE Pulsi"


def font(path, size):
    return ImageFont.truetype(path, size)


def emoji(ch: str, size: int, flip=False) -> Image.Image:
    f = font(EMOJI, 200)
    box = f.getbbox(ch)
    im = Image.new("RGBA", (box[2] - box[0] + 20, box[3] - box[1] + 20), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((10 - box[0], 10 - box[1]), ch, font=f, embedded_color=True)
    im = im.crop(im.getbbox())
    k = size / max(im.size)
    im = im.resize((max(1, round(im.width * k)), max(1, round(im.height * k))), Image.LANCZOS)
    return im.transpose(Image.FLIP_LEFT_RIGHT) if flip else im


def px(x, y):
    return round(x * W), round(TOP + y * (H - TOP - BOTTOM))


def arrow_head(d, a, b, color, width):
    import math
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    L = 14 + width * 2
    pts = [b, (b[0] - L * math.cos(ang - 0.45), b[1] - L * math.sin(ang - 0.45)),
           (b[0] - L * math.cos(ang + 0.45), b[1] - L * math.sin(ang + 0.45))]
    d.polygon(pts, fill=color)


def dashed(d, a, b, color, width, dash=22):
    import math
    dist = math.dist(a, b)
    n = max(1, int(dist // dash))
    for i in range(0, n, 2):
        p = (a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)
        q = (a[0] + (b[0] - a[0]) * min(i + 1, n) / n, a[1] + (b[1] - a[1]) * min(i + 1, n) / n)
        d.line([p, q], fill=color, width=width)


def badge(d, x, y, n):
    r = 25
    d.ellipse([x - r - 3, y - r - 3, x + r + 3, y + r + 3], fill="white")
    d.ellipse([x - r, y - r, x + r, y + r], fill="#e53935")
    f = font(BOLD, 30)
    d.text((x, y - 2), str(n), font=f, fill="white", anchor="mm")


def render(item: dict) -> Path:
    s = item["sahna"]
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im, "RGBA")
    hz = px(0, s.get("ufq", 0.6))[1]
    sky0, sky1 = s.get("osmon", ["#7ec8f2", "#d8f0fc"])
    for y in range(TOP, hz):  # osmon gradienti
        t = (y - TOP) / max(1, hz - TOP)
        c0, c1 = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in (sky0, sky1)]
        d.line([(0, y), (W, y)], fill=tuple(round(c0[i] + (c1[i] - c0[i]) * t) for i in range(3)))
    d.rectangle([0, hz, W, H - BOTTOM], fill=s.get("yer", "#9ccc65"))
    for sh in s.get("shakllar", []):
        col = sh.get("rang", "#888")
        if "rect" in sh:
            x0, y0 = px(*sh["rect"][:2]); x1, y1 = px(*sh["rect"][2:])
            d.rounded_rectangle([x0, y0, x1, y1], radius=sh.get("r", 0), fill=col,
                                outline=sh.get("chet"), width=sh.get("en", 4) if sh.get("chet") else 0)
        elif "ellipse" in sh:
            x0, y0 = px(*sh["ellipse"][:2]); x1, y1 = px(*sh["ellipse"][2:])
            d.ellipse([x0, y0, x1, y1], fill=col, outline=sh.get("chet"), width=sh.get("en", 4) if sh.get("chet") else 0)
        elif "yarim" in sh:  # ellipsning chap/o'ng yarmi (masalan, orqa miya yarim kesilishi)
            x0, y0 = px(*sh["yarim"][:2]); x1, y1 = px(*sh["yarim"][2:])
            a = (90, 270) if sh.get("tomon", "chap") == "chap" else (270, 90)
            d.chord([x0, y0, x1, y1], *a, fill=col)
        elif "poly" in sh:
            d.polygon([px(*p) for p in sh["poly"]], fill=col, outline=sh.get("chet"))
        elif "chiziq" in sh:
            pts = [px(*p) for p in sh["chiziq"]]
            w = sh.get("en", 8)
            for a, b in zip(pts, pts[1:]):
                (dashed if sh.get("uzuk") else lambda dd, p, q, c, ww: dd.line([p, q], fill=c, width=ww))(d, a, b, col, w)
            if sh.get("strelka"):
                arrow_head(d, pts[-2], pts[-1], col, w)
        elif "matn" in sh:
            x, y = px(*sh["xy"])
            f = font(BOLD, sh.get("olcham", 28))
            if sh.get("fon"):
                bb = d.textbbox((x, y), sh["matn"], font=f, anchor="mm")
                d.rounded_rectangle([bb[0] - 10, bb[1] - 6, bb[2] + 10, bb[3] + 6], radius=10, fill=sh["fon"])
            d.text((x, y), sh["matn"], font=f, fill=col if col != "#888" else "#222", anchor="mm")
    badges = []
    for ob in s.get("obrazlar", []):
        if not ob.get("e"):  # faqat raqam belgisi (masalan, shakl ustida)
            badges.append((*px(*ob["xy"]), ob["n"]))
            continue
        e = emoji(ob["e"], ob.get("s", 140), ob.get("aks", False))
        x, y = px(*ob["xy"])
        im.paste(e, (x - e.width // 2, y - e.height // 2), e)
        if ob.get("n"):
            badges.append((x - e.width // 2 + 6, y - e.height // 2 + 6, ob["n"]))
    d = ImageDraw.Draw(im, "RGBA")
    for b in badges:
        badge(d, *b)
    d.rectangle([0, 0, W, TOP], fill="#1a237e")
    d.text((28, TOP // 2), "🎨", font=font(EMOJI, 46), embedded_color=True, anchor="lm")
    title = item["sarlavha"]
    size = 44
    while font(BOLD, size).getlength(title) > W - 130 and size > 24:
        size -= 2
    d.text((100, TOP // 2), title, font=font(BOLD, size), fill="white", anchor="lm")
    d.rectangle([0, H - BOTTOM, W, H], fill="#1a237e")
    d.text((W - 20, H - BOTTOM // 2), "USMLE Pulsi  •  @usmlepulsi_uz", font=font(BOLD, 22), fill="#c5cae9", anchor="rm")
    d.text((20, H - BOTTOM // 2), "SKETCH MNEMONIC", font=font(BOLD, 22), fill="#ffca28", anchor="lm")
    out = BASE / item["fayl"]
    out.parent.mkdir(exist_ok=True)
    im.save(out, quality=90)
    return out


def main():
    data = json.loads(DATA.read_text(encoding="utf-8"))
    only = sys.argv[1:]
    for n, items in data.items():
        if not n.isdigit() or only and n not in only:
            continue
        for item in items:
            print(render(item))


if __name__ == "__main__":
    main()
