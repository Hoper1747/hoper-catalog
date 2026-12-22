"""Надсилає Дмитру в чат з ботом прев'ю репосту (альбом) і повідомлення з кнопками «Опублікувати» / «Пропустити».
Потрібні змінні середовища: TG_TOKEN, DIGEST_KEY, APPS_URL. Запуск: python scripts/notify_repost.py repost-... [repost-...]"""
import json, sys, os, hmac, hashlib, urllib.request, urllib.parse, uuid

ADMIN_CHAT = 310626847
tok, key, apps = os.environ["TG_TOKEN"], os.environ["DIGEST_KEY"], os.environ["APPS_URL"]

def post_multipart(method, fields, files):
    b = uuid.uuid4().hex; body = b""
    for k, v in fields.items():
        body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
    for k, path in files.items():
        body += f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{k}.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode() + open(path, "rb").read() + b"\r\n"
    body += f"--{b}--\r\n".encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/{method}", data=body, headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    return json.load(urllib.request.urlopen(req, timeout=120))

def send(method, **kw):
    req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/{method}", data=urllib.parse.urlencode(kw).encode())
    return json.load(urllib.request.urlopen(req, timeout=60))

for did in sys.argv[1:]:
    dr = json.load(open(f"drafts/{did}.json"))
    files = {f"p{i}": p for i, p in enumerate(dr["files"][:10], 1)}
    media = [{"type": "photo", "media": f"attach://{k}"} for k in files]
    media[0].update(caption=dr["caption"], parse_mode="HTML")
    if len(files) == 1:
        post_multipart("sendPhoto", {"chat_id": ADMIN_CHAT, "caption": dr["caption"], "parse_mode": "HTML", "photo": "attach://p1"}, files)
    else:
        post_multipart("sendMediaGroup", {"chat_id": ADMIN_CHAT, "media": json.dumps(media, ensure_ascii=False)}, files)
    sig = hmac.new(key.encode(), did.encode(), hashlib.sha256).hexdigest()[:32]
    link = lambda a: apps + "?" + urllib.parse.urlencode(dict(a=a, d=did, k=sig))
    kb = {"inline_keyboard": [[{"text": "✅ Опублікувати в каналі", "url": link("pub")}], [{"text": "⏭ Пропустити", "url": link("skip")}]]}
    note = "📝 ЧЕРНЕТКА репосту: " + dr["title"] + ("\n⚠️ Фото нестандартного розміру: перевірте, чи не лишився логотип KVERB." if dr.get("warn") else "")
    print(send("sendMessage", chat_id=ADMIN_CHAT, text=note, reply_markup=json.dumps(kb, ensure_ascii=False))["ok"])
