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
<title>Zcash Pay Link · ZIP 321</title>
<style>
 :root{
  --bg:#0b0b0c; --panel:#151517; --panel2:#1c1c1f; --line:#2a2a2e;
  --text:#f4f1ea; --muted:#9a968c; --gold:#f4b728; --gold2:#ffd36b;
  --sky:#00afca; --ok:#4cc38a; --warn:#f2994a; --bad:#ff6b6b;
 }
 *{box-sizing:border-box}
 html{background:var(--bg)}
 body{margin:0;color:var(--text);font:16px/1.5 Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;
  background:radial-gradient(900px 420px at 85% -10%,#f4b72822,transparent 60%),
             radial-gradient(700px 380px at -10% 0%,#00afca14,transparent 60%),var(--bg);min-height:100vh}
 .wrap{max-width:1040px;margin:0 auto;padding:28px 20px 56px}
 header{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:34px;flex-wrap:wrap}
 .brand{display:flex;align-items:center;gap:12px}
 .mark{width:40px;height:40px;border-radius:50%;background:var(--gold);color:#111;display:grid;place-items:center;
  font-weight:800;font-size:22px;box-shadow:0 0 0 6px #f4b72826}
 .brand b{font-size:18px;letter-spacing:.2px} .brand span{display:block;color:var(--muted);font-size:13px;margin-top:-2px}
 .pill{font-size:12px;letter-spacing:.08em;text-transform:uppercase;border:1px solid var(--line);color:var(--muted);
  padding:6px 12px;border-radius:999px;white-space:nowrap}
 .pill i{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--sky);margin-right:8px}
 h1{font-size:clamp(28px,4.2vw,44px);line-height:1.1;margin:0 0 10px;letter-spacing:-.02em}
 h1 em{font-style:normal;color:var(--gold)}
 .lead{color:var(--muted);max-width:620px;margin:0 0 30px}
 .grid{display:grid;grid-template-columns:1.05fr .95fr;gap:22px;align-items:start}
 @media(max-width:860px){.grid{grid-template-columns:1fr}}
 .card{background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:22px}
 .card h2{font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:var(--muted);margin:0 0 14px;font-weight:600}
 label{display:block;margin:14px 0 6px;font-size:14px;font-weight:600}
 label small{color:var(--muted);font-weight:400}
 input,textarea{width:100%;padding:12px 13px;font:inherit;color:var(--text);background:var(--panel2);
  border:1px solid var(--line);border-radius:11px;outline:none;transition:border-color .15s, box-shadow .15s}
 input:focus,textarea:focus{border-color:var(--gold);box-shadow:0 0 0 3px #f4b72826}
 input::placeholder,textarea::placeholder{color:#5f5c55}
 .mono{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:14px}
 .row{display:grid;grid-template-columns:1fr 1fr;gap:14px}
 @media(max-width:520px){.row{grid-template-columns:1fr}}
 .examples{margin-top:16px;display:flex;gap:8px;flex-wrap:wrap}
 button,.btn{font:inherit;font-size:14px;font-weight:600;border-radius:10px;border:1px solid var(--line);cursor:pointer;
  background:var(--panel2);color:var(--text);padding:9px 14px;text-decoration:none;display:inline-block}
 button:hover,.btn:hover{border-color:#4a4a50}
 .primary{background:var(--gold);border-color:var(--gold);color:#16130a}
 .primary:hover{background:var(--gold2);border-color:var(--gold2)}
 #err{color:var(--bad);font-size:14px;min-height:22px;margin-top:12px}
 .empty{color:var(--muted);text-align:center;padding:54px 10px}
 .empty .big{font-size:42px;margin-bottom:8px;opacity:.55}
 #out{display:none}
 .badges{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px}
 .badge{font-size:12px;font-weight:600;border-radius:999px;padding:4px 11px;border:1px solid var(--line);color:var(--muted)}
 .badge.test{color:var(--sky);border-color:#00afca66;background:#00afca14}
 .badge.main{color:var(--gold);border-color:#f4b72866;background:#f4b72814}
 .badge.ok{color:var(--ok);border-color:#4cc38a55;background:#4cc38a12}
 .badge.warn{color:var(--warn);border-color:#f2994a66;background:#f2994a12}
 .amount{font-size:34px;font-weight:700;letter-spacing:-.02em;margin:2px 0 2px}
 .amount span{color:var(--gold);font-size:18px;margin-left:8px;font-weight:600}
 .sub{color:var(--muted);font-size:14px;margin:0 0 14px;word-break:break-word}
 .qrbox{background:#fff;border-radius:14px;padding:14px;width:min(100%,300px);margin:6px auto 16px}
 .qrbox svg{width:100%;height:auto;display:block}
 .uri{word-break:break-all;background:var(--panel2);border:1px solid var(--line);border-radius:11px;padding:11px 12px;
  color:var(--gold2);font-size:13px}
 .actions{display:flex;gap:8px;flex-wrap:wrap;margin-top:12px}
 footer{margin-top:34px;color:var(--muted);font-size:13px;display:flex;gap:16px;flex-wrap:wrap;justify-content:space-between}
 footer b{color:var(--text)}
</style></head><body><div class="wrap">
<header>
 <div class="brand"><div class="mark">Z</div><div><b>Zcash Pay Link</b><span>ZIP 321 generator</span></div></div>
 <div class="pill"><i></i>Zcash Build Weekend · Kazakhstan</div>
</header>
<h1>Платёжная ссылка и QR<br>для <em>Zcash</em> за секунды</h1>
<p class="lead">Введи адрес и сумму. Получишь готовую ссылку <span class="mono">zcash:</span> и QR-код, который понимает кошелёк.
Всё считается локально, ничего не уходит в интернет.</p>

<div class="grid">
 <div class="card">
  <h2>Платёж</h2>
  <label for="address">Адрес получателя</label>
  <input id="address" class="mono" placeholder="utest1… (testnet) или u1… / zs1… (mainnet)" autocomplete="off" spellcheck="false">
  <div class="row">
   <div><label for="amount">Сумма <small>(до 8 знаков)</small></label><input id="amount" placeholder="0.125" inputmode="decimal" autocomplete="off"></div>
   <div><label for="label">Название <small>(label)</small></label><input id="label" placeholder="Кафе «Нур»" autocomplete="off"></div>
  </div>
  <label for="message">Сообщение <small>(message)</small></label>
  <input id="message" placeholder="Заказ №42" autocomplete="off">
  <label for="memo">Memo <small>(только shielded-адреса, до 512 байт)</small></label>
  <textarea id="memo" rows="2" placeholder="order 42"></textarea>
  <div id="err"></div>
  <div class="examples"><button type="button" id="demo">Демо-данные</button><button type="button" id="clear">Очистить</button></div>
 </div>

 <div class="card">
  <h2>Результат</h2>
  <div id="empty" class="empty"><div class="big">▦</div>Здесь появятся ссылка и QR-код</div>
  <div id="out">
   <div class="badges" id="badges"></div>
   <div class="amount" id="amt"></div>
   <p class="sub" id="who"></p>
   <div class="qrbox" id="qr"></div>
   <div class="uri mono" id="uri"></div>
   <div class="actions">
    <button class="primary" id="copy" type="button">Копировать ссылку</button>
    <button id="dl" type="button">Скачать QR (.svg)</button>
    <a class="btn" id="open" href="#">Открыть в кошельке</a>
   </div>
  </div>
 </div>
</div>

<footer><span><b>zip321-gen</b> · Developer Tools &amp; Infrastructure</span><span>Спецификация: ZIP 321 · работает локально на 127.0.0.1</span></footer>
</div>
<script>
const ids=["address","amount","label","message","memo"];
const $=id=>document.getElementById(id);
let timer, lastSvg="";
const badge=(cls,t)=>`<span class="badge ${cls}">${t}</span>`;
function esc(s){return s.replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]))}
function show(on){$("out").style.display=on?"block":"none";$("empty").style.display=on?"none":"block"}
async function update(){
  const q=new URLSearchParams();
  ids.forEach(i=>{const v=$(i).value.trim(); if(v) q.set(i,v)});
  $("err").textContent="";
  if(!q.get("address")){show(false);return}
  try{
    const r=await fetch("/api/build?"+q); const d=await r.json();
    if(!r.ok){show(false);$("err").textContent=d.error;return}
    lastSvg=d.svg; $("qr").innerHTML=d.svg; $("uri").textContent=d.uri; $("open").href=d.uri;
    const unit=d.network==="testnet"?"TAZ":"ZEC";
    $("amt").innerHTML=d.amount?esc(d.amount)+"<span>"+unit+"</span>":'<span style="margin:0">сумма не указана</span>';
    const kinds={unified:"Unified",sapling:"Sapling",transparent:"Transparent"};
    $("who").textContent=[d.label,d.message].filter(Boolean).join(" · ")||"Получатель: "+d.address.slice(0,14)+"…"+d.address.slice(-6);
    let b=badge(d.network==="testnet"?"test":"main",d.network==="testnet"?"TESTNET":"MAINNET")+badge("",kinds[d.kind]||"");
    if(d.checksum===true) b+=badge("ok","✓ контрольная сумма адреса верна");
    else if(d.checksum===false) b+=badge("warn","⚠ контрольная сумма не сходится — проверь адрес");
    if(d.memo) b+=badge("","memo");
    if($("address").value.trim()===window.demoAddr) b+=badge("warn","демо-адрес, не настоящий");
    $("badges").innerHTML=b; show(true);
  }catch(e){$("err").textContent="Сервер не отвечает: "+e}
}
ids.forEach(i=>$(i).addEventListener("input",()=>{clearTimeout(timer);timer=setTimeout(update,180)}));
$("copy").onclick=async()=>{try{await navigator.clipboard.writeText($("uri").textContent);$("copy").textContent="Скопировано ✓"}catch(e){$("copy").textContent="Выдели и скопируй вручную"}
  setTimeout(()=>$("copy").textContent="Копировать ссылку",1600)};
$("dl").onclick=()=>{const a=document.createElement("a");
  a.href=URL.createObjectURL(new Blob([lastSvg],{type:"image/svg+xml"}));a.download="zcash-pay-qr.svg";a.click();URL.revokeObjectURL(a.href)};
$("demo").onclick=async()=>{const r=await fetch("/api/demo");window.demoAddr=(await r.json()).address;$("address").value=window.demoAddr;$("amount").value="0.125";$("label").value="Кафе «Нур»";
  $("message").value="Заказ №42";$("memo").value="order 42";update()};
$("clear").onclick=()=>{ids.forEach(i=>$(i).value="");update()};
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
    addr = p.address
    kind = ("transparent" if zip321.is_transparent(addr)
            else "unified" if addr.startswith(("u1", "utest1")) else "sapling")
    return {
        "uri": uri, "svg": svg, "address": addr, "amount": p.amount,
        "label": p.label, "message": p.message, "memo": bool(p.memo),
        "network": zip321.detect_network(addr), "kind": kind,
        "checksum": zip321.verify_checksum(addr),
    }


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
        elif url.path == "/api/demo":
            self._send(200, json.dumps({"address": zip321.make_demo_address()}).encode(),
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
