"""Tiny OpenAI-chat -> Ollama native /api/chat shim (from the local SkillOpt v0.2.0 trial).
Why: Ollama's /v1 endpoint ignores num_ctx, so we call /api/chat with options.num_ctx
and think=false. Local only; no keys, no cloud.

Env:
  OLLAMA_URL  Ollama base URL (default http://host.docker.internal:11434)
  NUM_CTX     context length sent as options.num_ctx (default 16384)
  PROXY_LOG   optional JSONL call log (model, token counts, timing); disabled if unset
  SHIM_HOST   listen address (default 127.0.0.1)
  SHIM_PORT   listen port (default 8000)
"""
import json, os, time, urllib.request
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
OLLAMA = os.environ.get("OLLAMA_URL", "http://host.docker.internal:11434")
NUM_CTX = int(os.environ.get("NUM_CTX", "16384"))
LOG = os.environ.get("PROXY_LOG", "")
HOST = os.environ.get("SHIM_HOST", "127.0.0.1")
PORT = int(os.environ.get("SHIM_PORT", "8000"))
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        opts = {"num_ctx": NUM_CTX}
        if body.get("temperature") is not None: opts["temperature"] = body["temperature"]
        mt = body.get("max_tokens") or body.get("max_completion_tokens")
        if mt: opts["num_predict"] = int(mt)
        native = {"model": body["model"], "messages": body["messages"], "stream": False,
                  "think": False, "options": opts}
        if body.get("tools"): native["tools"] = body["tools"]
        t0 = time.time()
        try:
            req = urllib.request.Request(OLLAMA + "/api/chat", data=json.dumps(native).encode(),
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=900) as r:
                d = json.loads(r.read())
        except Exception as e:
            self.send_response(502); self.end_headers(); self.wfile.write(str(e).encode()); return
        msg = d.get("message", {})
        pt, ct = d.get("prompt_eval_count", 0) or 0, d.get("eval_count", 0) or 0
        out = {"id": "ollama-shim", "object": "chat.completion", "model": body["model"],
               "choices": [{"index": 0, "finish_reason": d.get("done_reason", "stop"),
                            "message": {"role": "assistant", "content": msg.get("content", ""),
                                        **({"tool_calls": msg["tool_calls"]} if msg.get("tool_calls") else {})}}],
               "usage": {"prompt_tokens": pt, "completion_tokens": ct, "total_tokens": pt + ct}}
        if LOG:
            with open(LOG, "a") as f:
                f.write(json.dumps({"t": round(t0, 1), "secs": round(time.time() - t0, 2), "model": body["model"],
                                    "prompt_tokens": pt, "completion_tokens": ct,
                                    "done_reason": d.get("done_reason")}) + "\n")
        b = json.dumps(out).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
if __name__ == "__main__":
    ThreadingHTTPServer((HOST, PORT), H).serve_forever()
