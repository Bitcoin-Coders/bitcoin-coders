# Regras de Consenso no Bitcoin Core

por Rafael Santos

Atualizado em: 17/02/2026 ∙ 30 min leitura

Até aqui, estudamos como o Bitcoin Core se conecta à rede, descobre peers, negocia compatibilidade e processa mensagens. O node já é capaz de receber blocos e transações.

Mas isso levanta a pergunta central:

> Como o Bitcoin Core decide o que é válido?
>

Essa decisão não é uma preferência local. Não é configurável. Não é subjetiva. Ela é definida por um conjunto rígido de regras chamado **regras de consenso**. Essas regras são o que permitem que milhares de nodes independentes operem como um único sistema coerente.

Este artigo inaugura o subsistema de consenso e estabelece a base conceitual necessária para entender o pipeline crítico implementado em `validation.cpp`.

### **O que são regras de consenso**

As **regras de consenso** são as condições que definem se:

- um bloco é válido
- uma transação é válida
- uma cadeia é válida

Essas regras determinam o estado legítimo do ledger. Se um node aceita algo inválido, ele deixa de participar do mesmo sistema que os outros nodes.

Consenso não é votação. Consenso é **validação determinística independente**.

Cada full node executa localmente a lógica que define validade.

Se todos executam o mesmo código e aplicam as mesmas regras, todos chegam ao mesmo resultado.

---

**Determinismo é obrigatório**

Consenso precisa ser completamente determinístico.

Dado:

- o mesmo bloco
- o mesmo estado anterior

todos os nodes devem chegar exatamente ao mesmo veredito:

```
válido
ou
inválido
```

Não pode existir ambiguidade. Qualquer divergência cria um fork.

Por isso, as regras de consenso são:

- rígidas
- previsíveis
- independentes de fatores externos

Nenhuma regra depende de:

- horário do sistema local
- configurações do usuário
- opinião de outros peers

Tudo depende apenas de:

- dados do bloco
- estado da cadeia
- regras codificadas no Core

---

**Relação com full nodes**

Full nodes são os executores dessas regras.

Eles:

- recebem blocos
- validam completamente
- só aceitam blocos válidos
- rejeitam blocos inválidos

Não confiam em mineradores.

Mineradores propõem blocos.

Nodes decidem se aceitam.

O poder final está na validação.

**Consenso vs política (mempool policy)**

É fundamental separar dois conceitos: **Consenso** e **Política.**

Consenso define o que é válido no ledger.

Política define o que o node aceita na mempool.

Nem toda transação válida pelo consenso é aceita pela mempool.

Exemplo:

Consenso permite:

```
transação com fee extremamente baixa
```

Mas a política da mempool pode rejeitar por:

```
fee insuficiente
```

Isso não torna a transação inválida. Apenas significa que o node não deseja armazená-la temporariamente. Se essa transação entrar em um bloco válido, ela será aceita.

Consenso é obrigatório.

Política é opcional.

Consenso está principalmente em:

```cpp
src/consensus/
src/validation.cpp
src/script/
src/pow.cpp
```

Política está em:

```cpp
src/policy/
```

Essa separação é arquiteturalmente explícita.

### **Onde estão as regras de consenso no código**

As regras não estão em um único arquivo. Elas estão distribuídas por subsistemas especializados.

**consensus/**

Define limites fundamentais e regras estruturais.

Exemplo:

```cpp
// consensus/consensus.h

static const unsigned int MAX_BLOCK_WEIGHT = 4000000;
static const int64_t MAX_BLOCK_SIGOPS_COST = 80000;
static const int COINBASE_MATURITY = 100;
```

Esses valores são invariantes globais.

Regras monetárias fundamentais, como o limite máximo de supply, são definidas em:

```cpp
// consensus/amount.h

static constexpr CAmount MAX_MONEY = 21000000 * COIN;
```

Essas constantes definem propriedades fundamentais do sistema.

---

**pow.cpp**

Implementa validação de Proof of Work.

Arquivo:

```cpp
src/pow.cpp
```

Função central:

```cpp
bool CheckProofOfWork(uint256 hash, unsigned int nBits, const Consensus::Params& params)
```

Essa função garante que o bloco satisfaz a dificuldade exigida.

---

**script/**

Implementa o sistema de validação de scripts.

Arquivo:

```cpp
src/script/interpreter.cpp
```

Responsável por validar assinaturas, condições e restrições de gasto.

Scripts fazem parte do consenso.

Todos os nodes devem executá-los da mesma forma.

---

**validation.cpp**

É o principal ponto de coordenação da validação no Bitcoin Core.

Arquivo:

```
src/validation.cpp
```

Esse arquivo não concentra todas as regras de consenso, mas organiza o pipeline que as aplica na prática.

Entre as funções centrais estão:

```cpp
CheckBlock()
```

Executa verificações estruturais e independentes de contexto, como formato do bloco, merkle root, coinbase e limites básicos.

```cpp
AcceptBlock()
```

Encaminha o bloco aprovado nas checagens iniciais para aceitação no índice de blocos e armazenamento, preparando-o para possível ativação na cadeia.

```cpp
ProcessNewBlock()
```

Coordena o fluxo de entrada de um novo bloco: chama `CheckBlock()`, depois `AcceptBlock()`, e por fim aciona a ativação da melhor cadeia.

```cpp
ActivateBestChain()
```

Tenta avançar a chain ativa até a melhor cadeia válida com mais trabalho acumulado, conectando e desconectando blocos quando necessário.

Essas funções operam em conjunto com o estado atual da cadeia, e esse mecanismo será o foco do próximo artigo.

### Estrutura de blocos e limites fundamentais

Para validar um bloco, o Core verifica se ele respeita limites estruturais. Esses limites são regras de consenso.

---

**Estrutura básica de um bloco**

Um bloco contém:

```
header
lista de transações
```

Header contém:

```
version
previous block hash
merkle root
timestamp
nBits
nonce
```

Esses campos são validados estruturalmente.

---

**Peso máximo do bloco**

O limite é definido como:

```cpp
MAX_BLOCK_WEIGHT = 4000000
```

Esse valor foi introduzido com SegWit.

O Core verifica:

```cpp
if (GetBlockWeight(block) > MAX_BLOCK_WEIGHT)
    return state.Invalid(...);
```

Esse limite é consenso.

Nenhum bloco pode ultrapassar.

---

**Merkle root**

O Merkle root no header deve corresponder às transações do bloco.

Verificação conceitual:

```cpp
if (block.hashMerkleRoot != ComputeMerkleRoot(block.vtx))
    return state.Invalid(...);
```

Isso garante integridade.

---

**Coinbase**

Todo bloco deve ter exatamente uma coinbase.

A coinbase:

- cria novos bitcoins
- coleta fees

Mas coinbase tem restrições.

---

**Maturidade da coinbase**

Outputs de coinbase não podem ser gastos imediatamente.

Regra:

```cpp
COINBASE_MATURITY = 100 blocks
```

Isso impede reorganizações exploratórias.

---

**Limite de supply**

O supply máximo é definido como:

```cpp
static constexpr CAmount MAX_MONEY = 21000000 * COIN;
```

O Core verifica:

```cpp
MoneyRange(amount)
```

Nenhuma transação pode criar dinheiro além do permitido.

Isso é uma regra absoluta.

---

**Limite de sigops**

Cada bloco possui um limite máximo de **operações de assinatura (sigops)**.

Sigops são instruções como:

```bash
OP_CHECKSIG
OP_CHECKMULTISIG
```

Essas operações exigem verificação criptográfica, que é computacionalmente cara.

Sem um limite, um minerador poderia incluir milhares de verificações de assinatura em um único bloco, tornando a validação excessivamente lenta para os nodes.

Por isso, o consenso impõe um teto total de sigops por bloco.

O Core contabiliza o número de sigops durante a validação e rejeita o bloco caso o limite seja ultrapassado.

Esse limite garante que:

- a validação seja previsível em custo
- nodes comuns consigam acompanhar a rede
- o sistema permaneça resistente a ataques de exaustão de CPU

### Proof of Work e validação básica

Proof of Work é o mecanismo que protege o encadeamento dos blocos. Cada bloco deve provar que realizou trabalho computacional suficiente. Isso é verificado usando o campo:

```cpp
nBits
```

Esse campo codifica o **target de dificuldade** que o hash do bloco precisa satisfazer.

A verificação é implementada no Bitcoin Core pela função:

```cpp
CheckProofOfWork(...)
```

localizada em:

```
src/pow.cpp
```

---

**Verificação conceitual**

Trecho simplificado baseado na função real:

```cpp
arith_uint256 target;
target.SetCompact(nBits);

if (hash > target)
    return false;
```

Isso garante que o hash do bloco seja **menor ou igual ao target definido pela dificuldade**.

Quanto menor o target, mais difícil é produzir um hash válido.

Essa verificação impede que blocos sejam criados arbitrariamente sem trabalho computacional.

---

Nenhum bloco pode ser aceito sem PoW válido. Todos os full nodes executam essa verificação de forma independente durante a validação do bloco.

### Checks estruturais vs checks contextuais

Nem todas as validações são iguais. Algumas dependem apenas do bloco. Outras dependem do estado atual da chain. Isso cria duas categorias fundamentais.

---

**Checks estruturais**

Dependem apenas dos dados contidos no próprio bloco. Eles não precisam consultar o estado anterior da cadeia.

Exemplos:

- formato válido
- peso dentro do limite
- merkle root correto
- Proof of Work válido
- presença de exatamente uma coinbase

Esses checks podem ser feitos isoladamente.

Exemplo conceitual simplificado:

```cpp
// peso máximo
if (GetBlockWeight(block) > MAX_BLOCK_WEIGHT)
    return state.Invalid(...);

// merkle root consistente
if (block.hashMerkleRoot != ComputeMerkleRoot(block.vtx))
    return state.Invalid(...);
```

Aqui, nenhuma informação da chain é necessária.

O bloco é avaliado apenas por sua própria estrutura.

---

**Checks contextuais**

Dependem do estado atual da cadeia.

Eles exigem conhecimento como:

- altura atual
- UTXOs existentes
- regras já ativadas
- histórico de blocos anteriores

Exemplos:

- maturidade de coinbase
- ativação de soft forks
- regras ativadas por altura
- verificação de que os inputs referenciam UTXOs válidos e ainda não gastos

Exemplo conceitual:

```cpp
if (next_block_height < activation_height)
    apply_old_rules();
else
    apply_new_rules();
```

Esses checks evoluem ao longo do tempo. Mas continuam determinísticos. Dado o mesmo estado da chain, todos os nodes aplicam exatamente a mesma lógica.

### Evolução das regras e invariantes do sistema

Regras de consenso podem evoluir. Mas apenas de forma restritiva. Soft forks adicionam novas condições de validade. Nunca removem regras antigas. Isso preserva compatibilidade entre versões. A ativação ocorre de forma coordenada, normalmente via version bits.

Nodes verificam condições como:

```cpp
IsSoftForkActive(...)
```

E passam a aplicar as novas restrições quando ativadas. Mesmo com evolução, alguns princípios permanecem invariáveis. O sistema depende de invariantes críticos, que o Core protege rigorosamente.

---

**Invariantes fundamentais**

**Nenhum bloco inválido é aceito**

Se qualquer regra for violada:

```cpp
return state.Invalid(...)
```

O bloco é rejeitado. Não entra na chain.

---

**Nenhuma transação inválida entra no ledger**

Se uma única transação for inválida, o bloco inteiro é inválido. Isso impede corrupção parcial do estado.

---

**Supply máximo nunca é violado**

Nenhuma operação pode criar bitcoins além do limite definido por consenso. Essa regra é absoluta.

---

**Encadeamento é preservado**

Cada bloco deve referenciar corretamente o anterior:

```cpp
block.hashPrevBlock
```

Isso garante continuidade e imutabilidade acumulada.

### O papel arquitetural do consenso e próximos passos

Consenso não é uma função isolada. É um sistema distribuído de validação rigorosa que combina:

- validação estrutural
- validação contextual
- validação criptográfica
- validação econômica

Essas validações são aplicadas continuamente à medida que blocos chegam da rede.

O resultado é um ledger global consistente, sem coordenação central, sem confiança externa, apenas execução determinística de regras.

---

Neste artigo, vimos que o Bitcoin Core implementa um conjunto rigoroso de regras que definem validade no sistema.

Essas regras garantem que:

- blocos inválidos são rejeitados
- transações inválidas não entram no ledger
- supply máximo é preservado
- o encadeamento permanece consistente
- todos os nodes convergem para o mesmo estado

Mas ainda não vimos **como essas regras são executadas na prática**.

Como o Core organiza o processo de validação?

Como ele decide:

```
Check → Accept → Activate
```

Como um bloco passa de:

```
dados recebidos
```

para:

```
estado ativo da chain
```

Esse é o papel do arquivo mais crítico do sistema.

No próximo artigo, entraremos no coração do mecanismo de consenso do Bitcoin Core:

**validation.cpp, o pipeline que executa as regras que sustentam o sistema.**

![IMG-20250722-WA0010.jpg](../assets/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
