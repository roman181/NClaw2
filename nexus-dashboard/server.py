#!/usr/bin/env python3
"""NEXUS local bridge for Termux. Bind only to loopback; never expose publicly."""
import datetime
import getpass
import json
import os
import pathlib
import platform
import subprocess
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent
WORKSPACE = ROOT / "workspace"
KNOWLEDGE = ROOT / "knowledge"
UPLOADS = ROOT / "uploads"
CONFIG = ROOT / "nexus.local.json"
MAX_BODY = 8_000_000
MAX_TEXT = 5_000_000
TEXT_EXTENSIONS = {".txt", ".md", ".csv", ".json", ".py", ".js", ".html", ".xml", ".log"}
OLLAMA = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
for folder in (WORKSPACE, KNOWLEDGE, UPLOADS):
    folder.mkdir(exist_ok=True)

class RequestTooLarge(Exception):
    pass

def read_config():
    try:
        data = json.loads(CONFIG.read_text("utf-8"))
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {"api_keys": {}, "model": "qwen2.5:3b", "ollama_url": OLLAMA}

def ollama_url(value):
    value = str(value or OLLAMA).strip().rstrip("/")
    parsed = urllib.parse.urlparse(value)
    if parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost", "::1"} or parsed.username or parsed.password:
        raise ValueError("Ollama URL muss auf localhost/127.0.0.1/::1 zeigen")
    return value

def valid_model_name(value):
    value = str(value or "").strip()
    return bool(value) and len(value) <= 200 and value[0] not in "-." and all(c.isalnum() or c in "._:/-" for c in value)

def write_config(data):
    temp = CONFIG.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
    os.chmod(temp, 0o600)
    os.replace(temp, CONFIG)
    try:
        os.chmod(CONFIG, 0o600)
    except OSError:
        pass

def workspace_path(raw):
    raw = str(raw or ".")
    candidate = pathlib.Path(raw)
    if candidate.is_absolute() or ".." in candidate.parts:
        raise ValueError("Nur relative Workspace-Pfade ohne .. erlaubt")
    workspace_root = WORKSPACE.resolve()
    workspace_root.relative_to(ROOT.resolve())
    resolved = (workspace_root / candidate).resolve()
    resolved.relative_to(workspace_root)
    return resolved

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        print("[NEXUS]", fmt % args)

    def send_headers(self, status=200, typ="application/json; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", typ)
        self.send_header("Cache-Control", "no-store")
        origin = self.headers.get("Origin", "")
        if origin in {"http://127.0.0.1:8080", "http://localhost:8080"}:
            self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def json(self, data, status=200):
        self.send_headers(status)
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def body(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise ValueError("Ungültige Content-Length")
        if n < 0:
            raise ValueError("Ungültige Content-Length")
        if n > MAX_BODY:
            raise RequestTooLarge("Request größer als 8 MB")
        raw = self.rfile.read(n)
        if len(raw) != n:
            raise ValueError("Unvollständiger Request")
        return json.loads(raw or b"{}")

    def do_OPTIONS(self):
        self.send_headers(204)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/health":
            return self.json({"ok": True, "service": "NEXUS local bridge"})
        if path == "/api/config":
            c = read_config()
            keys = c.get("api_keys", {})
            if not isinstance(keys, dict):
                keys = {}
            c["api_keys"] = {k: ("configured" if v else "") for k, v in keys.items()}
            return self.json(c)
        if path == "/api/models":
            try:
                url = ollama_url(read_config().get("ollama_url", OLLAMA))
                req = urllib.request.Request(url + "/api/tags")
                with urllib.request.urlopen(req, timeout=8) as r:
                    return self.json(json.load(r))
            except Exception as e:
                return self.json({"error": str(e)}, 502)
        if path == "/api/knowledge":
            docs = [{"name": f.name, "size": f.stat().st_size} for f in KNOWLEDGE.glob("*.txt") if f.is_file()]
            return self.json({"documents": docs})
        if path == "/api/update":
            branch = os.environ.get("NEXUS_UPDATE_BRANCH", "").strip()
            if not branch:
                try:
                    branch = subprocess.check_output(
                        ["git", "-C", str(ROOT.parent), "rev-parse", "--abbrev-ref", "HEAD"],
                        text=True, timeout=3, stderr=subprocess.DEVNULL
                    ).strip()
                except Exception:
                    branch = "main"
            branch = branch or "main"
            try:
                ref = urllib.parse.quote(branch, safe="")
                req = urllib.request.Request(
                    "https://api.github.com/repos/roman181/NClaw2/commits/" + ref,
                    headers={"User-Agent": "NEXUS-AI", "Accept": "application/vnd.github+json"}
                )
                with urllib.request.urlopen(req, timeout=8) as r:
                    data = json.load(r)
                return self.json({"branch": branch, "latest_commit": data.get("sha", "")[:12],
                                 "message": data.get("commit", {}).get("message", "")})
            except Exception as e:
                return self.json({"error": str(e)}, 502)
        return self.json({"error": "not found"}, 404)

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        try:
            d = self.body()
        except RequestTooLarge as e:
            return self.json({"error": str(e)}, 413)
        except (ValueError, json.JSONDecodeError) as e:
            return self.json({"error": "invalid JSON body: " + str(e)}, 400)
        if not isinstance(d, dict):
            return self.json({"error": "JSON object required"}, 400)

        if path == "/api/config":
            old = read_config()
            try:
                if d.get("ollama_url"):
                    old["ollama_url"] = ollama_url(d["ollama_url"])
                if d.get("model"):
                    if not valid_model_name(d["model"]):
                        return self.json({"error": "Ungültiger Modellname"}, 400)
                    old["model"] = str(d["model"]).strip()
                incoming = d.get("api_keys", {})
                if incoming is not None and not isinstance(incoming, dict):
                    return self.json({"error": "api_keys muss ein Objekt sein"}, 400)
                keys = old.get("api_keys")
                if not isinstance(keys, dict):
                    keys = {}
                    old["api_keys"] = keys
                for key in ("openai", "anthropic", "google"):
                    value = incoming.get(key) if isinstance(incoming, dict) else None
                    if value is not None and str(value).strip():
                        if len(str(value)) > 4096:
                            return self.json({"error": "API-Key zu lang"}, 400)
                        keys[key] = str(value).strip()
                write_config(old)
                return self.json({"ok": True})
            except (ValueError, OSError) as e:
                return self.json({"error": str(e)}, 400)

        if path == "/api/model/pull":
            name = d.get("name", "")
            if not valid_model_name(name):
                return self.json({"error": "Ungültiger Modellname"}, 400)
            try:
                url = ollama_url(read_config().get("ollama_url", OLLAMA))
                req = urllib.request.Request(url + "/api/pull",
                    data=json.dumps({"name": name, "stream": False}).encode(),
                    headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=900) as r:
                    return self.json(json.load(r))
            except Exception as e:
                return self.json({"error": str(e)}, 502)

        if path == "/api/chat":
            c = read_config()
            model = d.get("model") or c.get("model", "qwen2.5:3b")
            messages = d.get("messages", [])
            if not valid_model_name(model) or not isinstance(messages, list) or not messages or len(messages) > 100:
                return self.json({"error": "Modell oder Nachrichtenliste ungültig"}, 400)
            clean = []
            total = 0
            for item in messages:
                if not isinstance(item, dict) or item.get("role") not in {"system", "user", "assistant"} or not isinstance(item.get("content"), str):
                    return self.json({"error": "Ungültige Chat-Nachricht"}, 400)
                total += len(item["content"])
                if total > 1_000_000:
                    return self.json({"error": "Chat-Kontext größer als 1 MB"}, 413)
                clean.append({"role": item["role"], "content": item["content"]})
            try:
                url = ollama_url(c.get("ollama_url", OLLAMA))
                payload = {"model": model, "messages": clean, "stream": False}
                req = urllib.request.Request(url + "/api/chat", data=json.dumps(payload).encode(),
                                            headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=300) as r:
                    return self.json(json.load(r))
            except Exception as e:
                return self.json({"error": str(e)}, 502)

        if path == "/api/upload":
            name = pathlib.Path(str(d.get("name", "file.txt"))).name
            content = d.get("content", "")
            if not name or name in {".", ".."} or not isinstance(content, str):
                return self.json({"error": "Dateiname oder Inhalt ungültig"}, 400)
            if len(content) > MAX_TEXT:
                return self.json({"error": "Textdatei größer als 5 MB"}, 413)
            if pathlib.Path(name).suffix.lower() not in TEXT_EXTENSIONS:
                return self.json({"error": "Nur unterstützte Textdateien: " + ", ".join(sorted(TEXT_EXTENSIONS))}, 415)
            dest = UPLOADS / name
            if dest.exists():
                dest = UPLOADS / (dest.stem + "_" + uuid.uuid4().hex[:8] + dest.suffix)
            try:
                dest.write_text(content, "utf-8")
                indexed = pathlib.Path(name).suffix.lower() in TEXT_EXTENSIONS
                if indexed:
                    (KNOWLEDGE / (dest.name + ".txt")).write_text(content, "utf-8")
                return self.json({"ok": True, "name": dest.name, "indexed": indexed})
            except OSError as e:
                return self.json({"error": str(e)}, 500)

        if path == "/api/knowledge/search":
            q = str(d.get("query", "")).lower().strip()
            if len(q) > 300:
                return self.json({"error": "Suchbegriff maximal 300 Zeichen"}, 400)
            results = []
            if q:
                for f in KNOWLEDGE.glob("*.txt"):
                    if not f.is_file():
                        continue
                    for i, line in enumerate(f.read_text("utf-8", errors="ignore").splitlines(), 1):
                        if q in line.lower():
                            results.append({"file": f.name, "line": i, "text": line[:700]})
                            if len(results) >= 50:
                                break
                    if len(results) >= 50:
                        break
            return self.json({"results": results})

        if path == "/api/agent/task":
            task = str(d.get("task", "")).strip()
            if not task or len(task) > 20000:
                return self.json({"error": "Aufgabe fehlt oder ist zu lang (max. 20.000 Zeichen)"}, 400)
            c = read_config()
            model = d.get("model") or c.get("model", "qwen2.5:3b")
            if not valid_model_name(model):
                return self.json({"error": "Ungültiger Modellname"}, 400)
            prompt = "Du bist ein NEXUS-Agent. Erstelle einen konkreten Plan und führe keine externen Aktionen aus. Aufgabe: " + task
            try:
                url = ollama_url(c.get("ollama_url", OLLAMA))
                payload = {"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False}
                req = urllib.request.Request(url + "/api/chat", data=json.dumps(payload).encode(),
                                            headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=300) as r:
                    answer = json.load(r).get("message", {}).get("content", "")
                return self.json({"task": task, "status": "plan_ready", "result": answer})
            except Exception as e:
                return self.json({"error": str(e)}, 502)

        if path == "/api/terminal":
            command = str(d.get("command", "")).strip()
            if not command or len(command) > 2048:
                return self.json({"error": "Befehl fehlt oder ist zu lang"}, 400)
            try:
                import shlex
                args = shlex.split(command)
            except ValueError as e:
                return self.json({"error": str(e)}, 400)
            if not args:
                return self.json({"error": "Leerer Befehl"}, 400)
            cmd, argv = args[0], args[1:]
            try:
                if cmd == "pwd" and not argv:
                    output = str(WORKSPACE)
                elif cmd == "date" and not argv:
                    output = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
                elif cmd == "whoami" and not argv:
                    output = getpass.getuser()
                elif cmd == "uname" and not argv:
                    output = platform.platform()
                elif cmd == "echo":
                    output = " ".join(argv)
                elif cmd in {"ls", "cat", "mkdir"}:
                    if len(argv) > 1 or (cmd == "cat" and len(argv) != 1):
                        return self.json({"error": cmd + " erwartet höchstens einen relativen Pfad"}, 400)
                    target = workspace_path(argv[0] if argv else ".")
                    if cmd == "ls":
                        if not target.is_dir():
                            return self.json({"error": "Kein Verzeichnis"}, 400)
                        output = "\n".join(sorted(p.name + ("/" if p.is_dir() else "") for p in target.iterdir())[:300])
                    elif cmd == "mkdir":
                        target.mkdir(parents=True, exist_ok=True)
                        output = "Verzeichnis erstellt: " + str(target.relative_to(WORKSPACE.resolve()))
                    else:
                        if not target.is_file():
                            return self.json({"error": "Datei nicht gefunden"}, 404)
                        if target.stat().st_size > 100_000:
                            return self.json({"error": "cat begrenzt auf 100 KB"}, 413)
                        output = target.read_text("utf-8", errors="replace")
                else:
                    return self.json({"error": "Nur pwd, ls, cat, mkdir, echo, date, whoami und uname sind erlaubt. Keine Shell-/Code-Ausführung."}, 403)
                return self.json({"returncode": 0, "stdout": output[-12000:], "stderr": ""})
            except (OSError, ValueError) as e:
                return self.json({"error": str(e)}, 400)
        return self.json({"error": "not found"}, 404)

if __name__ == "__main__":
    print("NEXUS local bridge listening on http://127.0.0.1:8765")
    ThreadingHTTPServer(("127.0.0.1", 8765), Handler).serve_forever()
