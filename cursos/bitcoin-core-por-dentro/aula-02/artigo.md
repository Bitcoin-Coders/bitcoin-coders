# Ciclo de Inicialização do Bitcoin Core: do main() ao loop principal

por Rafael Santos

Atualizado em: 1/01/2026 ∙ 30 min leitura

Quando executamos `bitcoind`, parece que simplesmente “um node sobe”. Mas, por dentro, o Bitcoin Core passa por um **processo rigoroso de inicialização**, dividido em fases bem definidas. Nada acontece por acaso.

Antes de aceitar conexões, validar blocos ou responder RPCs, o Core precisa:

- entender **como foi chamado**
- validar **seu ambiente**
- configurar **logs, paths e parâmetros**
- inicializar **subsystems críticos**
- criar **threads**
- e só então entrar no **loop principal**

Neste artigo, vamos acompanhar esse caminho **do primeiro byte executado (`main()`) até o node estar efetivamente vivo**.

### Onde tudo começa: o `main()`

O ponto de entrada do daemon Bitcoin está em:

```
src/bitcoind.cpp
```

Primeiramente, o `main()` do Bitcoin Core executa uma **fase preliminar de setup**, responsável por preparar o ambiente antes que o node seja efetivamente criado.

Entre as responsabilidades dessa fase inicial estão:

- tratamento de argumentos básicos (`help`, `version`)
- configuração de locale
- preparação do ambiente de execução
- instalação de handlers de sinais
- encaminhamento para o fluxo principal de inicialização

Ou seja:

> O main() não inicializa o node.
>
>
> Ele garante que o processo esteja em um estado seguro antes que a inicialização real comece.
>

---

**Um olhar direto no código**

No Bitcoin Core atual, o `main()` não aparece literalmente como `int main(...)` em todos os builds. Em vez disso, ele é definido por uma macro para garantir portabilidade entre sistemas operacionais.

Conceitualmente, o fluxo do `main()` em `bitcoind.cpp` pode ser representado assim:

```cpp
MAIN_FUNCTION
{
    // 1. Preparação do processo
    PrepareEnvironment();
    ConnectSignalHandlers();
    CreateNodeContext();

    // 2. Processamento inicial de argumentos
    if (!ParseCommandLine(argc, argv)) {
        return EXIT_FAILURE;
    }

    if (HandleEarlyReturnCommands()) { // -help, -version
        return EXIT_SUCCESS;
    }

    // 3. Inicialização da aplicação
    if (!InitializeApplication()) {
        return EXIT_FAILURE;
    }

    // 4. Execução + coordenação do shutdown
    WaitForShutdownSignal();

    InterruptSubsystems();
    ShutdownApplication();

    return EXIT_SUCCESS;
}
```

⚠️ O código real contém detalhes adicionais, validações e condicionais específicas de plataforma, mas o papel geral do `main()` é exatamente esse:

> preparar o processo e então delegar o controle para o AppInit().
>

Essa separação é deliberada e recorrente no design do Bitcoin Core.

Ela permite que:

- erros triviais sejam tratados o mais cedo possível
- o ambiente esteja consistente antes de criar estado interno
- a inicialização real do node ocorra de forma controlada e previsível

---

**Observação 1 — `MAIN_FUNCTION` não é mágica**

A macro `MAIN_FUNCTION` expande para o `main()` real da plataforma alvo.

Isso existe porque:

- o Windows possui diferenças no entrypoint do processo
- o Core precisa tratar argumentos de linha de comando de forma específica nesse ambiente

Em sistemas Unix-like (Linux, macOS), essa diferença é praticamente invisível, mas no Windows ela é essencial.

---

**Observação 2 — `#if` e `#ifdef` não são `if`**

Ao longo do `bitcoind.cpp`, aparecem diversos trechos protegidos por diretivas como:

```cpp
#ifdef WIN32
#if HAVE_DECL_FORK
```

Essas diretivas **não são condicionais em tempo de execução**.

Elas são avaliadas pelo **pré-processador**, antes da compilação, e determinam **se um trecho de código fará ou não parte do binário final**.

Isso explica por que:

- certas partes do `main()` só existem em sistemas Unix
- outras são exclusivas do Windows
- funcionalidades como daemonização dependem da presença de `fork()`

Essa abordagem permite que o Bitcoin Core mantenha:

- um único código-fonte
- múltiplos comportamentos corretos por plataforma

---

**🔬 Teste prático**

Execute:

```bash
bitcoind -version
```

Saída:

```bash
Bitcoin Core daemon version v29.0
Copyright (C) 2009-2025 The Bitcoin Core developers

Please contribute if you find Bitcoin Core useful. Visit
<https://bitcoincore.org/> for further information about the software.
The source code is available from <https://github.com/bitcoin/bitcoin>.

This is experimental software.
Distributed under the MIT software license, see the accompanying file COPYING
or <https://opensource.org/licenses/MIT>
```

Note que:

- o programa responde
- o node **não chega a inicializar**
- nenhuma estrutura de blockchain é criada

Isso acontece porque o `main()` intercepta esse fluxo **antes** do `AppInit()`.

O mesmo vale para:

```bash
bitcoind -help
```

Saída:

```bash
Bitcoin Core daemon version v29.0

The Bitcoin Core daemon (bitcoind) is a headless program that connects to the Bitcoin network to validate and relay transactions and blocks, as well as relaying addresses.
It provides the backbone of the Bitcoin network and its RPC, REST and ZMQ services can provide various transaction, block and address-related services.
There is an optional wallet component which provides transaction services.
It can be used in a headless environment or as part of a server setup.

Usage: bitcoind [options]

Options:
  -alertnotify=<cmd>
       Execute command when an alert is raised (%s in cmd is replaced by
       message)
  -allowignoredconf
       For backwards compatibility, treat an unused bitcoin.conf file in the
       datadir as a warning, not an error.
...
  -rpcwhitelistdefault
       Sets default behavior for rpc whitelisting. Unless rpcwhitelistdefault
       is set to 0, if any -rpcwhitelist is set, the rpc server acts as
       if all rpc users are subject to empty-unless-otherwise-specified
       whitelists. If rpcwhitelistdefault is set to 1 and no
       -rpcwhitelist is set, rpc server acts as if all rpc users are
       subject to empty whitelists.
  -server
       Accept command line and JSON-RPC commands
```

💡 Esse comportamento já mostra uma característica central do Core:

> nem toda execução de bitcoind resulta em um node ativo.
>

Com o ambiente preparado e os casos triviais resolvidos, o Bitcoin Core está pronto para iniciar o processo real de criação do node.

Esse processo começa em uma única função:

```
AppInit()
```

### AppInit(node): o orquestrador do ciclo de vida do daemon

Com o ambiente mínimo preparado no `main()`, o Bitcoin Core inicia o node chamando a função:

```bash
static bool AppInit(NodeContext& node)
```

Essa função está definida em `src/bitcoind.cpp` e atua como um **orquestrador**: ela não implementa toda a lógica de inicialização diretamente, mas coordena uma sequência de fases bem definidas, muitas delas implementadas em `src/init.cpp`.

O papel do `AppInit(node)` é único e claro:

> decidir se o node pode entrar em operação e, em caso afirmativo, iniciar seu ciclo de vida.
>

Se qualquer etapa crítica falhar, `AppInit(node)` retorna `false` e o processo é encerrado.

No `main()`, isso aparece de forma explícita:

```cpp
// Start application
if (!AppInit(node) || !Assert(node.shutdown_signal)->wait()) {
    node.exit_status = EXIT_FAILURE;
}
Interrupt(node);
Shutdown(node);
```

Ou seja:

- `AppInit(node)` tenta subir o node
- se der certo, o processo **fica bloqueado**, aguardando um sinal de shutdown
- quando o shutdown ocorre, o node é interrompido e finalizado de forma ordenada

Esse trecho já revela algo importante:

> Inicialização e execução não são misturadas.
>
>
> O Core sobe o node, entra em espera e só depois executa o encerramento.
>

---

**Um pipeline explícito, não um “init monolítico”**

Ao ler o corpo do `AppInit(node)` em `bitcoind.cpp`, fica claro que ele implementa um **pipeline de fases**, chamando funções especializadas com responsabilidades bem delimitadas.

De forma simplificada, o fluxo é:

```
AppInit(node)
 ├── Setup inicial e logging preliminar
 ├── Interação e validação de parâmetros
 ├── Setup básico do ambiente
 ├── Checagens de sanidade
 ├── Lock de diretórios
 ├── Inicialização de interfaces
 └── Inicialização principal do node
```

Essas fases aparecem no código como chamadas para funções do tipo `AppInit*`, espalhadas entre `bitcoind.cpp` e `init.cpp`.

---

**Setup básico e pré-condições mínimas**

Uma das primeiras etapas críticas é executada por:

```cpp
AppInitBasicSetup(const ArgsManager& args, std::atomic<int>& exit_status)
```

Essa função, definida em `init.cpp`, garante pré-condições fundamentais antes de qualquer subsistema ser criado, como:

- inicialização de contexto criptográfico
- checagens básicas do ambiente
- preparação de estruturas essenciais

Se algo falhar aqui, o Core **não tenta continuar**.

Isso reforça um princípio central do projeto:

> Um node Bitcoin só deve existir se puder existir corretamente.
>

---

**Interação e validação de parâmetros**

Após o setup básico, o Core valida a **coerência entre parâmetros**, por meio de:

```cpp
AppInitParameterInteraction(const ArgsManager& args)
```

Aqui não se trata apenas de “ler flags”, mas de verificar **combinações válidas**:

- opções incompatíveis
- dependências implícitas
- modos de operação incoerentes

Essa separação entre:

- parsing
- e interação entre parâmetros

    torna o processo mais previsível e auditável.


---

**Checagens de sanidade antes de seguir**

Antes de permitir que o node avance para etapas mais pesadas, o Core executa checagens de sanidade por meio de:

```cpp
AppInitSanityChecks(const kernel::Context& kernel)
```

Essas checagens garantem que:

- primitivas criptográficas estão funcionais
- invariantes internas são respeitadas
- o processo está em um estado confiável

Novamente, qualquer falha aqui aborta o startup.

---

**Lock de diretórios e isolamento de instância**

Após passar pelas validações iniciais, o Core realiza o lock de diretórios críticos:

```cpp
AppInitLockDirectories()
```

Esse passo impede que múltiplas instâncias do node operem sobre os mesmos dados, protegendo:

- blockchain
- chainstate
- wallets

É um detalhe operacional simples, mas essencial para integridade.

---

**Inicialização das interfaces e do node propriamente dito**

Somente após todas as etapas anteriores é que o Core avança para:

- `AppInitInterfaces(node)`
- `AppInitMain(node)`

Essas funções marcam a transição conceitual mais importante:

> o processo deixa de ser apenas “um programa bem configurado”
>
>
> e passa a ser **um node Bitcoin em operação**.
>

A partir desse ponto, threads são iniciadas, subsistemas entram em funcionamento e o node começa a interagir com o mundo externo.

---

**Onde termina a inicialização**

Quando `AppInit(node)` retorna `true`, o Bitcoin Core:

- concluiu todas as validações
- inicializou seus subsistemas
- entrou em estado operacional

O processo então permanece bloqueado aguardando um shutdown, enquanto o node executa seu trabalho normal.

### Parâmetros e configuração: como flags viram estado interno

Antes de inicializar qualquer subsistema pesado, o Bitcoin Core precisa responder a uma pergunta fundamental:

> Em que modo exatamente esse node deve operar?
>

Essa resposta não vem apenas da linha de comando.

Ela é o resultado da combinação de:

- argumentos passados ao executar o binário
- arquivos de configuração (`bitcoin.conf`)
- valores padrão definidos no código
- regras de interação entre parâmetros

Todo esse processo converge para uma estrutura central: o **`ArgsManager`**.

---

**O papel do `ArgsManager`**

No Bitcoin Core, **nenhuma parte do sistema consulta diretamente `argv` ou arquivos `.conf`** depois da fase inicial. Em vez disso, todos os parâmetros são resolvidos e armazenados em uma instância de:

```cpp
ArgsManager
```

Essa estrutura é responsável por:

- registrar parâmetros conhecidos
- ler argumentos de linha de comando
- carregar arquivos de configuração
- aplicar valores padrão
- resolver precedência e conflitos

💡 Conceito-chave:

> Depois que o ArgsManager está configurado, o comportamento do node é determinado exclusivamente por ele.
>

---

**Linha de comando × arquivo de configuração**

Durante a inicialização, o Core combina duas fontes principais:

- **linha de comando**
- **`bitcoin.conf`**

A precedência é clara:

> linha de comando sempre sobrescreve o arquivo de configuração.
>

Isso permite, por exemplo, manter um `bitcoin.conf` estável e sobrescrever comportamentos pontuais ao iniciar o node.

**Exemplo prático**

Arquivo `bitcoin.conf`:

```
regtest=1
debug=net
```

Execução:

```bash
bitcoind -regtest -debug=mempool
```

Resultado:

- o node roda em `regtest`
- logs de `mempool` são ativados
- `debug=net` do arquivo é ignorado para essa execução

Esse comportamento é resolvido **antes** de qualquer subsistema ser inicializado.

---

**Parâmetros não são independentes**

Um detalhe importante do design do Core é que **parâmetros não são tratados isoladamente**.

Depois do parsing básico, o `AppInit(node)` chama:

```cpp
AppInitParameterInteraction(const ArgsManager& args)
```

Essa fase valida **relações entre parâmetros**, como:

- opções incompatíveis
- dependências implícitas
- modos de operação inválidos

Exemplos conceituais:

- certas opções só fazem sentido em `regtest`
- algumas flags só são válidas se outras estiverem ativas
- combinações perigosas são rejeitadas explicitamente

💡 Isso evita que o node entre em estados ambíguos ou mal definidos.

---

**Quando um parâmetro “passa a valer”**

Um ponto sutil, mas importante:

> um parâmetro só passa a valer depois que o Core decide que ele é válido.
>

Ou seja:

- ler uma flag ≠ aceitá-la
- aceitar uma flag ≠ aplicar seus efeitos imediatamente

Muitos efeitos práticos de parâmetros (como criação de diretórios, ativação de logs ou inicialização de interfaces) só ocorrem **depois** que todas as validações são concluídas.

Isso reforça a separação entre:

- **decisão de configuração**
- **execução do node**

---

**Observando parâmetros na prática**

Uma vez que o node está em execução, é possível consultar o estado final dos parâmetros via RPC.

**Exemplo**

```bash
bitcoin-cli -regtest getnetworkinfo
```

E:

```bash
bitcoin-cli -regtest getrpcinfo
```

Essas chamadas refletem **o estado consolidado**, não a origem dos parâmetros.

💡 Isso explica por que:

> dois nodes iniciados com flags diferentes podem apresentar exatamente o mesmo comportamento interno.
>

O que importa não é *como* o parâmetro foi fornecido, mas *qual valor final foi aceito*.

---

**Por que essa fase vem antes de tudo**

A resolução de parâmetros acontece **antes** de:

- criação de diretórios
- inicialização de chainstate
- abertura de sockets
- criação de threads

O motivo é simples:

> sem um conjunto consistente de parâmetros, não existe node válido.
>

Esse é mais um exemplo da filosofia defensiva do Bitcoin Core:

**falhar cedo, falhar claramente, não improvisar.**

---

Antes de criar qualquer estado persistente ou iniciar comunicação com outros nodes, o Bitcoin Core precisa ter certeza absoluta de como deve se comportar. Essa certeza vem da consolidação rigorosa de parâmetros e configuração.

### Diretórios, ambiente e isolamento por rede

Com os parâmetros resolvidos e validados, o Bitcoin Core passa para uma fase crítica:

**materializar essas decisões no sistema de arquivos**.

Até aqui, o node ainda não:

- abriu bancos de dados
- escreveu blockchain
- iniciou comunicação com outros nodes

Antes disso, ele precisa garantir **onde** tudo isso vai acontecer.

---

**`datadir`: o ponto de ancoragem do node**

Toda a persistência do Bitcoin Core gira em torno de um único conceito:

> data directory (datadir)
>

Esse diretório define:

- onde blocos são armazenados
- onde o `chainstate` é mantido
- onde logs são escritos
- onde wallets vivem

O valor final do `datadir` resulta da combinação de:

- parâmetros (`datadir`)
- valores padrão por sistema operacional
- regras internas do Core

Uma vez resolvido, ele se torna **imutável durante a execução**.

---

**Isolamento por rede: mainnet, testnet, signet e regtest**

O Bitcoin Core **nunca mistura dados de redes diferentes**.

Após determinar a rede ativa (`-mainnet`, `-testnet`, `-signet`, `-regtest`), o Core cria um isolamento automático dentro do `datadir`.

A estrutura típica é:

```
datadir/
├── blocks/
├── chainstate/
├── wallets/
└── debug.log
```

Para redes alternativas:

```
datadir/
├── main/
├── testnet3/
├── signet/
└── regtest/
```

Cada subdiretório contém **um node completamente independente**, mesmo usando o mesmo binário.

💡 Isso permite:

- múltiplos nodes locais
- testes isolados
- alternância segura entre redes

---

**Criação e verificação de diretórios**

Antes de seguir, o Core garante que:

- o `datadir` existe ou pode ser criado
- os subdiretórios da rede estão acessíveis
- permissões são válidas
- não há inconsistências óbvias

Essa verificação ocorre **antes** de qualquer banco de dados ser aberto.

Caso algo falhe:

- o node não inicia
- nenhuma escrita parcial ocorre

Novamente, a filosofia é clara:

> é melhor não iniciar do que criar estado corrompido.
>

---

**Lock de diretórios: uma instância por conjunto de dados**

Depois de validar os diretórios, o Bitcoin Core executa uma etapa essencial:

```cpp
AppInitLockDirectories()
```

Essa função cria um **lock exclusivo** no diretório de dados.

O objetivo é impedir que:

- duas instâncias do Core
- apontando para o mesmo `datadir`
- operem simultaneamente

Isso protege:

- blockchain
- chainstate
- wallets
- arquivos de índice

💡 Sem esse lock, corrupção de dados seria apenas questão de tempo.

---

**Teste prático: isolamento na prática**

**1️⃣ Inicie um node em regtest:**

```bash
bitcoind -datadir=/tmp/bitcoin-a -daemon
```

Observe a criação automática de:

```
/tmp/bitcoin-a/regtest/
```

**2️⃣ Em outro terminal, tente iniciar outro node usando o mesmo `datadir`:**

```bash
bitcoind -datadir=/tmp/bitcoin-a -daemon
```

O Core se recusará a iniciar, indicando que o diretório já está em uso.

**3️⃣ Agora use outro `datadir`:**

```bash
bitcoind -datadir=/tmp/bitcoin-b -daemon
```

Os dois nodes iniciam normalmente, de forma totalmente isolada.

---

**Quando o sistema de arquivos “entra em jogo”**

A partir deste ponto do pipeline:

- o local de persistência está definido
- o isolamento por rede está garantido
- o lock impede concorrência indevida

Somente agora o Core está em condições de:

- abrir bancos de dados
- inicializar chainstate
- criar arquivos de bloco
- preparar wallets

💡 Esse é o limite claro entre:

- **configuração**
- **estado persistente**

---

Antes de validar um único bloco ou aceitar uma única conexão, o Bitcoin Core garante que seu estado persistente esteja bem definido, isolado e protegido. Sem isso, não existe node seguro.

### Logging e observabilidade do startup

Até este ponto, o Bitcoin Core já:

- resolveu parâmetros
- validou ambiente
- definiu diretórios
- garantiu isolamento e lock de dados

Mas um node que não consegue **explicar o que está fazendo** é praticamente impossível de operar ou depurar. Por isso, antes de inicializar subsistemas complexos, o Core estabelece seu sistema de **logging definitivo**.

---

**Logging não é detalhe: é infraestrutura**

No Bitcoin Core, logs não são um recurso auxiliar. Eles fazem parte da **infraestrutura do node**.

O sistema de logging é responsável por:

- registrar eventos relevantes do startup
- indicar decisões internas importantes
- permitir auditoria de comportamento
- facilitar diagnóstico de falhas

Sem logging consistente, entender o estado real do node seria inviável.

---

**Do log preliminar ao logging definitivo**

Durante as fases iniciais do startup, o Core ainda não tem todas as informações necessárias para configurar o logging completo.

Somente após:

- parâmetros resolvidos
- rede definida
- `datadir` estabelecido

é que o Core configura o **logging definitivo**.

Esse ponto marca a transição entre:

- mensagens iniciais mínimas
- e logs estruturados e categorizados

---

**Estrutura do sistema de logs**

O Bitcoin Core utiliza um sistema de logging baseado em:

- categorias
- níveis
- destinos configuráveis

Exemplos de categorias comuns:

- `net` — rede e P2P
- `validation` — validação de blocos e transações
- `mempool` — mempool e política
- `rpc` — chamadas RPC
- `wallet` — operações de wallet

Essas categorias permitem:

- filtrar ruído
- focar em subsistemas específicos
- observar apenas o que é relevante para um determinado contexto

---

**Destinos do log: arquivo e console**

Por padrão, o Bitcoin Core escreve logs em:

```
debug.log
```

dentro do `datadir` da rede ativa.

Além disso, é possível direcionar logs para o console usando:

```bash
-printtoconsole
```

Isso é especialmente útil durante:

- testes em regtest
- desenvolvimento
- depuração de startup

---

**Teste prático: observando o startup**

Inicie o node assim:

```bash
bitcoind -regtest -printtoconsole
```

Observe:

- mensagens iniciais de configuração
- indicação da rede ativa
- confirmação de diretórios
- início da inicialização de subsistemas

Agora experimente ativar uma categoria específica:

```bash
bitcoind -regtest -printtoconsole -debug=net
```

Você verá logs detalhados relacionados à camada de rede, mesmo antes de conexões externas ocorrerem.

💡 Isso mostra que:

> o Core já está preparado para interagir com a rede, mesmo que ainda não o esteja fazendo.
>

---

**Logs como reflexo do pipeline de inicialização**

Uma observação importante ao ler o `debug.log`:

> a ordem das mensagens reflete diretamente a ordem das fases de inicialização.
>

Ao acompanhar o log do startup, é possível:

- identificar em que fase o node está
- detectar rapidamente onde ocorreu uma falha
- correlacionar mensagens com trechos específicos do código

Isso transforma o log em um **mapa de execução** do Core.

---

**Logs e falhas: falhar cedo, falhar claramente**

Quando algo dá errado durante o startup, o Bitcoin Core:

- registra mensagens explícitas
- encerra o processo
- evita estados parcialmente inicializados

Esse comportamento reforça um princípio recorrente ao longo do código:

> falhas devem ser visíveis, rastreáveis e não silenciosas.
>

---

O logging do Bitcoin Core não serve apenas para “ver mensagens”. Ele é o principal instrumento para compreender como o node nasce, decide e opera.

### Threads, scheduler e concorrência no startup

Até este ponto do ciclo de inicialização, o Bitcoin Core ainda estava essencialmente em **fluxo sequencial**: decisões eram tomadas uma após a outra, de forma previsível.

A partir de agora, isso muda.

Com os parâmetros resolvidos, diretórios definidos e logging ativo, o Core começa a preparar sua **infraestrutura de concorrência**.

---

**O Bitcoin Core nunca foi single-thread**

Desde suas primeiras versões, o Bitcoin Core foi projetado como um sistema **multi-threaded**.

Isso é necessário porque o node precisa, ao mesmo tempo:

- escutar conexões de rede
- validar dados
- responder RPCs
- escrever em disco
- executar tarefas periódicas

Essas atividades não podem bloquear umas às outras.

---

**Scheduler: o coração das tarefas assíncronas**

Um dos primeiros componentes de concorrência a ser inicializado é o **scheduler**.

Ele é responsável por:

- executar tarefas periódicas
- agendar callbacks
- lidar com ações que não devem bloquear o fluxo principal

O scheduler cria uma base para tarefas como:

- manutenção interna
- verificação periódica de estado
- limpeza e housekeeping

Ele:

- Não é executor de consenso.
- Não valida blocos.
- Não processa rede.

**Exemplos reais do que passa pelo scheduler:**

**1️⃣ Tarefas periódicas**

- Flush periódico do mempool para disco
- Atualizações internas de estado
- Estatísticas

**2️⃣ Ações atrasadas (delayed)**

- “Execute isso daqui a 5 segundos”
- “Reagende essa checagem”

**3️⃣ Reagendamentos internos**

Alguns subsistemas usam o scheduler para:

- evitar loops bloqueantes
- evitar `sleep()` dentro de threads críticas
- evitar criar threads extras

---

**Threads nomeadas e organização interna**

O Bitcoin Core nomeia suas threads explicitamente, o que facilita muito a observação e depuração. Durante o startup, threads são criadas com responsabilidades bem delimitadas, como:

- thread principal
- threads de rede
- threads de RPC
- threads do scheduler

Essa organização evita:

- competição desnecessária por recursos
- deadlocks difíceis de rastrear
- comportamento imprevisível

---

**Quando a concorrência começa de fato**

Um ponto conceitual importante:

> threads são criadas antes do node estar plenamente operacional, mas só passam a executar trabalho significativo quando o loop principal entra em ação.
>

Ou seja:

- infraestrutura de concorrência é preparada
- tarefas são registradas
- execução real acontece progressivamente

Isso mantém o startup previsível e controlado.

---

**Teste prático: observando threads em execução**

Com o node rodando:

```bash
bitcoind -datadir=/tmp/bitcoin-a -daemon
```

Em outro terminal:

```bash
ps -T -C bitcoind
ps -T -p 189798
```

retorna algo como:

```
PID    SPID TTY      TIME     CMD
88619  88619 pts/1  00:00:00 bitcoind
88619  88620 pts/1  00:00:00 b-scheduler
88619  88621 pts/1  00:00:00 b-http
88619  88622 pts/1  00:00:00 b-httpworker.0
88619  88623 pts/1  00:00:00 b-httpworker.1
...
88619  88626 pts/1  00:00:00 b-scriptch.0
...
88619  88636 pts/1  00:00:00 b-scriptch.10
88619  88638 pts/1  00:00:00 b-torcontrol
88619  88639 pts/1  00:00:01 b-net
88619  88641 pts/1  00:00:00 b-addcon
88619  88642 pts/1  00:00:00 b-opencon
88619  88643 pts/1  00:00:00 b-msghand
```

Cada uma dessas threads possui uma responsabilidade específica, explicitamente nomeada pelo Core, o que facilita observação, depuração e auditoria do comportamento do node.

Esse output confirma que o Bitcoin Core **não executa suas funções críticas em um único fluxo**, mas organiza sua operação em múltiplas threads bem delimitadas.

💡 Isso confirma que o Core já está operando como um sistema concorrente.

---

**Concorrência e segurança**

A forma como o Bitcoin Core introduz concorrência durante o startup é deliberada:

- primeiro: garantir ambiente e estado
- depois: criar infraestrutura concorrente
- só então: iniciar operação plena

Essa ordem reduz riscos como:

- corrupção de dados
- condições de corrida
- estados intermediários perigosos

Mais uma vez, aparece o mesmo princípio:

> controle antes de paralelismo.
>

---

A partir do momento em que threads e scheduler entram em cena, o Bitcoin Core deixa definitivamente a fase de inicialização linear e passa a operar como um sistema distribuído concorrente.

### Inicialização dos subsistemas: quando o node começa a existir

Até este ponto, o Bitcoin Core:

- preparou o ambiente
- resolveu parâmetros
- definiu diretórios
- ativou logging
- criou infraestrutura de concorrência

Mas nada disso, por si só, faz um node Bitcoin.

O node passa a existir de fato quando seus **subsistemas centrais** são inicializados e começam a interagir.

---

**Subsistemas não surgem juntos**

Um aspecto importante do design do Core é que os subsistemas **não são inicializados todos ao mesmo tempo**, nem de forma desordenada.

Durante o `AppInit(node)`, o Core inicializa gradualmente:

- **RPC** — interface de controle
- **P2P** — comunicação com a rede
- **Wallet** — gerenciamento de chaves e UTXOs (se habilitada)
- **Chainstate** — estado do UTXO set e validação

Cada um desses componentes depende das fases anteriores terem sido concluídas com sucesso.

---

**RPC: controle antes da rede**

O subsistema RPC é um dos primeiros a ser preparado.

Isso permite que:

- o node seja controlado localmente
- comandos administrativos funcionem
- o shutdown possa ser solicitado de forma limpa

Mesmo que o node ainda não esteja totalmente sincronizado, a interface RPC já existe como ponto de observação e controle.

💡 Isso explica por que comandos como:

```bash
bitcoin-cli -regtest getblockchaininfo
```

funcionam logo no início da execução.

---

**P2P: quando o node se conecta ao mundo**

Após o RPC, o Core inicializa o subsistema de rede P2P.

Nesse momento:

- sockets são preparados
- threads de rede entram em operação
- o node começa a aceitar e iniciar conexões

Aqui ocorre a transição mais visível para o mundo externo:

> o node deixa de ser um processo local e passa a ser parte da rede Bitcoin.
>

Os detalhes dessa fase como, handshake, mensagens e propagação, serão tratados no próximo artigo.

---

**Wallet: opcional, mas integrada**

Se o suporte a wallet estiver habilitado, o Core inicializa o subsistema de wallet como parte do startup.

Esse componente:

- gerencia chaves
- acompanha UTXOs relevantes
- interage com o chainstate

Importante notar:

> o Bitcoin Core pode operar perfeitamente sem wallet, mas nunca sem chainstate.
>

Essa separação é fundamental para entender a arquitetura do sistema.

---

**Chainstate: o estado vivo do Bitcoin**

O chainstate é o subsistema que mantém o **conjunto de UTXOs não gastos**.

Durante o startup:

- estruturas de dados são preparadas
- bancos de dados são abertos
- o estado local é validado

Sem chainstate, não existe:

- validação de transações
- verificação de blocos
- noção de saldo

É nesse ponto que o node passa a ter **memória do passado da blockchain**.

---

**O fim do startup e o início da operação contínua**

Quando todos os subsistemas estão inicializados com sucesso, o `AppInit(node)` retorna `true`.

A partir daí:

- o processo principal entra em espera por shutdown
- threads executam tarefas continuamente
- eventos são processados
- o node opera de forma autônoma

Conceitualmente, este é o momento em que:

> o Bitcoin Core deixa de “subir”
>
>
> e passa a **existir**.
>

---

O ciclo de inicialização do Bitcoin Core não é um detalhe de implementação, ele é parte fundamental da **segurança, previsibilidade e robustez** do sistema.

Cada etapa do startup:

- valida pré-condições
- reduz risco
- impede estados inconsistentes
- prepara o terreno para operação contínua

Entender esse ciclo é entender **por que o Bitcoin Core é difícil de quebrar**.

![IMG-20250722-WA0010.jpg](../assets/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
