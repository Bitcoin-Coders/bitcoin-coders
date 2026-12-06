# Máquina de Execução do Script (stack machine)

por Rafael Santos

Atualizado em: 18/02/2026 ∙ 30 min leitura

Até aqui, estudamos como o Bitcoin Core conecta-se à rede, processa mensagens e valida blocos e transações no pipeline `Check → Accept → Activate`. Neste subsistema, entramos em um dos componentes mais críticos da validação de consenso: **a Script Engine**.

O Bitcoin Script não é uma linguagem de propósito geral. Ele é uma **máquina determinística baseada em pilha**, executada de forma sequencial, restrita e rigorosamente limitada.

Este artigo explora:

- onde a Script Engine está no código do Core
- como funciona o modelo de stack machine
- como a execução ocorre passo a passo
- como falhas são detectadas

Sem entrar em SegWit, Taproot ou detalhes criptográficos profundos, isso será tratado no próximo artigo.

### Onde a Script Engine está no Bitcoin Core

A execução de Script ocorre principalmente dentro do módulo:

```
src/script/
```

Arquivos centrais:

- `interpreter.{h,cpp}` — núcleo da execução e verificação
- `script_flags` — As flags de verificação são definidas diretamente no `interpreter.h`, onde o conjunto de regras `SCRIPT_VERIFY_*` controla o comportamento da engine.
- `script.{h,cpp}` — estrutura e manipulação de `CScript`
- `script_error.{h,cpp}` — definição de `ScriptError`
- `solver.{h,cpp}` — identifica qual tipo de script um output representa (como P2PKH, P2SH, etc), extraindo sua estrutura, para uso por wallet e policy, mas sem participar da validação de consenso

O ponto conceitual mais importante é:

> A Script Engine é invocada durante a validação de inputs de transações.
>

Sempre que um input tenta gastar um UTXO, o Core precisa verificar se:

- o `scriptSig` (ou equivalente) satisfaz
- o `scriptPubKey` do output sendo gasto

Essa verificação ocorre por meio de uma chamada conceitual semelhante a (no `interpreter.cpp`):

```cpp
VerifyScript(scriptSig, scriptPubKey, flags, checker, &error);
```

O resultado dessa verificação integra diretamente a decisão de validação nas fases de `Accept` e `Connect` do pipeline. Se a execução falhar, a transação é inválida sob as regras de consenso.

### O modelo de execução: uma stack machine

O Bitcoin Script é uma **máquina baseada em pilha**.

Não possui:

- loops arbitrários
- chamadas externas
- estado global mutável
- memória dinâmica

Toda a execução ocorre manipulando uma estrutura de dados central: **a pilha**.

**Estruturas principais**

A engine mantém:

- **stack principal**
- **altstack** (pilha auxiliar)

A maioria dos scripts tradicionais (como P2PKH) utiliza apenas a pilha principal.

Cada elemento da pilha é representado como:

```cpp
std::vector<unsigned char>
```

Ou seja, uma sequência arbitrária de bytes.

A Script Engine não possui tipos de alto nível como “inteiro”, “booleano” ou “string”. Todos os valores são manipulados como bytes brutos. Quando necessário, os opcodes reinterpretam esses bytes de acordo com seu propósito.

Por exemplo, o opcode `OP_ADD` interpreta os bytes como números antes de realizar a operação, enquanto `OP_CHECKSIG` interpreta os mesmos bytes como assinatura e chave pública.

---

**Truthiness: como o Script define “verdade”**

O Script não possui tipo booleano explícito.

A regra geral é:

- Falso: vetor vazio ou representação numérica zero
- Verdadeiro: qualquer outro valor

Ao final da execução, o topo da pilha precisa ser verdadeiro para que o script seja considerado bem-sucedido.

---

**Limites estruturais**

A engine impõe limites sobre:

- tamanho máximo de script
- tamanho máximo de elemento na pilha
- número máximo de operações

Esses limites garantem que a execução permaneça:

- previsível
- economicamente viável
- determinística

A ausência de loops e a existência de limites rígidos são decisões arquiteturais centrais para manter consenso distribuído seguro.

### Fluxo de execução

A execução de um `CScript` ocorre como uma interpretação sequencial de bytes, realizada pela Script Engine no Bitcoin Core.

Conceitualmente, o interpretador percorre o script do início ao fim, processando cada elemento na ordem em que aparece.

```cpp
while (pc < script.end()) {
    if (!GetOp(pc, opcode, data))
        return set_error(...);

    bool shouldExecute = CheckConditionalExecution(vfExec);

    if (IsPush(opcode)) {
        if (shouldExecute) {
            stack.push_back(data);
        }
    } else {
        if (shouldExecute || IsControlFlow(opcode)) {
            if (!ExecuteOpcode(opcode, stack, altstack, flags, ...))
                return set_error(...);
        }
    }
}
```

Em termos conceituais, esse processo pode ser entendido como um ciclo simples e repetitivo:

1. **Ler o próximo elemento do script**
O interpretador avança pelo script e extrai o próximo item, que pode ser um opcode ou um conjunto de bytes.
2. **Decidir se aquele trecho deve ser executado**
Dependendo do estado atual de execução, especialmente em presença de condicionais, o interpretador pode ignorar ou executar o elemento.
3. **Empilhar dados ou executar uma operação**
    - Dados são colocados diretamente na pilha
    - Operações consomem e produzem valores na pilha
4. **Verificar imediatamente se houve falha**
Qualquer violação de regra encerra a execução naquele ponto.

Esse ciclo se repete até o final do script.

---

**Execução sequencial**

A execução é estritamente da esquerda para a direita.

Cada opcode atua apenas sobre o estado atual da pilha, sem dependência de contexto externo. Não há saltos arbitrários nem reexecução de trechos: o fluxo é linear e previsível.

---

**Controle de fluxo: IF / ELSE / ENDIF**

O Script permite execução condicional por meio de estruturas como `IF`, `ELSE` e `ENDIF`.

Quando um bloco condicional é avaliado:

- a engine decide se aquele trecho está ativo ou não
- trechos inativos não são executados

Mesmo assim, a estrutura do script continua sendo percorrida, garantindo que os blocos condicionais sejam corretamente fechados.

Esse modelo permite controle de fluxo sem introduzir complexidade ou indeterminação.

---

**Condição final de sucesso**

Ao final da execução, o script é considerado válido se:

- nenhuma falha ocorreu durante o processamento
- todas as regras impostas pelas flags foram respeitadas
- o topo da pilha final for verdadeiro

Caso contrário, a verificação falha.

---

O pseudocódigo apresentado representa uma simplificação do comportamento da função `EvalScript` no Bitcoin Core. Em conjunto com verificações adicionais, como limites estruturais, contagem de operações e regras condicionadas por flags, ele compõe o algoritmo completo de execução da Script Engine.

### Opcodes essenciais — execução na pilha

A seguir, exemplos representados com o topo da pilha à direita.

Formato:

```
[A, B, C]  ← C é o topo
```

---

**Pushes**

Push insere dados literais.

Script:

```csharp
PUSH("abc")
```

Antes:

```
[]
```

Depois:

```
["abc"]
```

---

**OP_DUP**

Duplica o topo da pilha.

Antes:

```
[X]
```

Depois:

```
[X, X]
```

Falha se a pilha estiver vazia.

---

**OP_DROP**

Remove o topo.

Antes:

```
[X, Y]
```

Depois:

```
[X]
```

---

**OP_EQUAL**

Compara dois elementos.

Antes:

```
[A, B]
```

Depois:

```
[TRUE]   ou   [FALSE]
```

---

**OP_EQUALVERIFY**

Compara e falha imediatamente se não forem iguais.

Antes:

```
[A, B]
```

Se iguais:

```
[]
```

Se diferentes:

→ execução falha

---

**OP_HASH160**

Aplica:

```cpp
RIPEMD160(SHA256(X))
```

Antes:

```
[X]
```

Depois:

```
[HASH160(X)]
```

---

**OP_CHECKSIG**

Consome assinatura e chave pública.

Antes:

```
[sig, pubkey]
```

Depois:

```
[TRUE]   ou   [FALSE]
```

Internamente, invoca verificação criptográfica determinística sobre a mensagem derivada da transação.

---

**OP_CHECKMULTISIG**

Valida múltiplas assinaturas contra múltiplas chaves.

Possui um detalhe histórico: um pop adicional é realizado devido a um bug mantido por compatibilidade de consenso. Regras adicionais foram introduzidas posteriormente via flags para mitigar ambiguidades.

### ScriptSig vs ScriptPubKey (modelo legacy)

No modelo tradicional (pré-SegWit), a validação ocorre executando:

1. `scriptSig`
2. `scriptPubKey`

O `scriptSig` prepara a pilha.

O `scriptPubKey` impõe a condição de gasto.

---

**Exemplo P2PKH**

`scriptPubKey`:

```bash
OP_DUP OP_HASH160 <pubKeyHash> OP_EQUALVERIFY OP_CHECKSIG
```

`scriptSig`:

```bash
<sig> <pubkey>
```

---

**Execução passo a passo**

Estado inicial:

```bash
[]
```

**scriptSig**

Push sig:

```bash
[sig]
```

Push pubkey:

```bash
[sig, pubkey]
```

**scriptPubKey**

OP_DUP:

```bash
[sig, pubkey, pubkey]
```

OP_HASH160:

```bash
[sig, pubkey, HASH160(pubkey)]
```

Push pubKeyHash:

```bash
[sig, pubkey, HASH160(pubkey), pubKeyHash]
```

OP_EQUALVERIFY:

Se iguais:

```bash
[sig, pubkey]
```

Se diferentes:

→ falha

OP_CHECKSIG:

Se assinatura válida:

```bash
[TRUE]
```

Caso contrário:

```bash
[FALSE]
```

Condição final: topo verdadeiro → sucesso.

### Falhas, ScriptError e Flags de Validação

A Script Engine opera sob um princípio simples e absoluto:

> A execução é binária: ou o script é válido, ou falha.
>

Não existe estado intermediário.

Qualquer violação encerra imediatamente a execução.

**Tipos de falha**

A execução pode falhar por diferentes categorias de erro, todas determinísticas:

**1) Falhas estruturais da máquina**

- **Stack underflow**: opcode requer mais elementos do que existem.
- **Opcode inválido ou desabilitado**.
- **Violação de limite estrutural**: tamanho de script, tamanho de elemento, número de operações.

Esses erros indicam quebra das regras fundamentais da máquina de execução.

---

**2) Falhas lógicas de validação**

- `OP_VERIFY` com topo falso.
- `OP_EQUALVERIFY` com valores diferentes.
- Resultado final com topo falso.

Aqui o script executou corretamente do ponto de vista estrutural, mas **a condição de gasto não foi satisfeita**.

---

**3) Falhas impostas por regras adicionais (flags)**

Algumas falhas não decorrem do fluxo lógico do script, mas de regras adicionais de validação aplicadas pelo interpretador.

Essas regras são controladas por **flags de verificação**.

---

**ScriptError**

Internamente, o interpretador categoriza falhas por meio de um `ScriptError`.

Conceitualmente:

```cpp
ScriptError err = SCRIPT_ERR_OK;

if (!VerifyScript(scriptSig, scriptPubKey, flags, checker, &err)) {
    // err contém a categoria da falha
}
```

O erro não altera o resultado final (que é binário), mas permite:

- diagnosticar a causa
- distinguir tipos de violação
- aplicar políticas adicionais (ex: mempool vs consenso)

A presença de `ScriptError` reforça que a engine é uma máquina formal, com estados bem definidos.

---

**Flags de validação**

Flags são parâmetros que ajustam o comportamento do interpretador.

Elas servem para:

- apertar validações
- introduzir regras mais estritas via soft forks
- reduzir ambiguidade de encoding
- mitigar malleability
- preservar compatibilidade histórica

Em termos arquiteturais, flags permitem evoluir o protocolo **sem alterar o significado de blocos antigos**.

---

**Exemplos ilustrativos**

Algumas flags amplamente utilizadas:

- `SCRIPT_VERIFY_DERSIG`

    Exige assinaturas em formato DER estrito.

- `SCRIPT_VERIFY_MINIMALDATA`

    Exige que pushes utilizem encoding mínimo.

- `SCRIPT_VERIFY_NULLDUMMY`

    Impõe dummy nulo em `CHECKMULTISIG`, mitigando o bug histórico do pop extra.

- `SCRIPT_VERIFY_STRICTENC`

    Aplica regras mais rigorosas de encoding.


Essas flags alteram o conjunto de condições que podem levar a falha.

Um script que antes era aceito pode tornar-se inválido quando novas flags passam a ser obrigatórias via consenso.

---

**Determinismo preservado**

Mesmo com flags, o sistema permanece determinístico.

Para um determinado bloco, em uma determinada altura, com um conjunto específico de regras ativas:

- todos os nodes aplicam as mesmas flags
- todos executam o mesmo interpretador
- todos chegam ao mesmo resultado

A Script Engine não é flexível; ela é evolutiva sob controle de consenso.

Essa distinção é fundamental.

---

A interação entre:

- execução estrutural da stack machine
- falhas categorizadas por `ScriptError`
- e regras moduladas por flags

forma o núcleo da validação de Script no Bitcoin Core.

Na próxima aula, veremos como SegWit e Taproot expandem esse modelo, alterando a forma como dados são fornecidos à engine e como novas regras passam a atuar sobre sua execução.

![IMG-20250722-WA0010.jpg](../assets/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
