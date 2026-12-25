"""A pretend Claude and a pretend web, so that the whole system can run without keys, costs or internet.

The pretend Claude is no model. It speaks the same protocol as the real one and gives the answers it was handed.
It also refuses what Claude Sonnet 5.5 refuses, so a request that gets through here has the right shape.
"""
import json
import re
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .web import Web, belongs_to


class PretendWeb(Web):
    """Searches a handful of invented pages instead of Google. Everything else is the real thing."""

    def __init__(self, pages, receipts, official=()):
        super().__init__("no key", receipts, official)
        self.pages = pages

    def _google(self, words, count):
        sites = re.findall(r"site:(\S+?)[)\s]", words + " ")
        asked = set(re.findall(r"[a-z]{4,}", re.sub(r"\(.*\)", "", words).lower()))
        hits = []
        for link, (title, text) in self.pages.items():
            host = link.split("/")[2]
            shared = asked & set(re.findall(r"[a-z]{4,}", f"{title} {text}".lower()))
            if shared and (not sites or belongs_to(host, sites)):
                hits.append((len(shared), {"title": title, "link": link, "snippet": text}))
        return [hit for _, hit in sorted(hits, key=lambda h: -h[0])][:count]

    def _open(self, link):
        if link not in self.pages:
            raise ValueError("There is no such page")
        title, text = self.pages[link]
        return f"<html><nav>Menu</nav><h1>{title}</h1><p>{text}</p></html>".encode()


def refusal(request):
    """The rules of Claude Sonnet 5.5 that frameworks trip over."""
    if any(name in request for name in ("temperature", "top_p", "top_k")):
        return "temperature, top_p and top_k are not supported for this model"
    if (request.get("tool_choice") or {}).get("type") in ("any", "tool"):
        return "tool_choice any and tool are not supported for this model"
    if (request.get("thinking") or {}).get("type") in ("enabled", "disabled"):
        return "thinking can only be adaptive on this model"
    return None


def words_in(content):
    """The text of a message, whether it is a string or a list of blocks."""
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text") or words_in(b.get("content") or "") for b in content or [])


class PretendClaude(BaseHTTPRequestHandler):
    answer = None           # a function: (everything the model was told, its turn) -> a text or a list of tool calls
    requests = None

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["content-length"])))
        if self.path.partition("?")[0].endswith("/count_tokens"):        # free on the real API too. CrewAI asks it often
            return self._send(200, {"input_tokens": len(json.dumps(request)) // 4})
        self.requests.append(request)
        if problem := refusal(request):
            return self._send(400, {"type": "error", "error": {"type": "invalid_request_error", "message": problem}})
        messages = request["messages"]
        told = "\n".join([words_in(request.get("system"))] + [words_in(m["content"]) for m in messages])
        tools = [t["name"] for t in request.get("tools", [])]        # CrewAI and n8n each put their own prefix on them
        turn = sum(m["role"] == "assistant" for m in messages)
        reply = type(self).answer(told, turn)

        blocks = [{"type": "thinking", "thinking": "", "signature": "pretend"}]
        if isinstance(reply, str):
            blocks.append({"type": "text", "text": reply})
        else:
            blocks += [{"type": "tool_use", "id": f"toolu_{turn}_{i}", "name": next(t for t in tools if t.endswith(name)),
                        "input": given} for i, (name, given) in enumerate(reply)]
        message = {"id": f"msg_{len(self.requests)}", "type": "message", "role": "assistant", "model": request["model"],
                   "content": blocks, "stop_reason": "end_turn" if isinstance(reply, str) else "tool_use", "stop_sequence": None,
                   "usage": {"input_tokens": len(told) // 4, "output_tokens": len(json.dumps(blocks)) // 4}}
        return self._stream(message) if request.get("stream") else self._send(200, message)

    def _stream(self, message):
        """The same message in small events, the way the real API streams it."""
        start = {**message, "content": [], "stop_reason": None}
        events = [{"type": "message_start", "message": start}]
        for i, block in enumerate(message["content"]):
            if block["type"] == "text":
                empty, delta = {**block, "text": ""}, {"type": "text_delta", "text": block["text"]}
            elif block["type"] == "tool_use":
                empty, delta = {**block, "input": {}}, {"type": "input_json_delta", "partial_json": json.dumps(block["input"])}
            else:
                empty, delta = {**block, "signature": ""}, {"type": "signature_delta", "signature": block["signature"]}
            events += [{"type": "content_block_start", "index": i, "content_block": empty},
                       {"type": "content_block_delta", "index": i, "delta": delta},
                       {"type": "content_block_stop", "index": i}]
        events += [{"type": "message_delta", "delta": {"stop_reason": message["stop_reason"], "stop_sequence": None},
                    "usage": {"output_tokens": message["usage"]["output_tokens"]}}, {"type": "message_stop"}]
        body = "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events)
        self._send(200, body, "text/event-stream")

    def _send(self, code, body, kind="application/json"):
        raw = (body if isinstance(body, str) else json.dumps(body)).encode()
        self.send_response(code)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


@contextmanager
def pretend_claude(answer, port=0):
    """Runs a pretend Claude. Gives its address and the list of the requests it gets."""
    handler = type("Handler", (PretendClaude,), {"answer": staticmethod(answer), "requests": []})
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}", handler.requests
    finally:
        server.shutdown()
        server.server_close()
