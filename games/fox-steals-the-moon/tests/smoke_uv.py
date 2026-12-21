"""Offline end-to-end smoke: actual documented uv entry point; no external network."""
import os
import subprocess
import json
from pathlib import Path
from html.parser import HTMLParser
from urllib import request
from http.cookiejar import CookieJar
from xml.etree import ElementTree

class Html(HTMLParser):
    def __init__(self):
        super().__init__();self.ids=set();self.places=set();self.refs=set()
    def handle_starttag(self,tag,attrs):
        d=dict(attrs)
        if "id" in d:self.ids.add(d["id"])
        if "data-place" in d:self.places.add(d["data-place"])
        self.refs.update(d[k] for k in ("href","src") if k in d)
def main():
    game_dir=Path(__file__).resolve().parents[1]
    p=subprocess.Popen(["uv","run","--offline","python","app.py","--port","0"],stdout=subprocess.PIPE,text=True,cwd=game_dir,env=dict(os.environ,MOON_MODE="offline"))
    try:
        base=p.stdout.readline().split()[2]
        c=request.build_opener(request.ProxyHandler({}),request.HTTPCookieProcessor(CookieJar()))
        def api(path,body=None):
            q=request.Request(base+path,data=None if body is None else json.dumps(body).encode(),headers={"Content-Type":"application/json"})
            with c.open(q,timeout=5) as r:return json.load(r)
        with c.open(base+"/") as r:
            page=Html();page.feed(r.read().decode())
        assert page.places=={"owl","beaver","snail","shore"}
        for ref in page.refs:
            with c.open(base+ref) as r:
                data=r.read()
                if ref.endswith(".svg"): ElementTree.fromstring(data)
                if ref.endswith(".js"):
                    import re
                    assert set(re.findall(r'\$\("([^"]+)"\)',data.decode()))<=page.ids
        g=api("/api/game")
        def act(n,a,note=""):
            nonlocal g
            assert a in {choice["id"] for choice in g["actions"][n]}
            g=api("/api/act",{"turn":g["turn"],"place":n,"action":a,"note":note})
        for n in ("owl","beaver"):
            act(n,"share");act(n,"talk","谢谢");act(n,"borrow");act("snail","mail_"+n)
        act("snail","make_up");act("shore","scoop")
        assert g["ending"].startswith("三只碗") and g["turn"]==10
        assert api("/api/game")["ending"]==g["ending"]
        g=api("/api/new",{"turn":10})
        act("owl","alone");act("beaver","alone");act("snail","mail_owl");act("beaver","borrow")
        assert g["events"][-1]["kind"]=="对质" and g["turn"]==4
        print("PASS: uv entry, live HTTP/static assets, map controls, 10-turn ending, reload, reset and rumor evidence.")
    finally:
        p.terminate()
        try:p.wait(timeout=5)
        except subprocess.TimeoutExpired:p.kill();p.wait()
if __name__=="__main__": main()
