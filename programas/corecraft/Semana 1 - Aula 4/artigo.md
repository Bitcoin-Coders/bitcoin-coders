# Interfaces, APIs e padrões reais de integração com Bitcoin Core

**Programa Core Craft**

por Rafael Santos

Atualizado em: 10/01/2026 ∙ 30 min leitura

Até aqui, você já entendeu algo fundamental:

> Bitcoin Core não é uma API.
É uma máquina de estados distribuída.
>

Nas aulas anteriores, vimos o node rodando, observamos estados reais, acompanhamos eventos da mempool e entendemos por que RPC e ZMQ existem como **fronteiras deliberadas** e não como conveniências.

Esta aula existe para responder à pergunta inevitável que surge depois disso:

> Como sistemas reais se integram corretamente com o Bitcoin Core?
>

Aqui, a integração acontece de vez.

---

**O problema real da integração**

Antes de falar de ferramentas, é importante reforçar o problema estrutural:

- Bitcoin Core mantém **múltiplos estados internos**
- Esses estados são:
    - locais
    - mutáveis
    - parcialmente observáveis
    - sujeitos a divergência e reorganizações
- Não existe uma “fonte única da verdade” instantânea

Por isso:

> Integração não é “buscar dados”.
Integração é observar estados, reagir a eventos e tomar decisões sob incerteza.
>

RPC e ZMQ não são atalhos. Eles são **contratos de integração** cuidadosamente definidos.

---

### Mapa geral — Estados × Interfaces

Vamos organizar o node mentalmente.

**Estados principais dentro do Bitcoin Core**

| Estado interno | O que representa |
| --- | --- |
| **P2P** | Conexões, mensagens, propagação |
| **Mempool** | Transações conhecidas e não confirmadas |
| **Validação** | Regras de consenso e política |
| **UTXO set** | Estado econômico atual |
| **Blocos** | Histórico validado |

Esses estados **não são APIs**. Eles não foram projetados para consumo direto por sistemas externos.

**Como esses estados são observados corretamente**

| Estado | Interface |
| --- | --- |
| **P2P** | Indiretamente (comportamento, métricas, logs) |
| **Mempool** | RPC + ZMQ |
| **Validação** | RPC (resultado, não processo) |
| **UTXO set** | RPC |
| **Blocos** | RPC + ZMQ |

📌 **O que não existe**:

- API direta para `chainstate/`
- API direta para `blocks/`
- Garantia de consistência instantânea

Esses diretórios são **storage interno**, não contratos de integração.

> Ler arquivos internos é acoplamento, não integração.
>

---

### RPC na prática — request / response

RPC é a interface clássica do Bitcoin Core.

**Modelo mental correto**

- Comunicação síncrona
- Pedido → resposta
- Sempre uma **fotografia do estado local**

Isso é poderoso (e limitado). **RPCs realmente são usados em integrações reais.**

Abaixo temos listas (não exaustivas) de comandos RPC que aparecem na prática.

**Consultas de estado**

- `getblockchaininfo`
- `getmempoolinfo`
- `getnetworkinfo`

Usadas para:

- health checks
- dashboards
- lógica de decisão

**Leitura de chainstate**

- `getblock`
- `getblockheader`
- `gettxout`
- `getrawtransaction`

Base de:

- explorers
- serviços de verificação
- backends de wallet

**Envio de transações**

- `sendrawtransaction`
- `testmempoolaccept`

Usadas por:

- wallets
- exchanges
- gateways de pagamento

**Fee e política**

- `estimatesmartfee`
- `getmempoolentry`

Essenciais para qualquer sistema que **cria transações**.

**Limitações naturais do RPC**

RPC responde perguntas, mas:

- não emite eventos
- exige polling para observação contínua
- escala mal quando usado ingenuamente

> RPC mostra fotografias.
>
>
> Ele não conta a história.
>

É aqui que entra o ZMQ.

---

### ZMQ na prática — sistemas orientados a eventos

ZMQ não é uma “API alternativa”. Ele representa **outro modelo de integração**.

**Modelo mental correto**

- Stream de eventos
- Publicação contínua
- Reatividade

Enquanto RPC mostra **o estado**, ZMQ mostra **as transições de estado**.

**Eventos usados na prática**

**Mempool**

- transações entrando
- transações saindo
- dinâmica rápida e instável

**Blocos**

- novo bloco conectado
- novo estado confirmado
- Fluxo mais lento, mais estável e economicamente relevante.

---

### Mini-sistema: ZMQ detecta bloco → RPC consulta → navegador exibe estatísticas

Este exemplo demonstra **o padrão real de mercado**:

> **ZMQ detecta o evento**
>
>
> **RPC consulta os dados completos**
>
> **A aplicação expõe o resultado**
>

Pré-requisito no Bitcoin Core (`bitcoin.conf` - utilizaremos na signet)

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

zmqpubrawtx=tcp://127.0.0.1:58332
zmqpubrawblock=tcp://127.0.0.1:58333
zmqpubhashblock=tcp://127.0.0.1:58334
```

**Código (Python): ZMQ + RPC + HTTP (Flask)**

Instale dependências:

```bash
sudo apt install -y python3-flask python3-zmq python3-requests
```

ou

```bash
pip install pyzmq flask requests
```

Script único (`block_watch_dashboard.py`):

```python
import os
import time
import json
import threading
from datetime import datetime, timezone

import zmq
import requests
from flask import Flask, jsonify, render_template_string

# =========================
# Config
# =========================
ZMQ_URL = os.getenv("ZMQ_URL","tcp://127.0.0.1:58334")
RPC_URL = os.getenv("RPC_URL","http://127.0.0.1:58443")
RPC_USER = os.getenv("RPC_USER","teste")
RPC_PASS = os.getenv("RPC_PASS","teste")

# =========================
# Estado em memória (último bloco observado)
# =========================
STATE = {
"last_seen_at":None,
"best_height":None,
"block_hash":None,
"block_time":None,
"tx_count":None,
"total_out_sats":None,
"total_fee_sats":None,
"avg_fee_rate_sat_vb":None,
}

# =========================
# Converte LE e BE
# =========================
def decode_hashblock(body: bytes) -> str:
    """
    ZMQ hashblock: em geral vem little-endian. Mas, para evitar pegadinha,
    tentamos as duas formas e escolhemos a que o RPC reconhece.
    """
    h_be = body.hex()
    h_rev = body[::-1].hex()

    # Tenta validar com getblockheader (barato)
    try:
        rpc_call("getblockheader", [h_rev])
        return h_rev
    except Exception:
        pass

    try:
        rpc_call("getblockheader", [h_be])
        return h_be
    except Exception:
        pass

    # Se nenhuma funcionar, devolve a reversa (mais comum) e deixa o erro aparecer no log
    return h_rev

# =========================
# JSON-RPC helper
# =========================
def rpc_call(method, params=None):
    payload = {
        "jsonrpc": "1.0",
        "id": "corecraft",
        "method": method,
        "params": params or []
    }

    r = requests.post(
        RPC_URL,
        auth=(RPC_USER, RPC_PASS),
        json=payload,
        timeout=15
    )
    r.raise_for_status()
    data = r.json()

    if data.get("error"):
        raise RuntimeError(data["error"])

    return data["result"]

# =========================
# Atualiza estatísticas do bloco via RPC
# =========================
def update_block_stats(block_hash: str):
# 1) Pega altura e timestamp (getblockheader é barato)
    header = rpc_call("getblockheader", [block_hash])
    height = header.get("height")
    blk_time = header.get("time")

# 2) Pega estatísticas agregadas (rápido e "real life" p/ dashboards)
# getblockstats existe há bastante tempo e é excelente para esse tipo de painel
    stats = rpc_call("getblockstats", [block_hash])

# Campos comuns:
# - txs: quantidade de tx
# - total_out: valor total de outputs (satoshis)
# - totalfee: taxa total (satoshis) [quando disponível no stats]
# - avgfeerate: taxa média (sat/vB) [quando disponível]
    txs = stats.get("txs")
    total_out = stats.get("total_out")
    total_fee = stats.get("totalfee")
    avgfeerate = stats.get("avgfeerate")

    STATE.update({
    "last_seen_at": datetime.now(timezone.utc).isoformat(),
    "best_height": height,
    "block_hash": block_hash,
    "block_time": (
        datetime.fromtimestamp(blk_time, tz=timezone.utc).isoformat()
        if blk_time else None
    ),
    "tx_count": txs,
    "total_out_sats": total_out,
    "total_fee_sats": total_fee,
    "avg_fee_rate_sat_vb": avgfeerate,
    })

# =========================
# Thread: subscriber ZMQ
# =========================
def zmq_subscriber_loop():
    ctx = zmq.Context.instance()
    sock = ctx.socket(zmq.SUB)

    print("[ZMQ] conectando em:", ZMQ_URL)
    sock.connect(ZMQ_URL)

    sock.setsockopt_string(zmq.SUBSCRIBE, "hashblock")
    print("[ZMQ] subscribe: hashblock")

    while True:
        try:
            topic, body, seq = sock.recv_multipart()
            topic = topic.decode("utf-8", errors="replace")
            print("[ZMQ] recebido:", topic, "len(body)=", len(body))

            if topic == "hashblock":
                block_hash = decode_hashblock(body)
                print("[ZMQ] novo bloco:", block_hash)
                update_block_stats(block_hash)

        except Exception as e:
            print("[ZMQ] erro:", repr(e))
            time.sleep(1)

# =========================
# HTTP (Flask): dashboard simples
# =========================
app = Flask(__name__)

HTML = """
<!doctype html>
<html>
<head>
  <meta charset="utf-8"/>
  <meta http-equiv="refresh" content="5">
  <title>Core Craft — Bloco (ZMQ → RPC)</title>
  <style>
    body { font-family: system-ui, sans-serif; margin: 32px; }
    .card { border: 1px solid #ddd; border-radius: 12px; padding: 16px; max-width: 720px; }
    .k { color: #666; font-size: 14px; margin-top: 10px; }
    .v { font-size: 18px; font-weight: 600; }
    code { background: #f4f4f4; padding: 2px 6px; border-radius: 6px; }
  </style>
</head>
<body>
  <h1>Core Craft — Evento de Bloco via ZMQ</h1>
  <p>Este painel é atualizado quando chega um <code>hashblock</code> pelo ZMQ e o sistema consulta o bloco via RPC.</p>

  <div class="card">
    <div class="k">Último evento visto</div>
    <div class="v">{{ s.last_seen_at or "—" }}</div>

    <div class="k">Altura</div>
    <div class="v">{{ s.best_height if s.best_height is not none else "—" }}</div>

    <div class="k">Hash</div>
    <div class="v"><code>{{ s.block_hash or "—" }}</code></div>

    <div class="k">Hora do bloco (UTC)</div>
    <div class="v">{{ s.block_time or "—" }}</div>

    <div class="k">Transações</div>
    <div class="v">{{ s.tx_count if s.tx_count is not none else "—" }}</div>

    <div class="k">Total de outputs (sats)</div>
    <div class="v">{{ s.total_out_sats if s.total_out_sats is not none else "—" }}</div>

    <div class="k">Fee total (sats)</div>
    <div class="v">{{ s.total_fee_sats if s.total_fee_sats is not none else "—" }}</div>

    <div class="k">Fee rate médio (sat/vB)</div>
    <div class="v">{{ s.avg_fee_rate_sat_vb if s.avg_fee_rate_sat_vb is not none else "—" }}</div>
  </div>

  <p style="margin-top:16px;">
    API JSON: <a href="/api/last-block">/api/last-block</a>
  </p>
</body>
</html>
"""

@app.get("/")
def index():
    return render_template_string(HTML, s=STATE)

@app.get("/api/last-block")
def api_last_block():
    return jsonify(STATE)

def main():
    t = threading.Thread(target=zmq_subscriber_loop, daemon=True)
    t.start()
    app.run(host="127.0.0.1", port=8080, debug=False)

if __name__ =="__main__":
    main()
```

**Como rodar:**

```bash
python block_watch_dashboard.py
# Abra: http://127.0.0.1:8080
```

Podemos ver nosso mini-sistema no navegador quando um bloco chega:


> Ilustração original indisponível. Consulte também o [material complementar](material.pdf).


Este mini-sistema implementa o padrão mais comum de integração com o Bitcoin Core: **ZMQ como mecanismo de detecção de eventos** e **RPC como fonte de dados detalhados**. O subscriber ZMQ escuta o tópico `hashblock` e reage imediatamente quando um novo bloco é conectado. A partir desse evento, o sistema consulta o node via RPC para obter estatísticas agregadas do bloco (`getblockheader` e `getblockstats`) e mantém esses dados em memória. Um endpoint HTTP simples permite visualizar o resultado no navegador, sem polling constante no node. O ponto central é que **o evento não carrega o estado completo**, ele apenas dispara a consulta correta no momento certo.

---

### Bibliotecas auxiliares

Aqui é importante ser preciso. Não existe SDK oficial de Bitcoin.

Isso é uma decisão consciente do projeto.

**Onde entram as bibliotecas auxiliares**

Elas existem para resolver **problemas locais de desenvolvimento**, não para abstrair o sistema distribuído.

Dois grupos são comuns:

1. Wrappers de RPC
2. Bibliotecas de protocolo (transações, scripts, assinaturas)

---

**O que é o `python-bitcoinlib`?**

O `python-bitcoinlib` é uma biblioteca de **baixo nível** que implementa estruturas e regras do **protocolo Bitcoin** em Python.

Ela fornece:

- estruturas de transações (`CTransaction`)
- inputs, outputs, scripts
- serialização e desserialização
- hashing correto (endianness, formatos, etc.)

O que ela **não faz**:

- não fala com a rede
- não valida consenso
- não decide aceitação em mempool
- não sabe o estado do blockchain

Em outras palavras:

> O Bitcoin Core sabe o que é verdade.
>
>
> O `python-bitcoinlib` sabe **como os dados são estruturados**.
>

Ela é usada para:

- criar transações corretamente
- inspecionar transações recebidas via RPC
- evitar erros manuais ao lidar com hex e bytes

---

### Mini-sistema: inspeção de transações usando `python-bitcoinlib`

Instalação:

```bash
sudo apt install python3-bitcoinlib python3-requests
```

Código (`tx_inspector.py`):

```python
import os
import requests
from bitcoin.core import CTransaction, b2lx

RPC_URL = os.getenv("RPC_URL", "http://127.0.0.1:58443")
RPC_USER = os.getenv("RPC_USER", "teste")
RPC_PASS = os.getenv("RPC_PASS", "teste")

def rpc_call(method, params=None):
    payload = {
        "jsonrpc": "1.0",
        "id": "corecraft",
        "method": method,
        "params": params or []
    }
    r = requests.post(RPC_URL, auth=(RPC_USER, RPC_PASS), json=payload, timeout=15)
    r.raise_for_status()
    data = r.json()
    if data.get("error"):
        raise RuntimeError(data["error"])
    return data["result"]

def summarize_tx(raw_hex: str):
    # Parse da transação a partir do hex
    tx = CTransaction.deserialize(bytes.fromhex(raw_hex))

    # TXID
    txid = b2lx(tx.GetTxid())

    vin_count = len(tx.vin)
    vout_count = len(tx.vout)
    total_out_sats = sum(int(v.nValue) for v in tx.vout)

    # Tamanho em bytes da serialização (didático)
    size_bytes = len(tx.serialize())

    return {
        "txid": txid,
        "vin": vin_count,
        "vout": vout_count,
        "total_out_sats": total_out_sats,
        "size_bytes": size_bytes,
    }

def main():
    best_hash = rpc_call("getbestblockhash")
    block = rpc_call("getblock", [best_hash, 2])  # verbosity=2 inclui hex das txs

    print("Bloco:", best_hash)
    print("Altura:", block["height"])
    print("Txs:", len(block["tx"]))
    print("----")

    for i, txinfo in enumerate(block["tx"][:10]):
        s = summarize_tx(txinfo["hex"])

        print(
            f"[{i}] {s['txid']} "
            f"vin={s['vin']} "
            f"vout={s['vout']} "
            f"total_out={s['total_out_sats']} sats "
            f"size={s['size_bytes']}B"
        )

if __name__ == "__main__":
    main()
```

Rodando o código python, temos a saída:

```bash
Bloco: 0000000c1d4cf76b7662c4767171528a70e2d1b30c1065c11efa7f5bfbb93462
Altura: 290088
Txs: 33
----
[0] 78687b33ee0e2f30b4a04c37dbe1f0dc1c060d891d0bb209461b7f4f1a949ff3 vin=1 vout=2 total_out=2500349164 sats size=261B
[1] bf3fcae040160d06db5d79bce9987eba96dc700e65f55ab0d509f0fb7990efd7 vin=1 vout=1 total_out=199999656 sats size=442B
[2] 8cdb1d3db5d32fc553b2a2ff6855a3e83a975d953881d2b1cf122dba188b65c4 vin=1 vout=1 total_out=99965800 sats size=438B
[3] 46e994e2906050fdf8a7b797362676fe17a5fac41097c0528cd6973a81d65b4e vin=1 vout=1 total_out=12466050 sats size=433B
[4] 8b0d1aff7caf282a8003950f9be7ac08dac2bd821142688db2146645f8564abc vin=1 vout=2 total_out=107929267052 sats size=188B
[5] 24d1a7075826bf866bdd982a3d014f3ddc6740617b01055918c53a82254f0813 vin=1 vout=2 total_out=107929266715 sats size=188B
[6] 39c18eef7c31d9f5b1eb36ebd25e1668b54416b271db95f2c11bda54558a518d vin=1 vout=2 total_out=107929266373 sats size=188B
[7] a9faf3e454cdab813c20c6e92b1a5b930efae3b2466ca5b2c402023cdf4a0820 vin=1 vout=2 total_out=107929266031 sats size=188B
[8] c0b441e51f03432101976ca13576db239be9fc99321d67330698ce55ebe9af5a vin=1 vout=2 total_out=107929265689 sats size=188B
[9] a851d21567ba8db746eb7be386750b9a4624bb61d1ffa97124d243f4d82c8554 vin=1 vout=2 total_out=107929265347 sats size=188B
```

Neste mini-sistema, o Bitcoin Core continua sendo a **fonte de verdade**, acessada via RPC para obter blocos e transações em formato bruto. A biblioteca `python-bitcoinlib` entra apenas para resolver o problema de **parse correto e seguro** das transações, convertendo o hex em estruturas tipadas (`CTransaction`). Isso permite inspecionar inputs, outputs, tamanhos e valores sem lidar manualmente com serialização binária. O ponto-chave é que a biblioteca melhora drasticamente a **ergonomia e a segurança do código**, mas **não substitui** RPC, ZMQ, nem resolve problemas de confirmação, reorganização ou consenso.

---

### Padrões reais de integração no mercado

Sistemas reais seguem padrões conservadores **porque eventos em Bitcoin não representam verdade econômica imediata**. Blocos, transações e sinais de rede são **informação observada**, não **finalidade garantida**. A rede é probabilística, sujeita a reorganizações, latência, falhas locais e divergência temporária entre nós.

**Explorers**

- RPC para leitura determinística do estado local
- ZMQ apenas para **detectar eventos**
- confirmação baseada em **profundidade de cadeia**, não em eventos isolados

**Wallets**

- RPC para criação e envio de transações
- ZMQ para acompanhar mempool e novos blocos
- decisões feitas **localmente**, assumindo que o nó pode estar temporariamente errado

**Exchanges**

- múltiplos nodes independentes
- confirmação tardia e conservadora
- separação clara entre:
    - **observação** (eventos, sinais, notificações)
    - **decisão econômica** (crédito, débito, liquidação)

Padrão recorrente:

> Evento ≠ verdade final
>
>
> Eventos são gatilhos operacionais,
>
> **confirmação é uma decisão econômica.**
>

---

Depois desta aula, fica claro que:

- Bitcoin Core é um sistema vivo
- RPC e ZMQ são interfaces complementares
- Integração correta exige:
    - aceitar incerteza
    - projetar para eventos
    - confirmar com blocos
- Bibliotecas ajudam o desenvolvedor, não o sistema
- Arquitetura vem antes de ferramentas



Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
