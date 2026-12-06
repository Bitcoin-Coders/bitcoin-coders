# Estrutura Interna do Mempool

por Rafael Santos

Atualizado em: 20/02/2026 ∙ 30 min leitura

Até aqui, o curso fechou o **Subsistema 6** explicando como o relay “materializa a policy”: o node não só **aceita** ou **rejeita** transações, ele decide **quais transações merecem ocupar memória**, **quais merecem ser propagadas** e **quais devem ser descartadas** quando recursos ficam escassos.

O próximo passo natural é olhar para dentro do motor que sustenta essa camada: **a mempool**.

O objetivo desse artigo é relacionado a arquitetura: **o que a mempool é dentro do Core**, **como ela organiza transações internamente**, e **quais mecanismos garantem consistência e controle de recursos**.

### O que é a mempool, arquiteturalmente

No Bitcoin Core, a mempool é uma **estrutura volátil** de transações **não confirmadas** que passaram por validações suficientes para serem consideradas **aceitáveis sob política local**. Ela não é consenso, não é “estado global” e não é replicada de forma determinística entre nodes. Ela é, em essência, um **cache econômico e operacional**: uma área de espera onde transações competem por espaço em bloco, e onde o node mantém informação suficiente para relay e para mineração.

A forma mais útil de enxergar o desenho é separar “estado confirmado” de “estado pendente”:

- **Chainstate → UTXOs confirmados** (o que já virou história do consenso local do node)
- **Mempool → transações não confirmadas** (o que *pode* virar bloco, mas ainda não virou)

A chainstate (via `ChainstateManager`/`CoinsTip()` e afins) representa o conjunto de UTXOs confirmado na cadeia ativa. A mempool representa um conjunto de propostas de gasto que **ainda não alteraram a chainstate**, mas que o node mantém como candidatas a entrarem num bloco.

Duas consequências diretas dessa separação:

1. **A mempool não faz parte do consenso.** Ela é policy e operação. O consenso começa quando um bloco é minerado e validado/ativado; antes disso, estamos no terreno de “o que o node aceita armazenar e encaminhar”.
2. **Cada node tem sua própria mempool.** Divergências são normais: latência, topologia, policy local, pressão de memória, timestamps, reconexões e até pequenas diferenças de configuração fazem dois nodes terem mempools diferentes, sem que isso signifique qualquer divergência de consenso.

A mempool, portanto, é uma camada pré-mineração: ela **organiza competição**, **resolve conflitos locais**, **protege recursos**, e **alimenta o montador de blocos**.

### O núcleo: `CTxMemPool` como modelo de dados interno

A entidade central é a classe (arquivos `txmempool.h` e `txmempool.cpp`):

```cpp
class CTxMemPool
```

Ela não é apenas “um mapa de txid → tx”. Ela é um **banco de dados em memória**, com múltiplos índices e metadados pré-computados, projetado para responder rapidamente perguntas do tipo:

- “Essa transação já está na mempool?”
- “Qual transação (se existir) está gastando este mesmo prevout?”
- “Quais são as melhores candidatas para mineração sob certos critérios de fee rate?”
- “Quais transações estão velhas demais e devem expirar?”
- “Sob pressão de memória, qual pacote deve ser evitado para manter o limite?”

**`mapTx`: o container principal (multi-índices)**

Dentro de `CTxMemPool`, o container principal é tipicamente descrito como `mapTx`, implementado como `boost::multi_index`. O ponto disso não é “um detalhe de biblioteca”: é um *desenho arquitetural*. O Core quer o mesmo conjunto de entradas com **várias ordenações eficientes**, sem duplicar estruturas. Por isso, `mapTx` é um multi-índice: uma coleção única com visões diferentes.

Na prática, esse multi-índice mantém a mempool ordenável e consultável por critérios como:

- **txid**
- **wtxid**
- **feerates derivados** (incluindo visões que consideram pacotes com ancestrais/descendentes)
- **tempo na mempool**

Você não precisa, aqui, mergulhar no grafo ancestor/descendant. Basta entender o motivo arquitetural: a mempool **não é só armazenamento**, é também **seleção e filtragem,** e para isso ela precisa de índices que respondam rápido a “quem é melhor candidato”, “quem é mais velho”, “quem conflita com quem”.

**`CTxMemPoolEntry`: transação + metadados pré-computados**

Cada transação na mempool não é guardada “crua”. Ela é encapsulada numa entrada (em geral, `CTxMemPoolEntry`) que carrega:

- referência à transação
- fee, size/vsize/weight
- timestamps (entrada e/ou última atualização relevante)
- sinalizações de policy
- e valores pré-computados úteis para decisões rápidas (incluindo informações relacionadas a ancestrais)

A ideia é simples e prática: a mempool é consultada o tempo todo por validação/relay/mineração. Recalcular tudo “na hora” seria caro. Então o Core paga um custo ao inserir/atualizar entradas e colhe desempenho no restante do ciclo de vida.

**Índices auxiliares: conflitos e ligações (sem entrar no “grafo profundo”)**

Além do `mapTx`, o Core mantém estruturas auxiliares para:

- identificar rapidamente **conflitos por prevout gasto** (double spend não confirmado)
- manter relações internas entre transações (links ancestrais/descendentes)

Mesmo sem ir a fundo, vale o mapa mental: **mempool não é lista**, é **conjunto indexado + consistência por invariantes locais**. Em outras palavras: inserir uma transação não é “push numa fila”, é atualizar um sistema interno coerente.

### Relação com validação e chainstate: aceitar na mempool exige olhar UTXO

A mempool não pode existir “isolada”. Para aceitar uma transação, o node precisa responder:

- Os inputs existem?
- Ainda estão disponíveis?
- São gastáveis sob as regras aplicáveis?
- A transação passa checks de consenso e policy?

No Core, a aceitação acontece pelo fluxo conceitual conhecido como **Accept-To-MemoryPool** (`AcceptToMemoryPool` do `validation.cpp`). O ponto estrutural é: **a mempool usa a chainstate como fonte de verdade para validar inputs confirmados** e, ao mesmo tempo, precisa considerar o estado pendente que ela própria mantém.

**Consistência: “UTXO confirmado” + “gastos pendentes”**

A chainstate te diz quais UTXOs existem *na cadeia ativa*. Mas a mempool precisa garantir que, dentro do conjunto pendente, não haja dois gastos para o mesmo prevout (a não ser em regras específicas de substituição, que ficam para o próximo artigo).

Então a mempool mantém mecanismos de detecção de conflito do tipo:

- “já existe na mempool uma transação gastando este `COutPoint`?”

Se sim, temos um **mempool conflict**: não é consenso (ninguém minerou nada ainda), mas é um conflito local que precisa ser resolvido por policy (rejeitar, ou substituir sob regras específicas, etc.). O importante, para este artigo, é: **a mempool implementa uma forma de ‘exclusividade de inputs’ local**, protegendo o node contra double spend não confirmado dentro do seu próprio espaço volátil.

**Por que isso importa, mesmo sem consenso?**

Porque o node tem obrigações operacionais:

- não desperdiçar memória armazenando “lixo redundante”
- não desperdiçar banda propagando transações inconsistentes com seu conjunto pendente
- não alimentar o minerador com candidatos internamente contraditórios

A mempool, portanto, é um “estado pendente coerente”, não é consenso, mas é um estado local com invariantes fortes.

### Limites de memória: mempool como sistema de recursos, não como repositório

Uma mempool sem limite vira, inevitavelmente, superfície de DoS. Por isso, o Core trata mempool como **um recurso governado**.

**`maxmempool`: teto e a lógica de eviction**

O Bitcoin Core impõe um tamanho máximo para a mempool; historicamente o padrão divulgado é **300 MB** (configurável via `-maxmempool`).

Quando a mempool atinge o limite e uma nova transação chegaria para ultrapassá-lo, o Core não “explode”: ele **evita** transações de menor atratividade econômica (por fee rate), tipicamente considerando pacotes (transação + descendentes). A ideia é manter o conjunto interno como uma **fronteira econômica**: sob pressão, ficam as propostas mais competitivas.

**`rolling minimum feerate`: o piso dinâmico que sobe sob congestão**

Além de remover transações para caber no limite, a mempool ajusta o que ela considera aceitável para novas entradas: um piso dinâmico frequentemente descrito como `rollingMinimumFeeRate`. O comportamento chave é:

- sob pressão (evictions), o piso sobe para refletir o fee rate do material removido
- isso evita que a mempool “re-absorva” imediatamente o mesmo tipo de transação barata que acabou de expulsar

Arquiteturalmente, isso é crucial: o Core não quer que `-maxmempool` seja um “cilindro sem controle” em que transações de baixa taxa entram e saem em thrash constante. Ele quer um mecanismo de amortecimento: **se a rede está congestionada, o node ajusta o piso local de aceitação**.

Essa é uma das razões pelas quais a mempool deve ser entendida como motor econômico: ela implementa, localmente, uma forma de “mercado por espaço em bloco”, mesmo antes da mineração.

### Expiração de transações: por que a mempool não é arquivo histórico

Mesmo sem congestionamento, manter transações para sempre seria custoso e pouco útil. Por isso existe **expiração por idade** (`-mempoolexpiry`).

O comportamento padrão amplamente documentado é **336 horas (duas semanas)**.

O motivo não é “capricho”, é arquitetura:

- transações muito antigas têm alta chance de já terem sido confirmadas (e você perdeu o evento), ou de estarem inválidas no contexto atual (por conflito, gasto, mudança de condições)
- carregar, validar e persistir em disco um conjunto velho demais é desperdício de CPU, I/O e tempo de inicialização
- expiração impede “acumulação eterna” e reduz a superfície de ataques que exploram retenção prolongada

O ponto importante para o modelo mental: a mempool é **buffer operacional**, não “repositório de transações não confirmadas global”. Se uma transação expira em mempools suficientes, do ponto de vista prático ela volta ao estado de “não existe para a rede”, e carteiras precisarão repropagar (ou reconstruir) se ainda fizer sentido econômico.

### Mempool como preparação para mineração: a fonte do `BlockAssembler`

A mempool não serve apenas para relay. Ela é a fonte do que o node pode propor como bloco. É aqui que entra o **`BlockAssembler`**: o componente que seleciona transações para montar um template, consultando a mempool como catálogo de candidatos.

O que importa, neste artigo, é só a interface arquitetural:

- **mempool mantém o conjunto candidato + índices úteis**
- **BlockAssembler consulta e seleciona priorizando fee rate e restrições de policy/consenso**
- o algoritmo detalhado (incluindo nuances de pacotes, dependências e regras avançadas) fica para depois

Ou seja: o pipeline do Core cria um “funil”:

1. entrada da TX pela rede
2. validações (consenso + policy) e consistência local
3. inserção em `CTxMemPool` com metadados e índices
4. relay e/ou mineração via seleção a partir da mempool

A mempool é o ponto onde “transação válida e aceitável” vira “transação competindo por espaço em bloco”.

---

A mempool do Bitcoin Core não é um detalhe periférico. Ela é um **motor econômico interno**, com quatro papéis simultâneos:

1. **Buffer pré-mineração**: mantém propostas de gasto pendentes sem tocar a chainstate.
2. **Coerência local**: resolve conflitos de inputs e impede double spend não confirmado *dentro do node*.
3. **Controle de recursos**: aplica limite (`maxmempool`), eviction por fee rate e piso dinâmico (rolling minimum feerate).
4. **Preparação para mineração**: organiza o conjunto candidato que alimenta o `BlockAssembler`.

E é exatamente por ela já manter relações e metadados suficientes que os mecanismos avançados fazem sentido em cima dela: **RBF**, **CPFP**, e o **grafo ancestor/descendant** não são “features soltas”, são extensões naturais de um sistema cujo trabalho é organizar competição e dependências num espaço limitado.

No próximo artigo, vamos entrar nesse território. Como o Core permite substituição, como pacotes emergem como unidade econômica, e como as relações ancestrais/descendentes moldam tanto aceitação quanto seleção para mineração.

![IMG-20250722-WA0010.jpg](../assets/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
