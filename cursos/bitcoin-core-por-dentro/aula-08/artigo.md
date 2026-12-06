# validation.cpp: o pipeline crítico “Check → Accept → Activate”

por Rafael Santos

Atualizado em: 17/02/2026 ∙ 30 min leitura

No artigo anterior, vimos quais regras de consenso definem se um bloco ou uma transação podem ser considerados válidos no Bitcoin. Agora o foco muda. A pergunta deixa de ser:

> Quais regras o Bitcoin Core aplica?
>

e passa a ser:

> Como o Bitcoin Core organiza a aplicação dessas regras quando um bloco entra no sistema?
>

Essa organização acontece em torno de um dos arquivos mais críticos de toda a base de código:

```cpp
src/validation.cpp
```

Mais do que “validar blocos”, esse arquivo coordena a passagem de um bloco por três estágios fundamentais:

```cpp
Check → Accept → Activate
```

Esses estágios separam três problemas diferentes:

- verificar se o bloco é estruturalmente válido
- decidir se ele pode ser aceito no contexto conhecido
- determinar se ele deve alterar a chain ativa

O ponto central deste artigo não é repetir as regras de consenso, mas mostrar **como o Core estrutura o caminho de um bloco desde o recebimento até sua possível ativação na cadeia principal**.

### O papel arquitetural do validation.cpp

O `validation.cpp` é o **orquestrador do pipeline de validação de blocos** no Bitcoin Core.

Ele não concentra sozinho todas as regras de consenso. Em vez disso, coordena subsistemas especializados que tratam diferentes dimensões da validação.

Ele interage com:

- `consensus/` → regras estruturais e contextuais
- `script/` → execução de scripts e validação de assinaturas
- `pow.cpp` → verificação de Proof of Work
- `chainstate` → estado ativo da cadeia e conjunto de UTXOs
- `block index` → representação interna dos blocos conhecidos

Arquiteturalmente, o fluxo pode ser visto assim:

```
Rede
 ↓
net_processing
 ↓
validation.cpp
 ↓
consensus + script + pow + chainstate
 ↓
estado ativo da blockchain
```

O papel do `validation.cpp` é organizar **quando** cada tipo de verificação acontece e **em que momento** o estado global pode ser alterado.

Essa separação é essencial.

Sem ela, o node misturaria:

- recepção de dados
- checagens estruturais
- validações dependentes de contexto
- alteração efetiva do estado

Com ela, o sistema consegue tratar blocos de forma segura, previsível e modular.

### **O pipeline conceitual: Check → Accept → Activate**

Quando um bloco chega ao node, ele não altera imediatamente a blockchain ativa.

Antes disso, ele passa por três fases com responsabilidades bem diferentes.

```
Recebido
   ↓
Check
   ↓
Accept
   ↓
Activate
   ↓
Chain ativa atualizada
```

Essas etapas não são apenas uma conveniência de implementação.

Elas expressam a própria arquitetura da validação no Core.

---

**Etapa 1 — Check: o bloco se sustenta sozinho?**

A primeira pergunta é simples:

> Este bloco é estruturalmente válido por si só?
>

Aqui entram verificações que **não dependem do estado atual da cadeia**.

Função central:

```cpp
CheckBlock(const CBlock& block, BlockValidationState& state)
```

Exemplos de checagens dessa etapa:

- formato do bloco
- presença de coinbase
- peso dentro dos limites
- Merkle root consistente
- estrutura das transações
- Proof of Work válido

Exemplo conceitual simplificado:

```cpp
if (!CheckProofOfWork(block_hash, block.nBits, params))
    return state.Invalid(...);

if (block.hashMerkleRoot != ComputeMerkleRoot(block.vtx))
    return state.Invalid(...);
```

Essas validações olham apenas para o próprio bloco.

Não importa ainda:

- em que altura ele estaria
- qual é o estado atual do UTXO set
- se a branch dele é a melhor
- se ele será ativado

A etapa `Check` responde apenas:

> Esse bloco tem estrutura válida?
>

Se a resposta for não, o bloco é descartado imediatamente.

Ele não avança no pipeline.

---

**Etapa 2 — Accept: esse bloco faz sentido aqui?**

Se o bloco passou em `Check`, ele ainda não está apto a alterar o estado.

Agora o Core precisa responder outra pergunta:

> Esse bloco é válido no contexto conhecido da cadeia?
>

Essa etapa é representada conceitualmente por funções como:

```cpp
AcceptBlock(...)
```

Aqui entram verificações contextuais, ou seja, checagens que dependem da posição do bloco no histórico.

Exemplos:

- o pai do bloco é conhecido
- a altura implícita faz sentido
- regras ativadas por altura ou versão são respeitadas
- a dificuldade está correta naquele ponto da cadeia
- restrições contextuais, como maturidade de coinbase, são observadas

Exemplo conceitual:

```cpp
if (!ContextualCheckBlock(block, state, pindexPrev))
    return false;
```

A diferença importante em relação à etapa anterior é esta:

- `Check` pergunta se o bloco é bem formado
- `Accept` pergunta se ele é válido **nesta posição da árvore de blocos**

Se ele falhar aqui, é rejeitado.

Se passar, ele se torna um bloco conhecido pelo sistema e pode ser incluído no índice interno de blocos.

Mas isso ainda não significa que virou parte da cadeia ativa.

---

**O block index: aceitar não é ativar**

Quando o Core aceita um bloco, ele passa a representá-lo por uma estrutura interna chamada:

```cpp
CBlockIndex
```

Essa estrutura registra informações como:

- hash do bloco
- ponteiro para o bloco pai
- altura
- trabalho acumulado
- flags e status de validação

Conceitualmente, o block index forma uma árvore de blocos conhecidos:

```
genesis
  │
  ├─ A
  │   └─ B
  │       └─ C
  │
  └─ X
      └─ Y
```

Essa distinção é fundamental:

**um bloco aceito pode existir no block index sem pertencer à cadeia ativa.**

Isso significa que o Core consegue:

- conhecer múltiplas branches
- armazenar forks temporários
- comparar cadeias concorrentes
- decidir depois qual delas deve se tornar ativa

Essa decisão fica para a terceira etapa.

---

**Etapa 3 — Activate: essa branch deve virar estado ativo?**

A última fase é a única que pode alterar o estado global do sistema.

Função central:

```cpp
ActivateBestChain(...)
```

Aqui o Core avalia as branches conhecidas e decide qual delas deve ser a chain ativa.

A regra central é:

**a cadeia com mais trabalho acumulado vence.**

Conceitualmente:

```cpp
if (candidate_chain.work > active_chain.work)
    activate(candidate_chain);
```

Essa escolha não depende de:

- ordem de chegada dos blocos
- popularidade entre peers
- preferência local do operador
- “aparência” da branch

O critério é puramente determinístico: **most work**.

Essa etapa responde:

> Entre as cadeias válidas conhecidas, qual deve ser a cadeia ativa?
>

É aqui que o bloco deixa de ser apenas “conhecido” e passa, potencialmente, a influenciar o estado canônico da blockchain.

---

**Relação com `chainstate`**

Para entender `ActivateBestChain`, é preciso introduzir outro conceito central: **chainstate.**

Conceitualmente, o chainstate representa o estado atual da blockchain validada pelo node.

Ele mantém, entre outras coisas:

- o conjunto de UTXOs
- a cadeia ativa
- o tip atual
- estruturas associadas ao estado validado

Podemos representá-lo assim:

```cpp
chainstate =
{
    UTXO set
    active chain
    current tip
}
```

O `validation.cpp` não atualiza esse estado “na mão”.

Ele coordena o processo e delega ao chainstate as mudanças efetivas.

Fluxo conceitual:

```
validation.cpp
    ↓
ActivateBestChain(...)
    ↓
chainstate
    ↓
ConnectTip / DisconnectTip
    ↓
UTXO set e tip atualizados
```

Essa separação é arquiteturalmente importante:

- `validation.cpp` coordena a lógica do pipeline
- `chainstate` mantém e atualiza o estado concreto

Isso permite que o sistema preserve clareza de responsabilidades.

### Falhas, reorganizações e preservação de consistência

O pipeline **Check → Accept → Activate** não serve apenas para validar blocos.

Ele também é o mecanismo que permite ao Core:

- rejeitar erros no estágio correto
- manter branches alternativas sem ativá-las
- aplicar reorganizações de forma segura
- preservar consistência mesmo sob competição entre cadeias

Essa é a parte mais dinâmica do `validation.cpp`.

---

**Quando um bloco falha**

Um bloco pode falhar em momentos diferentes do pipeline.

---

**Falha em `Check`**

Se o bloco é malformado ou viola regras estruturais, ele falha logo no início.

Exemplos:

- Proof of Work incorreto
- Merkle root inválido
- ausência de coinbase
- estrutura inconsistente

Resultado:

- o bloco é descartado
- não avança no pipeline
- não toca o estado global

---

**Falha em `Accept`**

Aqui o bloco é estruturalmente válido, mas não faz sentido no contexto conhecido.

Exemplos:

- pai desconhecido
- dificuldade incompatível com a posição pretendida
- regra contextual violada
- condição dependente de altura não satisfeita

Resultado:

- o bloco não é aceito como candidato válido naquela posição
- não altera a chain ativa
- pode ser tratado como rejeitado ou pendente, dependendo do caso

---

**“Falha” em `Activate`**

Aqui o termo “falha” precisa ser entendido com cuidado.

Às vezes o bloco é perfeitamente válido, mas a branch que ele compõe **não tem mais trabalho acumulado** do que a chain ativa atual.

Exemplo:

```
Chain ativa: A → B → C
Nova branch: A → B → X
```

Se:

```
work(ABX) < work(ABC)
```

então:

- o bloco permanece conhecido no block index
- a nova branch é mantida internamente
- nenhuma mudança ocorre no estado ativo

Nesse caso, o bloco não é inválido.

Ele apenas **não é a melhor escolha naquele momento**.

---

**Reorganizações (reorgs)**

Agora considere o cenário oposto.

```
Chain ativa: A → B → C
Nova branch: A → X → Y → Z
```

Se:

```
work(AXYZ) > work(ABC)
```

então o Core realiza uma reorganização.

Conceitualmente, ele:

```
encontra o ancestral comum (A)
desconecta C
desconecta B
conecta X
conecta Y
conecta Z
```

Essa operação é coordenada por:

```
ActivateBestChain(...)
```

Aqui está o ponto central: reorganização não é anomalia.

Ela é um comportamento normal de um sistema que acompanha múltiplas branches válidas e escolhe deterministicamente a melhor delas.

---

**Preservação de consistência**

O aspecto mais importante não é apenas que o Core consegue trocar de branch.

É que ele faz isso **sem expor um estado inconsistente**.

O sistema não pode “parar no meio” de uma reorganização de forma visível como:

```
A → B → X → ?
```

A transição é controlada.

O Core:

1. identifica o ponto de fork
2. desconecta blocos da cadeia antiga até esse ponto
3. conecta blocos da nova cadeia
4. atualiza o tip ativo

Se algo falha durante esse processo, a transição é abortada e o estado anterior é preservado.

Isso é o que permite ao node:

- manter consistência
- evitar estados parciais
- tratar forks como parte normal da operação

O `validation.cpp` não define sozinho as regras do Bitcoin, mas é ele que organiza quando e como essas regras são aplicadas ao estado da blockchain. Ao separar o processo em **Check → Accept → Activate**, o Core consegue validar blocos de forma segura, manter branches alternativas e atualizar a cadeia ativa sem comprometer a consistência do sistema. Se neste artigo vimos como o software estrutura o caminho de um bloco até se tornar parte do estado global, no próximo subsistema abriremos a caixa-preta mais delicada da validação: a **Script Engine**, responsável por interpretar os scripts que determinam se uma transação pode realmente gastar um UTXO.

![IMG-20250722-WA0010.jpg](../assets/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
