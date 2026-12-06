# SegWit, Witness e Taproot na Script Engine

por Rafael Santos

Atualizado em: 19/02/2026 ∙ 30 min leitura

No artigo anterior, vimos que o Bitcoin Core executa scripts por meio de uma máquina de pilha determinística, implementada principalmente em:

```cpp
EvalScript(...)
VerifyScript(...)
```

Essa máquina executa opcodes, manipula a pilha e decide se um input é válido.

Esse núcleo permanece o mesmo até hoje.

SegWit e Taproot não criam uma nova máquina de execução.

Eles modificam:

- como os dados são fornecidos à engine
- quais regras são aplicadas
- quais flags são obrigatórias
- e qual variante de script está sendo validada

A engine continua sendo uma máquina determinística de validação. O que muda é o **contexto em que ela opera**. A evolução ocorre através de um mecanismo chamado: **witness program versioning.** Ele permite que novas regras sejam introduzidas sem quebrar compatibilidade com versões anteriores.

### SegWit na arquitetura da Script Engine

SegWit introduz um novo conceito estrutural: o **witness program**.

Em vez de colocar toda a lógica de validação no `scriptSig`, o `scriptPubKey` pode conter apenas um marcador especial:

```
0 <20-byte hash>
```

Isso não é um script tradicional.

É uma instrução para o interpretador:

> “A lógica real de validação está no witness.”
>

No código, isso é detectado por (em `script.cpp`):

```cpp
IsWitnessProgram(...)
```

Se for verdadeiro, o fluxo muda.

---

**Separação estrutural de dados**

No modelo legacy:

```
scriptSig contém dados de execução
scriptPubKey contém lógica
```

No modelo SegWit:

```
scriptSig: vazio (em P2WPKH nativo)
scriptPubKey: witness program
witness: contém a pilha inicial
```

Os dados passam a existir em:

```cpp
tx.vin[i].scriptWitness
```

E esses dados:

- não fazem parte do txid
- são fornecidos diretamente à pilha da engine

---

**Mudança no fluxo de validação**

No modelo legacy, a validação pode ser entendida de forma direta:

```cpp
EvalScript(stack, scriptSig, ... , SigVersion::BASE)
EvalScript(stack, scriptPubKey, ... , SigVersion::BASE)
```

Os dois scripts são executados sequencialmente sobre a mesma pilha, e o resultado final determina a validade do input.

---

Com SegWit, esse fluxo não é substituído, ele é **estendido**.

No `VerifyScript(...)`, a execução continua começando pelo caminho base:

```cpp
EvalScript(stack, scriptSig, ..., SigVersion::BASE, ...)
EvalScript(stack, scriptPubKey, ..., SigVersion::BASE, ...)
```

> Em transações SegWit nativas, o `scriptSig` é vazio, então essa etapa não altera a pilha. Já em casos como P2SH-wrapped SegWit, o `scriptSig` ainda contém dados (redeemScript) e continua relevante no fluxo.
>

Após essa etapa, o Core verifica se o `scriptPubKey` representa um **witness program**:

```cpp
if (scriptPubKey.IsWitnessProgram(...)) {
    VerifyWitnessProgram(...)
}
```

---

**O que muda de fato**

A Script Engine continua sendo a mesma.

O que muda é o contexto de execução:

- a pilha inicial pode vir do **witness**, não do `scriptSig`
- quais flags são ativadas
- qual conjunto de regras é aplicado

### Execução comparativa: Legacy P2PKH vs P2WPKH

Vamos comparar os dois fluxos.

---

**Legacy P2PKH**

Dados:

```bash
scriptSig: [sig] [pubkey]
scriptPubKey: DUP HASH160 <hash> EQUALVERIFY CHECKSIG
```

Fluxo:

1. EvalScript(scriptSig)

Pilha:

```bash
[sig]
[pubkey]
```

1. EvalScript(scriptPubKey)

Execução:

```bash
DUP
HASH160
PUSH <hash>
EQUALVERIFY
CHECKSIG
```

Resultado final:

```bash
[true]
```

---

**SegWit P2WPKH**

Dados:

```bash
scriptSig: vazio
scriptPubKey: 0 <hash>
witness: [sig] [pubkey]
```

Fluxo:

1. Detecta que o `scriptPubKey` é um **witness program v0** de 20 bytes.
2. Usa o witness como pilha inicial:

```bash
[sig]
[pubkey]
```

1. O Core monta internamente o script que será realmente executado:

```bash
DUP HASH160 <hash-do-scriptPubKey> EQUALVERIFY CHECKSIG
```

1. Executa EvalScript(scriptCode)

Resultado final:

```bash
[true]
```

A lógica é praticamente a mesma de um P2PKH tradicional. A diferença é que, em vez de receber assinatura e chave pública pelo `scriptSig`, a engine recebe esses dados pelo **witness** (resolvendo o problema da maleabilidade) ****e monta internamente o script equivalente antes da execução.

### Endurecimento de Regras e o Papel do `scriptCode`

SegWit não altera apenas onde os dados estão. Ele altera **como a assinatura é interpretada** e **quais regras passam a ser obrigatórias**. Essas duas mudanças são estruturais.

---

**O `scriptCode` como fonte canônica de validação**

No modelo legacy, a assinatura depende indiretamente da forma como o `scriptSig` é construído.

Durante a execução de `CHECKSIG`, o Bitcoin Core precisa determinar qual script será considerado no cálculo do hash que a assinatura valida. No modelo original, esse processo envolve manipulações no `scriptSig`, o que abre espaço para variações estruturais que não alteram o efeito econômico da transação, mas alteram o seu identificador (`txid`).

Esse é um dos vetores de **malleability** no modelo original.

---

SegWit corrige isso introduzindo um conceito central: `scriptCode`

O `scriptCode` é, essencialmente:

> **“Qual script eu devo considerar ao gerar/verificar essa assinatura?”**
>

Ele define exatamente qual lógica entra no cálculo do hash que será assinado (ou verificado), independentemente de como os dados foram serializados na transação.

---

No caso de P2WPKH, por exemplo, o `scriptPubKey`:

```bash
0 <20-byte-hash>
```

não contém diretamente a lógica de validação.

Em vez disso, o Core define explicitamente qual é o script correspondente:

```bash
DUP HASH160 <hash> EQUALVERIFY CHECKSIG
```

Esse script é então utilizado como `scriptCode` no momento em que o `CHECKSIG` calcula e verifica a assinatura.

---

O efeito dessa mudança é:

- a assinatura passa a cobrir um script **fixo e bem definido**
- o `scriptSig` deixa de influenciar o cálculo da assinatura
- elimina-se uma fonte estrutural de malleability

---

**Tightening Rules — quando flags deixam de ser opcionais**

SegWit também introduz o conceito de **endurecimento de regras por consenso**. Diversas flags que já existiam passam a ser obrigatórias no contexto witness.

Exemplos:

```
SCRIPT_VERIFY_CLEANSTACK
SCRIPT_VERIFY_DERSIG
SCRIPT_VERIFY_NULLDUMMY
SCRIPT_VERIFY_MINIMALDATA
```

Antes do SegWit:

- Algumas dessas regras podiam depender de política de mempool.
- Certos encodings eram tolerados.

No contexto witness:

- Elas tornam-se mandatórias.
- São aplicadas por consenso.
- Não são negociáveis.

No fluxo interno, isso ocorre dentro de:

```cpp
VerifyWitnessProgram(...)
```

O efeito é arquitetural:

- elimina ambiguidades
- reduz vetores de malleability
- torna o modelo mais estrito
- simplifica futuras evoluções

SegWit não apenas separa dados. Ele torna a validação mais rígida.

### Taproot como Nova Versão de Witness Program

SegWit introduziu witness version 0.

Taproot introduz:

```bash
witness version 1
```

Representado como:

```bash
1 <32-byte key>
```

Esse é o tipo conhecido como:

**P2TR**

A diferença fundamental não está apenas na chave de 32 bytes. Está na semântica associada à versão. Taproot redefine o modelo de autorização de gasto. Existem dois caminhos possíveis.

---

**Key Path Spend**

No modo mais simples, o gasto é autorizado diretamente por uma chave pública agregada.

O witness contém apenas:

```bash
[signature]
```

A engine executa o equivalente a:

```bash
CHECKSIG
```

Mas agora usando **Schnorr**. Não há script complexo. Não há pilha inicial com múltiplos elementos.

Arquiteturalmente:

- menos superfície de validação
- menos ambiguidade
- maior eficiência

É o caminho mais simples possível. Mas não permite expressar condições complexas diretamente nesse caminho.

---

**Script Path Spend**

Se o gasto não ocorre via chave agregada, pode ocorrer via script.

Nesse caso, o witness contém:

```bash
[stack elements]
[script]
[control block]
```

---

**Múltiplas condições, uma revelada**

Um UTXO em Taproot pode ser construído com várias condições de gasto.

Por exemplo:

- Alice sozinha pode gastar
- Alice + Bob juntos podem gastar
- Após um timelock, Carol pode gastar

Essas condições não ficam expostas diretamente. Em vez disso, são organizadas em uma **árvore de Merkle** e comprometidas na saída.

Na hora do gasto, o spender escolhe apenas uma dessas condições.

Por exemplo:

- escolhe o caminho “Alice + Bob”
- fornece apenas esse script
- e prova que ele fazia parte da árvore original

---

**Estrutura do witness**

O witness então contém:

- os dados necessários para execução (`stack elements`)
- **um único script válido**
- o `control block`, que prova que esse script pertence ao compromisso original

O `control block` inclui:

- chave pública base
- Merkle path
- versão da leaf

---

**Fluxo de validação**

O Core primeiro valida o compromisso criptográfico:

```cpp
VerifyTaprootCommitment(...)
```

Isso reconstrói a raiz da árvore a partir do script fornecido e do Merkle path, verificando que ele corresponde ao output original.

Somente após essa verificação:

```cpp
EvalScript(...)
```

é chamado.

---

O fluxo completo é:

1. Verifica que o script pertence ao compromisso Taproot
2. Executa apenas o script revelado
3. Aplica regras específicas de Tapscript

### Tapscript e a Seleção Dinâmica de Regras

Tapscript não é uma nova máquina. É uma nova variante de script executada pela mesma engine. A diferença está nas regras.

---

**Mudanças conceituais**

Em Tapscript:

- `CHECKSIG` utiliza Schnorr
- `CHECKMULTISIG` tradicional deixa de ser necessário
- limites históricos específicos são removidos
- novos limites específicos são definidos
- o modelo torna-se mais limpo e previsível

A execução ainda ocorre em:

```cpp
EvalScript(...)
```

Mas com flags diferentes.

---

**Seleção dinâmica do conjunto de regras**

A Script Engine opera como um interpretador versionado.

O fluxo conceitual consolidado é:

```cpp
VerifyScript(...) {

    // Caminho base (sempre executado)
    EvalScript(scriptSig, BASE_FLAGS);
    EvalScript(scriptPubKey, BASE_FLAGS);

    // Se for witness program, aplica regras adicionais
    if (IsWitnessProgram(scriptPubKey)) {

        if (version == 0) {
            VerifyWitnessProgram(...);
        }

        else if (version == 1) {

            VerifyTaprootCommitment(...);

            EvalScript(
                tapscript,
                BASE_FLAGS | TAPROOT_FLAGS
            );
        }
    }
}
```

A engine é única. O conjunto de regras é que muda. Essa é a chave da arquitetura.

### Determinismo e Versionamento do Interpretador

Apesar de todas as mudanças (SegWit, Taproot, Tapscript), uma propriedade permanece intacta: **determinismo.**

Dado:

- a mesma transação
- o mesmo UTXO
- o mesmo conjunto de regras

Todos os nodes chegam ao mesmo resultado. Sempre.

Witness programs funcionam como um mecanismo de versionamento formal.

Cada versão define:

- um conjunto específico de regras
- uma semântica específica
- um modelo específico de validação

Mas todos convergem para o mesmo núcleo:

```cpp
EvalScript(...)
VerifyScript(...)
```

A Script Engine não foi substituída. Ela foi refinada. Esse é o ponto central:

> O Bitcoin evolui adicionando versões ao interpretador, não criando máquinas paralelas.
>

Essa abordagem permite:

- compatibilidade retroativa
- ativação por soft fork
- evolução segura
- consenso determinístico global

SegWit separou dados e endureceu regras. Taproot refinou o modelo de autorização e simplificou o script. Mas a essência permanece:

- Uma única engine.
- Versionada por witness program.
- Regida por consenso.

![IMG-20250722-WA0010.jpg](../assets/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
