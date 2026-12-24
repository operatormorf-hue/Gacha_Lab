import argparse
import csv
import io
import json
import os
import shutil
import subprocess
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
from .core import Store, decode_image, encode_image, crop, demo_cards
STATIC=Path(__file__).parent/"static"
MAX_BODY=32*1024*1024

def handler(store):
    class Handler(BaseHTTPRequestHandler):
        def send_data(self,body,content_type="application/json; charset=utf-8",status=200,download=None):
            if not isinstance(body,bytes):body=json.dumps(body,ensure_ascii=False).encode()
            self.send_response(status);self.send_header("Content-Type",content_type)
            self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff");self.send_header("Referrer-Policy","no-referrer")
            self.send_header("Content-Security-Policy","default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'")
            if download:self.send_header("Content-Disposition",f'attachment; filename="{download}"')
            self.end_headers();self.wfile.write(body)
        def safe(self):
            host=self.headers.get("Host","")
            expected=f"127.0.0.1:{self.server.server_port}"
            origin=self.headers.get("Origin")
            if host!=expected or (origin and origin!=f"http://{expected}") or self.headers.get("Sec-Fetch-Site")=="cross-site":
                self.send_data({"error":"Лише локальний доступ"},status=403);return False
            return True
        def do_GET(self):
            if not self.safe():return
            path=urlsplit(self.path);p=parse_qs(path.query).get("profile",["imr"])[0]
            try:
                if path.path in ("/","/app.js","/style.css"):
                    f=STATIC/({"/":"index.html","/app.js":"app.js","/style.css":"style.css"}[path.path])
                    self.send_data(f.read_bytes(),{"/":"text/html; charset=utf-8","/app.js":"application/javascript; charset=utf-8","/style.css":"text/css; charset=utf-8"}[path.path])
                elif path.path=="/api/demo":self.send_data({"image":encode_image(demo_cards()[1])})
                elif path.path=="/api/heroes":self.send_data(store.heroes(p))
                elif path.path=="/api/history":self.send_data(store.history(p))
                elif path.path=="/api/export":
                    out=io.StringIO();w=csv.writer(out);w.writerow(["id","utc","hero","tier","note"])
                    def plain(s):return "'"+s if s.startswith(("=","+","-","@","\t","\r")) else s
                    for a in store.history(p):
                        for r in a["results"]:w.writerow([a["id"],a["at"],plain(r["name"]),r["tier"],plain(a["note"])])
                    self.send_data(out.getvalue().encode("utf-8-sig"),"text/csv; charset=utf-8",download="gacha-history.csv")
                else:self.send_data({"error":"Не знайдено"},status=404)
            except ValueError as ex:self.send_data({"error":str(ex)},status=400)
        def do_POST(self):
            if not self.safe():return
            try:
                if not self.headers.get("Content-Type","").startswith("application/json"):raise ValueError("Потрібен JSON")
                n=int(self.headers.get("Content-Length",0))
                if not 0<n<=MAX_BODY:raise ValueError("Завеликий запит")
                d=json.loads(self.rfile.read(n));p=d.get("profile","imr")
                if self.path=="/api/hero":
                    img=crop(decode_image(d["image"]),d["box"]) if d.get("image") else None
                    store.upsert_hero(p,d["name"],d["tier"],img);self.send_data({"ok":True})
                elif self.path=="/api/analyze":
                    self.send_data(store.analyze(p,decode_image(d["image"]),d["box"],d["rows"],d["cols"],float(d["threshold"])))
                elif self.path=="/api/save":self.send_data({"id":store.save(p,d["results"],d.get("note",""))})
                elif self.path=="/api/adb":
                    if not shutil.which("adb"):raise ValueError("ADB не знайдено. Встановіть android-tools або імпортуйте PNG.")
                    # A single user-initiated screenshot; no input, login or account operations.
                    dev=subprocess.run(["adb","devices"],capture_output=True,text=True,timeout=5,check=True)
                    devices=[l.split()[0] for l in dev.stdout.splitlines() if l.endswith("\tdevice")]
                    if len(devices)!=1:raise ValueError("Підключіть один авторизований Android-пристрій.")
                    res=subprocess.run(["adb","-s",devices[0],"exec-out","screencap","-p"],capture_output=True,timeout=12,check=True)
                    import base64
                    self.send_data({"image":encode_image(decode_image(base64.b64encode(res.stdout).decode()))})
                else:self.send_data({"error":"Не знайдено"},status=404)
            except (ValueError,KeyError,TypeError,AttributeError,subprocess.SubprocessError) as ex:
                self.send_data({"error":str(ex)},status=400)
    return Handler

def main():
    ap=argparse.ArgumentParser(description="Local screenshot analysis")
    ap.add_argument("--port",type=int,default=8767);ap.add_argument("--db",default=str(Path(os.environ.get("XDG_DATA_HOME",Path.home()/".local/share"))/"gacha-lab"/"history.sqlite3"))
    a=ap.parse_args();server=ThreadingHTTPServer(("127.0.0.1",a.port),handler(Store(a.db)))
    print(f"Gacha Lab: http://127.0.0.1:{server.server_port}",flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
if __name__=="__main__":main()
