# Mentoria Prática 02 — Do Estado ao Fluxo: Integrando Bitcoin Core com RPC, ZMQ e VPS

**Programa Core Craft**

por Rafael Santos

Atualizado em: 19/01/2026 ∙ 30 min leitura

**O que vamos construir**

Um painel web que exibe, lado a lado:

- **Fluxo (ZMQ):** eventos recém-chegados
    - novos blocos (`hashblock`)
    - novas txs vistas na mempool (`hashtx`)
- **Estado (RPC):** fotografia confirmada do node
    - `getbestblockhash`, `getblockchaininfo`
    - `getmempoolinfo`
- **Comparação explícita:** evento **≠** confirmação

    (ex.: último bloco visto via ZMQ pode divergir do best block via RPC por latência/reorg/timing)


---

**Arquitetura**

```
Bitcoin Core
 ├─ RPC (foto do estado)
 └─ ZMQ (fluxo de eventos)
        ↓
Backend Python
 ├─ ingestão ZMQ (threads)
 ├─ estado derivado em RAM (ring buffers)
 ├─ RPC sob demanda
 └─ API HTTP
        ↓
Frontend (bonito)
 └─ consome apenasa API HTTP
```

> Regra: Frontend nunca fala com Bitcoin Core. Só com o backend.
>

---

### PARTE 1 — Tudo local

**1) Configurar o Bitcoin Core (RPC + ZMQ)**

No `bitcoin.conf` (regtest ou signet; recomendo signet para “vida real” e regtest para controle total):

```
signet=1
fallbackfee=0.0001

[signet]
port=58445
rpcbind=127.0.0.1
rpcallowip=127.0.0.1
rpcport=58443
rpcuser=teste
rpcpassword=teste

zmqpubhashtx=tcp://127.0.0.1:58331
zmqpubhashblock=tcp://127.0.0.1:58334
```

Reinicie o node e teste RPC:

```bash
bitcoin-cli -datadir="." getblockchaininfo
```

---

**2) Estrutura do projeto**

```
corecraft-aula2/
  backend/
    app.py
    requirements.txt
  frontend/
    index.html
    styles.css
    app.js
```

**3) Backend (arquivo completo)**

**`backend/requirements.txt`**

```
Flask==3.0.3
gunicorn==22.0.0
pyzmq==26.0.3
requests==2.32.3
```

**`backend/app.py`**

```python
import os
import time
import threading
from dataclasses import dataclass, asdict
from collections import deque

import zmq
import requests
from flask import Flask, jsonify, send_from_directory

# ----------------------------
# Config (env vars)
# ----------------------------
BITCOIN_RPC_URL = os.getenv("BITCOIN_RPC_URL", "http://127.0.0.1:8332")
BITCOIN_RPC_USER = os.getenv("BITCOIN_RPC_USER", "corecraft")
BITCOIN_RPC_PASS = os.getenv("BITCOIN_RPC_PASS", "corecraft_pass_forte")

ZMQ_HASHBLOCK = os.getenv("ZMQ_HASHBLOCK", "tcp://127.0.0.1:28332")
ZMQ_HASHTX = os.getenv("ZMQ_HASHTX", "tcp://127.0.0.1:28333")

MAX_BLOCK_EVENTS = int(os.getenv("MAX_BLOCK_EVENTS", "25"))
MAX_TX_EVENTS = int(os.getenv("MAX_TX_EVENTS", "60"))

# ----------------------------
# Estado derivado em RAM
# ----------------------------
@dataclass
class Event:
    topic: str
    value: str
    ts: float

class InMemoryState:
    def __init__(self):
        self.lock = threading.Lock()
        self.blocks = deque(maxlen=MAX_BLOCK_EVENTS)
        self.txs = deque(maxlen=MAX_TX_EVENTS)
        self.count_blocks = 0
        self.count_txs = 0
        self.last_zmq_ts = None
        self.last_seen_blockhash = None
        self.last_seen_block_ts = None

STATE = InMemoryState()

# ----------------------------
# RPC helper
# ----------------------------
_rpc_id = 0
def rpc_call(method: str, params=None):
    global _rpc_id
    _rpc_id += 1
    payload = {
        "jsonrpc": "1.0",
        "id": _rpc_id,
        "method": method,
        "params": params or []
    }
    r = requests.post(
        BITCOIN_RPC_URL,
        auth=(BITCOIN_RPC_USER, BITCOIN_RPC_PASS),
        json=payload,
        timeout=6
    )
    r.raise_for_status()
    j = r.json()
    if j.get("error"):
        raise RuntimeError(j["error"])
    return j["result"]

# ----------------------------
# ZMQ ingestão (threads)
# ----------------------------
def _zmq_subscribe(topic: str, endpoint: str):
    ctx = zmq.Context.instance()
    sock = ctx.socket(zmq.SUB)
    sock.connect(endpoint)
    sock.setsockopt(zmq.SUBSCRIBE, topic.encode("utf-8"))

    while True:
        try:
            frames = sock.recv_multipart()
            # frames tipicamente: [topic, body, sequence]
            topic_b = frames[0]
            body = frames[1]

            topic_s = topic_b.decode("utf-8", errors="replace")
            value_hex = body.hex()
            now = time.time()

            ev = Event(topic=topic_s, value=value_hex, ts=now)

            with STATE.lock:
                STATE.last_zmq_ts = now

                if topic_s == "hashblock":
                    STATE.blocks.appendleft(ev)
                    STATE.count_blocks += 1
                    STATE.last_seen_blockhash = value_hex
                    STATE.last_seen_block_ts = now
                elif topic_s == "hashtx":
                    STATE.txs.appendleft(ev)
                    STATE.count_txs += 1

        except Exception:
            # Mantém resiliente para mentoria (em prod: logging de verdade)
            time.sleep(0.2)

def start_zmq_threads():
    t1 = threading.Thread(target=_zmq_subscribe, args=("hashblock", ZMQ_HASHBLOCK), daemon=True)
    t2 = threading.Thread(target=_zmq_subscribe, args=("hashtx", ZMQ_HASHTX), daemon=True)
    t1.start()
    t2.start()

# ----------------------------
# Flask (serve frontend e API)
# ----------------------------
app = Flask(__name__, static_folder="../frontend", static_url_path="")

@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")

@app.get("/styles.css")
def styles():
    return send_from_directory(app.static_folder, "styles.css")

@app.get("/app.js")
def js():
    return send_from_directory(app.static_folder, "app.js")

@app.get("/api/health")
def health():
    rpc_ok = False
    rpc_err = None
    try:
        rpc_call("getblockchaininfo")
        rpc_ok = True
    except Exception as e:
        rpc_err = str(e)

    with STATE.lock:
        last_zmq_ts = STATE.last_zmq_ts

    now = time.time()
    zmq_age_s = None if last_zmq_ts is None else round(now - last_zmq_ts, 3)

    return jsonify({
        "ok": True,
        "rpc_ok": rpc_ok,
        "rpc_error": rpc_err,
        "zmq_last_event_age_s": zmq_age_s,
        "server_time": now
    })

@app.get("/api/state")
def state():
    # Foto via RPC
    rpc_error = None
    bestblockhash = None
    chaininfo = None
    mempoolinfo = None

    try:
        bestblockhash = rpc_call("getbestblockhash")
        chaininfo = rpc_call("getblockchaininfo")
        mempoolinfo = rpc_call("getmempoolinfo")
    except Exception as e:
        rpc_error = str(e)

    # Fluxo via ZMQ
    with STATE.lock:
        blocks = [asdict(ev) for ev in list(STATE.blocks)]
        txs = [asdict(ev) for ev in list(STATE.txs)]
        count_blocks = STATE.count_blocks
        count_txs = STATE.count_txs
        last_seen_blockhash = STATE.last_seen_blockhash
        last_seen_block_ts = STATE.last_seen_block_ts

    divergence = None
    if bestblockhash and last_seen_blockhash:
        divergence = (bestblockhash != last_seen_blockhash)

    return jsonify({
        "rpc": {
            "bestblockhash": bestblockhash,
            "height": chaininfo.get("blocks") if chaininfo else None,
            "chain": chaininfo.get("chain") if chaininfo else None,
            "mempool_size": mempoolinfo.get("size") if mempoolinfo else None,
            "error": rpc_error
        },
        "zmq": {
            "last_seen_blockhash": last_seen_blockhash,
            "last_seen_block_ts": last_seen_block_ts,
            "counters": {
                "block_events": count_blocks,
                "tx_events": count_txs
            },
            "blocks": blocks,
            "txs": txs
        },
        "analysis": {
            "bestblock_vs_last_seen_diverged": divergence,
            "note": "Divergência pode ser latência, reorg, out-of-order, ou timing do polling."
        },
        "server_time": time.time()
    })

def main():
    start_zmq_threads()
    port = int(os.getenv("PORT", "8000"))
    app.run(host="0.0.0.0", port=port, debug=True)

if __name__ == "__main__":
    main()
```

**4) Frontend**

**`frontend/index.html`**

```html
<!doctype html>
<html lang="pt-br">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>Core Craft • Node Activity Panel (Aula 2)</title>
  <link rel="stylesheet" href="/styles.css" />
</head>
<body>
  <div class="wrap">
    <header class="top">
      <div class="brand">
        <div class="logo">CC</div>
        <div>
          <h1>Node Activity Panel</h1>
          <p class="sub">RPC = fotografia • ZMQ = fluxo • Eventos ≠ confirmação</p>
        </div>
      </div>

      <div class="right">
        <div class="pill" id="healthPill">checando…</div>
        <button class="btn" id="btnRefresh">Atualizar</button>
      </div>
    </header>

    <section class="grid">
      <div class="card">
        <div class="cardHead">
          <h2>Estado (RPC)</h2>
          <span class="tag">request/response</span>
        </div>

        <div class="kv">
          <div class="k">chain</div>
          <div class="v" id="chain">—</div>

          <div class="k">height</div>
          <div class="v" id="height">—</div>

          <div class="k">bestblockhash</div>
          <div class="v mono" id="bestblockhash">—</div>

          <div class="k">mempool size</div>
          <div class="v" id="mempoolSize">—</div>
        </div>

        <div class="hint">
          RPC responde “qual é o estado agora?”. Serve para confirmar e decidir.
        </div>
      </div>

      <div class="card">
        <div class="cardHead">
          <h2>Fluxo (ZMQ)</h2>
          <span class="tag">event stream</span>
        </div>

        <div class="kv">
          <div class="k">último bloco visto</div>
          <div class="v mono" id="lastSeenBlock">—</div>

          <div class="k">eventos de bloco</div>
          <div class="v" id="blockCount">—</div>

          <div class="k">eventos de tx</div>
          <div class="v" id="txCount">—</div>
        </div>

        <div class="warn" id="divergenceWarn" style="display:none;">
          ⚠ RPC bestblockhash ≠ último bloco visto via ZMQ.
          Pode ser latência, reorg, eventos fora de ordem ou timing do polling.
        </div>

        <div class="hint">
          ZMQ avisa “algo aconteceu”. Não é confirmação. Não é fonte final.
        </div>
      </div>

      <div class="card span2">
        <div class="cardHead">
          <h2>Últimos blocos (eventos)</h2>
          <span class="tag">hashblock</span>
        </div>
        <div class="list" id="blockList"></div>
      </div>

      <div class="card span2">
        <div class="cardHead">
          <h2>Últimas txs vistas na mempool (eventos)</h2>
          <span class="tag">hashtx</span>
        </div>
        <div class="list" id="txList"></div>
      </div>
    </section>

    <footer class="foot">
      <div class="muted">
        O frontend não escuta ZMQ. Ele só consome a API HTTP do backend.
      </div>
      <div class="muted" id="serverTime">—</div>
    </footer>
  </div>

  <script src="/app.js"></script>
</body>
</html>
```

**`frontend/styles.css`**

```css
:root{
  --bg:#0b0f14;
  --card:#111826;
  --muted:#8aa0b5;
  --text:#e9f0f7;
  --line:rgba(255,255,255,.10);
  --line2:rgba(255,255,255,.08);
  --glow:rgba(93,214,255,.12);
  --glow2:rgba(110,243,165,.10);
  --warn:rgba(255,204,102,.22);
  --warnBg:rgba(255,204,102,.08);
}

*{box-sizing:border-box}
body{
  margin:0;
  font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Arial;
  background:
    radial-gradient(1200px 600px at 20% 10%, var(--glow), transparent 60%),
    radial-gradient(900px 500px at 90% 30%, var(--glow2), transparent 60%),
    var(--bg);
  color:var(--text);
}

.wrap{max-width:1120px;margin:0 auto;padding:28px 18px 40px}

.top{
  display:flex;justify-content:space-between;gap:16px;align-items:flex-start;
  margin-bottom:18px;
}

.brand{display:flex;gap:12px;align-items:center}
.logo{
  width:42px;height:42px;border-radius:14px;
  display:flex;align-items:center;justify-content:center;
  border:1px solid rgba(93,214,255,.22);
  background:rgba(93,214,255,.08);
  font-weight:700;
}

h1{margin:0;font-size:28px;letter-spacing:.2px}
.sub{margin:6px 0 0;color:var(--muted)}

.right{display:flex;gap:10px;align-items:center;flex-wrap:wrap;justify-content:flex-end}
.pill{
  padding:10px 12px;border-radius:999px;
  background:rgba(255,255,255,.06);
  border:1px solid var(--line);
  color:var(--muted);
  font-size:13px;
}

.btn{
  border:1px solid rgba(93,214,255,.25);
  background:rgba(93,214,255,.10);
  color:var(--text);
  padding:10px 12px;border-radius:12px;
  cursor:pointer;
}
.btn:hover{background:rgba(93,214,255,.16)}

.grid{
  display:grid;
  grid-template-columns:1fr 1fr;
  gap:14px;
}

.card{
  background:rgba(17,24,38,.78);
  border:1px solid var(--line);
  border-radius:18px;
  padding:14px 14px 12px;
  box-shadow: 0 10px 30px rgba(0,0,0,.25);
}

.cardHead{
  display:flex;align-items:center;justify-content:space-between;gap:10px;
  margin-bottom:12px;
}
.card h2{margin:0;font-size:15px;color:#d7e6f4}

.tag{
  font-size:12px;
  color:rgba(233,240,247,.9);
  background:rgba(255,255,255,.05);
  border:1px solid var(--line2);
  padding:4px 10px;border-radius:999px;
}

.span2{grid-column: span 2;}

.kv{
  display:grid;
  grid-template-columns: 180px 1fr;
  gap:8px 12px;
  align-items:center;
}

.k{color:var(--muted);font-size:13px}
.v{font-size:14px}
.mono{font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; font-size:13px}

.list{
  display:flex;flex-direction:column;gap:8px;
  max-height:280px;overflow:auto;padding-right:4px;
}

.item{
  padding:10px 10px;
  border-radius:14px;
  background:rgba(255,255,255,.05);
  border:1px solid var(--line2);
  display:flex;justify-content:space-between;gap:12px;
}

.badge{
  color:rgba(233,240,247,.9);
  background:rgba(93,214,255,.08);
  border:1px solid rgba(93,214,255,.20);
  padding:4px 10px;border-radius:999px;font-size:12px;
  white-space:nowrap;
}

.warn{
  margin-top:12px;
  padding:10px 10px;
  border-radius:14px;
  background:var(--warnBg);
  border:1px solid var(--warn);
  color:rgba(255,240,210,.92);
  font-size:13px;
  line-height:1.35;
}

.hint{
  margin-top:12px;
  color:var(--muted);
  font-size:13px;
  line-height:1.35;
}

.foot{
  display:flex;justify-content:space-between;align-items:center;
  margin-top:14px;gap:10px;flex-wrap:wrap;
}

.muted{color:var(--muted);font-size:13px}

@media (max-width: 860px){
  .grid{grid-template-columns:1fr}
  .span2{grid-column: span 1;}
  .kv{grid-template-columns: 140px 1fr;}
}
```

**`frontend/app.js`**

```jsx
async function getJSON(url){
  const r = await fetch(url, { cache: "no-store" });
  if(!r.ok) throw new Error(`HTTP ${r.status}`);
  return await r.json();
}

function shortHex(h){
  if(!h) return "—";
  if(h.length <= 20) return h;
  return h.slice(0,10) + "…" + h.slice(-10);
}

function tsToLocal(ts){
  if(!ts) return "—";
  const d = new Date(ts * 1000);
  return d.toLocaleString();
}

function renderList(el, items, label){
  el.innerHTML = "";
  if(!items || items.length === 0){
    el.innerHTML = `<div class="muted">Nenhum evento ainda. (Em signet/mainnet isso aparece naturalmente; em regtest, gere blocos/txs.)</div>`;
    return;
  }
  for(const it of items){
    const row = document.createElement("div");
    row.className = "item";
    row.innerHTML = `
      <div class="mono">${shortHex(it.value)}</div>
      <div class="badge">${label} • ${tsToLocal(it.ts)}</div>
    `;
    el.appendChild(row);
  }
}

async function refresh(){
  const [health, state] = await Promise.all([
    getJSON("/api/health"),
    getJSON("/api/state")
  ]);

  const pill = document.getElementById("healthPill");
  if(health.rpc_ok){
    const age = (health.zmq_last_event_age_s === null || health.zmq_last_event_age_s === undefined)
      ? "—"
      : `${health.zmq_last_event_age_s}s`;
    pill.textContent = `RPC ok • ZMQ age: ${age}`;
    pill.style.borderColor = "rgba(110,243,165,.28)";
  } else {
    pill.textContent = `RPC falhou • ${String(health.rpc_error || "").slice(0,80)}`;
    pill.style.borderColor = "rgba(255,107,107,.35)";
  }

  const rpc = state.rpc || {};
  document.getElementById("chain").textContent = rpc.chain ?? "—";
  document.getElementById("height").textContent = rpc.height ?? "—";
  document.getElementById("bestblockhash").textContent = rpc.bestblockhash ?? "—";
  document.getElementById("mempoolSize").textContent = rpc.mempool_size ?? "—";

  const zmq = state.zmq || {};
  document.getElementById("lastSeenBlock").textContent = zmq.last_seen_blockhash ?? "—";
  document.getElementById("blockCount").textContent = zmq.counters?.block_events ?? "—";
  document.getElementById("txCount").textContent = zmq.counters?.tx_events ?? "—";

  const warn = document.getElementById("divergenceWarn");
  warn.style.display = (state.analysis?.bestblock_vs_last_seen_diverged) ? "block" : "none";

  renderList(document.getElementById("blockList"), zmq.blocks || [], "hashblock");
  renderList(document.getElementById("txList"), zmq.txs || [], "hashtx");

  document.getElementById("serverTime").textContent = `server_time: ${tsToLocal(state.server_time)}`;
}

document.getElementById("btnRefresh").addEventListener("click", () => refresh().catch(console.error));

refresh().catch(console.error);
setInterval(() => refresh().catch(()=>{}), 1500);
```

**5) Rodando localmente**

**Backend**

```bash
cd corecraft-aula2/backend
python app.py
```

Abra:

- `http://localhost:8000`

> Em regtest: gere eventos (blocos/tx).
>
>
> Em signet/mainnet: eventos aparecem naturalmente.
>

### **PARTE 2 — VPS como infra didática**

Nesta segunda parte da mentoria, o foco deixa de ser **construção de infraestrutura** e passa a ser **consumo de sistemas em ambiente de produção**.

O backend completo, incluindo:

- Bitcoin Core
- RPC e ZMQ configurados localmente
- ingestão de eventos
- estado derivado
- API HTTP

já está **em execução contínua** em uma VPS dedicada, hospedada na **Hetzner**.

Essa escolha não é acidental: ela reproduz exatamente o **modelo usado em sistemas reais**, onde desenvolvedores **não acessam o node diretamente**, mas consomem **interfaces bem definidas**.

---

**O que o aluno faz na prática**

Nesta etapa:

- o aluno **não acessa a VPS**
- o aluno **não configura RPC**
- o aluno **não configura ZMQ**
- o aluno **não “entra no servidor”**

Tudo isso já está resolvido.

O aluno atua exclusivamente como **cliente de um sistema em produção**, consumindo uma **API pública HTTP** exposta pelo backend.

Essa separação é **intencional e pedagógica**.

---

**A única mudança no código do aluno**

Do ponto de vista do frontend, **nenhuma lógica muda**.

A única alteração necessária é **o endereço da API**.

**Antes (ambiente local):**

```jsx
getJSON("/api/state")
```

**Depois (ambiente de produção):**

```jsx
getJSON("https://SEU_DOMINIO_OU_IP_DA_VPS/api/state")
```

Nada mais.

> Essa simplicidade é o sinal de que a arquitetura está correta.
>

---

### O que esta etapa ensina

Este momento da mentoria é fundamental para consolidar três ideias centrais:

1. **Boa arquitetura não muda quando o ambiente muda**

    O sistema construído localmente continua válido em produção.

2. **RPC e ZMQ permanecem encapsulados**

    Eles existem apenas dentro do backend, protegidos e isolados.

3. **O backend é a fronteira do sistema**

    O frontend não “sabe” que existe um node Bitcoin por trás, ele apenas consome uma API.


O aluno vivencia, na prática, o conceito de *boundary*:

> Bitcoin Core → Backend → API → Cliente
>

Esse é o mesmo modelo usado por:

- serviços de pagamento
- exploradores de blocos
- dashboards
- aplicações financeiras

---

Ao final desta mentoria, o aluno deixa de enxergar o Bitcoin Core como um processo isolado e passa a entendê-lo como **parte de um sistema maior**, inserido em uma arquitetura real, com fronteiras claras, responsabilidades bem definidas e comportamento dependente de tempo e eventos. RPC e ZMQ deixam de ser apenas “interfaces técnicas” e passam a ocupar seus papéis corretos: **fotografar estado, observar fluxo e sustentar decisões no backend**. Ao consumir essa arquitetura a partir de um ambiente de produção em VPS, o aluno vivencia exatamente o mesmo modelo adotado por sistemas profissionais do ecossistema Bitcoin. Esse entendimento, de que integrar Bitcoin Core é, antes de tudo, um problema de arquitetura de sistemas, é o que torna possível o próximo passo do programa: **deixar de apenas observar o que acontece na rede para passar a atuar diretamente nela**, criando, assinando e transmitindo transações de forma consciente e segura.



Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
