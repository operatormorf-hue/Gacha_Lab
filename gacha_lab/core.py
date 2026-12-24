import base64
import io
import json
import math
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageOps
from .starter import STARTER

MAX_PIXELS = 16_000_000
Image.MAX_IMAGE_PIXELS = MAX_PIXELS
TIERS = {"SS": 5, "S": 4, "A": 3, "B": 2, "C": 1, "?": 0}
PROFILES = {"demo", "imr"}

def decode_image(value):
    try:
        data = base64.b64decode(value.split(",", 1)[-1], validate=True)
        with Image.open(io.BytesIO(data)) as image:
            if image.width * image.height > MAX_PIXELS:
                raise ValueError("Зображення завелике")
            return ImageOps.exif_transpose(image).convert("RGB")
    except Exception as exc:
        raise ValueError("Некоректне або завелике зображення") from exc

def encode_image(image):
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")

def crop(image, box):
    if len(box) != 4 or any(not isinstance(v, (int,float)) or not math.isfinite(v) for v in box):
        raise ValueError("Некоректні координати")
    x,y,w,h = box
    if min(x,y) < 0 or min(w,h) <= 0 or x+w > image.width+0.01 or y+h > image.height+0.01:
        raise ValueError("Область виходить за межі кадру")
    r = (round(x),round(y),round(x+w),round(y+h))
    if r[2]-r[0] < 8 or r[3]-r[1] < 8:
        raise ValueError("Область має бути щонайменше 8 × 8")
    return image.crop(r)

def grid_boxes(box, rows, cols):
    if not isinstance(rows,int) or not isinstance(cols,int) or not (1 <= rows <= 10 and 1 <= cols <= 10):
        raise ValueError("Рядки/стовпці: від 1 до 10")
    x,y,w,h=box
    return [[x+c*w/cols,y+r*h/rows,w/cols,h/rows] for r in range(rows) for c in range(cols)]

def features(image):
    rgb = np.asarray(image.resize((48,48), Image.Resampling.LANCZOS), dtype=np.float32)/255
    gray = rgb.mean(axis=2)
    gx = np.diff(gray, axis=1); gy=np.diff(gray, axis=0)
    return rgb, gx, gy

def similarity(left,right):
    a,ax,ay=left; b,bx,by=right
    pixel = np.sqrt(np.mean((a-b)**2))
    edges = (np.sqrt(np.mean((ax-bx)**2))+np.sqrt(np.mean((ay-by)**2)))/2
    return float(max(0,1-0.72*pixel-0.28*edges))

def recognize(image, templates, threshold=0.88, margin=0.025):
    target=features(image)
    by_hero={}
    for t in templates:
        score=similarity(target,t["feature"])
        key=t["name"].casefold()
        if key not in by_hero or score>by_hero[key][0]:
            by_hero[key]=(score,t)
    ranked=sorted(by_hero.values(),key=lambda p:p[0],reverse=True)
    if not ranked:
        return {"name":"", "tier":"?", "similarity":None, "status":"unknown","candidate":""}
    best,t=ranked[0]
    ambiguous=len(ranked)>1 and best-ranked[1][0]<margin
    accepted=best>=threshold and not ambiguous
    return {"name":t["name"] if accepted else "", "tier":t["tier"] if accepted else "?",
            "similarity":round(best,4), "status":"matched" if accepted else "unknown",
            "candidate":t["name"]}

def demo_cards():
    cards=[]
    for name,tier,bg,shape,color in [
        ("Demo Sun","SS","#743B35","sun","#FFD67C"),
        ("Demo Moon","A","#303C78","moon","#C4EBFF"),
        ("Demo Leaf","S","#255B49","leaf","#94F0A3"),
        ("Demo Forge","B","#604878","forge","#E7B5FF")]:
        im=Image.new("RGB",(160,200),bg); d=ImageDraw.Draw(im)
        d.rounded_rectangle((8,8,151,191),radius=10,outline=color,width=4)
        if shape=="sun":
            d.ellipse((38,45,122,129),fill=color)
            for i in range(8):
                t=i*math.pi/4
                d.line((80+48*math.cos(t),87+48*math.sin(t),80+60*math.cos(t),87+60*math.sin(t)),fill=color,width=5)
        elif shape=="moon":
            d.ellipse((28,42,130,144),fill=color);d.ellipse((58,27,144,121),fill=bg)
        elif shape=="leaf":
            d.polygon([(30,130),(45,65),(132,40),(113,115),(61,148)],fill=color);d.line((34,145,120,60),fill=bg,width=4)
        else:
            d.polygon([(28,62),(132,62),(132,92),(95,92),(95,145),(65,145),(65,92),(28,92)],fill=color)
        d.text((18,166),name,fill=color)
        cards.append((name,tier,im))
    frame=Image.new("RGB",(640,200))
    for i,(_,_,im) in enumerate(cards):frame.paste(im,(i*160,0))
    return cards,frame

class Store:
    def __init__(self,path):
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS heroes(profile TEXT, name TEXT COLLATE NOCASE, tier TEXT NOT NULL, PRIMARY KEY(profile,name));
            CREATE TABLE IF NOT EXISTS templates(id INTEGER PRIMARY KEY, profile TEXT, name TEXT COLLATE NOCASE, png TEXT NOT NULL, FOREIGN KEY(profile,name) REFERENCES heroes(profile,name) ON DELETE CASCADE);
            CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY, profile TEXT, at TEXT, results TEXT, note TEXT);
            """)
            for name,tier in STARTER:
                c.execute("INSERT OR IGNORE INTO heroes VALUES(?,?,?)",("imr",name,tier))
            for name,tier,img in demo_cards()[0]:
                c.execute("INSERT OR IGNORE INTO heroes VALUES(?,?,?)",("demo",name,tier))
                if not c.execute("SELECT 1 FROM templates WHERE profile=? AND name=?",("demo",name)).fetchone():
                    c.execute("INSERT INTO templates(profile,name,png) VALUES(?,?,?)",("demo",name,encode_image(img)))
    def connect(self):
        c=sqlite3.connect(self.path)
        c.row_factory=sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        return c
    def validate_profile(self,p):
        if p not in PROFILES: raise ValueError("Невідомий профіль")
        return p
    def heroes(self,p):
        self.validate_profile(p)
        with self.connect() as c:
            return [dict(r) for r in c.execute("SELECT h.name,h.tier,count(t.id) AS templates FROM heroes h LEFT JOIN templates t ON t.profile=h.profile AND t.name=h.name WHERE h.profile=? GROUP BY h.name ORDER BY h.name",(p,))]
    def upsert_hero(self,p,name,tier,img=None):
        self.validate_profile(p);name=name.strip()
        if not name or len(name)>100 or tier not in TIERS:raise ValueError("Вкажіть ім'я та коректний тир")
        with self.connect() as c:
            c.execute("INSERT INTO heroes VALUES(?,?,?) ON CONFLICT(profile,name) DO UPDATE SET tier=excluded.tier",(p,name,tier))
            if img is not None:
                img.thumbnail((256,256))
                c.execute("INSERT INTO templates(profile,name,png) VALUES(?,?,?)",(p,name,encode_image(img)))
    def templates(self,p):
        self.validate_profile(p)
        with self.connect() as c:
            rows=c.execute("SELECT t.name,h.tier,t.png FROM templates t JOIN heroes h ON t.profile=h.profile AND t.name=h.name WHERE t.profile=?",(p,)).fetchall()
        return [{"name":r["name"],"tier":r["tier"],"feature":features(decode_image(r["png"]))} for r in rows]
    def analyze(self,p,img,box,rows,cols,threshold):
        crop(img,box)
        if not 0.5<=threshold<=1:raise ValueError("Поріг має бути 0.5–1")
        refs=self.templates(p)
        return [{**recognize(crop(img,b),refs,threshold),"box":b} for b in grid_boxes(box,rows,cols)]
    def save(self,p,results,note):
        self.validate_profile(p)
        if not isinstance(results,list) or not 1<=len(results)<=100:raise ValueError("Некоректна кількість результатів")
        clean=[]
        for r in results:
            name=str(r.get("name","")).strip()[:100]; tier=r.get("tier","?")
            if tier not in TIERS:raise ValueError("Некоректний тир")
            if not name:tier="?"
            clean.append({"name":name,"tier":tier})
        with self.connect() as c:
            cur=c.execute("INSERT INTO attempts(profile,at,results,note) VALUES(?,?,?,?)",(p,datetime.now(timezone.utc).isoformat(),json.dumps(clean,ensure_ascii=False),str(note)[:1000]))
            return cur.lastrowid
    def history(self,p):
        self.validate_profile(p)
        with self.connect() as c:
            rows=c.execute("SELECT id,at,results,note FROM attempts WHERE profile=? ORDER BY id DESC",(p,)).fetchall()
        return [{**dict(r), "results":json.loads(r["results"])} for r in rows]
