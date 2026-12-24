import json
import tempfile
import threading
import unittest
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer
from pathlib import Path
from gacha_lab.__main__ import handler
from gacha_lab.core import Store

class HTTPTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.server=ThreadingHTTPServer(("127.0.0.1",0),handler(Store(Path(self.tmp.name)/"smoke.db")))
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.base=f"http://127.0.0.1:{self.server.server_port}"
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.tmp.cleanup()
    def req(self,path,data=None,headers=None):
        h={"Content-Type":"application/json"} if data is not None else {}
        h.update(headers or {})
        r=Request(self.base+path,data=json.dumps(data).encode() if data is not None else None,headers=h)
        with urlopen(r,timeout=5) as response:return response.read()
    def test_workflow(self):
        self.assertIn(b"Gacha Lab",self.req("/"))
        self.assertIn(b"renderResults",self.req("/app.js"))
        img=json.loads(self.req("/api/demo"))["image"]
        result=json.loads(self.req("/api/analyze",{"profile":"demo","image":img,"box":[0,0,640,200],"rows":1,"cols":4,"threshold":.88}))
        self.assertEqual([x["name"] for x in result],["Demo Sun","Demo Moon","Demo Leaf","Demo Forge"])
        id=json.loads(self.req("/api/save",{"profile":"demo","results":result,"note":"demo smoke"}))["id"]
        self.assertEqual(json.loads(self.req("/api/history?profile=demo"))[0]["id"],id)
        self.assertEqual(json.loads(self.req("/api/history?profile=imr")),[])
        self.assertIn(b"Demo Sun",self.req("/api/export?profile=demo"))
        self.assertEqual(len(json.loads(self.req("/api/heroes?profile=imr"))),6)
    def test_cross_origin(self):
        with self.assertRaises(HTTPError) as e:self.req("/api/save",{},{"Origin":"https://example.com"})
        self.assertEqual(e.exception.code,403)
    def test_bad_image(self):
        with self.assertRaises(HTTPError) as e:self.req("/api/analyze",{"profile":"imr","image":"bad","rows":1,"cols":1,"box":[0,0,100,100],"threshold":.88})
        self.assertEqual(e.exception.code,400)
