"""Terminal 24/7 - versao WEB de TESTE (beta). Nao altera servidor nem banco reais.
Produtos: leitura do servidor (opcional). Venda, PIX R$0 e estoque: 100% locais."""
import io, json, os, sys, threading, time, uuid
from urllib.parse import quote
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import qrcode
import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT.parent / ".env")
API = os.getenv("API_URL", "").rstrip("/")
TID = os.getenv("BETA_TERMINAL_ID", "").strip()
TOKEN = os.getenv("BETA_TERMINAL_TOKEN", "").strip()
PORT = int(os.getenv("BETA_PORT", "8090"))
WA_TOKEN = os.getenv("WHATSAPP_CLOUD_TOKEN", "").strip()
WA_PHONE_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
CMB_PHONE = "".join(c for c in os.getenv("CALLMEBOT_PHONE", "") if c.isdigit())
CMB_KEY = os.getenv("CALLMEBOT_APIKEY", "").strip()
CMB_BASE = os.getenv("CALLMEBOT_API_BASE", "https://api.callmebot.com/whatsapp.php")
WA_BASE = os.getenv("WHATSAPP_API_BASE", "https://graph.facebook.com/v21.0").rstrip("/")
PUBLIC = os.getenv("BETA_PUBLIC_URL", "").rstrip("/")
STATE = ROOT.parent / "data" / "beta_state.json"
EXPIRE = 300
LOCK = threading.Lock()
PAY, ST = {}, {"products": [], "stock": {}, "sales": [], "source": "demo"}

DEMO = [("Agua 500ml", 3.5, 20), ("Refrigerante Lata", 5.9, 15), ("Chocolate Barra", 6.5, 12),
        ("Salgadinho", 7.0, 10), ("Suco Caixinha", 4.5, 18), ("Barra de Cereal", 3.9, 25)]


def save():
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(ST, ensure_ascii=False), encoding="utf-8")


def fetch_products():
    if API and TID and TOKEN:
        try:
            r = requests.get(f"{API}/produtos/sync", params={"uuidTerminal": TID}, timeout=15,
                             headers={"X-Terminal-Token": TOKEN, "X-Terminal-Id": TID,
                                      "ngrok-skip-browser-warning": "1"})
            r.raise_for_status()
            out = []
            for c in r.json().get("changes", []):
                p = c.get("produto")
                if c.get("operation") == "UPSERT" and p and p.get("id") and p.get("nome") is not None:
                    out.append({"id": str(p["id"]), "nome": p["nome"], "preco": float(p.get("preco") or 0),
                                "qtd": int(p.get("quantidade") or 0), "categoria": p.get("categoria") or ""})
            if out:
                return out, "servidor"
            print("[BETA] servidor sem produtos; usando demo")
        except Exception as e:
            print("[BETA] falha ao ler produtos do servidor:", e.__class__.__name__, "- usando demo")
    return [{"id": f"demo{i}", "nome": n, "preco": p, "qtd": q, "categoria": "Demo"}
            for i, (n, p, q) in enumerate(DEMO)], "demo"


def reset_products():
    items, src = fetch_products()
    ST.update(products=items, stock={p["id"]: p["qtd"] for p in items}, source=src)
    save()


def view(p):
    if p["status"] == "PENDING" and time.time() - p["created"] > EXPIRE:
        p["status"] = "EXPIRED"
    return p


METHODS = {"PIX", "DEBITO", "CREDITO"}


def checkout(items, method="PIX"):
    lines, total = [], 0
    byid = {p["id"]: p for p in ST["products"]}
    for it in items:
        p, q = byid.get(str(it.get("id"))), int(it.get("qty", 0))
        if not p or q <= 0:
            raise ValueError("Item invalido")
        if ST["stock"].get(p["id"], 0) < q:
            raise ValueError(f"Estoque insuficiente: {p['nome']}")
        lines.append({"id": p["id"], "nome": p["nome"], "preco": p["preco"], "qty": q})
        total += round(p["preco"] * 100) * q
    if not lines:
        raise ValueError("Carrinho vazio")
    pid = uuid.uuid4().hex
    method = str(method or "PIX").upper()
    if method not in METHODS:
        raise ValueError("Forma de pagamento invalida")
    PAY[pid] = {"id": pid, "method": method, "items": lines, "total": total / 100, "charged": 0.0,
                "status": "PENDING", "created": time.time(), "reason": ""}
    return PAY[pid]


def decide(pid, ok):
    p = PAY.get(pid)
    if not p:
        return None
    view(p)
    if p["status"] != "PENDING":
        return p
    if not ok:
        p["status"] = "REFUSED"
        return p
    for it in p["items"]:
        if ST["stock"].get(it["id"], 0) < it["qty"]:
            p["status"], p["reason"] = "FAILED", f"Estoque insuficiente: {it['nome']}"
            return p
    for it in p["items"]:
        ST["stock"][it["id"]] -= it["qty"]
    p["status"] = "APPROVED"
    ST["sales"].append({"id": pid, "total": p["total"], "items": p["items"], "at": time.time()})
    save()
    return p


def norm_phone(value):
    d = "".join(c for c in str(value or "") if c.isdigit())
    if len(d) in (10, 11):
        d = "55" + d
    if not d.startswith("55") or len(d) not in (12, 13):
        raise ValueError("Digite um numero de WhatsApp valido.")
    return d


def receipt_text(p):
    fm = lambda v: "R$ " + f"{v:.2f}".replace(".", ",")
    metodo = {"PIX": "PIX", "DEBITO": "Cartao de debito", "CREDITO": "Cartao de credito"}[p["method"]]
    linhas = "\n".join(f"{i['qty']}x {i['nome']} - {fm(i['preco'] * i['qty'])}" for i in p["items"])
    return (f"*24/7 - COMPROVANTE DE TESTE*\n_Comprovante FICTICIO de ambiente de teste. Nenhuma cobranca real._\n\n"
            f"Compra #{p['id'][:8].upper()} em {time.strftime('%d/%m/%Y %H:%M', time.localtime(p['created']))}\n\n"
            f"{linhas}\n\nTotal da compra: {fm(p['total'])}\nForma de pagamento: {metodo}\n"
            f"Valor cobrado no teste: {fm(p['charged'])}\nStatus: PAGAMENTO APROVADO")


def send_receipt(pid, phone):
    to = norm_phone(phone)
    with LOCK:
        p = PAY.get(pid)
        if not p:
            raise ValueError("Pagamento nao encontrado")
        if p["status"] != "APPROVED":
            raise ValueError("O pagamento ainda nao foi aprovado")
        if p.get("receipt") == "ENVIADO":
            return {"status": "JA_ENVIADO"}
        text = receipt_text(p)
    if CMB_KEY and CMB_PHONE and to == norm_phone(CMB_PHONE):
        try:
            r = requests.get(CMB_BASE, timeout=20,
                             params={"phone": "+" + to, "text": text, "apikey": CMB_KEY})
        except requests.RequestException:
            raise ValueError("Falha de comunicacao com o servico de envio")
        if r.status_code != 200:
            raise ValueError(f"O servico de envio recusou a mensagem (HTTP {r.status_code})")
        res = {"status": "ENVIADO"}
    elif WA_TOKEN and WA_PHONE_ID:
        try:
            r = requests.post(f"{WA_BASE}/{WA_PHONE_ID}/messages", timeout=15,
                              headers={"Authorization": f"Bearer {WA_TOKEN}"},
                              json={"messaging_product": "whatsapp", "to": to, "type": "text", "text": {"body": text}})
        except requests.RequestException:
            raise ValueError("Falha de comunicacao com o WhatsApp")
        if r.status_code >= 300:
            raise ValueError(f"O WhatsApp recusou o envio (HTTP {r.status_code})")
        res = {"status": "ENVIADO"}
    else:
        res = {"status": "LINK", "url": f"https://wa.me/{to}?text={quote(text)}"}
    if res["status"] == "ENVIADO":
        with LOCK:
            p["receipt"] = "ENVIADO"
    return res


PAY_PAGE = (ROOT / "static" / "pay.html").read_text(encoding="utf-8") if (ROOT / "static" / "pay.html").exists() else ""


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else (json.dumps(body, ensure_ascii=False) if ctype == "application/json" else body).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if "text" in ctype or "json" in ctype else ""))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def base(self):
        if PUBLIC:
            return PUBLIC
        proto = self.headers.get("X-Forwarded-Proto", "http")
        return f"{proto}://{self.headers.get('X-Forwarded-Host') or self.headers.get('Host')}"

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}") if n else {}

    def do_GET(self):
        path = self.path.split("?")[0]
        with LOCK:
            if path == "/":
                return self.send(200, (ROOT / "static" / "index.html").read_text(encoding="utf-8"), "text/html")
            if path == "/logo.png":
                return self.send(200, (ROOT / "static" / "logo.png").read_bytes(), "image/png")
            if path == "/api/products":
                return self.send(200, {"source": ST["source"], "products": [
                    {**p, "estoque": ST["stock"].get(p["id"], 0)} for p in ST["products"]]})
            if path.startswith("/api/payment/"):
                p = PAY.get(path.rsplit("/", 1)[1])
                return self.send(200, view(p)) if p else self.send(404, {"error": "nao encontrado"})
            if path.startswith("/qr/"):
                pid = path.split("/")[2].removesuffix(".png")
                img = qrcode.make(f"{self.base()}/pay/{pid}")
                buf = io.BytesIO(); img.save(buf, "PNG")
                return self.send(200, buf.getvalue(), "image/png")
            if path.startswith("/pay/"):
                return self.send(200, PAY_PAGE, "text/html")
        self.send(404, {"error": "rota inexistente"})

    def do_POST(self):
        path = self.path.split("?")[0]
        try:
            data = self.body()
            seg = path.strip("/").split("/")
            if len(seg) == 4 and seg[:2] == ["api", "payment"] and seg[3] == "receipt":
                return self.send(200, send_receipt(seg[2], data.get("phone")))
            with LOCK:
                if path == "/api/checkout":
                    return self.send(200, checkout(data.get("items", []), data.get("method")))
                if path == "/api/reset":
                    PAY.clear(); ST["sales"].clear(); reset_products()
                    return self.send(200, {"ok": True, "source": ST["source"]})
                parts = path.strip("/").split("/")
                if len(parts) == 4 and parts[:2] == ["api", "payment"] and parts[3] in ("approve", "reject"):
                    p = decide(parts[2], parts[3] == "approve")
                    return self.send(200, p) if p else self.send(404, {"error": "nao encontrado"})
        except ValueError as e:
            return self.send(409, {"error": str(e)})
        except Exception as e:
            return self.send(400, {"error": e.__class__.__name__})
        self.send(404, {"error": "rota inexistente"})


if __name__ == "__main__":
    reset_products()
    print(f"[BETA] produtos: {len(ST['products'])} (fonte: {ST['source']})")
    print(f"[BETA] Abra http://localhost:{PORT}  |  ngrok: ngrok http {PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
