# Pipeline de Mensagens no Bitcoin Core

por Rafael Santos

Atualizado em: 14/02/2026 ∙ 30 min leitura

No artigo anterior vimos como o peer é aceito protocolarmente. Agora começa o que realmente sustenta a rede: **o fluxo contínuo de mensagens.**

Depois do `VERACK`, o peer deixa de ser apenas “compatível” e passa a ser:

- uma fonte de dados
- um consumidor de dados
- parte ativa do estado distribuído

Este artigo explica como o Bitcoin Core processa mensagens P2P internamente, sem entrar ainda em validação profunda de consenso.

### **O ponto de entrada: `ProcessMessage()`**

Arquivo:

```
src/net_processing.cpp
```

Função (simplificada):

```cpp
void PeerManagerImpl::ProcessMessage(CNode& pfrom,
                                     const std::string& msg_type,
                                     CDataStream& vRecv,
                                     const std::chrono::microseconds time_received)
{
    if (msg_type == NetMsgType::INV) {
        ProcessInvMessage(pfrom, vRecv);
    }
    else if (msg_type == NetMsgType::GETDATA) {
        ProcessGetDataMessage(pfrom, vRecv);
    }
    else if (msg_type == NetMsgType::TX) {
        ProcessTxMessage(pfrom, vRecv);
    }
    else if (msg_type == NetMsgType::BLOCK) {
        ProcessBlockMessage(pfrom, vRecv);
    }
    ...
}
```

A implementação real é maior e mais defensiva, mas estruturalmente é isso.

**ProcessMessage()** trata dezenas de tipos de mensagem.

Focamos no “núcleo do relay” pós-handshake (propagação de dados):

- INV → GETDATA → (TX|BLOCK)

As demais mensagens se organizam em famílias auxiliares:

- negociação de capacidades (ex.: SENDCMPCT, WTXIDRELAY)
- sincronização de headers/compact blocks (ex.: GETHEADERS, CMPCTBLOCK)
- descoberta de peers (GETADDR, ADDRV2)
- manutenção da conexão (PING/PONG)
- mecanismos para clientes leves (BIP37 bloom filters e BIP157/158 compact filters)

---

**Como ela é chamada**

Fluxo real (simplificado):

```cpp
Socket (net.cpp)
→ CNode (buffer de mensagens recebidas)
→ ThreadMessageHandler()
→ PeerManagerImpl::ProcessMessages()
→ ProcessMessage()
```

1. `net.cpp` lê bytes do socket.
2. Os bytes são convertidos em `CNetMessage`.
3. As mensagens são armazenadas no `CNode`.
4. A thread `ThreadMessageHandler()` percorre os peers.
5. Para cada mensagem pendente, chama `PeerManagerImpl::ProcessMessages()`.
6. Finalmente, `ProcessMessage()` é invocado.

### **Fluxo geral do pipeline**

Conceitualmente:

```
Recebimento (socket)
→ Decodificação
→ Roteamento por tipo
→ Validação estrutural
→ Agendamento interno
→ Atualização de estado
→ (Opcional) Relay
```

Separando claramente as etapas:

| Etapa | Responsável | O que acontece |
| --- | --- | --- |
| Recebimento | `net` | bytes chegam do socket |
| Parsing | `CNetMessage` | cabeçalho + payload |
| Roteamento | `ProcessMessage()` | identifica tipo |
| Validação estrutural | handlers específicos | checagens básicas |
| Agendamento | validation / mempool | passa adiante |
| Relay | announcement logic | decide retransmitir |

Importante:

> Nem toda mensagem vira validação.
>
>
> Nem toda mensagem vira relay.
>
> Nem toda mensagem vira armazenamento.
>

O node é seletivo.

### **INV e GETDATA — o protocolo de anúncio**

Essas duas mensagens formam o núcleo do mecanismo de propagação e sincronização no Bitcoin.

O modelo é simples e elegante:

1. Um peer anuncia que possui algo.
2. O outro decide se quer baixar.
3. Se quiser, envia um pedido explícito.

É um protocolo **pull-based**, não push.

---

**INV — anúncio de objetos**

Um peer diz:

> “Eu tenho esses objetos.”
>

Formato conceitual:

```cpp
INV
  type: TX or BLOCK
  hash: <objeto>
```

No Bitcoin Core atual, o tratamento ocorre dentro de:

```cpp
if (msg_type == NetMsgType::INV)
```

De forma simplificada, o fluxo é:

```cpp
std::vector<CInv> vInv;
vRecv >> vInv;

if (vInv.size() > MAX_INV_SZ) {
    Misbehaving(...);
    return;
}

for (CInv& inv : vInv) {
    if (inv.IsMsgBlk()) {
        // Atualiza disponibilidade do bloco
        // Pode disparar getheaders (headers-first)
    } else if (inv.IsGenTxMsg()) {
        // Registra anúncio da transação
        // Agenda possível download
    }
}
```

---

**O que realmente acontece internamente**

Para cada item anunciado, o Core:

**1️⃣ Verifica limites e integridade**

- `MAX_INV_SZ` impede inventários gigantescos
- peers podem ser penalizados (`Misbehaving`) se violarem regras

**2️⃣ Aplica filtros de compatibilidade**

- Respeita negociação como `wtxidrelay`
- Ignora tipos incompatíveis

**3️⃣ Se for bloco (`IsMsgBlk()`)**

- Verifica se já temos (`AlreadyHaveBlock`)
- Atualiza disponibilidade (`UpdateBlockAvailability`)
- Pode disparar `getheaders` via `MaybeSendGetHeaders`

Importante:

> O Core moderno prioriza **headers-first**.
>
>
> Receber um `INV` de bloco não significa baixar o bloco imediatamente.
>

**4️⃣ Se for transação (`IsGenTxMsg()`)**

- Registra que o peer anunciou aquela tx (`AddKnownTx`)
- Passa o anúncio para o gerenciador de downloads (`m_txdownloadman`)
- O download pode ser agendado posteriormente

De novo:

> Receber um `INV` não implica enviar `GETDATA` imediatamente.
>

O `INV` alimenta o estado interno e o scheduler.

---

**Filtros e estruturas que evitam redundância**

O Core mantém diversos mecanismos para evitar pedidos duplicados ou abuso:

- `AlreadyHaveBlock(...)`
- controle de blocos solicitados (`IsBlockRequested`)
- `mapBlocksInFlight`
- controle de anúncios de transações (`m_txdownloadman`)
- registro de tx já conhecidas por peer (`AddKnownTx`)
- limites como `MAX_INV_SZ`

Esses mecanismos garantem:

- não pedir o mesmo bloco várias vezes
- não baixar transações já conhecidas
- limitar pedidos simultâneos
- reduzir superfície de DoS

---

**GETDATA — o pedido explícito**

Se, após avaliar um `INV`, o Core decidir baixar o objeto, ele envia:

```cpp
GETDATA
  type: TX or BLOCK
  hash
```

Conceitualmente:

```cpp
m_connman.PushMessage(&pfrom,
    CNetMsgMaker(pfrom.GetCommonVersion())
        .Make(NetMsgType::GETDATA, inv));
```

Mas, no Core moderno, esse `GETDATA` geralmente não nasce diretamente dentro do handler de `INV`.

Ele é disparado por:

- lógica de sincronização (headers-first → download de blocos)
- gerenciador de download de transações
- scheduler interno que controla prioridade e paralelismo

Isso permite que o node:

- controle largura de banda
- priorize objetos importantes
- evite downloads redundantes
- distribua pedidos entre múltiplos peers

---

Podemos resumir assim:

```
INV  → atualiza estado / agenda decisão
GETDATA → compromisso de download
```

Ou, de forma ainda mais direta:

> `INV` é anúncio.
>
>
> `GETDATA` é compromisso de banda.
>

Esse modelo pull-based é o que permite ao Bitcoin funcionar de forma robusta em uma rede aberta e potencialmente hostil.

### TX — recebimento de transações

Uma transação não altera o estado global imediatamente. Ela altera o **estado potencial do próximo bloco**. Por isso ela não entra direto na blockchain. Ela entra primeiro na **mempool**, que funciona como um buffer entre a rede e o consenso.

No Bitcoin Core, mensagens `TX` são tratadas dentro de `ProcessMessage()`:

```cpp
if (msg_type == NetMsgType::TX)
```

De forma simplificada, o fluxo é:

```cpp
CTransactionRef ptx;
vRecv >> TX_WITH_WITNESS(ptx);

const auto& [should_validate, package_to_validate] =
    m_txdownloadman.ReceivedTx(pfrom.GetId(), ptx);

if (should_validate) {
    const MempoolAcceptResult result =
        m_chainman.ProcessTransaction(ptx);
}
```

---

**Etapas principais**

Quando uma transação chega ao node, o Core executa algumas etapas fundamentais:

1. **Filtragem inicial**
    - verifica se o peer pode enviar transações naquele contexto
    - interrompe o processamento durante **Initial Block Download (IBD)**
2. **Desserialização**
    - a transação é lida do stream de rede
    - dados de witness são incluídos (`TX_WITH_WITNESS`)
3. **Coordenação de download**
    - o gerenciador `m_txdownloadman` decide se a transação deve ser validada agora
    - evita processamento redundante
4. **Submissão ao pipeline de validação**
    - a transação é passada para `ProcessTransaction(...)`
    - que executa as regras necessárias para aceitação na mempool

---

Essa última etapa marca a transição entre **rede** e **consenso**. O subsistema `net_processing` não decide se a transação é válida, ele apenas encaminha o objeto para o pipeline de validação apropriado.

### BLOCK — entrada de blocos no pipeline

Blocos são diferentes de transações: eles podem alterar diretamente o **estado global da blockchain**. Por isso, seu processamento é mais cuidadoso e envolve etapas adicionais de verificação antes de entrar no pipeline de validação.

No Bitcoin Core, mensagens `BLOCK` são tratadas dentro de `ProcessMessage()`:

```cpp
if (msg_type == NetMsgType::BLOCK)
```

De forma simplificada, o fluxo começa assim:

```cpp
std::shared_ptr<CBlock> pblock = std::make_shared<CBlock>();
vRecv >> TX_WITH_WITNESS(*pblock);

ProcessBlock(pfrom, pblock, forceProcessing, min_pow_checked);
```

---

**Headers-first**

O Core não baixa blocos cegamente. Primeiro são sincronizados os **headers**, e somente depois os blocos necessários são solicitados via `GETDATA`.

Esse modelo permite:

- validar encadeamento de blocos antes do download completo
- reduzir tráfego desnecessário
- priorizar a cadeia com maior trabalho acumulado

---

**Etapas principais**

Quando um bloco chega ao node, o Core executa algumas verificações preliminares:

1. **Desserialização**
    - o bloco é lido do stream de rede
    - as transações são desserializadas com dados de witness
2. **Checagens iniciais**
    - verifica se o bloco está sendo recebido durante importação
    - detecta possíveis mutações de bloco (regras SegWit)
3. **Controle de requisições**
    - verifica se o bloco foi solicitado (`IsBlockRequested`)
    - remove o bloco da lista de downloads pendentes
4. **Encaminhamento para validação**
    - o bloco é passado para `ProcessBlock(...)`
    - que aciona o pipeline completo de validação

---

**Papel do `net_processing`**

Assim como no caso de transações, o subsistema de rede não executa a validação completa do bloco.

Ele atua como **camada de coordenação**, controlando:

- quais blocos foram solicitados
- de qual peer vieram
- quando devem entrar no pipeline de validação
- quais peers podem ser penalizados em caso de comportamento inválido

A validação completa do bloco acontece posteriormente no subsistema de **validation**, que estudaremos nas próximas aulas.

### **Controle de Blocos em Voo**

Durante a sincronização da blockchain, o node pode precisar baixar milhares de blocos. Para evitar downloads redundantes ou abusos da rede, o Bitcoin Core mantém um controle interno dos blocos que já foram solicitados.

Quando o node decide baixar um bloco, ele envia um `GETDATA` e registra que aquele bloco está **“em voo”** (in flight). Isso permite acompanhar:

- quais blocos já foram solicitados
- de qual peer estão sendo esperados
- quais ainda não foram recebidos

Quando o bloco chega, ele é removido dessa lista de pedidos pendentes.

Esse mecanismo evita problemas como:

- pedir o mesmo bloco para múltiplos peers
- aceitar blocos não solicitados
- travar a sincronização por causa de peers lentos

Conceitualmente, o pipeline de sincronização funciona assim:

```
HEADERS → selecionar blocos → GETDATA → bloco recebido → validação
```

Assim, o subsistema de rede não apenas recebe mensagens: ele também coordena o fluxo de download da blockchain.

### **Relay e o Papel do Pipeline**

Depois que um objeto é processado e aceito pelo node, seja uma transação, um bloco ou um header, o Bitcoin Core precisa decidir uma segunda coisa:

> Esse objeto deve ser anunciado para outros peers?
>

Esse processo é chamado de **relay**.

O Core não faz um broadcast ingênuo pela rede. Antes de anunciar algo via `INV`, ele considera fatores como:

- se o objeto foi aceito localmente
- se o peer já conhece aquele objeto
- o tipo de conexão com o peer (por exemplo, conexões `block-relay-only`)

De forma conceitual, o fluxo é:

```
objeto recebido
→ validação inicial
→ aceitação local
→ decisão de relay
→ anúncio via INV
```

Isso garante que o node **nunca propague algo que ele próprio rejeitou** e ajuda a evitar redundância ou loops de propagação.

---

**O pipeline como parte da rede**

Podemos resumir o papel do pipeline P2P assim:

```
Handshake
→ recebimento de mensagens
→ validação preliminar
→ atualização de estado
→ relay seletivo
```

O handshake apenas estabelece uma conexão válida entre peers.

O pipeline é o que transforma essa conexão em **fluxo de dados e sincronização da rede**.

É através dele que transações e blocos se propagam pelo sistema Bitcoin.

---

**O papel arquitetural do net_processing**

O arquivo `net_processing.cpp` é o ponto onde o transporte de rede se transforma em comportamento de protocolo.

É nele que mensagens recebidas dos peers passam a produzir efeitos no node:

- anúncios se tornam pedidos de dados
- dados recebidos entram em validação
- objetos aceitos podem ser retransmitidos pela rede

Esse subsistema não executa consenso profundo, não valida scripts complexos e não minera blocos. Seu papel é **coordenar o fluxo de mensagens que alimenta todo o restante do sistema**.

Grande parte dessa lógica converge para um ponto central:

```
ProcessMessage()
```

É ali que o node interpreta cada mensagem recebida e decide qual caminho seguir dentro do sistema.

---

**Encerrando o pipeline P2P**

Depois que o `VERACK` estabelece uma conexão válida, o node passa a participar ativamente da rede.

Nesse momento começa o fluxo contínuo de mensagens:

- anúncios de objetos (`INV`)
- pedidos de dados (`GETDATA`)
- recebimento de transações (`TX`)
- recebimento de blocos (`BLOCK`)
- encaminhamento para validação
- decisões de relay

Esse pipeline transforma uma simples conexão TCP em **sincronização real da rede Bitcoin**.

Agora que entendemos como mensagens fluem e são tratadas dentro do node, o próximo passo é estudar **como o Core valida e mantém o estado da blockchain**.

É isso que veremos no próximo artigo, ao explorar o subsistema de **regras de consenso**.

![IMG-20250722-WA0010.jpg](../assets/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
