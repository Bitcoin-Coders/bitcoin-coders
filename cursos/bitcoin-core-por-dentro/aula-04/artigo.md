# Gerenciamento de Peers (addrman)

por Rafael Santos

Atualizado em: 23/01/2026

No artigo anterior, descemos até o nível da camada P2P: sockets, threads (`opencon`, `net`, `msghand`) e o loop que mantém conexões vivas. Agora avançamos um passo **antes** disso tudo:

> De onde vêm os peers que o node tenta conectar?
>

A resposta é: do **addrman,** o subsistema responsável por aprender, armazenar, classificar e selecionar endereços de outros nodes. Sem ele, a camada P2P não teria memória, nem estratégia, nem defesa contra ataques de centralização.

---

### O papel do addrman na arquitetura P2P

O `addrman` é o **catálogo de peers** do Bitcoin Core. Ele não abre conexões. Ele não troca mensagens. Ele não valida nada. Ele apenas mantém uma base de endereços com políticas de:

- aprendizado
- retenção
- descarte
- promoção
- penalização
- seleção

Arquitetura:

```bash
addrman  ──► fornece endereços
│
▼
opencon  ──► decide tentar conectar
│
▼
net      ──► conexão TCP existe
│
▼
msghand  ──► protocolo começa
```

Ou seja:

> **addrman decide quem tentar.**
>
>
> **opencon decide *quando tentar*.**
>
> **net/msghand decidem *como conversar*.**
>

---

### **Onde ele vive no código**

O subsistema de gerenciamento de endereços está **exposto publicamente** em:

```
src/addrman.h
```

E sua lógica/implementação está em:

```
src/addrman.cpp
```

Mas aqui há um detalhe importante: **o `addrman.cpp` inclui um header de implementação**.

Logo no topo do arquivo:

```cpp
// src/addrman.cpp
#include<addrman.h>
#include<addrman_impl.h>
```

Ou seja: o `AddrMan` que aparece no header é, intencionalmente, uma **fachada**.

A estrutura interna (buckets, mapas, locks, contadores) vive em `AddrManImpl`.

**O núcleo público: `AddrMan` (fachada)**

No header:

```cpp
// src/addrman.h
class AddrMan
{
protected:
    const std::unique_ptr<AddrManImpl> m_impl;

public:
    explicit AddrMan(const NetGroupManager& netgroupman,
                     bool deterministic,
                     int32_t consistency_check_ratio);
    ~AddrMan();

    template <typename Stream>
    void Serialize(Stream& s_) const;

    template <typename Stream>
    void Unserialize(Stream& s_);

    size_t Size(std::optional<Network> net = std::nullopt,
                std::optional<bool> in_new = std::nullopt) const;

    bool Add(const std::vector<CAddress>& vAddr,
             const CNetAddr& source,
             std::chrono::seconds time_penalty = 0s);

    void Good(const CService& addr,
              bool test_before_evict = true,
              NodeSeconds time = Now<NodeSeconds>());

    void Attempt(const CService& addr,
                 bool fCountFailure,
                 NodeSeconds time = Now<NodeSeconds>());

    void Connected(const CService& addr,
                   NodeSeconds time = Now<NodeSeconds>());

    std::pair<CAddress, NodeSeconds> Select(bool new_only,
        const std::unordered_set<Network>& networks) const;

    std::vector<CAddress> GetAddr(size_t max_addresses,
                                  size_t max_pct,
                                  std::optional<Network> network,
                                  const bool filtered = true) const;
    ...
};
```

Ponto importante:

> O que chamamos de “addrman” é, na prática, a dupla AddrMan (API) + AddrManImpl (estado + regras).
>

**Onde mora o “estado” real: `AddrManImpl`**

É no `AddrManImpl` (declarado em `addrman_impl.h` e usado em `addrman.cpp`) que ficam:

- os buckets **new** e **tried**
- os índices e mapas de `AddrInfo`
- o RNG/seed (`nKey`) para espalhamento nos buckets
- os contadores e estruturas auxiliares
- o mutex interno (`cs`)

Isso aparece já no construtor:

```cpp
// src/addrman.cpp
AddrManImpl::AddrManImpl(...)
{
    for (auto& bucket : vvNew) {
        for (auto& entry : bucket) {
            entry = -1;
        }
    }
    for (auto& bucket : vvTried) {
        for (auto& entry : bucket) {
            entry = -1;
        }
    }
}
```

E durante serialização:

```cpp
// src/addrman.cpp
template <typename Stream>
void AddrManImpl::Serialize(Stream& s_) const
{
    LOCK(cs);
    ...
}
```

Ou seja:

> **O mutex e os buckets estão no impl, não na fachada.**
>

### Três estados fundamentais de um peer

O Bitcoin Core trabalha com três conceitos distintos:

**Endereço conhecido (new)**

Um peer entra aqui quando:

- chega via `addr` message
- vem de DNS seeds
- vem do arquivo `peers.dat`

Ainda **não sabemos** se ele responde.

**Endereço tentado (tried)**

Um peer migra para `tried` quando:

- uma conexão TCP foi aberta
- o handshake foi bem-sucedido

Ou seja: ele **provou que existe**.

**Endereço conectado (connected)**

É o estado **temporário** enquanto a conexão está ativa.

Esse estado não vive no `addrman`.

Ele vive em `net.cpp` (estruturas `CNode`).

### Estrutura de buckets: new vs tried

O `addrman` **não guarda endereços em uma lista plana** nem em uma tabela única.

Em vez disso, ele organiza os peers em **buckets,** que são basicamente **conjuntos independentes de slots**, cada um com capacidade limitada, usados para distribuir endereços segundo regras determinísticas e pseudoaleatórias.

Um bucket, aqui, significa:

> Um pequeno “balde” de endereços, com tamanho máximo fixo,
>
>
> escolhido por uma função de hash baseada no IP, na origem e em uma seed secreta do node.
>

Isso serve para três coisas ao mesmo tempo:

- **espalhar endereços**

    → evitar que muitos IPs semelhantes fiquem todos juntos

- **reduzir viés de seleção**

    → evitar que a ordem de chegada ou uma única fonte domine

- **mitigar ataques Sybil**

    → dificultar que um atacante injete milhares de IPs falsos em todos os lugares


Em outras palavras:

> O addrman não é um vetor de endereços.
>
>
> Ele é um sistema de dispersão probabilística com capacidade limitada.
>

---

**New buckets**

Os **new buckets** guardam endereços que o node **conhece**, mas **ainda não testou**.

Eles entram aqui quando:

- chegam via mensagens `addr`
- vêm de DNS seeds
- são carregados do `peers.dat`

Características importantes:

- Existem **muitos buckets pequenos**

    (em vez de poucos buckets grandes)

- Um mesmo endereço pode existir em **mais de um bucket new**

    (em posições diferentes)

- O bucket exato onde ele entra depende de:
    - grupo de rede do IP (ex.: /16 IPv4, /32 IPv6, Tor, etc.)
    - endereço de quem anunciou esse peer
    - uma chave aleatória interna do node

O efeito prático disso é:

> Um único atacante não consegue “dominar” o conjunto new apenas mandando milhares de IPs falsos a partir da mesma origem.
>

Mesmo que ele injete 10.000 endereços:

- eles tendem a cair nos **mesmos poucos buckets**
- colidem entre si
- substituem uns aos outros
- não se espalham pelo espaço inteiro do addrman

Isso limita o alcance real de um ataque Sybil.

---

**Tried buckets**

Os **tried buckets** guardam apenas peers que:

> Já tiveram uma conexão TCP bem-sucedida e completaram o handshake básico.
>

Ou seja: são peers que **provaram que existem**.

Características:

- Cada endereço existe em **apenas um bucket tried**
- Ele só entra aqui depois de passar por `Good()`
- Se o bucket estiver cheio:
    - ocorre uma colisão
    - o código decide se substitui um peer antigo

Isso cria um conjunto relativamente estável de peers confiáveis.

A diferença conceitual é:

> new = hipótese
>
>
> **tried = evidência**
>

---

**Por que dois conjuntos separados?**

Separar `new` e `tried` evita dois problemas clássicos:

**1) Ataques Sybil diretos**

Se qualquer endereço recém-chegado pudesse entrar direto no conjunto “confiável”,

um atacante dominaria rapidamente a lista.

**2) Esquecimento excessivo**

Se apenas peers antigos fossem lembrados, a rede ficaria rígida e pouco diversa. O design resolve isso mantendo dois mundos:

- `new` → diversidade e descoberta
- `tried` → estabilidade e confiabilidade

E promovendo endereços **aos poucos**, conforme eles se provam úteis.

---

**Intuição prática**

Pense no addrman como um funil:

```
chegou um endereço novo
        │
        ▼
		new buckets
        │
 (tentativas de conexão)
        │
        ▼
   conexão OK?
      │      │
     não     sim
      │      │
      ▼      ▼
 penaliza   tried buckets
 descarta   (núcleo confiável)
```

Ou seja:

> buckets não são só uma estrutura de dados.
>
>
> Eles são uma política de defesa e seleção.
>

---

**Por que isso existe: anti-Sybil e anti-eclipse**

Sem essa estrutura, um atacante poderia:

- injetar milhares de IPs falsos
- forçar o node a conectar apenas a nós controlados

O design do addrman mitiga isso via:

- buckets independentes
- múltiplas fontes
- promoção lenta
- penalização por falha
- seleção aleatória enviesada

Ou seja:

> addrman não é um cache.
>
>
> É um sistema de reputação probabilístico.
>

### Como endereços entram no addrman e Promoção: de new para tried

O método central para adicionar endereços é `Add()`:

```cpp
// src/addrman.cpp
bool AddrMan::Add(const std::vector<CAddress>& vAddr,
                  const CNetAddr& source,
                  std::chrono::seconds time_penalty)
```

Ele decide:

- se o endereço é válido
- se já existe
- se deve ser descartado
- em quais buckets new ele entra

Políticas importantes:

- Endereços privados são ignorados
- Endereços muito antigos perdem prioridade
- Um mesmo IP não domina múltiplos buckets

---

Quando uma conexão tem sucesso, `Good()` é chamado:

```cpp
// src/addrman.cpp
void AddrMan::Good(const CService& addr,
                   bool test_before_evict,
                   NodeSeconds time)
```

Ele:

- remove o endereço de todos os buckets new
- tenta inseri-lo em um bucket tried

Se o bucket tried estiver cheio:

- ocorre uma **colisão**
- o código decide se substitui um peer antigo

```cpp
// src/addrman.cpp
void AddrManImpl::ResolveCollisions()
```

Isso evita que peers novos e instáveis expulsem peers confiáveis.

### Penalização, seleção e o ciclo real de conexão

Até aqui, vimos como o `addrman` armazena e classifica endereços. Agora entra a parte **dinâmica**: o que acontece quando o node tenta usar esses endereços de verdade.

Tudo gira em torno de três operações:

- penalizar falhas (`Attempt`)
- promover sucessos (`Good`)
- selecionar o próximo candidato (`Select`)

E isso acontece **em loop**, dirigido por `opencon`.

---

**Falhas: `Attempt()`**

Quando uma tentativa de conexão falha, o Bitcoin Core chama:

```cpp
// src/addrman.cpp
void AddrMan::Attempt(const CService& addr,
										 bool fCountFailure,
                     NodeSeconds time)
```

Isso atualiza, internamente:

- o tempo da última tentativa
- o contador de falhas
- flags de tentativa recente

O efeito não é binário (“remove ou não remove”).

Em vez disso:

> cada falha reduz gradualmente a chance de esse peer ser escolhido de novo.
>

Falhas repetidas fazem com que o endereço:

- perca prioridade na seleção
- “afunde” dentro dos buckets
- eventualmente seja descartado

Ou seja:

> o addrman não pune com exclusão imediata, ele pune com **esquecimento probabilístico**.
>

---

**Sucessos: `Good()`**

Quando uma conexão TCP é bem-sucedida (e o handshake básico completa), o Core chama:

```cpp
// src/addrman.cpp
void AddrMan::Good(const CService& addr,
                   bool test_before_evict,
                   NodeSeconds time)
```

Isso faz duas coisas cruciais:

1. remove o endereço de todos os buckets `new`
2. tenta promovê-lo para um bucket `tried`

Se o bucket `tried` estiver cheio:

- ocorre uma colisão
- o código decide se substitui um peer antigo

```cpp
// src/addrman.cpp
void AddrManImpl::ResolveCollisions()
```

Isso evita que:

> peers novos e instáveis expulsem peers antigos e confiáveis.
>

---

**Seleção: `Select()`**

Sempre que `opencon` quer abrir uma nova conexão outbound, ele pergunta ao addrman:

```cpp
// src/addrman.cpp
std::pair<CAddress, NodeSeconds>
AddrMan::Select(bool new_only,
                const std::unordered_set<Network>& networks) const
```

Esse método:

- sorteia candidatos entre `new` e `tried`
- aplica aleatoriedade controlada
- favorece peers com sucesso recente
- penaliza peers com falhas recentes
- respeita filtros de rede (IPv4, IPv6, Tor, etc.)

Regra prática:

> Peers bons são escolhidos com mais frequência.
>
>
> Peers ruins nunca são totalmente esquecidos.
>

Isso mantém diversidade sem sacrificar estabilidade.

---

**O ciclo real: addrman ↔ opencon ↔ net**

O `addrman` **não abre sockets**. Ele apenas responde quando `opencon` pergunta:

> “Me dê um endereço para tentar agora.”
>

O ciclo real é este:

```cpp
opencon:
  ├─ chama addrman.Select()
  ├─ tenta socket TCP
  ├─ sucesso?
  │    └─ addrman.Good()
  └─ falha?
       └─ addrman.Attempt()
```

Ou, em forma de loop:

```
Select → tenta conectar → Good ou Attempt → Select → ...
```

Separação de responsabilidades:

> addrman = memória + política
>
>
> opencon = execução
>
> net = conexão TCP
>
> msghand = protocolo
>

---

O addrman não decide:

- quantas conexões abrir
- quando abrir
- por quanto tempo manter

Ele decide apenas:

> quem merece ser tentado agora.
>

E ajusta essa decisão continuamente com base em:

- falhas
- sucessos
- tempo
- diversidade
- aleatoriedade

### Observando o addrman em ação (regtest)

O comportamento do `addrman` não é apenas teórico, ele pode ser observado diretamente em `regtest`. Vamos usar dois nodes locais.

**Subindo dois nodes**

Terminal 1:

```bash
bitcoind -regtest -daemon -datadir=./node1
```

Terminal 2:

```bash
bitcoind -regtest -daemon -datadir=./node2 -port=18445 -rpcport=18443
```

---

**Forçando uma conexão**

No node1:

```bash
bitcoin-cli -regtest -datadir=./node1 addnode 127.0.0.1:18445 onetry
```

Agora verifique:

```bash
bitcoin-cli -regtest -datadir=./node1 getpeerinfo
```

Saída típica:

```cpp
[
  {
    "id": 0,
    "addr": "127.0.0.1:18445",
    "addrbind": "127.0.0.1:53324",
    "connection_type": "outbound-full-relay",
    "lastsend": 1714410212,
    "lastrecv": 1714410212,
    "bytessent": 238,
    "bytesrecv": 310
  }
]
```

Isso significa:

> o peer foi conectado com sucesso
>
>
> → `opencon` teve sucesso
>
> → `addrman.Good()` foi chamado
>
> → o endereço saiu de `new` e entrou em `tried`.
>

Você não vê diretamente os buckets, mas vê o **efeito** deles: o peer agora é tratado como confiável.

---

**Derrubando a conexão**

```bash
bitcoin-cli -regtest -datadir=./node1 disconnectnode 127.0.0.1:18445
```

Agora:

```bash
bitcoin-cli -regtest -datadir=./node1 getpeerinfo
```

Saída:

```json
[]
```

O peer saiu do estado **connected**, mas continua registrado no addrman.

---

**Observando falhas repetidas**

Agora tente conectar a um endereço que não existe:

```bash
bitcoin-cli -regtest -datadir=./node1 addnode 127.0.0.1:19999 onetry
```

Repita isso algumas vezes. Em cada falha:

- `addrman.Attempt()` é chamado
- o contador de falhas sobe
- o tempo da última tentativa é atualizado

Você não vê isso diretamente via RPC, mas pode observar o efeito indireto: depois de várias falhas, o node **para de tentar** esse endereço espontaneamente.

Ou seja:

> ele “afundou” nos buckets
>
>
> → perdeu prioridade
>
> → deixou de ser selecionado por `Select()`.
>

---

Mesmo sem um RPC explícito para o addrman, dá para observar o comportamento dele assim:

- Conexões bem-sucedidas

    → o peer reaparece com frequência em `getpeerinfo`

    → é preferido em tentativas futuras

- Falhas repetidas

    → o peer some das tentativas

    → deixa de ser escolhido

    → eventualmente é esquecido


---

O que você está vendo em regtest é exatamente o ciclo:

```
Select → tenta conectar → Good ou Attempt →Select → ...
```

Sem precisar inspecionar buckets internos. Ou seja:

> o addrman não é visível, mas é observável.
>

---

Agora sabemos:

- de onde vêm os peers
- como são armazenados
- como são classificados
- como são escolhidos

Mas ainda não vimos:

- o handshake
- o version/verack
- a troca de mensagens
- a validação de peers

Isso está em `net_processing`.

---

O addrman é o **sistema imunológico** da rede P2P do Bitcoin.

Ele decide:

- quem merece ser tentado
- quem merece ser lembrado
- quem merece ser esquecido

Sem ele:

- ataques Sybil seriam triviais
- eclipses seriam comuns
- a topologia da rede colapsaria

> Agora sabemos de onde vêm os peers.
>
>
> **O próximo passo é entender como o protocolo conversa com eles.**
>

No próximo artigo, entramos em `net_processing` e no ciclo real de mensagens do Bitcoin Core.

Escrito por:  

![IMG-20250722-WA0010.jpg](../assets/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
