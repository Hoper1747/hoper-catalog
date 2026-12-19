"""Щоденне оновлення каталогу з hoper-trade.com.ua: товари, ціни, наявність, фото.
Запуск: python scripts/update.py (з кореня репозиторію). Позиції з id "tg..." (з Telegram-каналу) зберігаються."""
import re, json, sys, time, html, urllib.request, concurrent.futures as cf
CK="challenge_passed=761ceb3a5d13952be175350bcc7e11613de391fc846ccb5044f814aefd5911a7"
CKD={"v":CK}
def get(u):
    for _ in range(3):
        r=urllib.request.Request(u,headers={"User-Agent":"Mozilla/5.0","Cookie":CKD["v"]})
        s=urllib.request.urlopen(r,timeout=40).read().decode("utf-8","replace")
        m=re.search(r'defaultHash = "([0-9a-f]+)".*?document.cookie = "(challenge_passed)=',s,re.S)
        if len(s)<3000 and m: CKD["v"]=f"{m.group(2)}={m.group(1)}"; time.sleep(1); continue
        return s
    return s
urls=[]
for i in ("01","02","03"):
    s=get(f"https://hoper-trade.com.ua/content/export/hoper-trade.com.ua/catalog-sitemap-{i}.xml")
    urls+= [u for u in re.findall(r"<loc>([^<]+)</loc>",s) if not re.search(r"\.com\.ua/(ru|en|pl)/",u)]
urls=sorted(set(urls)); print("urls",len(urls),file=sys.stderr)
def num(x): return int(re.sub(r"\D","",x)) if x and re.sub(r"\D","",x) else None
def parse(u):
    try: s=get(u)
    except Exception as e: return None
    m=re.search(r'itemprop="sku" content="([^"]*)"',s)
    if not m: return None
    g=lambda p:(re.search(p,s,re.S) or [None,None])[1]
    crumbs=[html.unescape(x.strip()) for x in re.findall(r'itemprop="name">\s*([^<]+?)\s*<',s[s.find('class="breadcrumbs"'):s.find('class="breadcrumbs"')+6000])]
    crumbs=[c for c in crumbs if c not in("Головна","Каталог")]
    return dict(url=u,code=html.unescape(m.group(1)),title=html.unescape(g(r'<meta property="og:title" content="([^"]*)"') or ""),
        price=num(g(r'itemprop="price" content="([\d.]+)"').split(".")[0]) if g(r'itemprop="price" content="([\d.]+)"') else None,
        old=num(g(r'product-price__old[^>]*>\s*([\d\s\u00a0]+)')),
        avail=html.unescape((g(r'product-header__availability[^"]*"[^>]*>\s*([^<]+?)\s*<') or "").strip()),
        img=g(r'<meta property="og:image" content="([^"]*)"'),crumbs=crumbs,
        specs=[(html.unescape(re.sub(r"\s+"," ",a)).strip(),html.unescape(re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",b))).strip())
               for a,b in re.findall(r'product-features__cell-title">(.*?)</span>.*?<td class="product-features__cell">(.*?)</td>',s,re.S)],
        gallery=list(dict.fromkeys(re.findall(r'gallery__link[^"]*"\s+data-href="([^"]+)"',s)))[:8],
        brand=html.unescape((g(r'itemprop="brand"[\s\S]{0,200}?itemprop="name" content="([^"]*)"') or "").split(" – ")[0].strip()))
out=[]
with cf.ThreadPoolExecutor(3) as ex:
    for r in ex.map(parse,urls):
        if r: out.append(r)

from PIL import Image
import os,io,hashlib
full=out; repo="."
prev=json.load(open(f"{repo}/data.json"))
extra=[x for x in prev["items"] if x["id"].startswith("tg")]
if len(full) < 0.8*(len(prev["items"])-len(extra)):
    sys.exit(f"Зібрано лише {len(full)} товарів, попередньо {len(prev['items'])-len(extra)}: дані не оновлено")
SEC={"Б/У Обладнання":"used","Інструмент та витратні матеріали":"tools","Промислова хімія":"chem"}
os.makedirs(f"{repo}/img/p",exist_ok=True)
def img(x,iid):
    fn=f"img/p/{iid}.jpg"; path=f"{repo}/{fn}"
    if not os.path.exists(path):
        r=urllib.request.Request(x["img"],headers={"User-Agent":"Mozilla/5.0"})
        im=Image.open(io.BytesIO(urllib.request.urlopen(r,timeout=40).read()))
        if im.mode in("RGBA","LA","P"):
            im=im.convert("RGBA"); bg=Image.new("RGB",im.size,"white"); bg.paste(im,mask=im.split()[-1]); im=bg
        else: im=im.convert("RGB")
        im.thumbnail((600,600)); im.save(path,quality=78,optimize=True)
    return fn
def item(x):
    c=x["crumbs"]; slug=x["url"].rstrip("/").rsplit("/",1)[-1]
    iid="s"+hashlib.md5(slug.encode()).hexdigest()[:10]
    sec=SEC.get(c[0] if c else "","new")
    cats=c[:-2] if len(c)>=3 else c[:1]
    cat=(cats[1] if len(cats)>1 else cats[0]) if cats else "Інше"
    if sec in("used","chem") or sec=="new" and len(cats)<2:
        t=x["title"].lower()
        KW=[("фрез","Фрезерні"),("токар","Токарні"),("шліф","Шліфувальні"),("пил","Пили"),("згин","Згинальні"),("гиб","Згинальні"),("зор","ЗОР і МХР"),("мхр","ЗОР і МХР"),("тельфер","Підйомне обладнання"),("лебід","Підйомне обладнання"),("каретк","Підйомне обладнання")]
        cat=next((v for k,v in KW if k in t),"Інше")
        if sec=="chem": cat="ЗОР і МХР"
    title=re.sub(r"\s+—\s+Hoper Trade$","",x["title"]).split(" | ")[0]
    title=re.sub(r"\s+[—-]\s+купити.*$","",title,flags=re.I).strip()
    try: im=img(x,iid)
    except Exception as e: print("img fail",x["url"],e,file=sys.stderr); im=""
    old=x["old"] if x["old"] and x["price"] and x["old"]>x["price"] else None
    specs=[(a,b) for a,b in x.get("specs",[]) if a and b and a not in("Виробник",)][:14]
    brand=next((b for a,b in x.get("specs",[]) if a=="Виробник"),"") or x.get("brand","")
    brand=brand.strip().upper() if brand else ""
    brand={"FDB-MASCHINEN":"FDB MASCHINEN","FDB":"FDB MASCHINEN","DISPA":"DISPA MAKINA"}.get(brand,brand)
    gal=["https://hoper-trade.com.ua"+re.sub(r"/\d+x\d+l\d+mc0/","/640x480l80mc0/",u) for u in x.get("gallery",[])]
    f={}
    if brand: f["Бренд"]=brand
    m=re.search(r"(\d{3,5})\s*[×x]\s*(\d{1,2})\s*[×x]\s*([\d,.]+)\s*мм,?\s*([\d/]+)\s*TPI",title)
    if m:
        f["Довжина, мм"]=m.group(1); f["Ширина, мм"]=m.group(2); f["Товщина, мм"]=m.group(3).replace(".",","); f["TPI"]=m.group(4)
    m=re.search(r"Ø\s*(\d+)\s*[×x]\s*([\d.,]+)\s*мм,\s*Z(\d+)",title)
    if m:
        f["Діаметр, мм"]=m.group(1); f["Посадка, мм"]=m.group(2).replace(",","."); f["Зубів (Z)"]=m.group(3)
    return dict(id=iid,section=sec,category=cat,title=title,code=x["code"],url=x["url"],img=im,price=x["price"] or None,old=old,avail=x["avail"],
                specs=specs,gallery=gal,f=f)
with cf.ThreadPoolExecutor(4) as ex: items=list(ex.map(item,full))
order={"В наявності":0,"Під замовлення":1,"Очікується":2,"Немає в наявності":3}
items.sort(key=lambda i:(order.get(i["avail"],4)))
import datetime
out=dict(updated=datetime.date.today().isoformat(),items=extra+items)
json.dump(out,open(f"{repo}/data.json","w"),ensure_ascii=False)
used={x["img"] for x in out["items"]}
for f in os.listdir(f"{repo}/img/p"):
    if "img/p/"+f not in used: os.remove(f"{repo}/img/p/{f}")
import collections
print(len(out["items"]),collections.Counter(i["section"] for i in out["items"]),file=sys.stderr)
