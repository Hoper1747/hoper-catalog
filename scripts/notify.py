"""Надсилає чернетку добірки змін Дмитру в чат з ботом, з кнопками «Опублікувати» / «Пропустити».
Потрібні змінні середовища: TG_TOKEN, DIGEST_KEY, APPS_URL. Запуск: python scripts/notify.py drafts/YYYY-MM-DD.json"""
import json, sys, os, hmac, hashlib, uuid, urllib.request, urllib.error, urllib.parse

ADMIN_CHAT = 310626847
dr = json.load(open(sys.argv[1]))
tok, key, apps = os.environ["TG_TOKEN"], os.environ["DIGEST_KEY"], os.environ["APPS_URL"]
sig = hmac.new(key.encode(), dr["date"].encode(), hashlib.sha256).hexdigest()[:32]
link = lambda a: apps + "?" + urllib.parse.urlencode(dict(a=a, d=dr["date"], k=sig))
kb = {"inline_keyboard": [
    [{"text": "✅ Опублікувати в каналі", "url": link("pub")}],
    [{"text": "⏭ Пропустити", "url": link("skip")}, {"text": "📋 Каталог", "url": "https://t.me/hopertrade_publisher_bot?startapp=digest"}]]}
body = dict(chat_id=ADMIN_CHAT, caption="📝 ЧЕРНЕТКА\n\n" + dr["caption"], parse_mode="HTML", reply_markup=json.dumps(kb, ensure_ascii=False))
def call(method, fields, photo=None):
    """Фото вантажимо файлом з репозиторію: raw.githubusercontent одразу після push ще може віддавати 404."""
    if photo:
        b = uuid.uuid4().hex
        data = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items())
        data += f'--{b}\r\nContent-Disposition: form-data; name="photo"; filename="p.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode() + open(photo, "rb").read() + f"\r\n--{b}--\r\n".encode()
        req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/{method}", data=data, headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    else:
        req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/{method}", data=urllib.parse.urlencode(fields).encode())
    try:
        return json.load(urllib.request.urlopen(req, timeout=60))
    except urllib.error.HTTPError as e:
        r = json.load(e); print(method, r.get("description"), file=sys.stderr); return r

local = dr.get("photo", "").replace("https://raw.githubusercontent.com/Hoper1747/hoper-catalog/main/", "")
r = call("sendPhoto", body, local) if local and os.path.exists(local) else {"ok": False}
if not r.get("ok"):  # без фото, щоб чернетка все одно дійшла
    body["text"] = body.pop("caption"); body["disable_web_page_preview"] = "true"
    r = call("sendMessage", body)
print(r.get("ok"))
if not r.get("ok"): sys.exit(1)
