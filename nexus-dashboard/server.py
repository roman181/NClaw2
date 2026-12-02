#!/usr/bin/env python3
"""NEXUS local bridge for Termux. Bind only to loopback; never expose publicly."""
import json, os, pathlib, shlex, subprocess, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent
WORKSPACE = ROOT / "workspace"
KNOWLEDGE = ROOT / "knowledge"
UPLOADS = ROOT / "uploads"
CONFIG = ROOT / "nexus.local.json"
for p in (WORKSPACE, KNOWLEDGE, UPLOADS): p.mkdir(exist_ok=True)
OLLAMA = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
ALLOWED = {"pwd", "ls", "cat", "mkdir", "git", "python", "python3", "pip", "echo", "date", "whoami", "uname"}

def read_config():
    try: return json.loads(CONFIG.read_text("utf-8"))
    except Exception: return {"api_keys": {}, "model": "qwen2.5:3b", "ollama_url": OLLAMA}

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args): print("[NEXUS]", fmt % args)
    def send_headers(self, status=200, typ="application/json; charset=utf-8"):
        self.send_response(status); self.send_header("Content-Type", typ)
        origin = self.headers.get("Origin", "")
        if origin in {"http://127.0.0.1:8080", "http://localhost:8080"}: self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
    def json(self, data, status=200):
        self.send_headers(status); self.wfile.write(json.dumps(data, ensure_ascii=False).encode())
    def body(self):
        n = min(int(self.headers.get("Content-Length", "0")), 8_000_000)
        return json.loads(self.rfile.read(n) or b"{}")
    def do_OPTIONS(self): self.send_headers(204)
    def do_GET(self):
        path = self.path.split("?",1)[0]
        if path == "/api/health": return self.json({"ok": True, "service":"NEXUS local bridge"})
        if path == "/api/config":
            c=read_config(); c["api_keys"]={k:("configured" if v else "") for k,v in c.get("api_keys",{}).items()}
            return self.json(c)
        if path == "/api/models":
            try:
                req=urllib.request.Request(read_config().get("ollama_url",OLLAMA)+"/api/tags")
                with urllib.request.urlopen(req,timeout=8) as r: return self.json(json.load(r))
            except Exception as e: return self.json({"error":str(e)},502)
        if path == "/api/knowledge":
            docs=[]
            for f in KNOWLEDGE.glob("*.txt"):
                docs.append({"name":f.name,"size":f.stat().st_size})
            return self.json({"documents":docs})
        if path == "/api/update":
            try:
                req=urllib.request.Request("https://api.github.com/repos/roman181/NClaw2/commits/main",headers={"User-Agent":"NEXUS-AI"})
                with urllib.request.urlopen(req,timeout=8) as r: data=json.load(r)
                return self.json({"latest_commit":data.get("sha","")[:12],"message":data.get("commit",{}).get("message","")})
            except Exception as e: return self.json({"error":str(e)},502)
        return self.json({"error":"not found"},404)
    def do_POST(self):
        path=self.path.split("?",1)[0]
        try: d=self.body()
        except Exception: return self.json({"error":"invalid JSON body"},400)
        if path == "/api/config":
            old=read_config(); old.update({k:v for k,v in d.items() if k in ("model","ollama_url","api_keys")})
            CONFIG.write_text(json.dumps(old,ensure_ascii=False,indent=2),"utf-8")
            os.chmod(CONFIG,0o600)
            return self.json({"ok":True})
        if path == "/api/model/pull":
            try:
                req=urllib.request.Request(read_config().get("ollama_url",OLLAMA)+"/api/pull",data=json.dumps({"name":d.get("name",""),"stream":False}).encode(),headers={"Content-Type":"application/json"})
                with urllib.request.urlopen(req,timeout=900) as r: return self.json(json.load(r))
            except Exception as e: return self.json({"error":str(e)},502)
        if path == "/api/chat":
            c=read_config(); model=d.get("model") or c.get("model","qwen2.5:3b")
            payload={"model":model,"messages":d.get("messages",[]),"stream":False}
            try:
                req=urllib.request.Request(c.get("ollama_url",OLLAMA)+"/api/chat",data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
                with urllib.request.urlopen(req,timeout=300) as r: return self.json(json.load(r))
            except Exception as e: return self.json({"error":str(e)},502)
        if path == "/api/upload":
            name=pathlib.Path(str(d.get("name","file.txt"))).name
            content=str(d.get("content",""))
            if not name or len(content)>5_000_000: return self.json({"error":"file too large or invalid"},413)
            dest=UPLOADS/name; dest.write_text(content,"utf-8")
            if pathlib.Path(name).suffix.lower() in (".txt",".md",".csv",".json",".py",".js",".html",".xml",".log"):
                (KNOWLEDGE/(dest.stem+".txt")).write_text(content,"utf-8")
            return self.json({"ok":True,"name":name,"indexed":(KNOWLEDGE/(dest.stem+".txt")).exists()})
        if path == "/api/knowledge/search":
            q=str(d.get("query","")).lower().strip(); results=[]
            if q:
                for f in KNOWLEDGE.glob("*.txt"):
                    for i,line in enumerate(f.read_text("utf-8",errors="ignore").splitlines(),1):
                        if q in line.lower(): results.append({"file":f.name,"line":i,"text":line[:700]})
                        if len(results)>=50: break
            return self.json({"results":results})
        if path == "/api/agent/task":
            task=str(d.get("task","")).strip()
            if not task: return self.json({"error":"task required"},400)
            c=read_config(); model=d.get("model") or c.get("model","qwen2.5:3b")
            prompt="Du bist ein NEXUS-Agent. Erstelle einen konkreten Plan und führe keine externen Aktionen aus. Aufgabe: "+task
            try:
                payload={"model":model,"messages":[{"role":"user","content":prompt}],"stream":False}
                req=urllib.request.Request(c.get("ollama_url",OLLAMA)+"/api/chat",data=json.dumps(payload).encode(),headers={"Content-Type":"application/json"})
                with urllib.request.urlopen(req,timeout=300) as r: answer=json.load(r).get("message",{}).get("content","")
                return self.json({"task":task,"status":"plan_ready","result":answer})
            except Exception as e: return self.json({"error":str(e)},502)
        if path == "/api/terminal":
            cmd=str(d.get("command","")).strip()
            try: args=shlex.split(cmd)
            except ValueError as e: return self.json({"error":str(e)},400)
            if not args or args[0] not in ALLOWED: return self.json({"error":"Command not allowed. Allowed: "+", ".join(sorted(ALLOWED))},403)
            if args[0] in ("cat",) and (len(args)<2 or ".." in args[1] or args[1].startswith("/")): return self.json({"error":"cat only reads relative workspace files"},403)
            try:
                p=subprocess.run(args,cwd=WORKSPACE,capture_output=True,text=True,timeout=30,env={**os.environ,"TERM":"dumb"})
                return self.json({"returncode":p.returncode,"stdout":p.stdout[-12000:],"stderr":p.stderr[-4000:]})
            except Exception as e: return self.json({"error":str(e)},400)
        return self.json({"error":"not found"},404)

if __name__ == "__main__":
    print("NEXUS local bridge listening on http://127.0.0.1:8765")
    ThreadingHTTPServer(("127.0.0.1",8765),Handler).serve_forever()
