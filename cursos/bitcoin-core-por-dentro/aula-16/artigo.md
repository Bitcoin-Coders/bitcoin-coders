# Reorgs, Activation e Initial Block Download

No artigo anterior exploramos como o Bitcoin Core representa e persiste o estado da blockchain através do **UTXO set**. Vimos a arquitetura `CCoinsView`, o papel do `CoinsViewCache` e como o estado é armazenado em disco usando LevelDB.

Mas isso levanta uma pergunta mais profunda:

> Como o Bitcoin Core evolui o estado do sistema ao longo do tempo?
>

O UTXO set não é apenas um banco de dados. Ele é o **estado resultante da aplicação sequencial de blocos válidos**.

Cada bloco:

- consome UTXOs existentes
- cria novos UTXOs
- altera o estado global do sistema.

Mas existe um detalhe fundamental: **o estado não muda quando um bloco chega ao node.**

Ele muda apenas quando o Core decide **ativar aquele bloco na cadeia principal**.

Esse processo é coordenado pelo mesmo arquivo que vimos no artigo anterior:

```cpp
src/validation.cpp
```

Se antes estudamos o pipeline de validação:

```
Check → Accept → Activate
```

agora vamos focar na última etapa, aquela que realmente transforma o estado do sistema.

---

### O momento em que o estado realmente muda

Quando um bloco chega da rede, o Core executa primeiro:

```cpp
CheckBlock(...)
```

Depois:

```cpp
AcceptBlock(...)
```

Somente após essas duas etapas o Core tenta atualizar o estado através de:

```cpp
ActiveChainstate().ActivateBestChain(...)
```

Esse trecho aparece diretamente no fluxo de processamento de blocos.

```cpp
if (!ActiveChainstate().ActivateBestChain(state, block)) {
    LogError("%s: ActivateBestChain failed (%s)\n", __func__, state.ToString());
    return false;
}
```

Esse é o ponto onde o Core pergunta:

> Este bloco deve alterar a chain ativa?
>

Ou seja, **o estado global do sistema só muda dentro de `ActivateBestChain`.**

---

### ActivateBestChain: o motor da convergência

A função central desse processo é:

```cpp
bool Chainstate::ActivateBestChain(BlockValidationState& state,
                                   std::shared_ptr<const CBlock> pblock)
```

Essa função coordena três tarefas fundamentais:

1. descobrir qual cadeia possui **mais trabalho acumulado**
2. desconectar blocos da cadeia antiga
3. conectar blocos da nova cadeia

Dentro dela, o Core primeiro identifica a melhor cadeia conhecida:

```cpp
if (pindexMostWork == nullptr) {
    pindexMostWork = FindMostWorkChain();
}
```

O objeto retornado é um `CBlockIndex` que representa o **tip da chain com mais trabalho**.

Se essa cadeia já for a ativa, nada acontece.

Caso contrário, inicia-se uma transição de estado.

---

### A estrutura que organiza as chains

Para entender isso precisamos lembrar como o Core representa a blockchain internamente.

Cada bloco conhecido possui uma estrutura:

```cpp
CBlockIndex
```

Esse objeto contém informações como:

- hash do bloco
- ponteiro para o bloco anterior
- altura
- trabalho acumulado
- status de validação

Esses objetos formam um **grafo de blocos conhecidos**.

```
genesis
   │
   A
  / \
 B   X
 │   │
 C   Y
 │
 tip ativo
```

A cadeia ativa é representada pela estrutura:

```cpp
CChain
```

que mantém uma sequência linear de `CBlockIndex` desde o genesis até o tip atual.

---

### Conectando blocos ao estado

Quando `ActivateBestChain` decide avançar a chain ativa, o Core conecta novos blocos ao estado.

Essa operação é feita por:

```cpp
ConnectTip
```

que por sua vez chama:

```cpp
ConnectBlock
```

É em `ConnectBlock` que as transações do bloco são aplicadas ao UTXO set.

---

**A aplicação de um bloco**

Dentro de `ConnectBlock`, cada transação do bloco é processada sequencialmente.

Um exemplo real do código:

```cpp
if (!Consensus::CheckTxInputs(tx, tx_state, view, pindex->nHeight, txfee)) {
    state.Invalid(...);
}
```

Aqui o Core valida se os inputs da transação existem no UTXO set.

Depois disso, o Core executa verificações adicionais:

- `SequenceLocks` (BIP68)
- limite de sigops
- execução de scripts
- regras de consenso

Exemplo real:

```cpp
if (!SequenceLocks(tx, nLockTimeFlags, prevheights, *pindex)) {
    state.Invalid(...);
}
```

Após essas validações, o estado é atualizado.

A atualização real ocorre em:

```cpp
UpdateCoins(...)
```

que:

- remove UTXOs gastos
- adiciona novos outputs

Ou seja, conceitualmente:

```
inputs  → SpendCoin
outputs → AddCoin
```

Tudo isso acontece sobre o `CCoinsViewCache`.

---

### Revertendo blocos: DisconnectTip

Agora considere o caso em que surge uma cadeia com **mais trabalho acumulado**.

O node precisa abandonar a chain antiga.

Isso é feito pela função:

```cpp
DisconnectTip
```

Trecho real do código:

```cpp
bool Chainstate::DisconnectTip(BlockValidationState& state,
                               DisconnectedBlockTransactions* disconnectpool)
```

Essa função:

1. lê o bloco atual do tip
2. reverte suas transações
3. restaura o estado anterior.

O bloco é carregado do disco:

```cpp
m_blockman.ReadBlock(block, *pindexDelete)
```

Depois disso, o estado é revertido usando:

```cpp
DisconnectBlock
```

---

**Revertendo as transações**

O processo inverso ocorre dentro de:

```cpp
DisconnectBlock(...)
```

Conceitualmente:

```
para cada transação (ordem reversa):
    remover outputs criados
    restaurar inputs gastos
```

Isso recria exatamente o estado anterior ao bloco.

Depois disso o tip da cadeia é movido:

```cpp
m_chain.SetTip(*pindexDelete->pprev);
```

O estado da blockchain voltou um bloco no tempo.

---

### O ciclo completo de reorganização

Combinando essas operações, o Core realiza reorganizações de chain.

Imagine o seguinte cenário:

```
Chain ativa:
A → B → C

Nova branch:
A → X → Y → Z
```

Se a nova branch possuir mais trabalho acumulado, o Core executa:

```
DisconnectTip(C)
DisconnectTip(B)

ConnectTip(X)
ConnectTip(Y)
ConnectTip(Z)
```

Esse processo ocorre dentro de `ActivateBestChain`.

O resultado final é:

```
A → X → Y → Z
```

O estado do UTXO set passa a refletir exatamente essa nova cadeia.

---

**Preservação de consistência**

Um detalhe crítico desse processo é que o Core **nunca expõe um estado intermediário inconsistente**.

A transição ocorre de forma controlada:

1. encontra o ponto de fork
2. desconecta blocos antigos
3. conecta blocos novos
4. atualiza o tip ativo

Se qualquer etapa falhar, o processo é abortado.

Isso garante que o estado do node **sempre corresponda a uma chain válida completa**.

---

### Initial Block Download (IBD)

Quando um node inicia pela primeira vez, ele não possui estado algum.

O UTXO set precisa ser construído do zero.

Esse processo é chamado:

```
Initial Block Download
```

Durante a inicialização, o Core importa blocos e executa `ActivateBestChain` para construir o estado.

Isso aparece diretamente no fluxo de inicialização do node:

```cpp
ImportBlocks(chainman, vImportFiles);
```

Depois disso o node espera que o tip seja conectado:

```cpp
kernel_notifications.m_tip_block_cv.wait(...)
```

Durante o IBD, o estado evolui assim:

```
genesis
   ↓
ConnectBlock
   ↓
ConnectBlock
   ↓
ConnectBlock
   ↓
...
```

Cada bloco aplica uma transformação incremental no UTXO set.

Ao final do processo o estado corresponde exatamente à história completa da blockchain.

---

**Determinismo do estado**

O aspecto mais importante desse design é o determinismo.

O estado do Bitcoin não depende de:

- ordem de chegada dos blocos
- preferências locais do operador
- decisões subjetivas.

Ele depende apenas da cadeia válida com mais trabalho acumulado.

Isso significa que:

```
mesma chain
→ mesmo UTXO set
```

Todos os nodes honestos da rede aplicam exatamente as mesmas regras e produzem exatamente o mesmo estado final.

Essa propriedade é o que permite que o Bitcoin funcione como um sistema distribuído sem coordenação central.

---

O Bitcoin Core trata a blockchain como uma sequência de **transições determinísticas de estado**.

Cada bloco modifica o UTXO set através de `ConnectBlock`.

Quando necessário, essas mudanças podem ser revertidas com `DisconnectBlock`.

O processo é coordenado por `ActivateBestChain`, que garante que o estado do node sempre reflita **a cadeia válida com maior trabalho acumulado**.

Esse mecanismo permite que o sistema:

- evolua continuamente com novos blocos
- trate forks como algo normal
- reorganize a chain com segurança
- reconstruir todo o estado durante o Initial Block Download.

O resultado é um modelo extremamente robusto de consistência global baseado apenas em regras determinísticas.

Na próxima aula vamos olhar para as estruturas fundamentais que representam os objetos que percorrem esse pipeline.

---

por Rafael Santos

Atualizado em: 16/03/2026
