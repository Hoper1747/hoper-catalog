"""Надсилає чернетку добірки змін Дмитру в чат з ботом, з кнопками «Опублікувати» / «Пропустити».
Потрібні змінні середовища: TG_TOKEN, DIGEST_KEY, APPS_URL. Запуск: python scripts/notify.py drafts/YYYY-MM-DD.json"""
import json, sys, os, hmac, hashlib, urllib.request, urllib.parse

ADMIN_CHAT = 310626847
dr = json.load(open(sys.argv[1]))
tok, key, apps = os.environ["TG_TOKEN"], os.environ["DIGEST_KEY"], os.environ["APPS_URL"]
sig = hmac.new(key.encode(), dr["date"].encode(), hashlib.sha256).hexdigest()[:32]
link = lambda a: apps + "?" + urllib.parse.urlencode(dict(a=a, d=dr["date"], k=sig))
kb = {"inline_keyboard": [
    [{"text": "✅ Опублікувати в каналі", "url": link("pub")}],
    [{"text": "⏭ Пропустити", "url": link("skip")}, {"text": "📋 Каталог", "url": "https://t.me/hopertrade_publisher_bot?startapp=digest"}]]}
body = dict(chat_id=ADMIN_CHAT, caption="📝 ЧЕРНЕТКА\n\n" + dr["caption"], parse_mode="HTML", reply_markup=json.dumps(kb, ensure_ascii=False))
method = "sendPhoto" if dr.get("photo") else "sendMessage"
if dr.get("photo"): body["photo"] = dr["photo"]
else: body["text"] = body.pop("caption")
req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/{method}", data=urllib.parse.urlencode(body).encode())
print(json.load(urllib.request.urlopen(req, timeout=30))["ok"])
