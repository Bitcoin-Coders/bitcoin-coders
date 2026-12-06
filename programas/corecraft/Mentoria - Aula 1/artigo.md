# Mentoria Prática 01 — Painel Web (RPC → Backend Python → Frontend)

**Programa Core Craft**

por Rafael Santos

Atualizado em: 11/01/2026 ∙ 30 min leitura

**Objetivo da aula (o que vamos construir)**

Construir um **mini-sistema real** e completo que:

- Fala com o **Bitcoin Core via RPC (HTTP)**
- Tem um **backend Python** com **endpoints HTTP**
- Tem um **frontend simples e bonito** (HTML/CSS/JS)
- Atualiza **sob demanda** (RPC = “fotografia do estado”)
- Deixa cristalino:
    - **onde está o estado** (node)
    - **onde está a interface** (frontend)
    - **onde está a lógica do sistema** (backend)

**Funcionalidades do painel**

- Mostrar:
    - chain (main/test/regtest), altura, headers, difficulty
    - mempool (qtd de txs e uso)
- Mostrar **estatísticas simples de blocos recentes**
- Consultar:
    - bloco por hash (resumo)
    - transação por txid (com ressalvas do RPC)

### A ideia principal: “fotografia do estado” com RPC

**RPC é request/response.**

Cada chamada é uma **fotografia** do estado atual *naquele node*, naquele momento.

Isso é perfeito para um painel “pull-based” (clicar e atualizar).

Não estamos tentando reagir em tempo real a eventos (isso é **Aula 2 - ZMQ**).

**Por que não ler `blocks/` e `chainstate/`**

Porque:

- não é API, é **storage interno** (pode mudar, tem invariantes internas, formato, locks…)
- você perde semântica e segurança de interpretação
- você “pula” validações e abstrações

Aqui, a arquitetura correta é simples:

- **Node** é a fonte de verdade **via RPC**
- **Backend** organiza chamadas, formata respostas, aplica “políticas” do sistema
- **Frontend** só consome API e mostra

### **Arquitetura: separando responsabilidades**

**Visão em blocos**


> Ilustração original indisponível. Consulte também o [material complementar](atividade-pratica.pdf).


**Onde está cada coisa?**

- **Estado**: Bitcoin Core (cadeia, mempool, blocos, txs…)
- **Interface**: navegador (UI)
- **Lógica do sistema**:
    - montar “view models” (resumos de bloco, lista de recentes)
    - tratar erros e limites
    - padronizar respostas e mensagens

### **Setup: preparando o node e o projeto**

**1) Pré-requisitos**

- Python 3.10+ (recomendado)
- Bitcoin Core rodando com RPC habilitado
- Um node local (regtest/testnet/mainnet)

> Dica: regtest é ótimo para testes controlados.
>
>
> **mainnet** é ótimo para “ver mempool viva” e blocos reais.
>

**2) Configuração do RPC no Bitcoin Core**

Você pode autenticar via:

- **cookie auth** (recomendado localmente)
- **rpcuser/rpcpassword** (ok também)

**Opção A — cookie auth (recomendada)**

Por padrão, o Core cria um arquivo `.cookie` dentro do datadir da rede (ex.: `~/.bitcoin/.cookie`, `~/.bitcoin/testnet3/.cookie`, `~/.bitcoin/regtest/.cookie`).

Nosso backend vai suportar isso automaticamente.

**Opção B — usuário e senha no `bitcoin.conf`**

Exemplo (ajuste conforme seu ambiente):

```
fallbackfee=0.0001
prune=20000

port=18111
rpcbind=127.0.0.1
rpcallowip=127.0.0.1
rpcport=18113
rpcuser=teste
rpcpassword=teste
```

> Importante: manter RPC bound em localhost é o padrão seguro para a aula.
>

**3) Estrutura do projeto**

Vamos criar isso:

```
corecraft-aula1/
  backend/
    app.py
    rpc.py
  frontend/
    index.html
    app.js
    styles.css
```

### Parte 1: Backend Python

Aqui vamos:

1. criar um **cliente RPC** simples (HTTP + JSON)
2. criar **endpoints HTTP** (Flask)
3. formar respostas “limpas” pro frontend

**Cliente RPC: `backend/rpc.py`**

Esse arquivo faz o básico **do jeito que integração real faz**: HTTP + JSON.

```python
import os
import json
import base64
from pathlib import Path
import requests

class BitcoinRPCError(Exception):
    pass

class BitcoinRPC:
    """
    Cliente JSON-RPC minimalista.
    - Usa RPC_USER/RPC_PASS se existir
    - Senão tenta cookie auth (ideal local)
    """

    def __init__(self):
        self.host = os.getenv("RPC_HOST", "127.0.0.1")
        self.port = int(os.getenv("RPC_PORT", "18113"))
        self.wallet = os.getenv("RPC_WALLET", "").strip()  # opcional, ex: "minha_wallet"
        self.network = os.getenv("BTC_NETWORK", "main").strip()  # main, testnet, regtest, signet

        self.user = os.getenv("RPC_USER","teste")
        self.password = os.getenv("RPC_PASS","teste")

        if not (self.user and self.password):
            self.user, self.password = self._read_cookie()

        self._session = requests.Session()
        self._url = self._build_url()

    def _build_url(self) -> str:
        # Wallet endpoint é /wallet/<name> (opcional)
        if self.wallet:
            return f"http://{self.host}:{self.port}/wallet/{self.wallet}"
        return f"http://{self.host}:{self.port}/"

    def _read_cookie(self):
        # Descobre caminho padrão do cookie por rede
        # main: ~/.bitcoin/.cookie
        # testnet: ~/.bitcoin/testnet3/.cookie
        # regtest: ~/.bitcoin/regtest/.cookie
        # signet: ~/.bitcoin/signet/.cookie
        base = Path(os.getenv("BTC_DATADIR", str(Path.home() / ".bitcoin")))
        net = self.network.lower()

        if net == "main":
            cookie_path = base / ".cookie"
        elif net == "testnet":
            cookie_path = base / "testnet3" / ".cookie"
        elif net == "regtest":
            cookie_path = base / "regtest" / ".cookie"
        elif net == "signet":
            cookie_path = base / "signet" / ".cookie"
        else:
            cookie_path = base / ".cookie"

        if not cookie_path.exists():
            raise BitcoinRPCError(
                f"Não achei cookie RPC em {cookie_path}. "
                "Defina RPC_USER/RPC_PASS ou ajuste BTC_NETWORK/BTC_DATADIR."
            )

        content = cookie_path.read_text().strip()
        # formato: user:password
        if ":" not in content:
            raise BitcoinRPCError(f"Cookie inválido em {cookie_path}")
        u, p = content.split(":", 1)
        return u, p

    def call(self, method: str, params=None):
        if params is None:
            params = []

        payload = {
            "jsonrpc": "1.0",
            "id": "corecraft-aula1",
            "method": method,
            "params": params
        }

        auth_str = f"{self.user}:{self.password}".encode("utf-8")
        auth_header = base64.b64encode(auth_str).decode("utf-8")

        try:
            r = self._session.post(
                self._url,
                data=json.dumps(payload),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Basic {auth_header}",
                },
                timeout=10,
            )
        except requests.RequestException as e:
            raise BitcoinRPCError(f"Falha de rede ao chamar RPC: {e}")

        if r.status_code != 200:
            raise BitcoinRPCError(f"RPC HTTP {r.status_code}: {r.text[:200]}")

        data = r.json()
        if data.get("error"):
            raise BitcoinRPCError(data["error"])

        return data["result"]

```

**Por que isso é “de mercado”?**

- você não está “acoplado” em abstrações mágicas
- você enxerga autenticação, URL, payload, timeout, erros
- você está preparando terreno para:
    - **retry**
    - **circuit breaker**
    - **cache**
    - **observabilidade**
    - **tratamento de incerteza**

Hoje: simples. Mas **a arquitetura já é a certa**.

---

**API HTTP: `backend/app.py` (Flask)**

Aqui entra a “lógica do sistema”: escolher o que mostrar, resumir, formatar.

```python
import os
from flask import Flask, jsonify, request, send_from_directory
from rpc import BitcoinRPC, BitcoinRPCError

app = Flask(__name__)
rpc = BitcoinRPC()

# ---------- utilitários ----------

def ok(data):
    return jsonify({"ok": True, "data": data})

def fail(message, details=None, code=400):
    payload = {"ok": False, "error": {"message": message}}
    if details is not None:
        payload["error"]["details"] = details
    return jsonify(payload), code

# ---------- endpoints API ----------

@app.get("/api/node")
def api_node():
    """
    Node snapshot:
    - getblockchaininfo (chain, blocks, headers, difficulty, bestblockhash)
    - getmempoolinfo (size, bytes, usage)
    - getnetworkinfo (subversion, connections)
    """
    try:
        bc = rpc.call("getblockchaininfo")
        mp = rpc.call("getmempoolinfo")
        nw = rpc.call("getnetworkinfo")

        data = {
            "chain": bc.get("chain"),
            "blocks": bc.get("blocks"),
            "headers": bc.get("headers"),
            "difficulty": bc.get("difficulty"),
            "bestblockhash": bc.get("bestblockhash"),
            "mempool": {
                "txcount": mp.get("size"),
                "bytes": mp.get("bytes"),
                "usage": mp.get("usage"),
                "maxmempool": mp.get("maxmempool"),
                "mempoolminfee": mp.get("mempoolminfee"),
            },
            "network": {
                "subversion": nw.get("subversion"),
                "connections": nw.get("connections"),
                "version": nw.get("version"),
            }
        }
        return ok(data)
    except BitcoinRPCError as e:
        return fail("Falha ao consultar estado do node via RPC.", details=str(e), code=502)

@app.get("/api/blocks/recent")
def api_blocks_recent():
    """
    Lista N blocos recentes com estatísticas simples.
    Usa:
      - getblockcount
      - getblockhash(height)
      - getblockheader(hash)  (leve)
      - getblockstats(hash)   (stats úteis)
    """
    n = int(request.args.get("n", 10))
    n = max(1, min(n, 25))  # limite didático: evita pancada no RPC

    try:
        tip = rpc.call("getblockcount")
        blocks = []
        for h in range(tip, max(tip - n, -1), -1):
            bh = rpc.call("getblockhash", [h])
            header = rpc.call("getblockheader", [bh])
            stats = rpc.call("getblockstats", [bh])

            blocks.append({
                "height": h,
                "hash": bh,
                "time": header.get("time"),
                "mediantime": header.get("mediantime"),
                "txs": stats.get("txs"),
                "totalfee": stats.get("totalfee"),
                "avgfee": stats.get("avgfee"),
                "feerate_percentiles": stats.get("feerate_percentiles"),
                "avgfeerate": stats.get("avgfeerate"),
                "avg_tx_size": stats.get("avgtxsize"),
                "total_size": stats.get("total_size"),
            })

        return ok({"tip": tip, "items": blocks})
    except BitcoinRPCError as e:
        return fail("Falha ao consultar blocos recentes via RPC.", details=str(e), code=502)

@app.get("/api/block/<blockhash>")
def api_block(blockhash):
    """
    Resumo de um bloco por hash.
    Usa getblock(hash, verbosity=1) para evitar payload gigante.
    """
    try:
        blk = rpc.call("getblock", [blockhash, 1])

        data = {
            "hash": blk.get("hash"),
            "height": blk.get("height"),
            "confirmations": blk.get("confirmations"),
            "time": blk.get("time"),
            "nTx": blk.get("nTx"),
            "size": blk.get("size"),
            "weight": blk.get("weight"),
            "version": blk.get("version"),
            "previousblockhash": blk.get("previousblockhash"),
            "nextblockhash": blk.get("nextblockhash"),
            "tx": blk.get("tx")[:20],  # mostra só 20 txids por segurança/UX
        }
        return ok(data)
    except BitcoinRPCError as e:
        return fail("Falha ao consultar bloco.", details=str(e), code=502)

@app.get("/api/tx/<txid>")
def api_tx(txid):
    """
    Consulta uma transação por txid.

    Importante (conceito de integração real):
    - getrawtransaction (verbose=1) só funciona se:
      a) tx estiver na mempool OU
      b) tx estiver na wallet OU
      c) node foi iniciado com txindex=1 (indexação completa)
    """
    try:
        tx = rpc.call("getrawtransaction", [txid, True])
        data = {
            "txid": tx.get("txid"),
            "hash": tx.get("hash"),
            "version": tx.get("version"),
            "size": tx.get("size"),
            "vsize": tx.get("vsize"),
            "weight": tx.get("weight"),
            "locktime": tx.get("locktime"),
            "vin": tx.get("vin"),
            "vout": tx.get("vout"),
            "confirmations": tx.get("confirmations"),  # pode não existir
            "blockhash": tx.get("blockhash"),
            "time": tx.get("time"),
            "blocktime": tx.get("blocktime"),
        }
        return ok(data)
    except BitcoinRPCError as e:
        return fail(
            "Falha ao consultar tx. Dica: isso exige txindex=1, ou a tx precisa estar na mempool/wallet.",
            details=str(e),
            code=502
        )

# ---------- servir frontend (opcional) ----------
# Vamos servir o frontend por Flask para facilitar (um único comando pra rodar tudo).
FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))

@app.get("/")
def index():
    return send_from_directory(FRONTEND_DIR, "index.html")

@app.get("/app.js")
def frontend_js():
    return send_from_directory(FRONTEND_DIR, "app.js")

@app.get("/styles.css")
def frontend_css():
    return send_from_directory(FRONTEND_DIR, "styles.css")

if __name__ == "__main__":
    # Dica: debug=True só em ambiente local
    app.run(host="127.0.0.1", port=8080, debug=True)

```

**Por que o backend existe se o frontend “poderia chamar RPC”?**

Porque em integrações reais você NÃO quer:

- expor credenciais RPC no browser
- acoplar UI ao “contrato” do RPC
- lidar com erros e particularidades do Core no frontend

Backend é **fronteira**:

- traduz Core → API do seu produto
- aplica regras, limites, normalizações
- encapsula credenciais e topologia

### **Parte 2: Frontend**

Aqui o objetivo é **consumir API** e exibir. Sem framework.

`frontend/index.html`

```html
<!doctype html>
<html lang="pt-br">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>Core Craft — Painel RPC</title>
  <link rel="stylesheet" href="/styles.css" />
</head>
<body>
  <div class="container">
    <header class="header">
      <div>
        <h1>Core Craft <span>RPC Panel</span></h1>
        <p>Painel local: <strong>RPC → Backend Python → Frontend</strong> (sem ZMQ)</p>
      </div>
      <div class="actions">
        <button id="btnRefresh" class="btn primary">Atualizar estado</button>
      </div>
    </header>

    <section class="grid">
      <div class="card">
        <h2>Estado do node</h2>
        <div id="nodeState" class="kv"></div>
        <div id="nodeError" class="error hidden"></div>
      </div>

      <div class="card">
        <h2>Mempool</h2>
        <div id="mempoolState" class="kv"></div>
      </div>
    </section>

    <section class="card">
      <div class="row">
        <h2>Blocos recentes</h2>
        <div class="row-right">
          <label>
            N:
            <select id="recentN">
              <option>5</option>
              <option selected>10</option>
              <option>15</option>
              <option>25</option>
            </select>
          </label>
          <button id="btnRecent" class="btn">Carregar</button>
        </div>
      </div>

      <div id="recentInfo" class="muted"></div>
      <div class="table-wrap">
        <table id="recentTable">
          <thead>
            <tr>
              <th>Height</th>
              <th>Txs</th>
              <th>Avg fee rate</th>
              <th>Total fee</th>
              <th>Time</th>
              <th>Hash</th>
            </tr>
          </thead>
          <tbody></tbody>
        </table>
      </div>
      <div id="recentError" class="error hidden"></div>
    </section>

    <section class="grid">
      <div class="card">
        <h2>Consultar bloco</h2>
        <p class="muted">Digite um hash de bloco e veja um resumo.</p>
        <div class="form">
          <input id="blockHashInput" placeholder="blockhash..." />
          <button id="btnBlock" class="btn">Consultar</button>
        </div>
        <pre id="blockResult" class="pre"></pre>
        <div id="blockError" class="error hidden"></div>
      </div>

      <div class="card">
        <h2>Consultar transação</h2>
        <p class="muted">
          <strong>Observação realista:</strong> isso pode falhar sem <code>txindex=1</code> (ou se não estiver na mempool/wallet).
        </p>
        <div class="form">
          <input id="txidInput" placeholder="txid..." />
          <button id="btnTx" class="btn">Consultar</button>
        </div>
        <pre id="txResult" class="pre"></pre>
        <div id="txError" class="error hidden"></div>
      </div>
    </section>

    <footer class="footer muted">
      Aula 1 — RPC como fotografia do estado • ZMQ fica para a Aula 2
    </footer>
  </div>

  <script src="/app.js"></script>
</body>
</html>
```

**`frontend/styles.css`**

```css
:root{
  --bg:#0b0f17;
  --card:#111827;
  --muted:#9ca3af;
  --text:#e5e7eb;
  --line:#1f2937;
  --accent:#f59e0b;
  --accent2:#fb7185;
  --error:#ef4444;
}

*{box-sizing:border-box}
body{
  margin:0;
  font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Arial;
  background: radial-gradient(1200px 600px at 20% 10%, rgba(245,158,11,.15), transparent 50%),
              radial-gradient(900px 500px at 80% 20%, rgba(251,113,133,.12), transparent 55%),
              var(--bg);
  color:var(--text);
}

.container{max-width:1100px;margin:0 auto;padding:24px}
.header{
  display:flex;justify-content:space-between;align-items:flex-end;
  gap:16px;margin-bottom:18px;border-bottom:1px solid var(--line);padding-bottom:16px;
}
.header h1{margin:0;font-size:28px;letter-spacing:.3px}
.header h1 span{color:var(--accent)}
.header p{margin:6px 0 0;color:var(--muted)}
.actions{display:flex;gap:10px;align-items:center}

.grid{
  display:grid;
  grid-template-columns: 1fr 1fr;
  gap:14px;
  margin:14px 0;
}

.card{
  background: linear-gradient(180deg, rgba(255,255,255,.03), rgba(255,255,255,.01));
  border:1px solid var(--line);
  border-radius:16px;
  padding:16px;
  box-shadow: 0 10px 30px rgba(0,0,0,.25);
}

.card h2{margin:0 0 10px;font-size:18px}
.muted{color:var(--muted);font-size:13px}

.kv{display:grid;grid-template-columns: 1fr 1fr;gap:8px}
.kv div{
  border:1px solid rgba(255,255,255,.06);
  border-radius:12px;
  padding:10px;
  background: rgba(17,24,39,.35);
}
.kv .k{color:var(--muted);font-size:12px}
.kv .v{margin-top:6px;font-size:15px;word-break:break-all}

.btn{
  background: rgba(255,255,255,.06);
  color: var(--text);
  border:1px solid rgba(255,255,255,.10);
  border-radius:12px;
  padding:10px 12px;
  cursor:pointer;
}
.btn:hover{border-color: rgba(245,158,11,.45)}
.btn.primary{
  background: linear-gradient(90deg, rgba(245,158,11,.95), rgba(251,113,133,.75));
  border:none;
  color:#111827;
  font-weight:700;
}

.row{display:flex;justify-content:space-between;align-items:center;gap:12px}
.row-right{display:flex;gap:10px;align-items:center}

select, input{
  width:100%;
  background: rgba(255,255,255,.04);
  color: var(--text);
  border:1px solid rgba(255,255,255,.10);
  border-radius:12px;
  padding:10px 12px;
  outline:none;
}
label{color:var(--muted);font-size:13px}
.form{display:flex;gap:10px}

.table-wrap{overflow:auto;border-radius:14px;border:1px solid rgba(255,255,255,.08)}
table{width:100%;border-collapse:collapse;font-size:13px}
th, td{padding:10px;border-bottom:1px solid rgba(255,255,255,.06);text-align:left}
th{color:var(--muted);font-weight:600;background: rgba(17,24,39,.35)}
tbody tr:hover{background: rgba(245,158,11,.06)}
a.hash{color:var(--accent);text-decoration:none}
a.hash:hover{text-decoration:underline}

.pre{
  margin-top:10px;
  padding:12px;
  border-radius:14px;
  border:1px solid rgba(255,255,255,.08);
  background: rgba(0,0,0,.25);
  overflow:auto;
  max-height:280px;
}

.error{
  margin-top:10px;
  padding:10px 12px;
  border-radius:12px;
  border:1px solid rgba(239,68,68,.35);
  background: rgba(239,68,68,.08);
  color: #fecaca;
  font-size:13px;
}
.hidden{display:none}
.footer{margin-top:18px;text-align:center}

@media (max-width: 900px){
  .grid{grid-template-columns:1fr}
  .header{align-items:flex-start;flex-direction:column}
}
```

**`frontend/app.js`**

```jsx
async function apiGet(path) {
  const r = await fetch(path);
  const data = await r.json();
  if (!data.ok) {
    throw new Error(data?.error?.message + (data?.error?.details ? " | " + data.error.details : ""));
  }
  return data.data;
}

function fmtTime(unix) {
  if (!unix) return "-";
  const d = new Date(unix * 1000);
  return d.toLocaleString();
}

function satToBTC(sats) {
  if (sats === null || sats === undefined) return "-";
  return (sats / 1e8).toFixed(8);
}

function setKV(el, obj) {
  el.innerHTML = "";
  for (const [k, v] of Object.entries(obj)) {
    const box = document.createElement("div");
    box.innerHTML = `<div class="k">${k}</div><div class="v">${v}</div>`;
    el.appendChild(box);
  }
}

function showError(el, msg) {
  el.textContent = msg;
  el.classList.remove("hidden");
}

function hideError(el) {
  el.textContent = "";
  el.classList.add("hidden");
}

// ----------- handlers -----------

async function refreshNode() {
  const nodeEl = document.getElementById("nodeState");
  const mpEl = document.getElementById("mempoolState");
  const errEl = document.getElementById("nodeError");

  hideError(errEl);

  try {
    const data = await apiGet("/api/node");

    setKV(nodeEl, {
      chain: data.chain,
      blocks: data.blocks,
      headers: data.headers,
      difficulty: data.difficulty,
      bestblockhash: data.bestblockhash
    });

    setKV(mpEl, {
      txcount: data.mempool.txcount,
      usage_bytes: data.mempool.usage,
      bytes: data.mempool.bytes,
      maxmempool: data.mempool.maxmempool,
      mempoolminfee: data.mempool.mempoolminfee
    });

  } catch (e) {
    showError(errEl, e.message);
  }
}

async function loadRecent() {
  const n = document.getElementById("recentN").value;
  const tbody = document.querySelector("#recentTable tbody");
  const infoEl = document.getElementById("recentInfo");
  const errEl = document.getElementById("recentError");

  hideError(errEl);
  tbody.innerHTML = "";
  infoEl.textContent = "Carregando...";

  try {
    const data = await apiGet(`/api/blocks/recent?n=${encodeURIComponent(n)}`);
    infoEl.textContent = `Tip: ${data.tip} — mostrando ${data.items.length} blocos`;

    for (const b of data.items) {
      const tr = document.createElement("tr");

      const hashShort = b.hash.slice(0, 16) + "…" + b.hash.slice(-8);

      tr.innerHTML = `
        <td>${b.height}</td>
        <td>${b.txs ?? "-"}</td>
        <td>${b.avgfeerate ?? "-"}</td>
        <td>${b.totalfee !== undefined ? satToBTC(b.totalfee) + " BTC" : "-"}</td>
        <td>${fmtTime(b.time)}</td>
        <td><a class="hash" href="#" data-hash="${b.hash}">${hashShort}</a></td>
      `;

      tbody.appendChild(tr);
    }

    // Clique no hash abre consulta de bloco
    document.querySelectorAll("a.hash").forEach(a => {
      a.addEventListener("click", async (ev) => {
        ev.preventDefault();
        const h = ev.target.getAttribute("data-hash");
        document.getElementById("blockHashInput").value = h;
        await consultBlock();
      });
    });

  } catch (e) {
    infoEl.textContent = "";
    showError(errEl, e.message);
  }
}

async function consultBlock() {
  const input = document.getElementById("blockHashInput");
  const out = document.getElementById("blockResult");
  const errEl = document.getElementById("blockError");

  hideError(errEl);
  out.textContent = "";

  const h = input.value.trim();
  if (!h) return showError(errEl, "Informe um blockhash.");

  try {
    const data = await apiGet(`/api/block/${encodeURIComponent(h)}`);
    out.textContent = JSON.stringify(data, null, 2);
  } catch (e) {
    showError(errEl, e.message);
  }
}

async function consultTx() {
  const input = document.getElementById("txidInput");
  const out = document.getElementById("txResult");
  const errEl = document.getElementById("txError");

  hideError(errEl);
  out.textContent = "";

  const txid = input.value.trim();
  if (!txid) return showError(errEl, "Informe um txid.");

  try {
    const data = await apiGet(`/api/tx/${encodeURIComponent(txid)}`);
    out.textContent = JSON.stringify(data, null, 2);
  } catch (e) {
    showError(errEl, e.message);
  }
}

document.getElementById("btnRefresh").addEventListener("click", refreshNode);
document.getElementById("btnRecent").addEventListener("click", loadRecent);
document.getElementById("btnBlock").addEventListener("click", consultBlock);
document.getElementById("btnTx").addEventListener("click", consultTx);

// Carrega algo ao abrir
refreshNode();
loadRecent();
```

### **Rodando e analisando**

Com o node rodando, execute:

```bash
cd backend
python app.py
```

Abra:

- `http://127.0.0.1:8080`

**O que o painel está provando na prática?**

1. **O estado está no node**
    - `getblockchaininfo` muda quando novos blocos chegam
    - `getmempoolinfo` muda quando a mempool cresce/encolhe
2. **A interface não decide nada**
    - ela só renderiza
3. **A lógica do sistema está no backend**
    - limites (n ≤ 25)
    - seleção de campos
    - tratamento de erro e mensagens úteis

**Por que RPC é suficiente aqui?**

Porque o produto dessa aula é:

- um painel “**me dá o estado agora**”
- atualização por clique
- comparação entre “snapshots”

ZMQ entra quando você quer:

- reagir a eventos
- streaming
- arquiteturas event-driven
- “observar fluxo” ao invés de tirar foto

---

O endpoint `/api/tx/<txid>` usa `getrawtransaction`.

Isso **pode falhar** em node padrão porque:

- o Core não mantém index completo de todas as txs por default
- sem `txindex=1`, você só encontra tx:
    - na mempool, ou
    - na sua wallet

> Isso é integração real: não é “bug do nosso sistema”.
>
>
> É uma propriedade do **estado disponível** e das **políticas/config do node**.
>

Se você quiser que funcione para qualquer tx, precisa iniciar o node com:

```
txindex=1
```

(e reindexar, dependendo do caso)

---

Ao final da Aula 1, o aluno já deve conseguir:

- estruturar um sistema mínimo “de verdade” com Bitcoin Core
- fazer RPC com HTTP + JSON
- montar backend que traduz Core → API de produto
- montar frontend simples consumindo API
- explicar com clareza onde está o estado e por que não ler arquivos internos



Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
