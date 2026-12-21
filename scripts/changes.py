"""Порівнює вчорашній і сьогоднішній data.json і готує чернетку добірки змін для Telegram-каналу.
Запуск: python scripts/changes.py prev.json data.json
Пише drafts/YYYY-MM-DD.json (лише якщо є що публікувати) і додає всі зміни в changes/YYYY-MM.jsonl."""
import json, sys, os, re, html, datetime

BOT = "https://t.me/hopertrade_publisher_bot?startapp="
RAW = "https://raw.githubusercontent.com/Hoper1747/hoper-catalog/main/"
MIN_PCT = 3          # поріг зміни ціни, %
MAX_ITEMS = 8        # позицій у пості
CAP_LIMIT = 1000     # ліміт підпису до фото в Telegram 1024

def money(v): return f"{v:,}".replace(",", " ") + " грн"
def pct(a, b): return round((b - a) / a * 100) if a else 0
def short(t, n=70):
    t = re.sub(r"\s+", " ", t.replace(" — ", ", ")).strip()
    return t if len(t) <= n else t[:n - 1].rsplit(" ", 1)[0] + "…"

def diff(prev, cur):
    P = {x["id"]: x for x in prev["items"] if not x["id"].startswith("tg")}
    ch = []
    for x in cur["items"]:
        if x["id"].startswith("tg"): continue
        p = P.get(x["id"])
        if not p:
            ch.append(dict(kind="new", it=x)); continue
        if x.get("old") and x.get("price"):
            d_now = pct(x["old"], x["price"])
            d_was = pct(p["old"], p["price"]) if p.get("old") and p.get("price") else 0
            if d_now <= d_was - 1:
                ch.append(dict(kind="disc", it=x, was=p.get("price"), pct=d_now)); continue
        if x.get("price") and p.get("price") and x["price"] != p["price"]:
            d = pct(p["price"], x["price"])
            ch.append(dict(kind="price", it=x, was=p["price"], pct=d, minor=abs(d) < MIN_PCT))
        if x.get("avail") == "В наявності" and p.get("avail") != "В наявності":
            ch.append(dict(kind="back", it=x, was=p.get("avail")))
        elif x.get("avail") != p.get("avail"):
            ch.append(dict(kind="avail", it=x, was=p.get("avail"), minor=True))
    gone = [p for i, p in P.items() if i not in {x["id"] for x in cur["items"]}]
    ch += [dict(kind="gone", it=p, minor=True) for p in gone]
    return ch

HEAD = {"disc": "🔥 <b>Нові знижки</b>", "down": "📉 <b>Ціну знижено</b>", "back": "✅ <b>Знову в наявності</b>",
        "new": "🆕 <b>Нові товари на сайті</b>", "up": "📈 <b>Нова ціна</b>"}

def line(c):
    it = c["it"]; t = html.escape(short(it["title"]))
    a = f'<a href="{BOT}digest-{it["id"]}">{t}</a>'
    if c["kind"] == "disc":
        return f'• {a}: <s>{money(it["old"])}</s> → <b>{money(it["price"])}</b> ({c["pct"]}%)'
    if c["kind"] == "price":
        if c["pct"] < 0: return f'• {a}: <s>{money(c["was"])}</s> → <b>{money(it["price"])}</b> ({c["pct"]}%)'
        return f'• {a}: {money(it["price"])}'
    if it.get("price"): return f'• {a}: {money(it["price"])}'
    return f"• {a}"

def plural(n):
    if n % 10 == 1 and n % 100 != 11: return "позиція"
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14: return "позиції"
    return "позицій"

def group(c):
    if c["kind"] == "price": return "down" if c["pct"] < 0 else "up"
    return c["kind"]

def build(ch, date):
    post = [c for c in ch if not c.get("minor") and c["kind"] in ("disc", "price", "back", "new")]
    if not post: return None
    rank = {"disc": 0, "down": 1, "new": 2, "back": 3, "up": 4}
    post.sort(key=lambda c: (rank[group(c)], c.get("pct", 0) if group(c) != "up" else -c.get("pct", 0), -(c["it"].get("price") or 0)))
    d = datetime.date.fromisoformat(date).strftime("%d.%m")
    top = []
    for n in range(min(MAX_ITEMS, len(post)), 0, -1):
        top = post[:n]
        parts = [f"💸 <b>Зміни в каталозі HOPER TRADE, {d}</b>"]
        for g in ("disc", "down", "new", "back", "up"):
            ls = [line(c) for c in top if group(c) == g]
            if ls: parts.append(HEAD[g] + "\n" + "\n".join(ls))
        rest = len(post) - n
        if rest: parts.append(f"…і ще {rest} {plural(rest)} у каталозі 👇")
        parts.append("💬 Питання та замовлення: @Hopertrade\n#знижки #надходження")
        cap = "\n\n".join(parts)
        if len(re.sub(r"<[^>]+>", "", html.unescape(cap))) <= CAP_LIMIT: break
    photo_it = next((c["it"] for c in top if c["it"].get("img")), None)
    return dict(date=date, caption=cap, photo=RAW + photo_it["img"] if photo_it else None,
                count=len(post), shown=len(top), items=[dict(kind=group(c), id=c["it"]["id"], title=c["it"]["title"]) for c in post])

def main(prev_path, cur_path):
    prev, cur = json.load(open(prev_path)), json.load(open(cur_path))
    date = cur.get("updated") or datetime.date.today().isoformat()
    if prev.get("updated") == date:
        print("Дані не змінились з минулого запуску"); return
    ch = diff(prev, cur)
    os.makedirs("changes", exist_ok=True)
    with open(f"changes/{date[:7]}.jsonl", "a") as f:
        for c in ch:
            f.write(json.dumps(dict(date=date, kind=c["kind"], id=c["it"]["id"], title=c["it"]["title"], price=c["it"].get("price"),
                                    old=c["it"].get("old"), was=c.get("was"), avail=c["it"].get("avail"), minor=bool(c.get("minor"))), ensure_ascii=False) + "\n")
    dr = build(ch, date)
    print(f"Змін: {len(ch)}, у пост: {dr['shown'] if dr else 0}")
    if dr:
        os.makedirs("drafts", exist_ok=True)
        json.dump(dr, open(f"drafts/{date}.json", "w"), ensure_ascii=False, indent=1)
        open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a").write(f"draft=drafts/{date}.json\n")

if __name__ == "__main__":
    main(*sys.argv[1:3])
