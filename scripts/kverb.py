"""Обробка постів KVERB, які Дмитро пересилає боту @hopertrade_publisher_bot.
Забирає нові пересилання (getUpdates), обрізає логотип KVERB на фото, переписує текст під HOPER TRADE,
кладе чернетку в drafts/repost-<id>.json + drafts/repost-<id>/N.jpg і друкує id чернеток для notify_repost.py.
Потрібні змінні середовища: TG_TOKEN."""
import json, os, re, sys, time, html, io, urllib.request, urllib.parse
from PIL import Image

TOK = os.environ["TG_TOKEN"]
ADMIN_CHAT = 310626847
RAW = "https://raw.githubusercontent.com/Hoper1747/hoper-catalog/main/"
SETTLE = 90  # с: альбом ще може доходити

def api(method, **kw):
    data = urllib.parse.urlencode(kw).encode() if kw else None
    return json.load(urllib.request.urlopen(f"https://api.telegram.org/bot{TOK}/{method}", data=data, timeout=60))

def crop(im):
    w, h = im.size
    if (w, h) == (940, 788) or (900 <= w <= 980 and 760 <= h <= 800): return im.crop((0, 0, w, round(h * 682 / 788))), True
    if h >= 1200 and 900 <= w <= 1000: return im.crop((0, 120, w, h)), True
    return im, False

STOP = re.compile(r"^(🔒|📍\s*Луцьк|📞|📱|#|Усі деталі|Звертайтесь)", re.I)

def rewrite(text):
    lines = [l.rstrip() for l in text.strip().splitlines()]
    lines = [l for l in lines if not re.search(r"АКТУАЛЬНО|ПРОДАЖУ", l, re.I)]
    while lines and not lines[0].strip(): lines.pop(0)
    title = lines.pop(0).strip() if lines else "Верстат з Європи"
    flag = "".join(re.findall(r"[\U0001F1E6-\U0001F1FF]{2}", title))
    title = re.sub(r"[\U0001F1E6-\U0001F1FF]", "", title).strip()
    body, extra, in_specs = [], [], False
    for l in lines:
        s = l.strip()
        if STOP.match(s):
            if s.lower().startswith("звертайтесь") or s.lower().startswith("усі деталі"): continue
            if s.startswith("📍") and "Луцьк" not in s: pass
            else: continue
        if re.match(r"^📍\s*Основні", s):
            body.append("📍 <b>Основні характеристики:</b>"); in_specs = True; continue
        if not s:
            in_specs = False
            if body and body[-1] != "": body.append("")
            continue
        s = html.escape(s)
        if in_specs: body.append("• " + s)
        elif "✔" in s: body.append("✔️ " + s.replace("✔️", "").replace("✔", "").strip(" -—"))
        else: body.append(s)
    while body and body[-1] == "": body.pop()
    brand = next((b for b in ("DMG MORI", "MAZAK", "KASTO", "TRUMPF", "HAAS", "OKUMA", "EMCO", "DMG", "HERMLE", "AMADA", "BYSTRONIC", "INDEX", "BEHRINGER") if b in title.upper()), "")
    tags = "#бв_верстати" + (" #" + brand.replace(" ", "_") if brand else "")
    foot = ("\n\n💬 Ціна, фото/відео та умови постачання: @Hopertrade\n📞 +38 (096) 766-09-02\n"
            '🌐 <a href="https://hoper-trade.com.ua/">hoper-trade.com.ua</a>\n\n' + tags)
    vis = lambda t: len(html.unescape(re.sub(r"<[^>]+>", "", t)))
    while body and vis("\n".join(body)) + vis(title) + vis(foot) > 990: body.pop()
    cap = (f"🏭 <b>{html.escape(title)}</b>{(' ' + flag) if flag else ''}\n" + "\n".join(body) +
           foot)
    return cap, title

def main():
    ups = api("getUpdates", timeout=0)["result"]
    now = time.time()
    groups, order, last_ok = {}, [], None
    for u in ups:
        m = u.get("message") or {}
        key = m.get("media_group_id") or f"m{m.get('message_id')}"
        if key not in groups: groups[key] = []; order.append(key)
        groups[key].append((u["update_id"], m))
    made = []
    for key in order:
        g = groups[key]
        if now - max(m.get("date", 0) for _, m in g) < SETTLE: break  # не чіпаємо незавершений альбом і все після нього
        last_ok = max(uid for uid, _ in g)
        ms = [m for _, m in g]
        fo = ms[0].get("forward_origin") or {}
        if ms[0].get("chat", {}).get("id") != ADMIN_CHAT or fo.get("type") != "channel": continue
        text = next((m.get("caption") or m.get("text") for m in ms if m.get("caption") or m.get("text")), "")
        did = f"repost-{fo['chat'].get('username') or 'ch'}-{fo.get('message_id')}"
        os.makedirs(f"drafts/{did}", exist_ok=True)
        photos, warn = [], False
        for i, m in enumerate(ms, 1):
            if not m.get("photo"): continue
            fp = api("getFile", file_id=m["photo"][-1]["file_id"])["result"]["file_path"]
            im = Image.open(io.BytesIO(urllib.request.urlopen(f"https://api.telegram.org/file/bot{TOK}/{fp}", timeout=60).read())).convert("RGB")
            im, ok = crop(im); warn |= not ok
            path = f"drafts/{did}/{i}.jpg"; im.save(path, quality=90)
            photos.append(path)
        if not photos: continue
        cap, title = rewrite(text)
        json.dump(dict(id=did, type="album", title=title, caption=cap, photos=[RAW + p for p in photos], files=photos,
                       warn=warn, after_text="👇 Ще більше верстатів у нашому каталозі",
                       kb={"inline_keyboard": [[{"text": "📋 Каталог", "url": "https://t.me/hopertrade_publisher_bot?startapp=post"},
                                                {"text": "💬 Менеджер", "url": "https://t.me/Hopertrade?text=" + urllib.parse.quote("Цікавить " + title[:80])}]]}),
                  open(f"drafts/{did}.json", "w"), ensure_ascii=False, indent=1)
        made.append(did)
    if last_ok: api("getUpdates", offset=last_ok + 1, timeout=0)
    print(" ".join(made))
    open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a").write(f"drafts={' '.join(made)}\n")

if __name__ == "__main__":
    main()
