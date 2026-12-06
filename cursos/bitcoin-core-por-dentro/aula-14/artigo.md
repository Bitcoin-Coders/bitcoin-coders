# RBF, CPFP e o Grafo Ancestor/ Descendant

por Rafael Santos

Atualizado em: 21/02/2026 ∙ 30 min leitura

No artigo anterior, examinamos a estrutura interna da mempool como sistema de armazenamento: seus índices, limites de memória e papel como buffer entre rede e mineração.

Mas a mempool não é apenas um repositório de transações pendentes. Ela é um sistema econômico ativo, que implementa competição, dependências e substituição dinâmica baseada em incentivos financeiros.

Transações não entram simplesmente e aguardam passivamente sua inclusão em um bloco. Elas competem. Substituem umas às outras. Formam pacotes interdependentes. Ajustam sua atratividade econômica ao longo do tempo.

Essa dinâmica é viabilizada por três pilares fundamentais no Bitcoin Core:

- Replace-By-Fee (RBF), que permite substituição competitiva
- Child Pays For Parent (CPFP), que permite resgate econômico de dependências
- O grafo ancestor/descendant, que organiza a mempool como uma estrutura relacional

Esses mecanismos transformam a mempool de um conjunto estático em um sistema dinâmico orientado a feerate.

### A mempool como sistema econômico relacional

Antes de entrar em RBF e CPFP, é essencial compreender uma mudança de perspectiva: a mempool não é um conjunto plano de transações. Ela é um grafo dirigido de dependências econômicas.

Cada transação na mempool é representada por um `CTxMemPoolEntry`, que contém não apenas a transação em si, mas também metadados derivados:

- fee individual
- tamanho virtual
- feerate individual
- ancestor count
- descendant count
- ancestor fees e sizes agregados
- descendant fees e sizes agregados

Essas métricas permitem que o Core avalie não apenas uma transação isoladamente, mas seu valor econômico agregado dentro de um conjunto.

Essa estrutura é mantida pelo `CTxMemPool`, que funciona como um banco de dados relacional em memória, com índices e conexões explícitas entre transações. Essas relações são a base de tudo que veremos a seguir.

### Replace-By-Fee (RBF): substituição como mecanismo competitivo

Sem substituição, uma transação com fee baixa pode ficar presa indefinidamente. Ela consome UTXOs, bloqueia gastos subsequentes e ocupa espaço na mempool, mas não oferece incentivo suficiente para mineradores. Isso criaria ineficiência econômica e rigidez no sistema.

O Replace-By-Fee resolve esse problema permitindo substituição competitiva.

**O modelo conceitual do BIP 125**

O BIP 125 define um modelo opt-in de substituição.

Uma transação sinaliza que pode ser substituída se qualquer input tiver:

```
nSequence < 0xffffffff - 1
```

Essa sinalização é interpretada pelo Bitcoin Core como permissão explícita para substituição futura. Essa escolha evita substituições inesperadas e mantém compatibilidade com sistemas existentes.

**Detecção de conflitos na mempool**

Quando uma nova transação chega via `AcceptToMemoryPool`, o Core verifica se ela entra em conflito com transações já presentes.

Conflito significa: duas transações gastam o mesmo UTXO.

Arquiteturalmente, isso é detectado através do índice de spends mantido pela mempool.

Conceitualmente:

```cpp
if (mempool already contains tx spending this input)
    conflict detected;
```

O Core então identifica o conjunto de transações conflitantes e avalia se substituição é permitida.

**O modelo de decisão de substituição**

A substituição não é automática. Ela é condicionada a um conjunto rigoroso de regras.

O Core exige que:

1. A transação original sinalize opt-in RBF (diretamente ou por herança)
2. A nova transação pague fee maior que o conjunto substituído
3. O feerate resultante seja maior
4. O número de transações substituídas esteja dentro de limites seguros
5. Não haja tentativa de introduzir novas dependências inválidas

Essas regras protegem contra abuso, especialmente ataques de DoS baseados em substituições repetidas. O Core avalia o conjunto inteiro de transações afetadas, não apenas uma única entrada. Substituição é uma operação de conjunto.

**Atualização da mempool após substituição**

Quando substituição é aceita, o `CTxMemPool` executa:

- remoção das transações substituídas
- atualização dos índices internos
- atualização das métricas ancestor/descendant
- inserção da nova transação

Essas operações mantêm a consistência estrutural do grafo. A mempool nunca entra em estado inconsistente.

### CPFP: Child Pays For Parent e o feerate agregado

Considere uma transação com fee baixa que não é atrativa para mineração. Qualquer transação que dependa dela também fica bloqueada. Isso cria um impasse econômico. O CPFP resolve isso permitindo que um descendente compense economicamente seu ancestor.

**O conceito de package feerate**

O minerador não avalia apenas transações isoladas. Ele avalia pacotes.

Se:

Ancestor: fee baixa

Child: fee alta

O pacote combinado pode ser economicamente atrativo.

O feerate relevante torna-se:

```
(total fees) / (total virtual size)
```

Esse valor é chamado de package feerate.

**Por que a mempool precisa manter métricas agregadas**

O `CTxMemPoolEntry` mantém explicitamente:

- ancestor fees
- ancestor sizes
- descendant fees
- descendant sizes

Essas métricas são atualizadas quando uma nova transação entra.

Conceitualmente:

```cpp
entry.ancestorFees += parent.fee;
entry.ancestorSize += parent.size;
```

Esses dados permitem avaliar economicamente conjuntos inteiros sem recomputação custosa.

Essa é uma otimização arquitetural crítica.

**Interação com o BlockAssembler**

O `BlockAssembler`, responsável pela construção de blocos candidatos, utiliza essas métricas para seleção. Ele não escolhe apenas a melhor transação individual. Ele escolhe o melhor pacote econômico válido. Isso permite que CPFP funcione naturalmente, sem lógica especial isolada.

### O grafo ancestor/descendant: a estrutura relacional da mempool

**Definições fundamentais**

**Ancestor:**

Uma transação da qual outra depende direta ou indiretamente.

**Descendant:**

Uma transação que depende direta ou indiretamente de outra.

Isso forma um grafo dirigido acíclico. Não pode haver ciclos, pois dependências são baseadas em UTXOs.

---

**Representação no CTxMemPool**

O `CTxMemPool` mantém explicitamente essas relações.

Cada `CTxMemPoolEntry` contém referências aos seus:

- parents
- children

E mantém contadores agregados:

- ancestor count
- descendant count

Isso permite navegação eficiente na estrutura.

---

**Atualização ao inserir uma nova transação**

Quando uma nova transação é aceita via `AcceptToMemoryPool`, o Core:

1. Identifica seus parents
2. Atualiza seus próprios ancestor stats
3. Atualiza descendant stats dos parents
4. Propaga atualização recursivamente

Esse processo mantém consistência global do grafo. Sem essa estrutura, CPFP seria impraticável.

---

**Limites arquiteturais e proteção contra DoS**

O Core impõe limites como:

- máximo de ancestors
- máximo de descendants

Esses limites impedem construção de cadeias arbitrariamente profundas. Sem esses limites, um atacante poderia criar grafos enormes e forçar operações custosas. Essas restrições são fundamentais para segurança operacional. Elas não são regras de consenso. São regras de política local da mempool.

### RBF e CPFP como expressões de uma mesma arquitetura econômica

É comum tratar Replace-By-Fee e Child Pays For Parent como funcionalidades distintas.

Arquiteturalmente, essa separação é artificial. Ambos emergem do mesmo princípio estrutural:

> A mempool organiza transações por valor econômico agregado dentro de um grafo relacional.
>

No RBF, conflitos tornam-se competição direta por feerate superior.

No CPFP, dependências tornam-se cooperação econômica dentro de um pacote.

Mas em ambos os casos:

- a estrutura subjacente é o grafo ancestor/descendant
- os metadados agregados são os mesmos (fees e sizes acumulados)
- a avaliação ocorre dentro de `AcceptToMemoryPool`
- o impacto final se manifesta no `BlockAssembler`

RBF não é um mecanismo “extra”. CPFP não é um atalho de carteira. São duas manifestações da mesma infraestrutura: uma mempool que mede valor econômico de forma relacional.

Essa unificação é um dos pontos mais elegantes do desenho do Core. Não existem duas engines. Existe uma única estrutura que permite competição e cooperação sob o mesmo modelo de dados.

### Limitações estruturais e a evolução para o modelo de clusters

O modelo atual é eficiente, mas carrega uma decisão fundamental: a unidade primária continua sendo a transação individual. Dependências são tratadas como relações derivadas, não como entidades econômicas primárias.

Isso exige que o Core:

- mantenha métricas agregadas incrementais
- atualize grafos recursivamente
- imponha limites rígidos de ancestor e descendant

À medida que grafos crescem, a complexidade estrutural cresce junto. A mempool precisa recalcular e propagar metadados sempre que um nó do grafo é inserido ou removido. Essa manutenção incremental é poderosa, mas estruturalmente custosa.

É nesse contexto que surge a discussão sobre o modelo de *cluster mempool*. A proposta é inverter a perspectiva: em vez de tratar transações como unidades primárias e agregar métricas depois, tratar clusters interdependentes como unidades econômicas desde o início. Um cluster representa um conjunto fechado de transações conectadas por dependência. A avaliação econômica passa a ser feita sobre o cluster como entidade.

Isso pode oferecer:

- seleção mais simples
- menor complexidade incremental
- melhor modelagem econômica do pacote

Importante: o modelo atual já contém o embrião dessa evolução. O grafo ancestor/descendant é a base estrutural que torna isso possível. Cluster mempool não é ruptura. É refinamento arquitetural.

### Da competição pendente ao estado confirmado

Com isso, o papel da mempool fica claro. Ela não é armazenamento passivo. Ela implementa competição econômica estruturada antes da confirmação.

Ela decide:

- quais transações permanecem viáveis
- quais são substituídas
- quais ganham prioridade via dependências
- quais são descartadas

O `CTxMemPool` é o motor estrutural.

`AcceptToMemoryPool` é o ponto de entrada.

`BlockAssembler` é o consumidor econômico da estrutura.

Juntos, regulam o estado pendente do protocolo. Mas a mempool não define o estado do sistema. Ela contém candidatos. O estado real do Bitcoin é definido pelo conjunto de UTXOs confirmados. Esse estado é mantido pelo chainstate.

Nos próximos artigos, deixaremos o domínio transitório, o mercado de transações pendentes, e entraremos no núcleo persistente do protocolo: o Chainstate e o UTXO Set.

![IMG-20250722-WA0010.jpg](../assets/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
