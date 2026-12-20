"""
"Kitob Pulsi 📖" kanali (t.me/kitobpulsi_uz): kuniga 7 marta (08:00-22:00) kitobdan iqtibos (rasm-kartochka).
Bulutda (GitHub Actions) ishlaydi: `python bulut.py kitob`. Iqtiboslar kitob_kontent.json da.
Muhokama guruhi moderatsiyasi - moderator.py.
"""

import html
import json
import logging
import re
from datetime import datetime
from pathlib import Path

from telethon import TelegramClient

import kitob_rasm
import moderator

BASE_DIR = Path(__file__).resolve().parent
STATE_FILE = BASE_DIR / "kitob_state.json"
CONTENT_FILE = BASE_DIR / "kitob_kontent.json"
USERNAME = "kitobpulsi_uz"
SLOTS = [8, 10, 13, 16, 18, 20, 22]  # Toshkent vaqti: kuniga 7 ta, 08:00 dan 22:00 gacha
LONG_SLOTS = {13, 20}  # bu soatlarda uzunroq "kitobdan parcha" (odamlar bo'sh, ko'proq o'qiydi)
LATE_HOURS = 1              # GitHub kechiksa ham shu soat ichida joylanadi
TAGS = {"jahon": "#jahon_adabiyoti", "ozbek": "#ozbek_adabiyoti", "motivatsiya": "#motivatsiya"}

log = logging.getLogger("kitob")
state: dict = {}


def load_state() -> None:
    if STATE_FILE.exists():
        state.update(json.loads(STATE_FILE.read_text(encoding="utf-8")))
    state.setdefault("used", [])


def save_state() -> None:
    STATE_FILE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


# kitob haqida umumiy postlar: kitobning birinchi posti - tanishtiruv, oxirgisi - xulosa
# "bob" - har bob/qism boshida uning qisqacha mazmuni (kitobni o'qimagan odam ham tasavvur qilsin)
INFO = {"tanishtiruv": ("📚", "YANGI KITOB"), "bob": ("📘", "BOB MAZMUNI"), "xulosa": ("📌", "KITOB XULOSASI")}


def is_long(q: dict) -> bool:
    return q.get("turi") == "parcha"


def label(q: dict) -> str:
    if q.get("turi") in INFO:
        return INFO[q["turi"]][1]
    return "KITOBDAN PARCHA" if is_long(q) else kitob_rasm.BRAND


def next_quote(quotes: list[dict], priority: list[str] = (), long: bool = False) -> tuple[int, dict]:
    """Avval ustuvor mualliflar (masalan, yangi yuborilgan kitob) ketma-ket chiqadi, keyin turkumlar
    navbatma-navbat aralashtiriladi (jahon -> o'zbek -> motivatsiya); hammasi tugasa - boshidan.
    long=True - parcha slotida faqat parchalar (tugasa - oddiy iqtibos), aks holda faqat qisqa iqtiboslar."""
    free = [i for i in range(len(quotes)) if i not in state["used"]]
    if not free:
        log.warning("Barcha iqtiboslar ishlatildi - qaytadan boshlanmoqda. kitob_kontent.json ni to'ldiring!")
        state["used"], free = [], list(range(len(quotes)))
    for author in priority:  # ro'yxat tartibida: muallif butunlay tugamaguncha faqat u chiqadi
        mine = [i for i in free if quotes[i]["muallif"] == author]
        if mine:
            intro = [i for i in mine if quotes[i].get("turi") == "tanishtiruv"]
            if intro:  # kitob doim tanishtiruvdan boshlanadi (slot turidan qat'i nazar)
                return intro[0], quotes[intro[0]]
            # kitob tartibi buzilmasin: parcha faqat navbati yaqin kelgan bo'lsa (keyingi 4 ta ichida) chiqadi,
            # aks holda parcha slotida ham navbatdagi qisqa post chiqadi
            near = mine[:4] if long else mine
            if len(mine) > 1:  # xulosa - kitobning eng oxirgi posti
                mine = [i for i in mine if quotes[i].get("turi") != "xulosa"]
                near = [i for i in near if quotes[i].get("turi") != "xulosa"]
            idx = next((i for i in near if is_long(quotes[i]) == long), mine[0])
            return idx, quotes[idx]
    free = [i for i in free if is_long(quotes[i]) == long] or free
    order = ["jahon", "ozbek", "motivatsiya"]
    want = order[len(state["used"]) % len(order)]
    idx = next((i for i in free if quotes[i].get("turkum") == want), free[0])
    return idx, quotes[idx]


def caption(q: dict) -> str:
    source = f", «{html.escape(q['manba'])}»" if q.get("manba") else ""
    author_tag = "#" + re.sub(r"\W", "", q["muallif"].split()[-1])
    tail = (f"— <b>{html.escape(q['muallif'])}</b>{source}\n\n"
            f"💬 Sizga qaysi so'z yoqdi? Izohlarda yozing\n\n#iqtibos {TAGS.get(q.get('turkum'), '')} {author_tag}"
            f"\n\n📲 @{USERNAME}")
    if q.get("turi") in INFO:
        icon, name = INFO[q["turi"]]
        text = f"{icon} <b>{name}</b>\n\n{html.escape(q['matn'])}\n\n" + tail
    else:
        head = "📜 <b>KITOBDAN PARCHA</b>\n\n" if is_long(q) else "📖 "
        text = f"{head}<i>«{html.escape(q['matn'])}»</i>\n\n" + tail
    # Telegram rasm izohi 1024 belgigacha: juda uzun parcha faqat kartochkada qoladi
    return text if len(re.sub(r"<[^>]+>", "", html.unescape(text))) <= 1024 else "📖 " + tail


def due_slot() -> str | None:
    now = datetime.now()
    for hour in SLOTS:
        if hour <= now.hour < hour + LATE_HOURS:
            slot = f"{now:%Y-%m-%d} {hour}"
            return slot if state.get("last_slot") != slot else None
    return None


async def run_once(client: TelegramClient) -> None:
    load_state()
    channel = await client.get_entity(USERNAME)
    slot = due_slot()
    if slot:
        content = json.loads(CONTENT_FILE.read_text(encoding="utf-8"))
        long = int(slot.split()[1]) in LONG_SLOTS
        idx, q = next_quote(content["iqtiboslar"], content.get("ustuvor", []), long)
        card = kitob_rasm.quote_card(q["matn"], q["muallif"], q.get("manba", ""), style=len(state["used"]),
                                     label=label(q), quote_mark=q.get("turi") not in INFO)
        await client.send_file(channel, card, caption=caption(q), parse_mode="html")
        state["used"].append(idx)
        state["last_slot"] = slot
        save_state()
        log.info("Iqtibos joylandi: %s — %s", q["muallif"], q["matn"][:50])
    try:
        await moderator.moderate(client, channel, state, USERNAME)
    except Exception as e:
        log.error("Moderator xatosi: %r", e)
    save_state()
