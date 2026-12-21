"""Run from this game's directory with: uv run --offline python app.py"""
import argparse
import json
import secrets
import threading
import time
from http import HTTPStatus
from http.cookies import SimpleCookie, CookieError
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from foxmoon.world import Game, step, view
from foxmoon.provider import Director

WEB=Path(__file__).resolve().parent/"web"
ASSETS={"/":("index.html","text/html; charset=utf-8"),"/game.css":("game.css","text/css; charset=utf-8"),
        "/game.js":("game.js","text/javascript; charset=utf-8"),"/map.svg":("map.svg","image/svg+xml")}
class Session:
    def __init__(self):
        self.game=Game()
        self.lock=threading.Lock()
        self.seen=time.monotonic()

class Server(ThreadingHTTPServer):
    daemon_threads=True
    def __init__(self, port, director):
        super().__init__(("127.0.0.1",port), Handler)
        self.director=director
        self.sessions={}
        self.sessions_lock=threading.Lock()
    def session(self,sid):
        now=time.monotonic()
        with self.sessions_lock:
            for k in list(self.sessions):
                if now-self.sessions[k].seen>7200: del self.sessions[k]
            if sid not in self.sessions:
                if len(self.sessions)>=128: del self.sessions[min(self.sessions,key=lambda x:self.sessions[x].seen)]
                sid=secrets.token_urlsafe(24); self.sessions[sid]=Session()
            s=self.sessions[sid]; s.seen=now
            return sid,s

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def send(self,code,data,kind="application/json; charset=utf-8",cookie=None):
        raw=data if isinstance(data,bytes) else json.dumps(data,ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type",kind); self.send_header("Content-Length",str(len(raw)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if cookie: self.send_header("Set-Cookie","moon_session="+cookie+"; Path=/; SameSite=Strict; HttpOnly")
        self.end_headers()
        try: self.wfile.write(raw)
        except (OSError,ConnectionError): pass
    def allowed(self):
        port=self.server.server_port
        hosts={f"localhost:{port}",f"127.0.0.1:{port}"}
        h=self.headers.get("Host","").lower()
        if h not in hosts or (self.headers.get("Origin") not in (None,"http://"+h)):
            self.send(403,{"error":"仅支持从本机页面访问。"}); return False
        return True
    def session(self):
        c=SimpleCookie()
        try: c.load(self.headers.get("Cookie",""))
        except CookieError: pass
        val=c.get("moon_session")
        return self.server.session(val.value if val else None)
    def do_GET(self):
        if not self.allowed(): return
        if self.path in ASSETS:
            name,kind=ASSETS[self.path]; self.send(200,(WEB/name).read_bytes(),kind); return
        if self.path=="/api/game":
            sid,s=self.session()
            with s.lock: self.send(200,view(s.game,self.server.director.label),cookie=sid)
        else: self.send(404,{"error":"路走错啦。"})
    def do_POST(self):
        if not self.allowed(): return
        if self.path not in ("/api/act","/api/new"): return self.send(404,{"error":"路走错啦。"})
        if self.headers.get_content_type()!="application/json": return self.send(415,{"error":"需要 JSON。"})
        try:
            n=int(self.headers.get("Content-Length","0"))
            if not 2<=n<=8192: raise ValueError()
            d=json.loads(self.rfile.read(n))
            if not isinstance(d,dict): raise ValueError()
        except (ValueError,UnicodeError): return self.send(400,{"error":"请求内容无效。"})
        sid,s=self.session()
        with s.lock:
            if type(d.get("turn")) is not int or d["turn"]!=s.game.turns:
                return self.send(409,{"error":"回合已变或记录已过期，请刷新。"},cookie=sid)
            if self.path=="/api/new": s.game=Game()
            else:
                try:
                    p,a,note=d.get("place"),d.get("action"),d.get("note","")
                    if not all(isinstance(x,str) for x in (p,a,note)) or len(note)>180: raise ValueError("最多写 180 个字。")
                    step(s.game,p,a,note.strip() if a=="talk" else "",self.server.director)
                except ValueError as exc: return self.send(400,{"error":str(exc)},cookie=sid)
            self.send(200,view(s.game,self.server.director.label),cookie=sid)

def main():
    parser=argparse.ArgumentParser(description="偷月亮的狐狸 · 单人本机故事游戏")
    parser.add_argument("--port",type=int,default=8781)
    args=parser.parse_args()
    with Server(args.port,Director()) as server:
        print(f"Moonlit Arcade: http://127.0.0.1:{server.server_port}  (Ctrl+C to stop)",flush=True)
        try: server.serve_forever()
        except KeyboardInterrupt: pass
if __name__=="__main__": main()
