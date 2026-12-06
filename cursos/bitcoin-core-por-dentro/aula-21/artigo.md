# Arquitetura RPC no Bitcoin Core

Até aqui, construímos o entendimento de como o Bitcoin Core **funciona internamente**:

- valida blocos (`validation.cpp`)
- mantém o estado (`chainstate`)
- gerencia transações (`mempool`)
- cria e assina transações (`wallet`)

Mas tudo isso ainda está **dentro do processo do node**.

A pergunta agora é:

> Como sistemas externos interagem com o Bitcoin Core?
>

A resposta é o **RPC**.

O RPC é a principal interface que transforma o Core em:

- backend de aplicações
- fonte de dados
- executor de operações (envio de transações, queries, etc.)

Não é uma camada “acoplada por fora”. É parte central da arquitetura.

### Onde está o RPC no código

A implementação do RPC está distribuída em dois níveis bem definidos:

**Camada HTTP (transporte)**

```
src/httpserver.cpp
src/httpserver.h
```

Responsável por:

- sockets TCP
- parsing HTTP
- gerenciamento de conexões
- thread pool

---

**Camada RPC (lógica)**

```
src/rpc/server.cpp
src/rpc/server.h
```

Responsável por:

- parsing JSON-RPC
- roteamento de comandos
- execução
- serialização de resposta

---

**Separação fundamental**

O Core separa explicitamente:

```
HTTP (transporte)
        ↓
JSON-RPC (protocolo)
        ↓
RPC commands (funções C++)
        ↓
subsistemas internos
```

Essa separação é **deliberada**:

- HTTP pode ser trocado → RPC continua igual
- RPC pode ser usado por outros transports no futuro
- lógica do node não depende da interface externa

### Arquitetura geral do rpcserver

O sistema RPC é baseado em quatro estruturas principais:

**`JSONRPCRequest`**

Representa uma chamada RPC já parseada:

```cpp
class JSONRPCRequest {
public:
    UniValue params;
    std::string strMethod;
    std::string URI;
    int id;
    ...
};
```

Contém:

- método (`getblockchaininfo`)
- parâmetros
- id da requisição

---

**`JSONRPCReply`**

Representa a resposta:

```cpp
UniValue JSONRPCReply(const UniValue& result,
                     const UniValue& error,
                     const UniValue& id);
```

Responsável por montar:

```bash
{
  "result": ...,
  "error": ...,
  "id": ...
}
```

---

**`CRPCCommand`**

Define um comando RPC:

```cpp
struct CRPCCommand {
    std::string category;
    std::string name;
    rpcfn_type actor;
    std::vector<std::string> argNames;
};
```

Cada comando é:

- nome (`sendrawtransaction`)
- categoria (`rawtransactions`)
- função C++ associada

---

**`RPCTable`**

É o dispatcher central:

```cpp
class RPCTable {
    std::map<std::string, const CRPCCommand*> mapCommands;
public:
    UniValue execute(const JSONRPCRequest& request) const;
};
```

Responsável por:

- mapear nome → comando
- executar função correspondente

### Fluxo de uma chamada RPC

O ponto mais importante: **o caminho completo dentro do Core**.

---

**Pipeline real**

```
HTTP request
   ↓
HTTP parsing (httpserver.cpp)
   ↓
JSON parsing
   ↓
JSONRPCRequest
   ↓
JSONRPCExec()
   ↓
tableRPC.execute()
   ↓
CRPCCommand.actor()
   ↓
resultado (UniValue)
   ↓
JSONRPCReply()
   ↓
HTTP response
```

---

**Entrada no sistema**

A execução começa em:

```cpp
UniValue JSONRPCExec(const JSONRPCRequest& jreq)
```

Essa função:

- valida estrutura
- chama o dispatcher

---

**Dispatch**

```cpp
tableRPC.execute(jreq)
```

Internamente:

```cpp
const CRPCCommand* pcmd = mapCommands.at(request.strMethod);
return pcmd->actor(request);
```

Ou seja:

> RPC = chamada direta de função C++ via string
>

---

**Execução real**

Exemplo simplificado:

```cpp
UniValue getblockchaininfo(const JSONRPCRequest& request)
{
    return GetBlockchainInfo();
}
```

Nenhuma lógica de negócio é criada no RPC. Ele apenas **expõe lógica existente**.

### Categorias de RPC

Os comandos são organizados por categorias:

```bash
{ "blockchain", "getblockchaininfo", ... }
{ "network", "getpeerinfo", ... }
{ "wallet", "sendtoaddress", ... }
{ "rawtransactions", "sendrawtransaction", ... }
```

---

**Papel das categorias**

- organização interna
- documentação
- help output

Não afetam execução. São metadados.

### Permissões e segurança

Este é um dos pontos mais importante do design.

---

**Autenticação**

**Cookie-based (padrão)**

Arquivo:

```bash
~/.bitcoin/.cookie
```

Gerado automaticamente pelo node a cada inicialização, contém credenciais temporárias usadas por clientes locais (como o `bitcoin-cli`) sem necessidade de configuração manual.

---

**Usuário/senha**

```bash
rpcuser=...
rpcpassword=...
```

Define credenciais estáticas no `bitcoin.conf`, permitindo autenticação explícita, mais comum em integrações externas ou ambientes controlados.

---

**Controle de acesso**

```bash
rpcbind=127.0.0.1
rpcallowip=...
```

Controla onde o servidor RPC escuta e quais IPs podem se conectar, restringindo a superfície de ataque a hosts confiáveis.

---

**Isolamento de superfície**

O RPC **não foi projetado para exposição pública**.

Motivos:

- permite envio de transações
- acesso ao estado completo
- potencial controle da wallet

---

**Wallet vs Node**

Comandos de wallet são carregados separadamente:

- só existem se wallet está habilitada
- operam sobre instâncias específicas de wallet dentro do contexto RPC

### RPC e subsistemas internos

O RPC não implementa lógica de negócio. Ele atua como uma **camada de entrada**, que traduz uma chamada externa em uma execução direta sobre os subsistemas internos do Core.

---

**Exemplos reais**

`getblockchaininfo`

→ chainstate

Essa chamada acessa diretamente o estado ativo da blockchain, consultando o `ChainstateManager` para extrair informações como altura, tip atual e estado de sincronização.

```cpp
ChainstateManager& chainman = EnsureChainman(request.context);
```

---

`sendrawtransaction`

→ validation + mempool

Aqui o RPC injeta uma transação no pipeline normal do node: ela passa pelas regras de validação e, se aceita, é inserida na mempool via `AcceptToMemoryPool`.

```cpp
AcceptToMemoryPool(...)
```

---

`getrawtransaction`

→ mempool + indexes

A consulta primeiro tenta localizar a transação na mempool. Se não estiver lá, depende de índices como o `txindex` para buscar no histórico da blockchain.

---

O ponto mais importante é estrutural:

> o RPC não “faz coisas” —> ele **ativa fluxos que já existem dentro do Core**
>

Isso garante que:

- não há duplicação de lógica
- as mesmas regras de consenso e policy são respeitadas
- qualquer operação via RPC é equivalente ao comportamento interno do node

### Execução concorrente

O servidor RPC do Bitcoin Core é projetado para lidar com múltiplas requisições simultaneamente.

Isso é essencial porque, na prática, o node pode estar sendo usado como backend por vários clientes ao mesmo tempo.

---

**Thread pool de RPC**

O processamento é controlado por um pool de threads configurável:

```
-rpcthreads=N
```

Esse parâmetro define quantas requisições RPC podem ser processadas em paralelo, limitando o grau de concorrência do sistema.

---

**Implementação**

A camada HTTP (`httpserver.cpp`) mantém:

- um conjunto de threads ativas
- uma fila de requisições pendentes

Cada requisição recebida é colocada na fila e processada por uma thread disponível do pool.

---

**Execução paralela**

Uma vez despachadas, chamadas RPC independentes podem executar simultaneamente, inclusive acessando diferentes partes do Core (chainstate, mempool, wallet).

Isso permite que o node atenda múltiplos clientes sem bloqueio global.

---

**Implicações internas**

A concorrência impõe restrições importantes ao design:

- estruturas compartilhadas precisam de sincronização (locks)
- operações críticas (como validação) já são projetadas para serem thread-safe
- conflitos são evitados via controle fino de acesso ao estado

---

O RPC não implementa concorrência por conta própria.

Ele depende do fato de que o Core já foi projetado como um sistema concorrente e apenas expõe essa capacidade para o mundo externo.

### Design do RPC no Core

O sistema RPC do Bitcoin Core não é apenas uma interface, ele reflete decisões arquiteturais profundas sobre simplicidade, controle e previsibilidade.

---

**JSON-RPC como protocolo**

O Core adota JSON-RPC como formato padrão de comunicação.

```bash
{
  "method":"getblockchaininfo",
  "params": [],
  "id":1
}
```

A escolha é deliberada: um protocolo simples, textual e amplamente suportado, que permite integração com praticamente qualquer linguagem sem necessidade de SDKs específicos.

---

**Comandos como funções C++**

No Core, cada comando RPC é diretamente mapeado para uma função C++.

```cpp
static const CRPCCommand commands[] =
{
    { "blockchain", "getblockchaininfo", &getblockchaininfo, {} },
};
```

E registrado no dispatcher:

```cpp
tableRPC.appendCommand(cmd.name, &cmd);
```

Não há camadas intermediárias ou DSLs complexas.

O modelo é direto:

> string → função C++
>

---

**Dispatch explícito**

A execução não usa reflexão dinâmica ou mecanismos implícitos. O comando é resolvido de forma explícita:

```cpp
const CRPCCommand* pcmd = mapCommands.at(request.strMethod);
return pcmd->actor(request);
```

Isso torna o comportamento:

- previsível
- fácil de auditar
- simples de debugar

---

**Separação entre transporte e execução**

A arquitetura separa claramente:

```
HTTP (httpserver.cpp)
        ↓
JSON-RPC (server.cpp)
        ↓
Core logic
```

A camada HTTP apenas transporta bytes.

Toda a semântica da operação está no RPC e a execução real acontece nos subsistemas internos.

---

Esse modelo torna o RPC:

- fácil de estender (adicionar comando = registrar função)
- difícil de quebrar (baixo acoplamento)
- alinhado com o restante do Core (sem “camada mágica”)

### Boas práticas

As boas práticas no uso do RPC não são apenas recomendações, elas decorrem diretamente do design e das capacidades expostas pelo Bitcoin Core.

---

**Não expor RPC publicamente**

O RPC oferece controle direto sobre o node, incluindo envio de transações e acesso à wallet.

Expor essa interface na internet amplia drasticamente a superfície de ataque e pode levar à perda de fundos ou controle do sistema.

---

**Usar backend intermediário**

Arquitetura recomendada:

```
Frontend (browser)
      ↓
Backend (API própria)
      ↓
Bitcoin Core (RPC)
```

O backend atua como camada de controle, validando entradas, restringindo operações e evitando que o frontend tenha acesso direto ao node.

---

**Tratar RPC como fonte de verdade**

O RPC é a interface oficial do Core para leitura e escrita de estado.

Acessar diretamente arquivos como `blocks/` ou `chainstate/` ignora regras internas e pode levar a interpretações incorretas ou inconsistentes.

---

**Separar estado e fluxo**

O RPC fornece snapshots do estado atual (ex: saldo, altura, mempool).

Para sistemas reativos ou em tempo real, é necessário complementar com ZMQ, que expõe eventos conforme eles acontecem.

---

O RPC é a **porta de entrada oficial do Bitcoin Core**:

- expõe o estado interno
- permite interação externa
- conecta o node ao mundo

Mas faz isso de forma **minimalista e controlada**:

- comandos são funções
- sem lógica duplicada
- sem abstrações desnecessárias

Isso permite transformar o Core em um backend programável.

---

Na próxima aula vamos sair do modelo request/response e entrar em REST e ZMQ:

- eventos em tempo real
- streaming de dados
- integração reativa

por Rafael Santos
