#!/usr/bin/env python3
"""Local web page for zip321-gen. Run: python3 app.py  ->  http://127.0.0.1:8321

Needs `pip install segno` for the QR code. Listens on localhost only.
"""
import io
import json
import re
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

import zip321

HOST, PORT = "127.0.0.1", 8321

PAGE = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Zcash payment link (ZIP 321)</title>
<style>
 :root{color-scheme:dark light}
 body{font:16px/1.5 system-ui,sans-serif;max-width:720px;margin:2rem auto;padding:0 1rem}
 h1{font-size:1.4rem;margin:0 0 .25rem} p.sub{margin:0 0 1.5rem;opacity:.7}
 label{display:block;margin:.8rem 0 .2rem;font-weight:600}
 input,textarea{width:100%;box-sizing:border-box;padding:.55rem;font:inherit;border:1px solid #8886;border-radius:6px;background:transparent;color:inherit}
 .row{display:grid;grid-template-columns:1fr 1fr;gap:1rem}
 small{opacity:.65;font-weight:400}
 #err{color:#d33;min-height:1.5rem;margin:.8rem 0}
 #out{display:none;margin-top:1rem;padding:1rem;border:1px solid #8886;border-radius:8px}
 #uri{word-break:break-all;font:14px ui-monospace,monospace;padding:.6rem;background:#8882;border-radius:6px}
 #qr{max-width:260px;background:#fff;padding:8px;border-radius:6px;margin:1rem 0}
 #qr svg{width:100%;height:auto;display:block}
 button{padding:.5rem 1rem;font:inherit;border-radius:6px;border:1px solid #8886;cursor:pointer;background:transparent;color:inherit}
</style></head><body>
<h1>Zcash payment link</h1>
<p class="sub">ZIP 321. Всё считается локально, ничего не отправляется в интернет.</p>
<label for="address">Адрес получателя</label>
<input id="address" placeholder="utest1… (testnet) или u1… / zs1… (mainnet)" autocomplete="off" spellcheck="false">
<div class="row">
 <div><label for="amount">Сумма <small>(ZEC/TAZ, до 8 знаков)</small></label><input id="amount" placeholder="0.125" inputmode="decimal"></div>
 <div><label for="label">Название <small>(label)</small></label><input id="label" placeholder="Кафе"></div>
</div>
<label for="message">Сообщение <small>(message)</small></label><input id="message" placeholder="Заказ №42">
<label for="memo">Memo <small>(только для shielded-адресов, до 512 байт)</small></label>
<textarea id="memo" rows="2" placeholder="order 42"></textarea>
<div id="err"></div>
<div id="out">
 <strong>Ссылка</strong>
 <div id="uri"></div>
 <p><button id="copy" type="button">Копировать</button></p>
 <div id="qr"></div>
</div>
<script>
const ids=["address","amount","label","message","memo"];
const $=id=>document.getElementById(id);
let timer;
async function update(){
  const q=new URLSearchParams();
  ids.forEach(i=>{const v=$(i).value.trim(); if(v) q.set(i,v)});
  $("err").textContent="";
  if(!q.get("address")){$("out").style.display="none";return}
  try{
    const r=await fetch("/api/build?"+q); const d=await r.json();
    if(!r.ok){$("out").style.display="none";$("err").textContent=d.error;return}
    $("uri").textContent=d.uri; $("qr").innerHTML=d.svg; $("out").style.display="block";
  }catch(e){$("err").textContent="Сервер не отвечает: "+e}
}
ids.forEach(i=>$(i).addEventListener("input",()=>{clearTimeout(timer);timer=setTimeout(update,200)}));
$("copy").onclick=async()=>{await navigator.clipboard.writeText($("uri").textContent);$("copy").textContent="Скопировано";setTimeout(()=>$("copy").textContent="Копировать",1500)};
</script></body></html>
"""


def build(params: dict) -> dict:
    get = lambda k: (params.get(k) or [None])[0]
    p = zip321.Payment(
        address=get("address") or "",
        amount=get("amount"),
        memo=get("memo"),
        label=get("label"),
        message=get("message"),
    )
    uri = zip321.build_uri([p])
    svg = ""
    try:
        import segno

        buf = io.BytesIO()
        segno.make(uri, error="m").save(buf, kind="svg", border=1, xmldecl=False, svgns=True, nl=False)
        svg = buf.getvalue().decode("utf-8")
        # segno gives fixed width/height and no viewBox; add one so CSS can scale it
        svg = re.sub(r'width="(\d+)" height="(\d+)"',
                     r'viewBox="0 0 \1 \2" shape-rendering="crispEdges"', svg, count=1)
    except ImportError:
        svg = "<p>QR недоступен: pip install segno</p>"
    except Exception as e:  # e.g. URI too long for a QR code
        svg = f"<p>QR не получился: {type(e).__name__}</p>"
    return {"uri": uri, "svg": svg}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802
        url = urlparse(self.path)
        if url.path == "/":
            self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
        elif url.path == "/api/build":
            try:
                data, code = build(parse_qs(url.query)), 200
            except zip321.Zip321Error as e:
                data, code = {"error": str(e)}, 400
            self._send(code, json.dumps(data, ensure_ascii=False).encode("utf-8"),
                       "application/json; charset=utf-8")
        elif url.path == "/favicon.ico":
            self._send(204, b"", "image/x-icon")
        else:
            self._send(404, b"not found", "text/plain")

    def log_message(self, fmt, *args):  # keep terminal quiet
        pass


if __name__ == "__main__":
    server = HTTPServer((HOST, PORT), Handler)
    print(f"Открой http://{HOST}:{PORT}  (Ctrl+C чтобы остановить)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nостановлено")
        sys.exit(0)
