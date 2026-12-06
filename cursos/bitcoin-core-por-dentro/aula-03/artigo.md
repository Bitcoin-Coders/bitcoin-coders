# Arquitetura da Camada P2P no Bitcoin Core

por Rafael Santos

Atualizado em: 22/01/2026

Quando você executa um node Bitcoin, ele não “se conecta” a uma rede externa. Ele **implementa a rede Bitcoin localmente**.

A camada P2P do Bitcoin Core é responsável por abrir conexões TCP, aceitar peers, iniciar conexões outbound, enviar e receber bytes, transformar esses bytes em mensagens do protocolo e sustentar o fluxo contínuo de dados que mantém a blockchain viva.

Neste artigo, damos continuidade direta aos Artigos 1 e 2 e entramos no **núcleo da arquitetura de rede do Bitcoin Core**, focando especificamente em:

- o papel arquitetural do `net.cpp`
- a abstração da camada P2P
- gerenciamento de sockets TCP
- tipos fundamentais (`netaddress`, `net_permissions`)
- distinção entre peers inbound e outbound
- threads de rede (`b-net`, `b-msghand`, `b-opencon`, `b-addcon`)
- o pipeline real: **socket → mensagem → protocolo → socket**
- observação prática do comportamento do node em regtest

👉 O pŕoximo artigo será dedicado exclusivamente ao **Gerenciamento de Peers (addrman)**. Aqui, preparamos o terreno sem aprofundar.

A camada P2P não é um detalhe periférico do Bitcoin Core. Ela é um **subsistema central**, responsável por:

- criar e gerenciar sockets TCP
- aceitar conexões inbound
- iniciar conexões outbound
- manter estado local de cada peer
- enviar e receber mensagens do protocolo
- aplicar políticas locais por peer

Historicamente, essas responsabilidades estavam concentradas em **`net.cpp`**. Hoje, parte da lógica foi separada (principalmente para `net_processing.cpp`), mas o **modelo arquitetural permanece**:

> `net` gerencia conexões e bytes.
>
>
> **`net_processing` interpreta mensagens e regras do protocolo.**
>

Essa separação é essencial para entender o design do Core.

### **Arquitetura geral da camada P2P**

A camada P2P pode ser entendida como dois grandes blocos independentes e cooperativos.

**A. Gerenciamento de conexões e I/O de rede**

Responsável por:

- abrir e fechar sockets
- escutar portas (`listen`)
- aceitar conexões (`accept`)
- conectar a peers (`connect`)
- multiplexar leitura e escrita
- lidar com timeouts e desconexões

Essa lógica gira em torno do **Connection Manager (`CConnman`)** e da estrutura que representa um peer conectado (**`CNode`**).

---

**B. Processamento de mensagens do protocolo**

Responsável por:

- interpretar mensagens (`version`, `verack`, `inv`, `tx`, `block`, …)
- validar cabeçalhos e limites
- despachar handlers
- decidir respostas e propagação

Essa lógica roda principalmente em **`net_processing.cpp`**, fora do caminho crítico de I/O.

📌 Essa separação evita que lógica pesada bloqueie a rede.

### `net.cpp` como abstração da rede

Mesmo com o código distribuído, o papel do `net.cpp` permanece claro:

- fornecer a infraestrutura de conectividade
- representar peers conectados
- manter buffers de entrada e saída
- coordenar threads de rede
- servir de ponte entre sockets TCP e mensagens P2P

Os tipos centrais são:

- **`CConnman`:**  gerenciador global de conexões
- **`CNode`:**  representação local de um peer
- buffers de envio (`vSendMsg`) e recepção
- flags de estado e permissões

A camada `net` **não valida transações nem blocos**.

Ela garante que **bytes certos cheguem às camadas certas**, no momento certo.

### **Threads de rede no Bitcoin Core**

O Bitcoin Core utiliza **threads especializadas**, criadas explicitamente no método `CConnman::Start()`, para separar responsabilidades críticas da camada P2P:

```cpp
// net.cpp
threadSocketHandler = std::thread(&util::TraceThread, "net",
    [this] { ThreadSocketHandler(); });

threadMessageHandler = std::thread(&util::TraceThread, "msghand",
    [this] { ThreadMessageHandler(); });

threadOpenConnections = std::thread(&util::TraceThread, "opencon",
    [this, ...] { ThreadOpenConnections(connect, seed_nodes); });

threadOpenAddedConnections = std::thread(&util::TraceThread, "addcon",
    [this] { ThreadOpenAddedConnections(); });
```

Cada uma dessas threads executa um loop próprio, com uma responsabilidade bem delimitada e isso é um dos motivos pelos quais o Core aguenta carga, latência e peers lentos sem travar o caminho crítico de I/O.

- **`b-net` — thread `"net"`**

Responsável por I/O de sockets:

```cpp
void CConnman::ThreadSocketHandler()
{
    AssertLockNotHeld(m_total_bytes_sent_mutex);

    while (!interruptNet) {
        DisconnectNodes();
        NotifyNumConnectionsChanged();
        SocketHandler();
    }
}
```

Esta é a thread de mais baixo nível da rede. Ela mantém um loop contínuo que primeiro aplica desconexões pendentes (`DisconnectNodes()`), atualiza contadores e notificações (`NotifyNumConnectionsChanged()`), e então chama `SocketHandler()`, onde ocorre a multiplexação real de TCP (quem está pronto para ler/escrever). O ponto essencial é que aqui o Core trabalha com **bytes e sockets**, não com o “protocolo Bitcoin”: ele recebe bytes do kernel (`recv`), empurra bytes para o kernel (`send`), lida com erros/timeouts e acorda a thread de mensagens quando há trabalho (via sinalização).

---

- **`b-msghand` — thread `"msghand"`**

Responsável por processamento de mensagens:

```cpp
for (CNode* pnode : snap.Nodes()) {
    if (pnode->fDisconnect) continue;

		// Receive messages
    bool fMoreNodeWork = m_msgproc->ProcessMessages(pnode, flagInterruptMsgProc);
    fMoreWork |= (fMoreNodeWork && !pnode->fPauseSend);
    if (flagInterruptMsgProc)
      return;

    // Send messages
    m_msgproc->SendMessages(pnode);
    if (flagInterruptMsgProc)
	    return;
}
```

Esta é a **thread de protocolo**. Aqui, o Bitcoin Core finalmente passa a lidar com:

- mensagens completas (`CNetMessage`)
- tipos de mensagem (`version`, `inv`, `tx`, `block`, etc.)
- regras do protocolo P2P
- decisões de resposta e propagação

O loop percorre um *snapshot* dos peers conectados e, para cada um:

1. **Processa mensagens recebidas**

    (`ProcessMessages`)

    - consome mensagens já montadas pela camada de transporte
    - executa handlers específicos do protocolo
    - pode gerar novas mensagens de resposta
2. **Prepara mensagens de saída**

    (`SendMessages`)

    - decide o que deve ser enviado naquele momento
    - empacota mensagens para envio futuro

📌 O detalhe mais importante aqui é arquitetural:

> Essa thread nunca faz recv() nem send() em sockets.
>

Ela apenas **consome e produz mensagens**, deixando o transporte físico dos bytes para a thread `b-net`.

Essa divisão cria um pipeline claro:

```
socket → bytes → mensagem → lógica → mensagem → bytes →socket
```

---

- **`b-opencon` — thread `"opencon"` (abertura de conexões outbound)**

A versão atual do Core não tem um “loop simples de tentar conectar”. Ela coordena múltiplas fontes (ex.: `-connect`, `addrman`, `seednode`/addrfetch, fixed seeds), além de escolher **tipos de conexão** (full-relay, block-relay, feeler, addr_fetch, etc.) em timers e condições específicas.

O início da função deixa isso claro:

```cpp
void CConnman::ThreadOpenConnections(const std::vector<std::string> connect,
                                     Span<const std::string> seed_nodes)
{
    FastRandomContext rng;

    // Connect to specific addresses
    if (!connect.empty())
    {
        const bool use_v2transport(GetLocalServices() & NODE_P2P_V2);
        for (int64_t nLoop = 0;; nLoop++)
        {
            for (const std::string& strAddr : connect)
            {
                CAddress addr(CService(), NODE_NONE);
                OpenNetworkConnection(addr, false, {}, strAddr.c_str(),
                                      ConnectionType::MANUAL,
                                      /*use_v2transport=*/use_v2transport);

                for (int i = 0; i < 10 && i < nLoop; i++)
                {
                    if (!interruptNet.sleep_for(std::chrono::milliseconds(500)))
                        return;
                }
            }
            if (!interruptNet.sleep_for(std::chrono::milliseconds(500)))
                return;
            PerformReconnections();
        }
    }

    // Initiate network connections
    auto start = GetTime<std::chrono::microseconds>();
    auto next_feeler = start + rng.rand_exp_duration(FEELER_INTERVAL);
    ...
    while (!interruptNet)
    {
        ProcessAddrFetch();

        if (!interruptNet.sleep_for(std::chrono::milliseconds(500)))
            return;

        PerformReconnections();

        CSemaphoreGrant grant(*semOutbound);
        if (interruptNet) return;

        ...
        // Decide connection type: anchors, full-relay, block-relay, feeler, etc.
        ConnectionType conn_type = ConnectionType::OUTBOUND_FULL_RELAY;
        ...
        // Finally open the connection
        const bool use_v2transport(addrConnect.nServices & GetLocalServices() & NODE_P2P_V2);
        OpenNetworkConnection(addrConnect, count_failures, std::move(grant),
                              /*strDest=*/nullptr, conn_type, use_v2transport);
    }
}
```

A `b-opencon` é a thread que “mantém o node abastecido” de conexões outbound. Se o usuário passou `-connect`, ela entra num modo especial: **tenta conectar apenas aos destinos fornecidos** (tipo `MANUAL`), com retentativas e reconexões (`PerformReconnections()`), inclusive tentando **BIP324 (v2 transport)** quando suportado.

Se não há `-connect`, ela entra no loop principal: processa `addrfetch` (quando aplicável), aguarda em batidas curtas (500ms), aplica reconexões pendentes, adquire um slot outbound via semáforo (`semOutbound`) e então **decide qual tipo de conexão abrir** (full-relay/block-relay/feeler/etc.) com base em timers e condições de segurança. Só então ela chama `OpenNetworkConnection(...)` para efetivamente iniciar o TCP e criar o `CNode`.

📌 **`opencon` não faz I/O; ela cria conexões.** O I/O será feito por `b-net`, e o protocolo por `b-msghand`.

> Observação de escopo (importante): perceba como a função consulta addrman e timers para decidir candidatos e tipos, mas a estrutura e lógica de addrman fica para o próximo artigo. Aqui, a mensagem é: opencon é o “executor” de abertura; addrman é a “fonte/estratégia” de candidatos.
>

---

**`b-addcon` — thread `"addcon"` (conexões manuais persistentes)**

No código atual, `ThreadOpenAddedConnections()` é bem objetivo e fiel ao nome: ele tenta manter conexões definidas por `-addnode` (ou equivalentes) de forma persistente, com limitação por semáforo (`semAddnode`), e com política de retry adaptativa.

```cpp
void CConnman::ThreadOpenAddedConnections()
{
    AssertLockNotHeld(m_unused_i2p_sessions_mutex);
    AssertLockNotHeld(m_reconnections_mutex);

    while (true)
    {
        CSemaphoreGrant grant(*semAddnode);
        std::vector<AddedNodeInfo> vInfo = GetAddedNodeInfo(/*include_connected=*/false);
        bool tried = false;

        for (const AddedNodeInfo& info : vInfo) {
            if (!grant) {
                // Avoid blocking here; state can change while waiting.
                break;
            }
            tried = true;
            CAddress addr(CService(), NODE_NONE);
            OpenNetworkConnection(addr, false, std::move(grant),
                                  info.m_params.m_added_node.c_str(),
                                  ConnectionType::MANUAL,
                                  info.m_params.m_use_v2transport);

            if (!interruptNet.sleep_for(std::chrono::milliseconds(500))) return;
            grant = CSemaphoreGrant(*semAddnode, /*fTry=*/true);
        }

        PerformReconnections();

        // Retry every 60 seconds if a connection was attempted, otherwise two seconds
        if (!interruptNet.sleep_for(std::chrono::seconds(tried ? 60 : 2)))
            return;
    }
}
```

`b-addcon` é um “operador automático” de conexões manuais. Ele coleta a lista de `-addnode` ainda não conectados (`GetAddedNodeInfo(false)`), tenta abrir conexões como `MANUAL` (novamente com suporte opcional a v2 transport), e respeita um limite de conexões simultâneas via `semAddnode`. Repare no detalhe de engenharia: se o semáforo acabou, ele **não bloqueia** esperando slot, ele sai do loop interno porque o conjunto de added nodes pode mudar enquanto espera. Depois, ele chama `PerformReconnections()` e dorme: **60s se tentou conectar**, ou **2s se não havia nada para tentar**. Esse “tried ? 60 : 2” é exatamente o tipo de lógica pragmática que aparece em subsistemas maduros.

### TCP na prática: multiplexação de leitura/escrita (o coração do `SocketHandler`)

O ponto mais crítico da camada `net` não é “abrir sockets”, mas **decidir corretamente quando ler e quando escrever em cada conexão**, sem bloquear o node, sem permitir flood e sem deixar peers lentos degradarem o sistema.

Essa lógica vive dentro do `SocketHandler()` e das funções auxiliares chamadas pela thread `b-net`.

---

**Decidindo se o socket pode receber e/ou enviar**

Antes de qualquer `recv()` ou `send()`, o Core decide se aquele peer **deve participar do `select`/`poll`** para leitura e escrita.

No código atual, isso aparece de forma explícita:

```cpp
// net.cpp
bool select_recv = !pnode->fPauseRecv;

LOCK(pnode->cs_vSend);
const auto& [to_send, more, _msg_type] =
    pnode->m_transport->GetBytesToSend(!pnode->vSendMsg.empty());
bool select_send = !to_send.empty() || more;
```

**O que esse trecho está fazendo:**

- **Leitura (`select_recv`)**
    - Só é permitida se `fPauseRecv == false`
    - `fPauseRecv` é acionado quando a fila de mensagens pendentes para processamento cresce demais
    - Isso é **backpressure explícito contra flood**
- **Escrita (`select_send`)**
    - O Core pergunta ao *transport* se:
        - já existem bytes prontos para enviar (`to_send`)
        - **ou** se existem mensagens pendentes que podem gerar bytes (`more`)
    - Ou seja: o envio não depende apenas de um buffer já cheio

        Ele considera o **pipeline completo mensagem → transporte → bytes**


📌 Conceito-chave:

> O socket só entra no loop de escrita se realmente houver algo útil a enviar, evitando wakeups inúteis e busy looping.
>

---

**Escrita no socket: protegendo o node contra peers lentos**
Quando o socket sinaliza que está pronto para escrita (`sendSet`), o Core executa:

```cpp
// net.cpp
if (sendSet) {
    auto [bytes_sent, data_left] =
        WITH_LOCK(pnode->cs_vSend, return SocketSendData(*pnode));

    if (bytes_sent) {
        RecordBytesSent(bytes_sent);

        if (data_left)
            recvSet = false; // evita enfileirar mais se o remoto está lento
    }
}
```

**O que acontece aqui:**

1. `SocketSendData()`:
    - pega bytes já serializados pelo transporte
    - tenta enviá-los via `send()` no socket TCP
2. Se **alguns bytes foram enviados**:
    - o Core atualiza estatísticas (`RecordBytesSent`)
3. Se **ainda restam bytes para enviar (`data_left`)**:
    - o Core **desabilita temporariamente a leitura (`recvSet = false`)**

📌 Esse detalhe é extremamente importante:

> Se o peer remoto está lento para receber,
>
>
> **o Core para de ler mais dados dele**,
>
> evitando que um peer lento cause crescimento infinito de buffers.
>

Isso cria **fairness** entre peers e impede que um único peer degrade o node inteiro.

---

**Leitura do socket: do TCP cru ao pipeline P2P**

Quando o socket está pronto para leitura (`recvSet`), o Core faz:

```cpp
// net.cpp
nBytes = pnode->m_sock->Recv(pchBuf,sizeof(pchBuf), MSG_DONTWAIT);
```

Até este ponto:

- não existe “mensagem Bitcoin”
- só existem **bytes vindos do kernel**

Se bytes foram recebidos:

```cpp
if (nBytes > 0) {
    bool notify = false;

    if (!pnode->ReceiveMsgBytes({pchBuf, (size_t)nBytes}, notify)) {
        pnode->CloseSocketDisconnect();
    }

    RecordBytesRecv(nBytes);

    if (notify) {
        pnode->MarkReceivedMsgsForProcessing();
        WakeMessageHandler();
    }
}
```

**Esse trecho concentra o encaixe exato entre TCP e protocolo:**

1. **`ReceiveMsgBytes`**
    - entrega bytes crus ao *transport* P2P
    - reconstrói framing e mensagens completas
    - pode gerar um ou mais `CNetMessage`
2. **Tratamento de erro**
    - se o framing falha → desconexão imediata
    - não existe tolerância a dados inválidos no transporte
3. **Estatísticas**
    - bytes recebidos são contabilizados
4. **Notificação**
    - se mensagens completas foram montadas (`notify == true`):
        - elas são movidas para a fila de processamento
        - a thread `b-msghand` é acordada explicitamente

📌 Aqui fica cristalino o design:

> A thread b-net nunca processa mensagens.
>
>
> Ela apenas entrega mensagens prontas e acorda quem deve processá-las.
>

---

**O encaixe completo: TCP → transporte → mensagens**

Esse trecho do `net.cpp` é didaticamente valioso porque ele mostra, sem abstração excessiva, o pipeline real:

- **TCP recv**
- **buffer de bytes**
- **transporte P2P (`ReceiveMsgBytes`)**
- **mensagens completas (`CNetMessage`)**
- **fila de processamento**
- **wake do message handler**

Em pseudofluxo:

```
socket recv
   ↓
ReceiveMsgBytes
   ↓
CNetMessage (completo)
   ↓
MarkReceivedMsgsForProcessing
   ↓
WakeMessageHandler
```

Todo esse caminho acontece **sem nunca misturar I/O com lógica de protocolo**.

---

**Por que isso importa arquiteturalmente**

Essa multiplexação explícita de leitura e escrita permite ao Bitcoin Core:

- resistir a peers lentos ou maliciosos
- aplicar backpressure real
- evitar crescimento descontrolado de memória
- manter latência baixa mesmo sob carga
- separar claramente:
    - **transporte de bytes** (`b-net`)
    - **decisão de protocolo** (`b-msghand`)

📌 Em termos de engenharia:

> O SocketHandler não é um detalhe de implementação.
>
>
> Ele é o **mecanismo que mantém o P2P estável sob condições adversas**.
>

### Inbound vs Outbound: não é só “quem conectou em quem”

Na camada P2P do Bitcoin Core, “inbound” e “outbound” não são rótulos conceituais: eles alteram decisões reais do node sobre:

- como representar o peer
- quais políticas aplicar (slots, permissões, proteções)
- e até **o que o node anuncia como “seu endereço local”** naquela conexão

**Um exemplo concreto no código: o endereço local anunciado (`addrlocal`)**

Quando o Core decide qual endereço local ele vai associar à conexão (o “meu lado” visto por aquele peer), ele trata inbound e outbound de forma diferente:

```cpp
// net.cpp
if (node.IsInboundConn()) {
// inbound: assume endereço + porta como vistos pelo peer
    addrLocal = CService{node.GetAddrLocal()};
}else {
// outbound: peer não observa nossa porta de listen - apenas CNetAddr
    addrLocal.SetIP(node.GetAddrLocal());
}
```

**O que esse trecho quer dizer:**

- **Inbound**: se o peer conectou em você, então ele “viu” a sua porta de listen (no regtest tipicamente `18444`).

    Por isso, o Core monta um **`CService` completo**: **IP + porta**.

- **Outbound**: se você conectou no peer, ele não observa (necessariamente) a sua porta de listen. Ele enxerga um socket de saída (porta efêmera), não a sua porta pública de P2P.

    Por isso, o Core mantém só o **IP** (via `SetIP`) e não fixa a porta como “o endereço local”.


📌 Esse detalhe é perfeito didaticamente porque mostra que:

> inbound/outbound impactam o modelo que o Core constrói da conexão, e não apenas “quem iniciou”.
>

---

**Conectando isso ao comportamento real (`getpeerinfo`)**

Você consegue ver isso no terminal com dois nodes em regtest.

1. Suba dois nodes (A e B) e conecte B → A:

```bash
bitcoind -regtest -datadir=/tmp/regA -port=18444 -rpcport=18443 -daemon
bitcoind -regtest -datadir=/tmp/regB -port=28444 -rpcport=28443 -daemon

bitcoin-cli -regtest -datadir=/tmp/regB addnode 127.0.0.1:18444 add
```

1. No node A (que recebeu a conexão), rode:

```bash
bitcoin-cli -regtest -datadir=/tmp/regA getpeerinfo
```

Você tende a ver `inbound: true` para aquele peer e, dependendo das condições, campos como `addrlocal` refletindo o “endereço local” completo (IP + porta).

1. No node B (que abriu a conexão outbound), rode:

```bash
bitcoin-cli -regtest -datadir=/tmp/regB getpeerinfo
```

Agora você verá `inbound: false` e o “endereço local” da perspectiva outbound não faz sentido como “porta P2P pública”, porque o socket de saída usa uma porta efêmera.

📌 A leitura correta para o aluno é:

- inbound → o peer viu seu listen → faz sentido falar “IP:porta P2P”
- outbound → o peer viu um socket de saída → não faz sentido travar a porta como “porta P2P pública”

---

**A diferença estrutural: inbound/outbound é parte do tipo de conexão (não só um booleano)**

No Core moderno, inbound/outbound são consequências do **tipo de conexão** (`ConnectionType`) e do caminho de criação do peer.

- conexões inbound são criadas a partir do accept de socket de listen
- conexões outbound são criadas pelos caminhos de `OpenNetworkConnection(...)`

Esse detalhe importa porque várias políticas do Core são tomadas por `ConnectionType`, e “inbound/outbound” vira apenas um aspecto de uma taxonomia mais rica (ex.: conexões `MANUAL`, `OUTBOUND_FULL_RELAY`, etc.).

👉 Aqui a gente não aprofunda porque isso encosta em estratégia de conexão e addrman (próximo artigo), mas é importante deixar o leitor com o modelo certo:

> inbound/outbound no Core moderno é parte de um conjunto maior de “papéis de conexão”.
>

---

**Por que o Core precisa dessa distinção?**

Não é apenas semântica, é engenharia:

- **Inbound** precisa de defesa:

    você não escolhe quem conecta em você, então precisa limitar e proteger recursos.

- **Outbound** é estratégico:

    você escolhe, mantém e usa esses peers para sincronização e propagação.


Mesmo em regtest, isso já existe como arquitetura, e em mainnet isso vira essencial para estabilidade.

---

A camada `net` mostra *o que acontece* quando existe uma conexão.

O próximo artigo vai explicar **como o Core decide quais conexões outbound abrir e manter**, e como isso se relaciona com:

- addrman (fonte e manutenção de endereços)
- seleção de candidatos
- feelers, anchors, rotação, etc.

### Representação e política de peers na camada `net`

Até aqui, vimos **como o Bitcoin Core cria conexões e move bytes**. Agora, o foco muda levemente: **como o Core representa um peer e decide como tratá-lo**. Na camada `net`, um peer não é apenas “um socket conectado”.

Ele é um **objeto rico**, com:

- um **endereço estruturado**
- um **conjunto de permissões locais**
- um **papel de conexão** (inbound ou outbound)

Esses três aspectos formam a **base de todas as decisões de política P2P** e são atributos do peer, não do protocolo global.

---

**Endereços não são strings (`netaddress`)**

No Bitcoin Core, um endereço de rede **não é tratado como texto** nem como um simples par `IP:porta`. Ele é representado por tipos próprios, definidos em `netaddress.h`.

O tipo fundamental é `CNetAddr`:

```cpp
// netaddress.h
class CNetAddr
{
protected:
    Network m_net{NET_UNROUTABLE};
    std::array<uint8_t, ADDR_IPV6_SIZE> m_addr{};
		uint32_t m_scope_id{0};
};
```

O ponto importante aqui **não é a estrutura interna**, mas o **modelo mental**:

- todo endereço carrega explicitamente **o tipo de rede**
- o endereço é armazenado de forma **normalizada**
- a camada `net` nunca precisa “reinterpretar strings” em lógica crítica

O enum `Network` deixa isso explícito:

```cpp
enum Network {
    NET_UNROUTABLE,
    NET_IPV4,
    NET_IPV6,
    NET_ONION,
    NET_I2P,
    NET_CJDNS,
    NET_INTERNAL,
};
```

📌 Leitura correta:

> Para o Core, “endereço” é sempre endereço + rede,
>
>
> não apenas um IP cru.
>

Quando a camada P2P precisa representar **um endpoint realmente conectável**, entra o tipo `CService`:

```cpp
// netaddress.h
class CService :public CNetAddr
{
protected:
		uint16_t m_port{0};
};
```

Regra prática (e suficiente para este artigo):

> CNetAddr = quem é o endereço
>
>
> **`CService` = onde o serviço está ouvindo**
>

Esse é o tipo que aparece em:

- conexões TCP
- anúncios de endereço
- campos como `addr`, `addrbind` e `addrlocal` em `getpeerinfo`

A camada `net` trabalha o tempo todo com esses objetos, **nunca com strings IP soltas**.

---

**Permissões são política local (`net_permissions`)**

Além do endereço, cada peer no Bitcoin Core carrega um **conjunto explícito de permissões**, definidas em `net_permissions.h`.

Essas permissões são flags locais, agrupadas em um enum:

```cpp
// net_permissions.h
enum class NetPermissionFlags :uint32_t {
    None        = 0,
    BloomFilter = (1U <<1),
    NoBan       = (1U <<3),
    ForceRelay  = (1U <<4),
    Relay       = (1U <<5),
    Mempool     = (1U <<6),
    Download    = (1U <<7),
    Addr        = (1U <<8),
};
```

Essas flags **não fazem parte do consenso** e **não são propagadas na rede**.

Elas representam **decisões locais do seu node** sobre aquele peer específico.

📌 Leitura didática correta:

> Permissões alteram política e comportamento local,
>
>
> não regras globais do Bitcoin.
>

Na prática, elas são influenciadas por opções como:

- `whitelist`
- `whitebind`
- tipo de conexão
- configuração local (regtest, redes privadas, lab)

E elas já entram na lógica da camada `net` em decisões concretas, como no `net.cpp`:

```cpp
// net.cpp
if (!NetPermissions::HasFlag(whitebind.m_flags, NetPermissionFlags::NoBan)) {
		return whitebind.m_service.GetPort();
}
```

Esse trecho deixa claro que:

- permissões são consultadas **durante decisões de rede**
- elas influenciam comportamento antes mesmo de qualquer lógica de protocolo

Isso é essencial para cenários como:

- peers confiáveis internos
- evitar banimento acidental (`NoBan`)
- forçar relay ou download em ambientes controlados

---

**Inbound e outbound como atributos do peer**

Na camada `net`, inbound e outbound são tratados como **atributos da conexão**, assim como:

- o endereço (`netaddress`)
- as permissões (`net_permissions`)

Ou seja, quando um `CNode` é criado, ele já nasce com:

- um endereço estruturado
- um conjunto de permissões locais
- um **papel de conexão** (inbound ou outbound)

Esses atributos influenciam:

- políticas de uso de recursos
- decisões de relay e download
- limites e prioridades de manutenção
- comportamento dentro do grafo P2P

📌 A leitura correta é:

> inbound/outbound não são apenas “quem conectou em quem”,
>
>
> são **metadados do peer** que afetam como o Core o trata ao longo do tempo.
>

### Observando a camada `net` em execução (regtest)

Depois de entender a arquitetura e o código, o próximo passo é **ver a camada `net` funcionando de verdade**.

Este laboratório consolida tudo em um único fluxo prático:

> subir o node → observar threads e sockets → conectar peers → observar o estado
>

Sem addrman, sem teoria extra, só comportamento real.

---

**Threads e sockets do processo**

Suba um node em regtest com logs de rede:

```bash
bitcoind -regtest -daemon -debug=net
```

Liste as threads do processo:

```bash
ps -T -p $(pidof bitcoind)
```

Você verá várias linhas com o mesmo PID e TIDs diferentes, por exemplo:

```bash
659053  659053 ?        Ssl    0:00 bitcoind -datadir=. -daemon -debug=net
659053  659054 ?        Ssl    0:00 bitcoind -datadir=. -daemon -debug=net
659053  659055 ?        Ssl    0:00 bitcoind -datadir=. -daemon -debug=net
...
```

O Bitcoin Core não roda “um loop único”. Ele cria **threads especializadas** (como vimos no código em `CConnman::Start()`), e o `ps -T` te permite confirmar isso de forma objetiva: há múltiplos TIDs ativos sob o mesmo processo.

Agora observe os sockets abertos:

```bash
ss -tulpn | grep bitcoind

tcp   LISTEN 0      4096                                      0.0.0.0:18444      0.0.0.0:*    users:(("bitcoind",pid=659053,fd=24))
tcp   LISTEN 0      4096                                    127.0.0.1:18445      0.0.0.0:*    users:(("bitcoind",pid=659053,fd=23))
tcp   LISTEN 0      128                                     127.0.0.1:18443      0.0.0.0:*    users:(("bitcoind",pid=659053,fd=11))
tcp   LISTEN 0      4096                                         [::]:18444         [::]:*    users:(("bitcoind",pid=659053,fd=22))

```

Em regtest, normalmente você verá:

- porta P2P (`18444`)
- portas RPC (e ZMQ, se habilitado)

📌 Aqui fica visível a separação arquitetural:

- o SO vê **sockets TCP**
- o Core associa esses sockets a **threads especializadas**

---

**Dois nodes conversando (código ↔ comportamento)**

Suba dois nodes com datadirs e portas distintas.

**Node A**

```bash
mkdir -p /tmp/regA
bitcoind -regtest -datadir=/tmp/regA -port=18444 -rpcport=18443 \
  -daemon -debug=net -debug=netconn
```

**Node B**

```bash
mkdir -p /tmp/regB
bitcoind -regtest -datadir=/tmp/regB -port=28444 -rpcport=28443 \
  -daemon -debug=net -debug=netconn
```

Conecte B → A:

```bash
bitcoin-cli -regtest -datadir=/tmp/regB addnode 127.0.0.1:18444 add
```

Observe os peers.

No **Node B**:

```bash
bitcoin-cli -regtest -datadir=/tmp/regB getpeerinfo
```

No **Node A**:

```bash
bitcoin-cli -regtest -datadir=/tmp/regA getpeerinfo
```

Você verá, em ambos os lados:

- um peer ativo
- estatísticas de bytes enviados/recebidos
- timestamps de `lastsend` / `lastrecv`
- flags que refletem o papel da conexão

Por fim, observe o socket no sistema:

```bash
ss -tnp | grep 18444
ss -tnp | grep 28444
```

📌 Leitura correta:

- `addnode` cria uma **intenção de conexão persistente**
- **`b-addcon`** atua para abrir/manter essa conexão
- **`b-net`** faz o bombeamento de bytes
- **`b-msghand`** processa o handshake e o estado do protocolo

Neste ponto, **não importa de onde veio o endereço,** apenas **o que acontece quando a conexão existe**. A origem e a estratégia de escolha entram no próximo artigo.

### O loop da rede: da conexão ao protocolo

Depois de percorrer o código, observar o node em execução e entender como peers são representados e tratados, podemos agora **fechar o ciclo mental da camada `net`**.

O Bitcoin Core organiza a rede como um **pipeline contínuo**, no qual cada parte tem uma responsabilidade clara e não sobreposta.

---

**O ciclo completo (visão de alto nível)**

De forma simplificada, mas fiel ao código, o loop da rede funciona assim:

```bash
opencon / addcon
        ↓
criação do peer (CNode + socket)
        ↓
b-net
(I/O TCP, recv/send de bytes)
        ↓
transporte P2P
(framing e montagem de mensagens)
        ↓
b-msghand
(ProcessMessages / SendMessages)
        ↓
decisões de protocolo
```

Cada etapa opera em seu próprio loop e thread, o que permite ao Core:

- manter I/O fluindo mesmo sob carga
- aplicar backpressure quando necessário
- separar transporte de lógica de protocolo
- evitar que peers lentos ou maliciosos degradem o node inteiro

---

**O que cada thread “enxerga”**

É útil pensar na camada `net` como **camadas de abstração sobrepostas**:

- **`opencon` / `addcon`**

    Criam e mantêm conexões. Não fazem I/O nem processam protocolo.

- **`b-net`**

    Enxerga apenas **sockets e bytes**.

    Decide quando ler, quando escrever e quando desconectar.

- **`b-msghand`**

    Enxerga apenas **mensagens completas**.

    Executa o protocolo P2P e decide novas mensagens a enviar.


Essa separação é explícita no código e visível no comportamento em runtime.

---

Neste artigo, o foco foi **o que acontece depois que uma conexão existe**:

- como o Core abre e mantém conexões
- como bytes viram mensagens
- como peers são representados e tratados
- como o loop de rede se mantém estável

O que **não** exploramos ainda é **de onde vêm os peers** e **como o Core decide quais conexões outbound abrir, manter ou rotacionar ao longo do tempo**.

Isto é responsabilidade de outro subsistema.

A camada `net` depende de **candidatos a conexão outbound**.

Esses candidatos não surgem do nada:

- podem vir de DNS seeds
- de opções manuais (`addnode`, `connect`)
- mas, principalmente, de uma base de endereços mantida pelo próprio node

Quem cuida dessa base, da estratégia de seleção e da manutenção ao longo do tempo é o **addrman**.

👉 **No próximo artigo**, vamos entender:

- como o Core aprende novos endereços
- como classifica e armazena peers
- e como decide, a cada momento, *quem* conectar e *quem* descartar

Escrito por:  

![IMG-20250722-WA0010.jpg](../assets/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
