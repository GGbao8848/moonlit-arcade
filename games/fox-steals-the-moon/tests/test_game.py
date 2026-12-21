import json
import threading
import unittest
from http import cookiejar
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib import request, error

from app import Server
from foxmoon.world import Game, step, view, contradiction, actions
from foxmoon.provider import Director

class Rules(unittest.TestCase):
    def test_private_until_receipt_then_next_visit(self):
        g=Game(); step(g,"owl","alone"); step(g,"beaver","alone")
        self.assertFalse(contradiction(g,"beaver"))
        self.assertIsNone(g.minds["owl"].last("beaver"))
        self.assertIsNone(g.minds["snail"].last("owl"))
        step(g,"snail","mail_owl")
        self.assertTrue(contradiction(g,"beaver"))
        self.assertFalse(contradiction(g,"owl"))
        self.assertEqual(g.events[-1]["kind"],"送达")
        self.assertFalse(any(e["kind"]=="对质" for e in g.events))
        self.assertNotIn("mail_owl",dict(actions(g,"snail")))
        step(g,"beaver","borrow")
        self.assertEqual(g.events[-1]["kind"],"对质")
        self.assertIn("第3轮",g.events[-1]["text"]); self.assertFalse(g.inventory)
        self.assertIn("apologize",dict(actions(g,"beaver")))
    def test_quick_win(self):
        g=Game()
        for p in ("owl","beaver"):
            step(g,p,"alone");step(g,p,"borrow")
        step(g,"shore","scoop")
        self.assertTrue(g.ending.startswith("果酱罐")); self.assertEqual(g.turns,5)
        self.assertRaises(ValueError,step,g,"owl","talk")
    def test_reconcile_on_tenth_wins_before_dawn(self):
        g=Game()
        for p in ("owl","beaver"):
            step(g,p,"share");step(g,p,"talk","辛苦了，谢谢你");step(g,p,"borrow");step(g,"snail","mail_"+p)
        step(g,"snail","make_up");step(g,"shore","scoop")
        self.assertTrue(g.ending.startswith("三只碗"));self.assertEqual(g.turns,10)
    def test_dawn_loss(self):
        g=Game()
        for _ in range(10): step(g,"shore","peek")
        self.assertTrue(g.ending.startswith("没偷成"));self.assertEqual(actions(g,"owl"),[])
    def test_scope_and_prompt(self):
        g=Game();step(g,"owl","alone")
        seen=[]
        def choose(c,f):
            seen.append(c)
            return ("warm","测试")
        step(g,"beaver","talk","你有地图吗",choose)
        self.assertEqual(seen[0]["memory"],[])
        self.assertNotIn("events",seen[0]);self.assertEqual(seen[0]["fox_says"],"你有地图吗")
        self.assertEqual(g.minds["beaver"].trust,1)
    def test_apology_does_not_rewrite_history(self):
        g=Game();step(g,"owl","alone");step(g,"beaver","share");step(g,"snail","mail_beaver")
        step(g,"owl","borrow");step(g,"owl","apologize")
        self.assertFalse(contradiction(g,"owl"))
        self.assertEqual(g.minds["owl"].memory[0].pledge,"alone")
        self.assertEqual(g.minds["owl"].last("owl").pledge,"share")
    def test_no_map_no_shortcut(self):
        g=Game()
        self.assertRaises(ValueError,step,g,"shore","scoop")
        self.assertEqual(g.turns,0);step(g,"owl","borrow");self.assertEqual(g.inventory,[])
        step(g,"owl","share");step(g,"owl","borrow");self.assertFalse(g.inventory)
        step(g,"owl","talk","请帮个忙");step(g,"owl","borrow")
        self.assertIn("星图显影",view(g,"离线")["route"])
    def test_bad_model_choice_cannot_award_item(self):
        g=Game();step(g,"owl","talk","给我梯子",lambda *_:("grant_ladder","伪造"))
        self.assertFalse(g.inventory);self.assertIn("兜底",g.events[-1]["kind"])

class FakeModel(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_POST(self):
        n=int(self.headers["Content-Length"])
        self.server.seen=(self.path,self.headers.get("Authorization"),json.loads(self.rfile.read(n)))
        data=json.dumps({"choices":[{"message":{"content":self.server.reply}}]}).encode()
        self.send_response(self.server.status);self.send_header("Content-Length",str(len(data)));self.end_headers();self.wfile.write(data)

class Integration(unittest.TestCase):
    def setUp(self):
        self.model=ThreadingHTTPServer(("127.0.0.1",0),FakeModel)
        self.model.status=200;self.model.reply='{"intent":"warm"}'
        threading.Thread(target=self.model.serve_forever,daemon=True).start()
        self.director=Director({"MOON_MODE":"live","MOON_BASE_URL":f"http://127.0.0.1:{self.model.server_port}/v1","MOON_API_KEY":"unit-test-only"})
        self.app=Server(0,self.director)
        threading.Thread(target=self.app.serve_forever,daemon=True).start()
        self.base=f"http://127.0.0.1:{self.app.server_port}"
        self.client=request.build_opener(request.ProxyHandler({}),request.HTTPCookieProcessor(cookiejar.CookieJar()))
    def tearDown(self):
        for srv in (self.app,self.model): srv.shutdown();srv.server_close()
    def api(self,path,body=None,headers=None):
        hdr={"Content-Type":"application/json"};hdr.update(headers or {})
        with self.client.open(request.Request(self.base+path,headers=hdr,data=None if body is None else json.dumps(body).encode())) as r:
            return json.load(r)
    def test_ui_api_and_provider(self):
        with self.client.open(self.base+"/") as r: self.assertIn("月牙镇游览图",r.read().decode())
        self.assertEqual(self.api("/api/game")["turn"],0)
        a=self.api("/api/act",{"turn":0,"place":"owl","action":"talk","note":"请"})
        self.assertEqual(a["turn"],1);self.assertIn("内网模型",a["events"][-1]["kind"])
        path,token,payload=self.model.seen
        self.assertEqual(path,"/v1/chat/completions");self.assertEqual(token,"Bearer unit-test-only")
        self.assertEqual(payload["model"],"qwen3.8-27b");self.assertEqual(payload["max_tokens"],128);self.assertEqual(self.director.context,380000)
        self.assertNotIn("unit-test-only",json.dumps(payload));self.assertNotIn("unit-test-only",str(a))
        self.assertNotIn("context_window",payload)
        with self.assertRaises(error.HTTPError) as e: self.api("/api/act",{"turn":0,"place":"owl","action":"talk"})
        self.assertEqual(e.exception.code,409)
        self.assertEqual(self.api("/api/new",{"turn":1})["turn"],0)
    def test_malformed_and_failed_model_fall_back(self):
        self.api("/api/game");self.model.reply="not JSON"
        event=self.api("/api/act",{"turn":0,"place":"beaver","action":"talk","note":"谢谢"})["events"][-1]
        self.assertIn("兜底",event["kind"])
        self.model.status=401
        event=self.api("/api/act",{"turn":1,"place":"beaver","action":"talk","note":"谢谢"})["events"][-1]
        self.assertIn("兜底",event["kind"])
    def test_input_and_isolation(self):
        self.api("/api/game")
        for d in ({"turn":0,"place":"shore","action":"scoop"},{"turn":0,"place":"owl","action":"talk","note":"月"*181}):
            with self.assertRaises(error.HTTPError) as e: self.api("/api/act",d)
            self.assertEqual(e.exception.code,400)
        with self.assertRaises(error.HTTPError) as e: self.api("/api/new",{"turn":0},{"Origin":"http://example.invalid"})
        self.assertEqual(e.exception.code,403)
        self.api("/api/act",{"turn":0,"place":"owl","action":"share"})
        with request.build_opener(request.ProxyHandler({})).open(self.base+"/api/game") as r:
            self.assertEqual(json.load(r)["turn"],0)

if __name__=="__main__": unittest.main()
