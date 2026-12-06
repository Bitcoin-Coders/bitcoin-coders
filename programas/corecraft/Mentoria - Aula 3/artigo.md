# Mentoria Prática 03 — Do Fluxo à Ação

**Programa Core Craft**

por Rafael Santos

Atualizado em: 20/01/2026 ∙ 30 min leitura

Nas mentorias anteriores, consolidamos uma arquitetura onde:

- o **Bitcoin Core** é tratado como um *motor de estado distribuído*
- o **RPC** fornece fotografias síncronas do estado
- o **ZMQ** fornece fluxo assíncrono de eventos
- o **backend Python** atua como a fronteira real do sistema
- o **frontend** apenas consome estado derivado

Até aqui, nosso sistema era **reativo**:

> Ele observava blocos, transações e mudanças de estado,
>
>
> mas **não influenciava** diretamente o estado da rede.
>

Nesta mentoria, damos um salto conceitual:

> O backend deixa de ser apenas um observador e passa a ser um ator econômico real dentro da rede Bitcoin.
>

Ou seja, agora nosso sistema:

- cria transações
- seleciona UTXOs
- calcula taxas
- assina inputs
- transmite para a rede
- observa sua própria transação entrar na mempool
- acompanha sua confirmação em bloco

Isso fecha o ciclo completo:

```
backend → tx → mempool → bloco → estado confirmado
```

### Arquitetura da Mentoria 03

Mantemos continuidade total com as mentorias anteriores:

```
Bitcoin Core (regtest ou signet)
 ├─ RPC  ←──────────────┐
 ├─ ZMQ  ────────┐      │
 │               │      │
 ↓               ↓      ↓
Backend Python (orquestrador)
 ├─ Wallet logic
 ├─ UTXO selection
 ├─ Fee estimation
 ├─ TX builder (python-bitcoinlib)
 ├─ Signer
 ├─ Broadcaster (RPC)
 ├─ ZMQ listeners
 └─ Estado derivadoem memória
          ↓
Frontend (status da tx)
```

Pilares arquiteturais:

- **RPC**
    - fonte de dados para UTXOs
    - estimativa de taxa
    - broadcast da transação
- **python-bitcoinlib**
    - construção da transação
    - serialização
    - assinatura ECDSA
- **ZMQ**
    - observação de `hashtx` (entrada na mempool)
    - observação de `hashblock` (confirmação)
- **Backend Python**
    - única entidade com chave privada
    - única entidade que entende o ciclo completo
    - responsável por manter o estado da transação

### Escopo funcional do sistema

Vamos construir um backend que:

1. consulta UTXOs de uma wallet controlada
2. cria uma transação simples (1 output + troco)
3. estima a taxa
4. assina os inputs
5. transmite a transação
6. monitora:
    - quando ela aparece na mempool
    - quando ela entra em um bloco
7. expõe o status via uma API HTTP simples

**Restrições explícitas (deliberadas):**

- sem Lightning
- sem Taproot / Schnorr
- sem Miniscript
- sem indexadores
- sem banco de dados
- sem frameworks pesados
- sem abstrações mágicas

Tudo é feito:

> com RPC puro + python-bitcoinlib + threads + estado em memória.
>

### Pré-requisitos

**Bitcoin Core**

Rodando em:

- **signet** ou
- **regtest**

Configuração mínima (`bitcoin.conf`):

```bash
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

---

**Bibliotecas Python**

```bash
sudo apt update
sudo apt install python3-bitcoinlib python3-flask python3-zmq python3-requests
```

ou

```bash
pip install python-bitcoinlib flask pyzmq requests
```

### Estrutura do projeto e códigos

Abaixo temos os arquivos que farão parte de nosso sistema:

```bash
corecraft_tx/
├─ [backend.py](http://backend.py/)
├─ [rpc.py](http://rpc.py/)
├─ [wallet.py](http://wallet.py/)
├─ tx_builder.py
├─ zmq_listener.py
├─ [state.py](http://state.py/)
└─ frontend.html
```

---

**Estado derivado em memória (state.py)**

```python
# state.py

state = {
"current_txid":None,
"status":"idle",
"seen_in_mempool":False,
"confirmed":False,
"block_hash":None
}
```

**Cliente RPC (rpc.py)**

```python
# rpc.py

import requests
import json

class BitcoinRPC:
    def __init__(self, url, user, password):
        self.url = url
        self.auth = (user, password)

    def call(self, method, params=[]):
        payload = {
            "jsonrpc": "1.0",
            "id": "corecraft",
            "method": method,
            "params": params
        }

        response = requests.post(
            self.url,
            auth=self.auth,
            data=json.dumps(payload)
        )

        result = response.json()
        if result.get("error"):
            raise Exception(result["error"])

        return result["result"]
```

**Lógica de wallet e UTXOs (wallet.py)**

```python
# wallet.py

from rpc import BitcoinRPC

rpc = BitcoinRPC(
    "http://127.0.0.1:58443",
    "teste",
    "teste"
)

def get_utxos():
    return rpc.call("listunspent", [1, 9999999])

def get_new_address():
    return rpc.call("getnewaddress")

def get_balance():
    return rpc.call("getbalance")
```

**Construtor de transações (tx_builder.py)**

```python
# tx_builder.py

from bitcoin.core import (
    CMutableTransaction, CMutableTxIn, CMutableTxOut,
    COutPoint, lx, b2x, COIN, CScript, x
)

from rpc import BitcoinRPC
from wallet import get_utxos

# ✅ Seus dados de RPC
rpc = BitcoinRPC(
    "http://127.0.0.1:58443",
    "teste",
    "teste"
)

def scriptpubkey_from_address(addr: str) -> CScript:
    """
    Usa o Bitcoin Core para transformar endereço (base58/bech32) em scriptPubKey (hex).
    Evita depender de suporte Bech32 da versão do python-bitcoinlib.
    """
    info = rpc.call("getaddressinfo", [addr])
    spk_hex = info.get("scriptPubKey")
    if not spk_hex:
        raise Exception("Não foi possível obter scriptPubKey via getaddressinfo")
    return CScript(x(spk_hex))

def build_transaction(to_address: str, amount_btc: float) -> str:
    utxos = get_utxos()

    if not utxos:
        raise Exception("Nenhum UTXO disponível (listunspent vazio)")

    # Simplificação controlada para mentoria.
    # Em produção você calcularia em sat/vB com base em vsize estimado.
    fee = 0.00001

    # ✅ alvo correto: amount + fee
    target = amount_btc + fee

    selected = []
    total_in = 0.0

    # Seleciona UTXOs até cobrir amount+fee
    for utxo in utxos:
        selected.append(utxo)
        total_in += float(utxo["amount"])
        if total_in >= target:
            break

    # Se não cobriu, falha com mensagem útil
    if total_in < target:
        missing = target - total_in
        raise Exception(
            "Saldo insuficiente para amount+fee: "
            f"total_utxos={total_in:.8f} precisa={target:.8f} "
            f"(amount={amount_btc:.8f} + fee={fee:.8f}) falta={missing:.8f}"
        )

    change = total_in - amount_btc - fee

    # ✅ Inputs (compatível com versões antigas do python-bitcoinlib)
    txins = []
    for utxo in selected:
        prevout = COutPoint(lx(utxo["txid"]), int(utxo["vout"]))
        txins.append(CMutableTxIn(prevout))

    # Outputs
    txouts = []

    # Output destino
    to_script = scriptpubkey_from_address(to_address)
    txouts.append(CMutableTxOut(int(amount_btc * COIN), to_script))

    # Troco (só cria se for significativo)
    # (mantém simples, mas evita output poeira/troco minúsculo)
    if change > 0:
        # (opcional) limiar mínimo de troco: 1000 sats (~0.00001 BTC)
        # Como você já usa fee fixa de 0.00001, esse limiar evita troco muito pequeno.
        if change < 0.00001:
            # Se o troco ficar muito pequeno, absorve no fee (fica mais "real")
            fee += change
            change = 0.0
        else:
            change_addr = rpc.call("getrawchangeaddress")
            change_script = scriptpubkey_from_address(change_addr)
            txouts.append(CMutableTxOut(int(change * COIN), change_script))

    tx = CMutableTransaction(txins, txouts)
    raw_tx = b2x(tx.serialize())
    return raw_tx
```

**Listener ZMQ (zmq_listener.py)**

```python
# zmq_listener.py

import zmq
import threading
from state import state
from rpc import BitcoinRPC

rpc = BitcoinRPC(
    "http://127.0.0.1:58443",
    "teste",
    "teste"
)

def start_zmq_listeners():
    context = zmq.Context()

    socket_tx = context.socket(zmq.SUB)
    socket_tx.connect("tcp://127.0.0.1:58331")
    socket_tx.setsockopt(zmq.SUBSCRIBE, b"hashtx")

    socket_block = context.socket(zmq.SUB)
    socket_block.connect("tcp://127.0.0.1:58334")
    socket_block.setsockopt(zmq.SUBSCRIBE, b"hashblock")

    def listen_tx():
        while True:
            parts = socket_tx.recv_multipart()
            if len(parts) < 2:
                continue

            topic = parts[0]
            payload = parts[1]
            if len(payload) != 32:
                print("[ZMQ hashtx] payload len inesperado:", len(payload), "topic=", topic)
                continue

            # No teu ambiente, payload.hex() bate com txid humano (você já viu isso funcionar)
            txid = payload.hex()
            cur = state.get("current_txid")

            print(f"[ZMQ hashtx] topic={topic} txid={txid} current={cur}")

            if cur and txid == cur:
                state["seen_in_mempool"] = True
                state["status"] = "mempool"
                print(f"[ZMQ hashtx] ✅ MATCH! {txid} entrou na mempool")

    def _confirm_via_wallet(txid: str) -> bool:
        """
        Confirmação via wallet (não precisa txindex).
        Retorna True se confirmou e atualizou state.
        """
        try:
            wtx = rpc.call("gettransaction", [txid])
            conf = wtx.get("confirmations", 0)
            bh = wtx.get("blockhash")
            if conf and conf > 0 and bh:
                state["confirmed"] = True
                state["block_hash"] = bh
                state["status"] = "confirmed"
                print(f"[CONFIRM gettransaction] ✅ {txid} confirmado no bloco {bh} (conf={conf})")
                return True
        except Exception as e:
            print(f"[CONFIRM gettransaction] não deu (ok, vamos fallback): {e}")
        return False

    def _confirm_via_block(block_hash_hex: str, txid: str) -> bool:
        """
        Confirmação sem txindex: busca o bloco e checa se txid está na lista.
        """
        try:
            blk = rpc.call("getblock", [block_hash_hex, 1])  # verbose=1 -> "tx" é lista de txids
            txs = blk.get("tx", [])
            if txid in txs:
                state["confirmed"] = True
                state["block_hash"] = blk.get("hash", block_hash_hex)
                state["status"] = "confirmed"
                print(f"[CONFIRM getblock] ✅ {txid} está no bloco {state['block_hash']}")
                return True
        except Exception as e:
            # bloco pode não estar disponível ainda, ou hash está invertido
            # não é erro fatal
            # print aqui é útil pra debug
            print(f"[CONFIRM getblock] falhou para {block_hash_hex[:16]}...: {e}")
        return False

    def listen_block():
        while True:
            parts = socket_block.recv_multipart()
            if len(parts) < 2:
                continue

            topic = parts[0]
            payload = parts[1]
            if len(payload) != 32:
                print("[ZMQ hashblock] payload len inesperado:", len(payload), "topic=", topic)
                continue

            # Testa as duas representações, porque o teu log anterior mostrava hash com muitos zeros (endianness suspeito)
            block_raw = payload.hex()
            block_rev = payload[::-1].hex()

            state["last_block_seen_raw"] = block_raw
            state["last_block_seen_rev"] = block_rev

            print(f"[ZMQ hashblock] topic={topic} raw={block_raw} rev={block_rev}")

            cur = state.get("current_txid")
            if not (state.get("seen_in_mempool") and cur and not state.get("confirmed")):
                continue

            # 1) tenta via wallet (melhor)
            if _confirm_via_wallet(cur):
                continue

            # 2) fallback via bloco (tenta raw e rev)
            if _confirm_via_block(block_raw, cur):
                continue
            _confirm_via_block(block_rev, cur)

    threading.Thread(target=listen_tx, daemon=True).start()
    threading.Thread(target=listen_block, daemon=True).start()
```

**Backend principal (backend.py)**

```python
# backend.py

from flask import Flask, request, jsonify
from flask_cors import CORS

from tx_builder import build_transaction
from zmq_listener import start_zmq_listeners
from state import state
from rpc import BitcoinRPC

app = Flask(__name__)
CORS(app)  # libera CORS para o frontend em outra porta

# ✅ Seus dados de RPC
rpc = BitcoinRPC(
    "http://127.0.0.1:58443",
    "teste",
    "teste"
)

@app.route("/send", methods=["POST"])
def send_tx():
    try:
        print("\n>>> ENTROU NO /send (POST)")
        print("Origin:", request.headers.get("Origin"))
        print("Content-Type:", request.headers.get("Content-Type"))
        print("Raw body:", request.data)

        data = request.get_json(silent=True)
        print("JSON parseado:", data)

        if not data:
            return jsonify({"error": "JSON inválido ou ausente"}), 400

        to_address = data.get("address")
        amount = data.get("amount")

        if not to_address or amount is None:
            return jsonify({"error": "Campos obrigatórios: address, amount"}), 400

        amount = float(amount)

        print(f"Construindo TX -> address={to_address} amount={amount}")

        # 1) Build raw tx (unsigned) via python-bitcoinlib
        raw_tx = build_transaction(to_address, amount)
        print("Raw TX gerada (hex, início):", raw_tx[:80] + "...")

        # 2) Sign via Bitcoin Core wallet (RPC)
        signed = rpc.call("signrawtransactionwithwallet", [raw_tx])
        if not signed.get("complete"):
            raise Exception(f"Falha ao assinar TX: {signed}")

        signed_tx = signed["hex"]
        print("Signed TX (hex, início):", signed_tx[:80] + "...")

        # 3) Broadcast via RPC
        txid = rpc.call("sendrawtransaction", [signed_tx])
        print("✅ TX enviada! txid =", txid)

       # ✅ atualiza estado imediatamente
        state["current_txid"] = txid
        state["status"] = "broadcast"
        state["seen_in_mempool"] = False
        state["confirmed"] = False
        state["block_hash"] = None

        # ✅ elimina race: se já entrou na mempool, marca agora via RPC
        try:
            rpc.call("getmempoolentry", [txid])
            state["seen_in_mempool"] = True
            state["status"] = "mempool"
            print("[RPC mempool] ✅ tx já está na mempool, marcando state=mempool")
        except Exception:
            print("[RPC mempool] tx ainda não está na mempool (ou já confirmou)")

        return jsonify({"txid": txid})

    except Exception as e:
        import traceback
        print("❌ ERRO no /send:", str(e))
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500

@app.route("/tx/<txid>", methods=["GET"])
def tx_status(txid):
    """
    Retorna o status de um txid específico SEM precisar de txindex,
    usando gettransaction (wallet). Perfeito pro nosso caso (signrawtransactionwithwallet).
    """
    try:
        info = rpc.call("gettransaction", [txid])
        conf = int(info.get("confirmations", 0) or 0)
        bh = info.get("blockhash")

        if conf > 0 and bh:
            return jsonify({
                "txid": txid,
                "status": "confirmed",
                "confirmed": True,
                "confirmations": conf,
                "block_hash": bh
            })

        # ainda não confirmou (ou está só broadcast/mempool)
        return jsonify({
            "txid": txid,
            "status": "mempool",
            "confirmed": False,
            "confirmations": conf,
            "block_hash": None
        })
    except Exception as e:
        return jsonify({
            "txid": txid,
            "status": "unknown",
            "confirmed": False,
            "error": str(e)
        }), 404

@app.route("/status", methods=["GET"])
def status():
    # Auto-cura: se vimos na mempool mas ainda não confirmamos,
    # tenta checar confirmação via RPC
    try:
        cur = state.get("current_txid")
        if state.get("seen_in_mempool") and cur and not state.get("confirmed"):
            tx = rpc.call("getrawtransaction", [cur, True])
            bh = tx.get("blockhash")
            conf = tx.get("confirmations", 0)

            if bh and conf and conf > 0:
                state["confirmed"] = True
                state["block_hash"] = bh
                state["status"] = "confirmed"
    except Exception as e:
        print("[/status confirm-check] erro:", e)

    return jsonify(state)

if __name__ == "__main__":
    start_zmq_listeners()
    app.run(host="127.0.0.1", port=5000, debug=True, use_reloader=False)

```

**Frontend (frontend.html)**

```html
<!doctype html>
<html lang="pt-br">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Core Craft — TX Monitor</title>
  <style>
    :root{
      --bg:#0b1020;
      --panel:#111a33;
      --panel2:#0f1730;
      --text:#e9eefc;
      --muted:#a8b3d6;
      --line:rgba(255,255,255,.08);
      --shadow: 0 14px 40px rgba(0,0,0,.45);
      --radius:16px;

      --ok:#2be4a7;
      --warn:#ffcc66;
      --bad:#ff5c7a;
      --brand:#ff9f1a;
    }

    *{box-sizing:border-box}
    html,body{height:100%}
    body{
      margin:0;
      font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, Arial, "Apple Color Emoji","Segoe UI Emoji";
      color:var(--text);
      background:
        radial-gradient(1200px 700px at 20% -10%, rgba(255,159,26,.25), transparent 55%),
        radial-gradient(1000px 600px at 90% 10%, rgba(43,228,167,.18), transparent 50%),
        linear-gradient(180deg, #070a14 0%, #0b1020 60%, #070a14 100%);
    }

    .wrap{max-width:1050px; margin:0 auto; padding:28px 18px 60px}
    header{
      display:flex; align-items:flex-end; justify-content:space-between; gap:16px;
      margin-bottom:18px;
    }
    .brand{display:flex; align-items:center; gap:12px;}
    .logo{
      width:44px; height:44px; border-radius:12px;
      background:
        radial-gradient(circle at 30% 30%, rgba(255,255,255,.25), transparent 40%),
        linear-gradient(135deg, rgba(255,159,26,.95), rgba(255,85,0,.85));
      box-shadow: 0 12px 30px rgba(255,159,26,.18);
      position:relative;
    }
    .logo:after{
      content:"₿";
      position:absolute; inset:0;
      display:grid; place-items:center;
      font-weight:800; font-size:22px;
      color:rgba(12,16,32,.85);
      text-shadow: 0 1px 0 rgba(255,255,255,.15);
    }
    h1{margin:0; font-size:20px; letter-spacing:.2px}
    .subtitle{margin-top:2px; color:var(--muted); font-size:13px}

    .pill{
      display:inline-flex; align-items:center; gap:8px;
      border:1px solid var(--line);
      background:rgba(255,255,255,.03);
      padding:10px 12px;
      border-radius:999px;
      color:var(--muted);
      font-size:13px;
      white-space:nowrap;
    }
    .dot{
      width:9px; height:9px; border-radius:50%;
      background:var(--warn);
      box-shadow: 0 0 0 4px rgba(255,204,102,.12);
    }

    .grid{display:grid; grid-template-columns: 1fr; gap:16px;}

    .card{
      background: linear-gradient(180deg, rgba(17,26,51,.92), rgba(15,23,48,.9));
      border:1px solid var(--line);
      border-radius: var(--radius);
      box-shadow: var(--shadow);
      overflow:hidden;
    }
    .cardHeader{
      padding:16px 18px;
      border-bottom:1px solid var(--line);
      display:flex; align-items:center; justify-content:space-between; gap:12px;
      background: rgba(255,255,255,.02);
    }
    .cardHeader h2{
      margin:0;
      font-size:14px;
      letter-spacing:.3px;
      color:#dfe7ff;
      display:flex; align-items:center; gap:10px;
    }
    .tag{
      font-size:12px;
      color:var(--muted);
      border:1px solid var(--line);
      border-radius:999px;
      padding:6px 10px;
      background: rgba(255,255,255,.03);
    }

    .cardBody{padding:16px 18px}

    .formRow{
      display:grid;
      grid-template-columns: 1.2fr .6fr auto;
      gap:10px;
    }
    @media (max-width:820px){
      .formRow{grid-template-columns: 1fr; }
      .pill{display:none}
    }

    label{display:block; font-size:12px; color:var(--muted); margin:0 0 6px}
    input{
      width:100%;
      padding:12px 12px;
      border-radius:12px;
      border:1px solid var(--line);
      background: rgba(0,0,0,.22);
      color:var(--text);
      outline:none;
    }
    input::placeholder{color:rgba(168,179,214,.55)}
    input:focus{border-color: rgba(255,159,26,.5); box-shadow: 0 0 0 4px rgba(255,159,26,.10);}

    button{
      height:44px;
      padding:0 14px;
      border-radius:12px;
      border:1px solid rgba(255,159,26,.35);
      background: linear-gradient(135deg, rgba(255,159,26,.95), rgba(255,85,0,.85));
      color:#10142a;
      font-weight:700;
      cursor:pointer;
      box-shadow: 0 14px 30px rgba(255,159,26,.14);
    }
    button:disabled{opacity:.55; cursor:not-allowed; filter: grayscale(.4);}

    .hint{
      margin-top:10px;
      font-size:12px;
      color:var(--muted);
      display:flex; gap:12px; flex-wrap:wrap;
    }
    .hint code{
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace;
      background: rgba(255,255,255,.06);
      border:1px solid var(--line);
      padding:2px 6px;
      border-radius:8px;
      color:#dfe7ff;
    }

    .toast{
      margin-top:12px;
      padding:12px 12px;
      border-radius:14px;
      border:1px solid var(--line);
      background: rgba(255,255,255,.03);
      display:flex; align-items:flex-start; justify-content:space-between; gap:10px;
    }
    .toast strong{display:block; font-size:13px}
    .toast small{display:block; color:var(--muted); margin-top:3px; font-size:12px}
    .toast .right{display:flex; align-items:center; gap:10px}
    .badge{
      font-size:12px; font-weight:700;
      padding:7px 10px;
      border-radius:999px;
      border:1px solid var(--line);
      background: rgba(255,255,255,.04);
      color: var(--muted);
      display:inline-flex; align-items:center; gap:8px;
    }
    .badge .bDot{width:8px; height:8px; border-radius:50%}
    .b-broadcast .bDot{background:var(--warn); box-shadow:0 0 0 4px rgba(255,204,102,.12)}
    .b-mempool   .bDot{background:var(--ok);   box-shadow:0 0 0 4px rgba(43,228,167,.12)}
    .b-confirmed .bDot{background:var(--ok);   box-shadow:0 0 0 4px rgba(43,228,167,.12)}
    .b-error     .bDot{background:var(--bad);  box-shadow:0 0 0 4px rgba(255,92,122,.12)}

    .list{display:flex; flex-direction:column; gap:10px;}
    .item{
      border:1px solid var(--line);
      background: rgba(0,0,0,.18);
      border-radius: 14px;
      padding:12px 12px;
      display:grid;
      grid-template-columns: 1fr auto;
      gap:10px;
    }
    .itemTop{
      display:flex;
      align-items:center;
      justify-content:space-between;
      gap:10px;
      flex-wrap:wrap;
    }
    .meta{
      font-size:12px;
      color:var(--muted);
      margin-top:6px;
      display:flex;
      gap:10px;
      flex-wrap:wrap;
    }
    .mono{
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace;
      font-size:12px;
      color:#dfe7ff;
      background: rgba(255,255,255,.06);
      border:1px solid var(--line);
      padding:2px 6px;
      border-radius:8px;
    }
    .txid{word-break: break-all; line-height: 1.2;}
    .actions{display:flex; align-items:center; gap:8px; justify-content:flex-end;}
    .ghost{
      height:34px;
      padding:0 10px;
      border-radius:10px;
      border:1px solid var(--line);
      background: rgba(255,255,255,.03);
      color: var(--muted);
      font-weight:600;
      box-shadow:none;
    }

    .empty{
      border:1px dashed rgba(255,255,255,.18);
      background: rgba(255,255,255,.02);
      border-radius:14px;
      padding:18px;
      color:var(--muted);
      font-size:13px;
    }

    .footerNote{
      margin-top:14px;
      color:rgba(168,179,214,.65);
      font-size:12px;
    }
  </style>
</head>

<body>
  <div class="wrap">
    <header>
      <div class="brand">
        <div class="logo"></div>
        <div>
          <h1>Core Craft — TX Monitor</h1>
          <div class="subtitle">Do fluxo à ação: criação → broadcast → mempool → bloco</div>
        </div>
      </div>
      <div class="pill" title="Backend Flask rodando em 127.0.0.1:5000">
        <span class="dot" id="apiDot"></span>
        <span id="apiText">Conectando ao backend…</span>
      </div>
    </header>

    <div class="grid">
      <!-- Card 1: Envio -->
      <section class="card">
        <div class="cardHeader">
          <h2>Enviar transação <span class="tag">Signet / Bitcoin Core RPC</span></h2>
          <span class="tag" id="lastStatusTag">status: —</span>
        </div>

        <div class="cardBody">
          <div class="formRow">
            <div>
              <label for="address">Endereço destino</label>
              <input id="address" placeholder="tb1q..." autocomplete="off" />
            </div>

            <div>
              <label for="amount">Valor (BTC)</label>
              <input id="amount" placeholder="0.00002" autocomplete="off" />
            </div>

            <div style="display:flex; align-items:flex-end;">
              <button id="btnSend" onclick="sendTx()">Enviar</button>
            </div>
          </div>

          <div class="hint">
            <span>Dica: o front está em <code>localhost:8000</code> e o backend em <code>127.0.0.1:5000</code></span>
            <span>Atualiza status automaticamente a cada <code>2s</code></span>
          </div>

          <div class="toast" id="toast" style="display:none;">
            <div>
              <strong id="toastTitle">—</strong>
              <small id="toastBody">—</small>
            </div>
            <div class="right">
              <span class="badge b-broadcast" id="toastBadge">
                <span class="bDot"></span><span id="toastBadgeText">—</span>
              </span>
              <button class="ghost" onclick="hideToast()">Ok</button>
            </div>
          </div>
        </div>
      </section>

      <!-- Card 2: Lista -->
      <section class="card">
        <div class="cardHeader">
          <h2>Transações enviadas</h2>
          <div style="display:flex; gap:8px; align-items:center;">
            <span class="tag" id="countTag">0 itens</span>
            <button class="ghost" onclick="clearHistory()">Limpar</button>
          </div>
        </div>

        <div class="cardBody">
          <div id="list" class="list"></div>
          <div id="empty" class="empty">
            Nenhuma transação enviada ainda. Envie a primeira pelo card acima.
          </div>

          <div class="footerNote">
            Cada envio cria um item local nesta lista. Agora o front também consulta <code>/tx/&lt;txid&gt;</code> para atualizar confirmações antigas.
          </div>
        </div>
      </section>
    </div>
  </div>

<script>
  const API_BASE = "http://127.0.0.1:5000";

  // Histórico local (persistente)
  const STORAGE_KEY = "corecraft_tx_history_v2";
  let history = loadHistory();

  function nowIso(){ return new Date().toISOString(); }
  function fmtTime(iso){
    const d = new Date(iso);
    return d.toLocaleString();
  }

  function loadHistory(){
    try{
      const raw = localStorage.getItem(STORAGE_KEY);
      if(!raw) return [];
      const arr = JSON.parse(raw);
      return Array.isArray(arr) ? arr : [];
    }catch(e){ return []; }
  }
  function saveHistory(){
    localStorage.setItem(STORAGE_KEY, JSON.stringify(history));
  }

  function statusClass(status, confirmed){
    if(status === "error" || status === "unknown") return "b-error";
    if(confirmed || status === "confirmed") return "b-confirmed";
    if(status === "mempool") return "b-mempool";
    return "b-broadcast";
  }
  function statusLabel(status, confirmed){
    if(status === "error" || status === "unknown") return "erro";
    if(confirmed || status === "confirmed") return "confirmada";
    if(status === "mempool") return "mempool";
    return "broadcast";
  }

  function showToast(title, body, status="broadcast", confirmed=false){
    const toast = document.getElementById("toast");
    const badge = document.getElementById("toastBadge");
    const badgeText = document.getElementById("toastBadgeText");

    document.getElementById("toastTitle").innerText = title;
    document.getElementById("toastBody").innerText = body;

    badge.className = "badge " + statusClass(status, confirmed);
    badgeText.innerText = statusLabel(status, confirmed);

    toast.style.display = "flex";
  }
  function hideToast(){
    document.getElementById("toast").style.display = "none";
  }

  function setBackendIndicator(ok, text){
    const dot = document.getElementById("apiDot");
    const label = document.getElementById("apiText");
    label.innerText = text;

    if(ok){
      dot.style.background = "var(--ok)";
      dot.style.boxShadow = "0 0 0 4px rgba(43,228,167,.12)";
    }else{
      dot.style.background = "var(--bad)";
      dot.style.boxShadow = "0 0 0 4px rgba(255,92,122,.12)";
    }
  }

  async function sendTx(){
    const btn = document.getElementById("btnSend");
    const address = document.getElementById("address").value.trim();
    const amount = document.getElementById("amount").value.trim();

    if(!address || !amount){
      showToast("Campos obrigatórios", "Preencha endereço e valor antes de enviar.", "error", false);
      return;
    }

    btn.disabled = true;

    try{
      const res = await fetch(`${API_BASE}/send`, {
        method: "POST",
        headers: {"Content-Type":"application/json"},
        body: JSON.stringify({ address, amount })
      });

      const data = await res.json().catch(()=> ({}));

      if(!res.ok){
        const msg = data?.error || data?.message || `HTTP ${res.status}`;
        showToast("Falha ao enviar", msg, "error", false);
        btn.disabled = false;
        return;
      }

      const txid = data.txid;
      history.unshift({
        txid,
        address,
        amount,
        createdAt: nowIso(),
        status: "broadcast",
        confirmed: false,
        block_hash: null
      });
      saveHistory();
      render();

      showToast("Transação enviada", `txid: ${txid}`, "broadcast", false);
      document.getElementById("amount").value = "";

    }catch(e){
      showToast("Erro de rede", String(e), "error", false);
    }finally{
      btn.disabled = false;
    }
  }

  function clearHistory(){
    history = [];
    saveHistory();
    render();
    showToast("Histórico limpo", "Lista de transações removida do navegador.", "broadcast", false);
  }

  function copy(text){
    navigator.clipboard?.writeText(text).then(()=>{
      showToast("Copiado", text, "mempool", false);
    }).catch(()=>{
      showToast("Não foi possível copiar", "Seu navegador bloqueou clipboard.", "error", false);
    });
  }

  function render(){
    const list = document.getElementById("list");
    const empty = document.getElementById("empty");
    const countTag = document.getElementById("countTag");

    countTag.innerText = `${history.length} item${history.length === 1 ? "" : "s"}`;

    list.innerHTML = "";

    if(history.length === 0){
      empty.style.display = "block";
      return;
    }
    empty.style.display = "none";

    for(const item of history){
      const confirmed = !!item.confirmed;
      const sClass = statusClass(item.status, confirmed);
      const sLabel = statusLabel(item.status, confirmed);

      const blockInfo = item.block_hash
        ? `<span class="mono txid">bloco: ${item.block_hash}</span>`
        : `<span class="mono">bloco: —</span>`;

      const el = document.createElement("div");
      el.className = "item";
      el.innerHTML = `
        <div>
          <div class="itemTop">
            <span class="badge ${sClass}">
              <span class="bDot"></span>
              <span>${sLabel}</span>
            </span>
            <span class="mono">${fmtTime(item.createdAt)}</span>
          </div>

          <div class="meta">
            <span class="mono">destino: ${item.address}</span>
            <span class="mono">valor: ${item.amount} BTC</span>
          </div>

          <div class="meta" style="margin-top:8px;">
            <span class="mono txid">txid: ${item.txid}</span>
            ${blockInfo}
          </div>
        </div>

        <div class="actions">
          <button class="ghost" onclick="copy('${item.txid}')">Copiar txid</button>
          ${item.block_hash ? `<button class="ghost" onclick="copy('${item.block_hash}')">Copiar bloco</button>` : ``}
        </div>
      `;
      list.appendChild(el);
    }
  }

  // Atualiza o item ativo com base no /status (estado global do backend)
  function applyBackendState(st){
    const tag = document.getElementById("lastStatusTag");
    tag.innerText = `status: ${st?.status || "—"}`;

    const current = st?.current_txid;
    if(!current) return;

    const idx = history.findIndex(x => x.txid === current);
    if(idx === -1) return;

    history[idx].status = st.status || history[idx].status;
    history[idx].confirmed = !!st.confirmed;
    history[idx].block_hash = st.block_hash || history[idx].block_hash || null;

    saveHistory();
    render();
  }

  async function refreshOneTx(txid){
    try{
      const res = await fetch(`${API_BASE}/tx/${txid}`);
      if(!res.ok) return null;
      return await res.json();
    }catch(e){
      return null;
    }
  }

  // Atualiza TODAS as transações pendentes consultando /tx/<txid>
  async function refreshPendingTxs(){
    const pending = history.filter(x => !x.confirmed).slice(0, 6); // até 6 por tick

    let changed = false;

    for(const item of pending){
      const st = await refreshOneTx(item.txid);
      if(!st) continue;

      // status "unknown" não atualiza (evita sobrescrever)
      if(st.status && st.status !== "unknown"){
        item.status = st.status;
      }
      if(typeof st.confirmed === "boolean"){
        item.confirmed = st.confirmed;
      }
      if(st.block_hash){
        item.block_hash = st.block_hash;
      }

      // se confirmou agora, mostra toast
      if(item.confirmed && item.block_hash){
        // só exibe se antes estava sem bloco
        // (evita spam se recarregar)
        // não temos "antes" aqui, então só mostra se acabou de receber block_hash
        // heurística: se acabou de setar, "changed" vai ser true
      }

      changed = true;
    }

    if(changed){
      saveHistory();
      render();
    }
  }

  async function poll(){
    try{
      const res = await fetch(`${API_BASE}/status`);
      if(!res.ok) throw new Error(`HTTP ${res.status}`);
      const st = await res.json();

      setBackendIndicator(true, "Backend online");
      applyBackendState(st);

      // ✅ novo: também atualiza transações antigas
      await refreshPendingTxs();

    }catch(e){
      setBackendIndicator(false, "Backend offline");
    }
  }

  render();
  poll();
  setInterval(poll, 2000);
</script>
</body>
</html>
```

### **Colocando o sistema para rodar (backend + frontend)**

A partir da pasta do projeto:

```bash
cd corecraft_tx
```

**1) Rodar o backend (Flask)**

> Garanta que o Bitcoin Core já esteja rodando com RPC + ZMQ conforme o bitcoin.conf.
>

Em um terminal:

```bash
python3 backend.py
```

Você deve ver algo como:

- Flask escutando em `http://127.0.0.1:5000`
- logs do ZMQ quando surgirem `hashtx` e `hashblock`

**2) Rodar o frontend (servidor HTTP simples)**

Em **outro** terminal (na mesma pasta `corecraft_tx/`):

```bash
python3 -m http.server 8000
```

Isso sobe um servidor estático e evita os problemas de CORS / paths relativos que surgem ao abrir o HTML direto no navegador.

Agora abra no navegador:

- `http://localhost:8000/frontend.html`

**3) Teste rápido**

1. Cole um endereço de destino (signet/regtest, conforme sua rede).
2. Informe um valor (ex.: `0.00002`).
3. Clique em **Enviar**.
4. Acompanhe o ciclo no painel:
- `broadcast` → `mempool` → `confirmed`
- `block_hash` deve aparecer quando confirmar.

---

**Print do sistema rodando**

Abaixo podemos ver o sistema funcionando:


> Ilustração original indisponível. Consulte também o [material complementar](atividade-pratica.pdf).


---

Com esta Mentoria Prática 03, fechamos o ciclo mais importante do Core Craft: sair da observação passiva do estado (RPC) e do fluxo (ZMQ) para **atuar diretamente na rede**, como um sistema real faria em produção. O backend Python não apenas lê o mundo, ele **constrói uma transação**, **seleciona UTXOs**, **define taxa e troco**, **assina**, **transmite** e então **acompanha o caminho completo** da própria ação: *broadcast → mempool → bloco*. Isso consolida, de forma prática, a ideia central do programa: o Bitcoin Core é o motor de consenso, mas o **produto de software nasce na fronteira**, onde o backend traduz eventos e fotografias do node em decisões, estados derivados e interfaces claras. A partir daqui, estamos prontos para o Hackathon: evoluir de “enviar uma tx” para pipelines mais robustos (múltiplas transações, filas, regras de negócio, observabilidade e tolerância a falhas), mantendo o mesmo princípio arquitetural que guia todo o Core Craft.



Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
