# Mempool, políticas e comportamento do node

**Programa Core Craft**

por Rafael Santos

Atualizado em: 9/01/2026 ∙ 30 min leitura

Integrar sistemas com o Bitcoin Core significa, na prática, **observar e reagir a diferentes estados internos do node**, cada um com natureza, estabilidade e dinâmica próprias.

Entre esses estados estão:

- **Rede P2P** → conexões, propagação, latência
- **Mempool** → transações não confirmadas
- **Validação** → aplicação das regras de consenso
- **UTXO set (chainstate)** → estado confirmado
- **Blocos (storage)** → histórico persistente

Esses estados **não são acessados diretamente**.

Eles são expostos apenas por **interfaces deliberadas**, principalmente **RPC** e **ZMQ**.

Nesta aula, vamos focar no **mempool**, porque ele é o estado que **melhor evidencia, de forma imediata e observável**, os desafios reais de integração com o Bitcoin Core:

- decisões locais
- alta volatilidade
- dependência de tempo e rede
- ausência de garantias

O mempool funciona aqui como um **laboratório**.

Tudo o que você aprender observando o mempool **se aplica, em graus diferentes**, aos demais estados do node.

---

**O mempool existe porque o Bitcoin não é síncrono**

O Bitcoin não foi projetado para confirmar transações instantaneamente.

Entre, a criação de uma transação e sua inclusão em um bloco, existe um intervalo de tempo **incerto**. O **mempool** representa exatamente esse intervalo.

Mas é fundamental entender:

> O mempool não faz parte do consenso.
>

Ele é:

- local
- temporário
- descartável
- baseado em políticas

Cada node mantém o seu próprio mempool, de forma independente.

---

**Consenso vs políticas locais: por que o mempool diverge**

**Consenso**

Define o que é **válido para toda a rede**:

- regras de scripts
- estrutura de transações
- regras de blocos
- validação de UTXOs

Violação de consenso implica isolamento do node.

---

**Políticas locais**

Definem o que o node:

- aceita
- mantém
- propaga

Exemplos:

- taxa mínima de relay
- limites de tamanho
- RBF
- expiração
- regras anti-spam

Essas políticas:

- variam entre nodes
- não são sincronizadas
- não afetam consenso

O resultado é que Mempools diferentes não são erro, são consequência direta do design do Bitcoin.

---

### Observando o mempool na prática (RPC na mainnet)

Para **sentir** o comportamento real do mempool, a **mainnet é o ambiente ideal**.

Na mainnet:

- transações entram constantemente
- taxas variam o tempo todo
- o mempool nunca está estático

Isso torna a dinâmica **imediatamente visível**.

**Script mínimo em Python (RPC)**

Este script **não integra nenhum sistema**.

Ele apenas observa o estado local do node ao longo do tempo.

```python
import time
import requests
from requests.auth import HTTPBasicAuth

RPC_URL = "http://127.0.0.1:58443"
AUTH = HTTPBasicAuth("teste", "teste")

def rpc(method, params=[]):
    payload = {
        "jsonrpc": "1.0",
        "id": "corecraft",
        "method": method,
        "params": params
    }
    r = requests.post(RPC_URL, json=payload, auth=AUTH)
    return r.json()["result"]

while True:
    info = rpc("getmempoolinfo")
    print(
        f"txs={info['size']} | "
        f"bytes={info['bytes']} | "
        f"total_fee={info['total_fee']}"
    )
    time.sleep(10)
```

Exemplo de saída:

```
txs=71 | bytes=106046 | total_fee=0.02427582
txs=2 | bytes=469 | total_fee=6.99e-06
txs=27 | bytes=3894 | total_fee=9.281e-05
txs=28 | bytes=4035 | total_fee=9.422e-05
txs=29 | bytes=6125 | total_fee=0.00028035
txs=30 | bytes=6774 | total_fee=0.00030603
```

Observe:

- os números mudam continuamente
- não existe estabilidade
- não há “versão final” do estado

👉 **Esse comportamento não corresponde a um banco de dados.**

---

**Onde o mempool está na arquitetura do Bitcoin Core**

Conceitualmente:

```
Chainstate (UTXO set)
        ↑
   Validação
        ↑
     Mempool
```

- **Chainstate** → persistente, confirmado
- **Validação** → regras de consenso
- **Mempool** → estado transitório mantido em memória

Ao reiniciar o node:

- o chainstate permanece
- o mempool pode ser completamente descartado

Isso é comportamento esperado, não exceção.

---

**RPC mostra estado; ZMQ mostra comportamento**

As duas principais interfaces do Bitcoin Core têm papéis distintos:

- **RPC** responde:

    > “Como o node está agora?”
    >
- **ZMQ** responde:

    > “O que acabou de acontecer?”
    >

Essa diferença será essencial para qualquer integração real.

---

### ZMQ: observando fluxo — mempool × blocos

Nem todos os eventos do Bitcoin Core têm a mesma **dinâmica**, nem o mesmo **peso operacional**. A comparação entre **eventos de mempool** e **eventos de blocos** deixa isso claro.

---

**Eventos de mempool: alta frequência, baixa estabilidade**

Eventos de mempool representam:

- chegada de novas transações
- substituições (RBF)
- conflitos
- remoções

Esses eventos:

- acontecem continuamente
- podem ocorrer em rajadas
- não garantem permanência
- não garantem confirmação

Na prática, monitorar o mempool via ZMQ significa observar um **fluxo intenso e instável**.

**Exemplo ilustrativo (ZMQ — mempool)**

```python
import zmq
import time

ctx = zmq.Context()
sock = ctx.socket(zmq.SUB)
sock.connect("tcp://127.0.0.1:18122")
sock.setsockopt_string(zmq.SUBSCRIBE,"rawtx")

print("Monitorando eventos de mempool...")

while True:
    topic, msg, seq = sock.recv_multipart()
    print(f"[{time.strftime('%H:%M:%S')}] evento de mempool")
```

Exemplo de saída:

```bash
Monitorando eventos de mempool...
...
[15:11:11] evento de mempool
[15:11:11] evento de mempool
[15:11:11] evento de mempool
[15:11:11] evento de mempool
[15:11:16] evento de mempool
[15:11:16] evento de mempool
[15:11:16] evento de mempool
[15:11:16] evento de mempool
[15:11:16] evento de mempool
[15:11:16] evento de mempool
[15:11:16] evento de mempool
[15:11:16] evento de mempool
...
```

Esse tipo de evento é útil para:

- UX em tempo real
- métricas
- estimativas
- reações rápidas

Mas **não** para decisões finais.

---

**Eventos de blocos: baixa frequência, alta estabilidade**

Eventos de blocos representam:

- avanço do consenso
- confirmação de transações
- mudança efetiva do estado global

Na mainnet:

- blocos surgem, em média, a cada ~10 minutos
- eventos são raros
- cada evento carrega **alto peso semântico**

### Exemplo ilustrativo (ZMQ — blocos)

```python
import zmq
import time

ctx = zmq.Context()
sock = ctx.socket(zmq.SUB)
sock.connect("tcp://127.0.0.1:38333")
sock.setsockopt_string(zmq.SUBSCRIBE,"rawblock")

print("Monitorando eventos de blocos...")

while True:
    topic, msg, seq = sock.recv_multipart()
    print(f"[{time.strftime('%H:%M:%S')}] novo bloco recebido")
```

Exemplo de saída:

```bash
Monitorando eventos de blocos...
[10:43:58] novo bloco recebido
```

Esses eventos são usados para:

- liquidação
- contabilidade
- confirmação definitiva

---

**Comparação direta**

| Aspecto | Mempool | Blocos |
| --- | --- | --- |
| Frequência | Alta | Baixa |
| Estabilidade | Baixa | Alta |
| Consenso | ❌ | ✅ |
| Garantia de permanência | ❌ | ✅ |
| Uso típico | UX, reação | Liquidação |

> Nem todo evento deve ser tratado da mesma forma.
>

Sistemas bem projetados:

- reagem rapidamente ao mempool
- confirmam decisões apenas com blocos

### O ciclo real de uma transação no mempool

Uma transação pode:

- entrar no mempool
- ser substituída
- expirar
- desaparecer após um bloco
- nunca confirmar

Nada disso é exceção.

> O mempool é instável por definição.
>

---

**O que isso ensina sobre integrações reais**

Por isso:

- exploradores não tratam o mempool como verdade final
- wallets aguardam confirmações
- exchanges exigem múltiplos blocos

O mempool é útil para:

- observação
- UX
- estimativas
- reação

Não para:

- liquidação
- garantias
- decisões finais

---

**O mempool como caso representativo**

Tudo o que você observou:

- estado local
- decisões independentes
- instabilidade
- ausência de garantias

**não é exclusivo do mempool**.

Esses mesmos princípios reaparecem:

- na propagação P2P
- na validação
- nas projeções do UTXO set
- no acesso a blocos

O mempool apenas torna esses efeitos **mais visíveis mais cedo**.

---

Nessa aula, usamos o mempool como **laboratório** para entender o Bitcoin Core como sistema vivo. Na próxima, vamos:

- mapear **todos os estados do node**
- relacioná-los com **RPC e ZMQ**
- entender onde entram bibliotecas auxiliares
- discutir padrões corretos de integração

---

> Bitcoin Core não é um banco de dados.
>
>
> Ele é um conjunto de estados vivos, expostos apenas por projeções e eventos.
>
> Seu sistema não os controla, **ele reage a eles**.
>



Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
