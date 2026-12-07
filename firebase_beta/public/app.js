// "Servidor" do terminal beta rodando no navegador: mesmas rotas /api/... da versao Python,
// guardando estoque e pagamentos no Firestore (ou no localStorage no modo local).
import { FIREBASE_CONFIG } from "/config.js";

const useFb = !!(FIREBASE_CONFIG && FIREBASE_CONFIG.apiKey && FIREBASE_CONFIG.projectId);
const EXPIRE = 300000, METHODS = ["PIX", "DEBITO", "CREDITO"];
const DEMO = [["Água 500ml", 3.5, 20], ["Refrigerante Lata", 5.9, 15], ["Chocolate Barra", 6.5, 12],
  ["Salgadinho", 7.0, 10], ["Suco Caixinha", 4.5, 18], ["Barra de Cereal", 3.9, 25]];
const demoDocs = () => DEMO.map(([nome, preco, q], i) => ({ id: "demo" + i, nome, preco, estoque: q, estoqueInicial: q, categoria: "Demo" }));
const rid = () => (crypto.randomUUID ? crypto.randomUUID() : Math.random().toString(16).slice(2) + Date.now().toString(16)).replace(/-/g, "");
const withTimeout = (p, ms = 10000) => Promise.race([p, new Promise((_, rej) => setTimeout(() => rej(new Error("tempo esgotado")), ms))]);
// Ignora produtos com cadastro invalido (sem nome/preco numerico) para nao derrubar a vitrine inteira.
function clean(list) {
  return (list || []).filter(p => p && typeof p.nome === "string" && p.nome.trim() && p.preco !== null && p.preco !== "" && Number.isFinite(Number(p.preco)) && Number(p.preco) >= 0)
    .map(p => ({ ...p, preco: Number(p.preco), estoque: Math.max(0, Math.floor(Number(p.estoque)) || 0) }));
}
const byName = (a, b) => a.nome.localeCompare(b.nome, "pt-BR");

// Regra unica de decisao (igual ao servidor Python): so decide se PENDENTE.
function decideLogic(p, stock, ok) {
  if (p.status !== "PENDING") return null;
  if (Date.now() - p.created > EXPIRE) return { status: "EXPIRED", reason: "" };
  if (!ok) return { status: "REFUSED", reason: "" };
  for (const it of p.items) if ((stock[it.id] ?? 0) < it.qty) return { status: "FAILED", reason: "Estoque insuficiente: " + it.nome };
  return { status: "APPROVED", reason: "", dec: true };
}
const view = p => (p && p.status === "PENDING" && Date.now() - p.created > EXPIRE ? { ...p, status: "EXPIRED" } : p);

// ---------- modo local (localStorage; funciona entre abas do mesmo navegador) ----------
const L = { get(k, d) { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } }, set(k, v) { localStorage.setItem(k, JSON.stringify(v)); } };
const local = {
  async products() { let p = L.get("b_prod", null); if (!p) { p = demoDocs(); L.set("b_prod", p); } return p; },
  async getPayment(id) { return L.get("b_pay", {})[id] || null; },
  async createPayment(pay) { const m = L.get("b_pay", {}); m[pay.id] = pay; L.set("b_pay", m); },
  async decide(id, ok) {
    const m = L.get("b_pay", {}), p = m[id]; if (!p) return null;
    const prods = await this.products(), stock = Object.fromEntries(prods.map(x => [x.id, x.estoque]));
    const d = decideLogic(p, stock, ok); if (!d) return p;
    if (d.dec) { p.items.forEach(it => { prods.find(x => x.id === it.id).estoque -= it.qty; }); L.set("b_prod", prods); }
    Object.assign(p, { status: d.status, reason: d.reason }); L.set("b_pay", m); return p;
  },
  async reset() { L.set("b_prod", demoDocs()); L.set("b_pay", {}); }
};

// ---------- Firestore ----------
const SDK = "https://www.gstatic.com/firebasejs/11.0.2/";
let F, prodReady, prodCache; const payC = {};
async function fb() {
  if (F) return F;
  const [a, s] = await withTimeout(Promise.all([import(SDK + "firebase-app.js"), import(SDK + "firebase-firestore.js")]));
  F = { s, db: s.getFirestore(a.initializeApp(FIREBASE_CONFIG)) }; return F;
}
async function seed() {
  const { s, db } = await fb(), b = s.writeBatch(db);
  demoDocs().forEach(({ id, ...d }) => b.set(s.doc(db, "products", id), d)); await b.commit();
}
const firestore = {
  async products() {
    const { s, db } = await fb();
    if (!prodReady) prodReady = new Promise(res => {
      s.onSnapshot(s.collection(db, "products"), snap => {
        if (snap.empty) { seed(); return; }
        prodCache = snap.docs.map(d => ({ id: d.id, ...d.data() })).sort(byName); res();
      }, () => { prodCache = prodCache || []; res(); });
    });
    await withTimeout(prodReady); return prodCache;
  },
  async getPayment(id) {
    const { s, db } = await fb();
    if (!payC[id]) payC[id] = { ready: new Promise(res => {
      s.onSnapshot(s.doc(db, "payments", id), snap => { payC[id].v = snap.exists() ? { id, ...snap.data() } : null; res(); },
        () => { payC[id].v = null; res(); });
    }) };
    await withTimeout(payC[id].ready); return payC[id].v;
  },
  async createPayment(pay) { const { s, db } = await fb(); const { id, ...d } = pay; await s.setDoc(s.doc(db, "payments", id), d); },
  async decide(id, ok) {
    const { s, db } = await fb(); let out = null;
    await s.runTransaction(db, async tx => {
      const pr = s.doc(db, "payments", id), ps = await tx.get(pr);
      if (!ps.exists()) { out = null; return; }
      const p = { id, ...ps.data() };
      if (p.status !== "PENDING") { out = p; return; }
      const refs = p.items.map(i => s.doc(db, "products", i.id)), snaps = await Promise.all(refs.map(r => tx.get(r))), stock = {};
      snaps.forEach((x, i) => { stock[p.items[i].id] = x.exists() ? x.data().estoque : 0; });
      const d = decideLogic(p, stock, ok), up = { status: d.status, reason: d.reason };
      if (d.dec) p.items.forEach((it, i) => tx.update(refs[i], { estoque: stock[it.id] - it.qty }));
      tx.update(pr, up); out = { ...p, ...up };
    });
    return out;
  },
  async reset() {
    const { s, db } = await fb(), snap = await s.getDocs(s.collection(db, "products")), b = s.writeBatch(db);
    snap.docs.forEach(d => b.update(d.ref || s.doc(db, "products", d.id), { estoque: d.data().estoqueInicial ?? 0 })); await b.commit();
  }
};
const A = useFb ? firestore : local;

// ---------- comprovante fictício (abre o WhatsApp com a mensagem pronta) ----------
const fm = v => "R$ " + v.toFixed(2).replace(".", ",");
function receiptText(p) {
  const m = { PIX: "PIX", DEBITO: "Cartao de debito", CREDITO: "Cartao de credito" }[p.method];
  return `*24/7 - COMPROVANTE DE TESTE*\n_Comprovante FICTICIO de ambiente de teste. Nenhuma cobranca real._\n\n` +
    `Compra #${p.id.slice(0, 8).toUpperCase()} em ${new Date(p.created).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })}\n\n` +
    p.items.map(i => `${i.qty}x ${i.nome} - ${fm(i.preco * i.qty)}`).join("\n") +
    `\n\nTotal da compra: ${fm(p.total)}\nForma de pagamento: ${m}\nValor cobrado no teste: ${fm(p.charged)}\nStatus: PAGAMENTO APROVADO`;
}
function normPhone(v) {
  let d = String(v || "").replace(/\D/g, "");
  if (d.length === 10 || d.length === 11) d = "55" + d;
  if (!d.startsWith("55") || (d.length !== 12 && d.length !== 13)) throw new Error("Digite um numero de WhatsApp valido.");
  return d;
}

// ---------- rotas (mesmo contrato da versao Python) ----------
export async function api(url, body) {
  const path = url.split("?")[0], seg = path.split("/").filter(Boolean);
  if (path === "/api/products") {
    const ps = clean(await A.products());
    return { source: useFb ? "firebase" : "local", products: ps.map(p => ({ ...p, qtd: p.estoqueInicial ?? p.estoque })) };
  }
  if (path === "/api/checkout") {
    const prods = clean(await A.products()), byId = Object.fromEntries(prods.map(p => [p.id, p])), lines = []; let cents = 0;
    const method = String((body && body.method) || "PIX").toUpperCase();
    if (!METHODS.includes(method)) throw new Error("Forma de pagamento invalida");
    for (const it of (body && body.items) || []) {
      const p = byId[String(it.id)], q = parseInt(it.qty, 10);
      if (!p || !(q > 0)) throw new Error("Item invalido");
      if (p.estoque < q) throw new Error("Estoque insuficiente: " + p.nome);
      lines.push({ id: p.id, nome: p.nome, preco: p.preco, qty: q }); cents += Math.round(p.preco * 100) * q;
    }
    if (!lines.length) throw new Error("Carrinho vazio");
    const pay = { id: rid(), method, items: lines, total: cents / 100, charged: 0, status: "PENDING", created: Date.now(), reason: "" };
    await A.createPayment(pay); return pay;
  }
  if (path === "/api/reset") { await A.reset(); return { ok: true, source: useFb ? "firebase" : "local" }; }
  if (seg[0] === "api" && seg[1] === "payment" && seg[2]) {
    const id = seg[2], act = seg[3];
    if (!act) { const p = await A.getPayment(id); if (!p) throw new Error("nao encontrado"); return view(p); }
    if (act === "approve" || act === "reject") { const p = await A.decide(id, act === "approve"); if (!p) throw new Error("nao encontrado"); return view(p); }
    if (act === "receipt") {
      const to = normPhone(body && body.phone), p = await A.getPayment(id);
      if (!p) throw new Error("Pagamento nao encontrado");
      if (p.status !== "APPROVED") throw new Error("O pagamento ainda nao foi aprovado");
      return { status: "LINK", url: `https://wa.me/${to}?text=${encodeURIComponent(receiptText(p))}` };
    }
  }
  throw new Error("rota inexistente");
}

export function qrImg(text) {
  try {
    const q = window.qrcode(0, "M"); q.addData(text); q.make();
    return `<img src="${q.createDataURL(6, 0)}" alt="QR Code" style="image-rendering:pixelated">`;
  } catch (e) {
    return `<div style="width:240px;max-width:70vw;padding:16px;color:#17324D;font-weight:700;text-align:center">QR Code indisponível no momento. Use o link abaixo para pagar.</div>`;
  }
}
