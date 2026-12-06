# Estruturas internas do Core (CBlock, CTransaction)

Até aqui, acompanhamos o fluxo de validação do Bitcoin Core: desde a chegada de blocos pela rede até sua integração ao estado global via `ActivateBestChain`.

Entendemos:

- como blocos são validados
- como o UTXO set é atualizado
- como reorgs reescrevem o estado

Mas isso levanta uma pergunta mais fundamental:

> O que exatamente está sendo validado?
>

Antes de `ConnectBlock`, antes de `CheckTxInputs`, antes da mempool, existem estruturas/objetos. São representações internas que carregam toda a semântica do protocolo. Este artigo é sobre essas estruturas.

### O papel das estruturas primitivas

Dentro do Bitcoin Core, praticamente tudo gira em torno de dois tipos:

- `CTransaction`
- `CBlock`

Eles aparecem em todos os subsistemas:

- rede (`net_processing`)
- validação (`validation.cpp`)
- mempool
- armazenamento (LevelDB / block files)

Esses objetos são:

- **serializáveis**
- **hasháveis**
- **determinísticos**

E mais importante:

> Eles são a forma canônica como o protocolo existe dentro do código.
>

---

### CTransaction por dentro

A estrutura de uma transação no Core é definida em `primitives/transaction.h`.

Versão simplificada:

```cpp
class CTransaction
{
public:
    const std::vector<CTxIn> vin;
    const std::vector<CTxOut> vout;
    const uint32_t nVersion;
    const uint32_t nLockTime;

private:
    const Txid hash;
    const Wtxid m_witness_hash;
};
```

Alguns pontos importantes aqui:

**1. Imutabilidade**

Os campos são `const`.

Isso significa:

> Uma `CTransaction` é imutável após construção.
>

Qualquer modificação implica recriação.

Isso evita inconsistências entre:

- conteúdo
- hash
- serialização

---

**2. Inputs e outputs**

Cada transação é composta por:

```cpp
std::vector<CTxIn> vin;
std::vector<CTxOut> vout;
```

Onde:

- `CTxIn` referencia um UTXO anterior
- `CTxOut` define novas condições de gasto

Nada novo conceitualmente, mas aqui é importante notar:

> Essa estrutura é exatamente o que será serializado e transmitido na rede.
>

---

**3. Hash pré-calculado**

O Core armazena internamente:

```cpp
const Txid hash;
const Wtxid m_witness_hash;
```

Ou seja:

- o hash não é recalculado toda hora
- ele é derivado na construção e armazenado

Isso é crítico para performance.

---

**Serialização: o contrato invisível**

Toda `CTransaction` precisa ser transformada em bytes.

Isso acontece via o sistema de serialização do Core:

```cpp
template <typename Stream>
void Serialize(Stream& s) const;
```

O formato segue:

```
[nVersion]
[vin]
[vout]
[nLockTime]
```

E, se houver witness:

```
[marker][flag]
[witness data]
```

---

**Por que isso é crítico?**

Porque **tudo depende da serialização**:

- hashing
- transmissão P2P
- armazenamento em disco

> A regra fundamental é:
>
>
> **mesma estrutura → mesmos bytes → mesmo hash**
>

Qualquer divergência aqui quebra consenso.

---

**TXID vs WTXID**

Uma das decisões mais importantes do protocolo moderno é a separação entre:

- `txid`
- `wtxid`

**TXID**

Hash da transação **sem witness**:

```cpp
Txid GetHash() const;
```

**WTXID**

Hash da transação **com witness**:

```cpp
Wtxid GetWitnessHash() const;
```

---

**Por que essa separação existe?**

Antes do SegWit, o hash incluía tudo.

Problema:

> Assinaturas (scripts) são maleáveis.
>

Isso permitia alterar o hash sem alterar o efeito econômico.

---

**Solução do SegWit**

- `txid` → base sem witness (estável)
- `wtxid` → inclui witness (completo)

Resultado:

- elimina maleabilidade para inputs SegWit
- mantém compatibilidade com estrutura antiga

---

**Consequência prática**

```
        +---------------------+
        |   CTransaction      |
        +---------------------+
           |            |
        txid         wtxid
   (sem witness)  (com witness)
```

---

**Witness: onde está?**

O witness não está diretamente em `vin/vout`.

Ele está dentro de:

```cpp
CTxIn::scriptWitness
```

Ou seja:

```cpp
class CTxIn {
public:
    COutPoint prevout;
    CScript scriptSig;
    uint32_t nSequence;
    CScriptWitness scriptWitness;
};
```

### CBlock por dentro

Agora subimos um nível.

Em `primitives/block.h`:

```cpp
class CBlock
{
public:
    CBlockHeader header;
    std::vector<CTransactionRef> vtx;
};
```

---

**Separação essencial**

O bloco é dividido em:

**Header**

```cpp
class CBlockHeader
{
public:
    int32_t nVersion;
    uint256 hashPrevBlock;
    uint256 hashMerkleRoot;
    uint32_t nTime;
    uint32_t nBits;
    uint32_t nNonce;
};
```

**Body**

```cpp
std::vector<CTransactionRef> vtx;
```

O corpo do bloco é representado por um vetor de transações.  O bloco não armazena diretamente as transações, mas referências compartilhadas para objetos `CTransaction`.

Isso evita cópias desnecessárias de estruturas potencialmente grandes e permite que a mesma transação seja reutilizada eficientemente em diferentes subsistemas do Core, como mempool, validação e mineração.

O vetor `vtx` preserva a ordem exata das transações no bloco, sendo que vtx[0] corresponde sempre à transação coinbase. As demais posições contêm as transações incluídas pelo minerador.

---

**Por que separar header e corpo?**

Porque:

> O header é o que é minerado.
>

O Proof of Work atua apenas sobre:

```
hash(header)
```

Não sobre todas as transações diretamente.

---

**Merkle Root**

O `hashMerkleRoot` conecta o header ao conteúdo.

Ele é calculado a partir das transações:

```cpp
uint256 BlockMerkleRoot(const CBlock& block);
```

Processo:

```
tx1   tx2   tx3   tx4
 |     |     |     |
 h1    h2    h3    h4
   \   /       \  /
    h12         h34
        \     /
         root
```

---

**Propriedades importantes**

- qualquer mudança em uma transação → muda a raiz
- a raiz está no header
- o header é protegido por PoW

Ou seja:

> o conteúdo inteiro do bloco está criptograficamente comprometido no header
>

---

**Validação estrutural**

Durante `CheckBlock`, o Core valida:

- formato do bloco
- número de transações
- consistência da merkle root

Exemplo conceitual:

```cpp
if (block.hashMerkleRoot != BlockMerkleRoot(block))
    return error("bad merkle root");
```

Isso garante:

- integridade estrutural
- ausência de manipulação interna

### Como tudo se conecta

Agora podemos conectar tudo que vimos até aqui:

```
CTransaction
    ↓ serialize
    ↓ hash (txid / wtxid)

Transações → Merkle Tree → hashMerkleRoot
                              ↓
                        CBlockHeader
                              ↓
                         Proof of Work
                              ↓
                        validação (CheckBlock)
                              ↓
                        ConnectBlock
                              ↓
                        Chainstate (UTXO)
```

---

**O fluxo completo**

1. transações são construídas (`CTransaction`)
2. serializadas e hashadas
3. organizadas em um bloco (`CBlock`)
4. merkle root é calculada
5. header é minerado
6. bloco é validado
7. estado é atualizado

---

O Bitcoin Core não opera sobre conceitos abstratos.

Ele opera sobre estruturas extremamente concretas:

- `CTransaction`
- `CBlock`

Essas estruturas:

- definem o formato do protocolo
- determinam o hashing
- sustentam a validação
- conectam rede, consenso e estado

Tudo que vimos nos artigos anteriores (mempool, validação, reorgs) depende diretamente dessas representações.

---

No próximo artigo, vamos aprofundar um dos componentes mais importantes dessa estrutura:

> Árvores de Merkle e validação estrutural
>

E entender como elas permitem:

- verificação eficiente
- SPV (Simplified Payment Verification)
- escalabilidade do protocolo

---

por Rafael Santos

Atualizado em: 17/03/2026
