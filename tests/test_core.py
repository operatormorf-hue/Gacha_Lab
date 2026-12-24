import tempfile
import unittest
from pathlib import Path
from PIL import Image
from gacha_lab.core import Store, crop, grid_boxes, demo_cards, decode_image, encode_image

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.db=Path(self.tmp.name)/"test.db"
        self.store=Store(self.db)
        self.cards,self.frame=demo_cards()
    def tearDown(self):self.tmp.cleanup()
    def test_demo_exact(self):
        r=self.store.analyze("demo",self.frame,[0,0,640,200],1,4,.88)
        self.assertEqual([x["name"] for x in r],[x[0] for x in self.cards])
        self.assertTrue(all(x["similarity"]==1 for x in r))
    def test_profile_isolation(self):
        r=self.store.analyze("imr",self.frame,[0,0,640,200],1,4,.88)
        self.assertTrue(all(x["status"]=="unknown" and not x["name"] for x in r))
        self.assertEqual(len(self.store.heroes("imr")),6)
    def test_training(self):
        self.store.upsert_hero("imr","Test","A",self.cards[0][2])
        r=self.store.analyze("imr",self.cards[0][2],[0,0,160,200],1,1,.88)
        self.assertEqual((r[0]["name"],r[0]["tier"]),("Test","A"))
    def test_unknown_ambiguous(self):
        for name in ("One","Two"):self.store.upsert_hero("imr",name,"A",self.cards[1][2])
        r=self.store.analyze("imr",self.cards[1][2],[0,0,160,200],1,1,.88)
        self.assertEqual(r[0]["status"],"unknown")
    def test_unknown_threshold(self):
        r=self.store.analyze("demo",Image.new("RGB",(160,200),"white"),[0,0,160,200],1,1,.99)
        self.assertEqual(r[0]["status"],"unknown")
    def test_persistence(self):
        self.store.upsert_hero("imr","Mont Dan","B")
        self.store.save("imr",[{"name":"Mont Dan","tier":"B"},{"name":"","tier":"SS"}],"test")
        s=Store(self.db)
        self.assertEqual(s.history("imr")[0]["results"][1]["tier"],"?")
        self.assertEqual(s.history("demo"),[])
        self.assertEqual(next(x for x in s.heroes("imr") if x["name"]=="Mont Dan")["tier"],"B")
    def test_boxes(self):
        self.assertEqual(grid_boxes([0,0,100,100],2,2)[3],[50,50,50,50])
        for b in ([0,0,999,10],[-1,0,10,10],[0,0,1,1]):
            with self.assertRaises(ValueError):crop(self.frame,b)
        with self.assertRaises(ValueError):grid_boxes([0,0,100,100],0,1)
    def test_invalid_image(self):
        with self.assertRaises(ValueError):decode_image("invalid")
        self.assertEqual(decode_image(encode_image(self.frame)).size,self.frame.size)
    def test_bad_tier(self):
        with self.assertRaises(ValueError):self.store.upsert_hero("imr","test","bad")
        with self.assertRaises(ValueError):self.store.save("imr",[{"name":"test","tier":"bad"}],"")
if __name__=="__main__":unittest.main()
