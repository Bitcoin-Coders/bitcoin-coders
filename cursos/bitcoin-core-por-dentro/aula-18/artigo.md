# Árvores de Merkle e validação estrutural no Bitcoin Core

No artigo anterior, exploramos como o Bitcoin Core representa blocos e transações internamente através de estruturas como `CBlock` e `CTransaction`.

Vimos também que cada bloco contém um campo crítico no header:

```cpp
uint256 hashMerkleRoot;
```

Esse campo é um **commitment criptográfico** de todas as transações do bloco.

Mas isso levanta uma questão fundamental:

> Como esse hash é construído e por que ele é confiável?
>

Neste artigo, descemos um nível na arquitetura do Core para entender:

- como a Merkle Tree é construída
- como o Merkle Root é calculado
- como essa estrutura é validada
- e como ela sustenta mecanismos como SPV

### O papel da Merkle Tree no Bitcoin

A Merkle Tree conecta três elementos fundamentais do sistema:

```
Transações → Merkle Root → Block Header → Proof of Work
```

Ou seja:

- o header **não contém as transações**
- ele contém apenas um **resumo criptográfico delas**

Esse resumo é o `hashMerkleRoot`.

**Propriedade central**

Se qualquer transação for alterada:

```
tx → hash → ... → merkle root → block hash
```

→ todo o encadeamento muda

Isso implica:

- o hash do bloco muda
- o Proof of Work deixa de ser válido
- o bloco é rejeitado

A Merkle Tree transforma uma lista arbitrária de transações em um único valor verificável.

### Construção da Merkle Tree no Core

No Bitcoin Core, a raiz é calculada dinamicamente. Não existe uma árvore persistida.

A função central é:

```cpp
uint256 BlockMerkleRoot(const CBlock& block)
{
    std::vector<uint256> leaves;
    leaves.reserve(block.vtx.size());

    for (const auto& tx : block.vtx) {
        leaves.push_back(tx->GetHash());
    }

    return ComputeMerkleRoot(leaves);
}
```

Aqui vemos claramente:

1. Cada `CTransaction` → `txid`
2. Esses hashes viram as folhas da árvore
3. A raiz é computada iterativamente

### Algoritmo passo a passo

A função `ComputeMerkleRoot` implementa a construção em níveis:

```cpp
uint256 ComputeMerkleRoot(std::vector<uint256> hashes)
{
    if (hashes.empty()) return uint256();

    while (hashes.size() > 1) {
        if (hashes.size() % 2 != 0) {
            hashes.push_back(hashes.back());
        }

        std::vector<uint256> new_level;

        for (size_t i = 0; i < hashes.size(); i += 2) {
            new_level.push_back(
                Hash(hashes[i], hashes[i + 1])
            );
        }

        hashes = std::move(new_level);
    }

    return hashes[0];
}
```

**Fluxo estrutural**

```
tx1   tx2   tx3   tx4
 ↓     ↓     ↓     ↓
h1    h2    h3    h4
  \   /      \   /
   h12        h34
       \     /
        root
```

**Características importantes**

- **ordem importa** → não é comutativo
- **determinístico** → mesma entrada, mesmo root
- **não armazenado** → sempre recomputado

Isso garante que qualquer node possa verificar o bloco independentemente.

---

**Caso especial: número ímpar de transações**

Quando há um número ímpar de hashes:

```cpp
if (hashes.size() % 2 != 0) {
    hashes.push_back(hashes.back());
}
```

Ou seja:

```
h1 h2 h3
→ h1 h2 h3 h3
```

**Por que isso existe?**

Para garantir que:

- todos os níveis tenham pares
- a árvore seja completamente reduzida até um único hash

**Implicações**

- não há perda de informação
- mantém a estrutura binária completa
- preserva determinismo

Esse comportamento é uma **decisão de design histórica do protocolo**, e hoje é parte do consenso.

### Validação estrutural no Core

A Merkle Tree não é apenas construção, ela é **verificada explicitamente**.

No pipeline de validação (`validation.cpp`), temos:

```cpp
if (block.hashMerkleRoot != BlockMerkleRoot(block))
    return state.Invalid(BlockValidationResult::BLOCK_MUTATED, "bad-txnmrklroot");
```

**O que isso garante?**

- as transações correspondem ao header
- não houve alteração estrutural
- o bloco não foi corrompido

**Importante**

Isso ocorre **antes da execução de scripts**.

Ou seja:

> primeiro valida-se a estrutura
>
>
> depois valida-se o conteúdo
>

---

**Validação top-down**

O pipeline do Core segue uma lógica clara:

```
1. Header
2. Estrutura (Merkle Tree)
3. Conteúdo (scripts / UTXO)
```

**Interpretação arquitetural**

- o header é barato de validar
- a Merkle Tree garante integridade
- só então executamos validações caras

Isso evita:

- desperdício de CPU
- ataques de negação de serviço

### SPV — Simplified Payment Verification

Até aqui vimos que a Merkle Tree permite provar que uma transação está dentro de um bloco.

Mas no Bitcoin Core isso não é apenas teoria, existe uma implementação concreta para isso:

- `CMerkleBlock`
- `CPartialMerkleTree`

Essas estruturas permitem enviar **provas compactas de inclusão**.

---

**Construção de um Merkle Block**

No Core, um bloco parcial é construído assim:

```cpp
CMerkleBlock::CMerkleBlock(const CBlock& block, CBloomFilter* filter, const std::set<Txid>* txids)
{
    header = block.GetBlockHeader();

    std::vector<bool> vMatch;
    std::vector<uint256> vHashes;

    for (unsigned int i = 0; i < block.vtx.size(); i++)
    {
        const Txid& hash{block.vtx[i]->GetHash()};

        if (txids && txids->count(hash)) {
            vMatch.push_back(true);
        } else if (filter && filter->IsRelevantAndUpdate(*block.vtx[i])) {
            vMatch.push_back(true);
        } else {
            vMatch.push_back(false);
        }

        vHashes.push_back(hash);
    }

    txn = CPartialMerkleTree(vHashes, vMatch);
}
```

**O que está acontecendo aqui?**

Para cada transação:

- calcula-se o `txid`
- decide-se se ela é **relevante**
- constrói-se:
    - `vHashes` → todas as folhas
    - `vMatch` → quais devem aparecer na prova

Esse vetor `vMatch` é o ponto-chave:

> ele define **quais ramos da árvore precisam ser expandidos**
>

---

**Construção da árvore parcial**

A construção ocorre via:

```cpp
TraverseAndBuild(...)
```

Trecho central:

```cpp
bool fParentOfMatch = false;

for (unsigned int p = pos << height; p < (pos+1) << height && p < nTransactions; p++)
    fParentOfMatch |= vMatch[p];

vBits.push_back(fParentOfMatch);

if (height==0 || !fParentOfMatch) {
    vHash.push_back(CalcHash(height, pos, vTxid));
} else {
    TraverseAndBuild(height-1, pos*2, vTxid, vMatch);
    ...
}
```

**Interpretação estrutural**

A árvore parcial funciona assim:

- se um nó **não contém nenhuma transação relevante**

    → armazenamos apenas o hash daquele subárvore

- se contém

    → descemos até encontrar as folhas relevantes


Resultado:

> a prova contém apenas o mínimo necessário para reconstruir a raiz
>

---

**Estrutura compacta da prova**

A prova é composta por dois vetores:

- `vBits` → estrutura da árvore (flags)
- `vHash` → hashes necessários

Essa combinação permite reconstruir exatamente os caminhos relevantes.

---

**Extração e verificação**

Do lado do cliente, ocorre:

```cpp
uint256 CPartialMerkleTree::ExtractMatches(...)
{
    uint256 hashMerkleRoot = TraverseAndExtract(...);

    if (fBad) return uint256();
    if (nHashUsed != vHash.size()) return uint256();

    return hashMerkleRoot;
}
```

Durante a reconstrução:

- a árvore é reconstituída
- os hashes são recombinados
- a raiz é recalculada

Se tudo for consistente:

→ obtemos o mesmo `hashMerkleRoot` do header

---

**Exemplo**

Imagine um bloco com quatro transações:

```
tx1   tx2   tx3   tx4
 ↓     ↓     ↓     ↓
h1    h2    h3    h4
  \   /      \   /
   h12        h34
       \     /
        root
```

Agora suponha que um cliente SPV queira apenas verificar se `tx3` foi realmente incluída nesse bloco.

O Core marca as transações de interesse em `vMatch`:

```
tx1   tx2   tx3   tx4

 0     0     1     0
```

Internamente isso equivale a:

```
vMatch = {false,false,true,false};
```

O objetivo passa a ser:

> provar a existência de `tx3` sem enviar o bloco inteiro.
>

O que o cliente realmente precisa?

Para reconstruir a raiz, ele não precisa conhecer todas as transações.

Basta receber:

```
h3     ← tx3
h4     ← irmão de h3
h12    ← hash da outra metade da árvore
```

Com isso ele consegue calcular:

```
h3 + h4
   ↓
 h34

h12 + h34
    ↓
  root
```

E então comparar:

```
root calculada
        =
root do header
```

Se forem iguais:

→ `tx3` está no bloco.

---

**Propriedade fundamental**

Esse design garante:

> a prova é mínima, determinística e verificável
>

Sem precisar:

- baixar o bloco inteiro
- executar scripts
- manter UTXO set

---

**O que o SPV valida (na prática)**

Um cliente SPV valida:

```
1. Cadeia de headers (PoW)
2. Merkle Root
3. Prova de inclusão (partial tree)
```

Mas não valida:

- scripts
- regras completas de consenso
- estado UTXO

---

**Insight arquitetural**

Observe o alinhamento com o Core:

- `ComputeMerkleRoot` → construção global
- `CPartialMerkleTree` → projeção seletiva
- `CheckBlock` → validação estrutural completa

Ou seja:

> a mesma estrutura suporta tanto full validation quanto validação leve
>

### Implicações de segurança e integração no Core

A Merkle Tree não é apenas um mecanismo de verificação, ela é um componente central de segurança e performance no Bitcoin Core.

**Integridade estrutural**

Durante `CheckBlock`, o Core garante:

```cpp
if (block.hashMerkleRoot != BlockMerkleRoot(block))
    return state.Invalid(...);
```

Isso assegura que:

- o header corresponde exatamente às transações
- não há corrupção ou mutação no bloco

---

**Ligação com Proof of Work**

O Merkle Root está dentro do header:

```cpp
Block Header = {
    prev_block
    merkle_root
    time
    nBits
    nonce
}
```

Isso implica:

- qualquer alteração em uma transação
- altera o Merkle Root
- altera o hash do bloco
- invalida o Proof of Work

Ou seja:

> o PoW protege indiretamente todas as transações via Merkle Tree
>

---

**Eficiência no pipeline de validação**

O Core utiliza a Merkle Tree como uma barreira estrutural:

```
1. Header válido (PoW)
2. Merkle Root consistente
3. Execução de scripts
```

Isso evita:

- processar blocos corrompidos
- executar scripts desnecessariamente
- desperdiçar CPU em dados inválidos

---

**Papel sistêmico**

A Merkle Tree conecta múltiplos subsistemas:

- `CBlock` → commitment das transações
- `validation.cpp` → verificação estrutural
- rede P2P → propagação eficiente
- RPC → suporte a clientes leves

Ela atua como um **ponto de convergência entre dados, validação e consenso**.

---

A Merkle Tree, dentro do Bitcoin Core, não é apenas uma estrutura de agregação de hashes.

Ela é o mecanismo que:

- conecta a lista de transações ao header do bloco
- permite que o Proof of Work comprometa todo o conteúdo do bloco
- garante integridade estrutural antes da validação de consenso
- viabiliza diferentes formas de verificação, completas e parciais

Mais importante:

> ela estabelece um ponto de compromisso entre **dados brutos (transações)** e **validação eficiente (header + PoW)**
>

Com isso, encerramos o **Subsistema 9 — Block & Transaction Primitives**.

Até aqui, construímos a base:

- como transações são representadas
- como blocos são estruturados
- como esses dados são agregados e comprometidos criptograficamente

---

A partir do próximo subsistema, mudamos de perspectiva.

Se até agora analisamos **como o protocolo funciona internamente**, agora passamos a explorar **como os usuários interagem com ele**.

Entramos no domínio da **Wallet**.

Nos próximos artigos, veremos:

- como o Bitcoin Core gerencia chaves (HD, derivação, keypool)
- como armazena e organiza fundos
- como constrói e assina transações
- e como decide **quais UTXOs usar** (coin selection)

Se a Merkle Tree responde:

> “como sabemos que um bloco é íntegro?”
>

A Wallet responde:

> “como criamos uma transação válida para entrar nele?”
>

---

por Rafael Santos

Atualizado em: 17/03/2026
