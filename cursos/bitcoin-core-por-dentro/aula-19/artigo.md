# Arquitetura da Wallet no Bitcoin Core (HD, Keys, DB)

Até aqui, percorremos o núcleo do Bitcoin Core:

- validação de blocos (`validation.cpp`)
- manutenção do estado global (`chainstate`)
- estruturas fundamentais (`CBlock`, `CTransaction`)
- árvores de Merkle e validação estrutural

Esse caminho descreve **como o sistema decide o que é válido**. Mas agora a perspectiva muda. A pergunta deixa de ser:

> “O que a rede aceita?”
>

E passa a ser:

> **“Como um usuário interage com esse sistema?”**
>

É nesse ponto que entra a **Wallet**. Ela não participa do consenso. Ela não decide validade. Ela é uma **camada local**, responsável por:

- custodiar chaves
- identificar UTXOs pertencentes ao usuário
- construir e assinar transações

Em outras palavras:

> A Wallet é a interface entre identidade criptográfica e estado global.
>

### O papel da Wallet no Bitcoin Core

A Wallet no Core é deliberadamente **não-consensual**.

Isso significa:

- Dois nodes podem ter wallets diferentes
- A ausência de wallet não impede validação
- A lógica da wallet não influencia regras da rede

Ela opera como um módulo independente.

**Responsabilidades principais**

- Gerenciamento de chaves
- Mapeamento de scripts → pertencimento
- Rastreamento de UTXOs
- Criação e assinatura de transações

**O que ela *não* faz**

- validar blocos
- validar regras de consenso
- decidir forks

Essa separação é uma decisão de design crítica:

```
[ Consensus Engine ]   → verdade global
[ Wallet Layer     ]   → visão local
```

### **Arquitetura geral da Wallet**

A Wallet no Bitcoin Core é estruturada como um conjunto de componentes desacoplados, cada um responsável por uma dimensão específica do problema:

- estado da wallet
- gerenciamento de scripts e chaves
- persistência
- acesso ao estado da blockchain

Essa separação permite que a wallet evolua independentemente do núcleo de consenso.

---

**Visão estrutural**

```
CWallet
   ├── ScriptPubKeyMan(s)
   │       ├── LegacyScriptPubKeyMan
   │       └── DescriptorScriptPubKeyMan
   ├── WalletDatabase
   └── interfaces::Chain
```

---

**CWallet — estado e coordenação**

Arquivo: `src/wallet/wallet.h`

A `CWallet` é o ponto central da wallet, responsável por manter o estado em memória e coordenar os demais componentes.

Internamente, ela mantém:

```cpp
std::map<uint256, CWalletTx> mapWallet;
```

Esse mapa representa todas as transações relevantes para a wallet, incluindo metadata (confirmações, origem, etc.).

Além disso:

```cpp
interfaces::Chain& chain;
```

É a ponte com o node, usada para acessar informações da blockchain e reagir a novos blocos.

A `CWallet` **não implementa lógica de derivação de chaves nem de scripts**, ela delega isso aos `ScriptPubKeyMan`.

---

### ScriptPubKeyMan — chaves e scripts

Arquivo: `src/wallet/scriptpubkeyman.h`

O `ScriptPubKeyMan` define **o conjunto de scripts que a wallet controla**.

Ele é responsável por:

- gerar novos scripts (endereços)
- gerenciar derivação de chaves
- mapear scripts → pertencimento à wallet
- fornecer chaves para assinatura

Existem duas implementações principais:

- `LegacyScriptPubKeyMan`
- `DescriptorScriptPubKeyMan`

A versão moderna (`DescriptorScriptPubKeyMan`) utiliza descritores para definir explicitamente como os scripts são construídos, eliminando inferências implícitas do modelo antigo.

---

**WalletDatabase — persistência**

Arquivo: `src/wallet/walletdb.h`

A persistência é feita via `WalletDatabase`, uma abstração sobre o backend (Berkeley DB ou SQLite).

Ela armazena:

- chaves e seeds
- descritores
- transações da wallet
- metadata

A escrita ocorre via batches:

```cpp
WalletBatch batch(*database);
```

Separando claramente:

- estado em memória (`CWallet`)
- estado persistente (database)

---

**interfaces::Chain — acesso ao node**

Arquivo: `src/interfaces/chain.h`

A wallet não acessa diretamente `chainstate` ou `validation.cpp`.

Ela usa a interface:

```cpp
interfaces::Chain
```

Que fornece:

- altura da chain
- acesso a blocos
- broadcast de transações

Esse design desacopla completamente a wallet da implementação interna do node.

---

A Wallet no Core não é um módulo único, mas um sistema composto onde:

- `CWallet` coordena
- `ScriptPubKeyMan` define pertencimento
- `WalletDatabase` persiste
- `interfaces::Chain` conecta ao node

Essa separação é o que permite evoluções como as descriptor wallets sem impacto no consenso.

### Gerenciamento de chaves

A Wallet gira em torno de um pipeline fundamental:

```
Private Key → Public Key → Script → UTXO
```

Mas, no Bitcoin Core, esse fluxo não é apenas conceitual, ele define **como a wallet reconhece pertencimento e capacidade de gasto**.

---

**Fluxo real**

```
[ chave privada ]
        ↓
[ CPubKey ]
        ↓
[ scriptPubKey ]
        ↓
[ aparece em uma transação na blockchain ]
        ↓
[ wallet reconhece como seu ]
        ↓
[ UTXO controlado ]
```

O ponto central aqui é:

> A wallet não “procura por endereços”, ela verifica se consegue **gastar um script**.
>

Quando uma transação é processada (via rescan ou novo bloco), a wallet:

1. percorre os outputs (`tx.vout`)
2. extrai o `scriptPubKey`
3. pergunta aos seus `ScriptPubKeyMan`:

```
"esse script é meu?"
```

Se a resposta for sim:

→ aquele output passa a ser tratado como um UTXO da wallet.

---

**Onde isso está no código**

Esse processo está distribuído entre:

- `scriptpubkeyman.cpp`
- `wallet.cpp`
- `ismine.cpp`

Um ponto central é a lógica de pertencimento:

```cpp
isminetype IsMine(const CScript& scriptPubKey);
```

Essa função determina se um script é:

- spendable (controlado pela wallet)
- watch-only
- não pertencente

Ela é usada ao processar transações:

```cpp
for (const CTxOut& txout : tx.vout) {
    if (IsMine(txout.scriptPubKey)) {
        // pertence à wallet
    }
}
```

---

Esse modelo tem uma consequência importante:

- a wallet é orientada a **scripts**, não a “endereços”
- “endereço” é apenas uma representação externa

Internamente, tudo se resume a:

> **“eu tenho as chaves necessárias para satisfazer esse script?”**
>

Essa decisão é o que conecta:

- criptografia (chaves)
- estrutura de transações (scripts)
- estado global (UTXOs)

### HD Wallet (Hierarchical Deterministic)

O Core usa modelo HD baseado em BIP32.

**Estrutura principal**

Arquivo:

```cpp
src/wallet/hdchain.h
```

Classe:

```cpp
class CHDChain {
public:
    CKeyID seed_id;
    uint32_t nExternalChainCounter;
    uint32_t nInternalChainCounter;
};
```

**Conceito**

Uma única seed gera:

- todas as chaves externas (recebimento)
- todas as chaves internas (change)

```
seed
 ├── m/0/0 → endereço 1
 ├── m/0/1 → endereço 2
 └── m/1/0 → change
```

**Consequência importante**

A wallet não precisa armazenar todas as chaves.

Ela armazena:

- seed
- contadores de derivação

### Descriptor-based wallets (modelo moderno)

O Core evoluiu de um modelo “implícito” para um modelo **baseado em descritores**.

**Classe central**

```cpp
DescriptorScriptPubKeyMan
```

Arquivo:

```cpp
src/wallet/scriptpubkeyman.h
```

**O que muda?**

Antes:

- wallet armazenava chaves e inferia scripts

Agora:

- wallet armazena **descritores explícitos**

Exemplo conceitual:

```
wpkh([fingerprint/derivation]xpub/.../0/*)
```

**Vantagens**

- suporte natural a multisig
- suporte a diferentes tipos de script
- maior previsibilidade

**Arquitetura**

```
CWallet
   └── ScriptPubKeyMan(s)
           └── DescriptorScriptPubKeyMan
```

### Armazenamento — Wallet DB

A wallet persiste seu estado em:

```
wallet.dat
```

**Backend**

Historicamente:

- Berkeley DB

Depois:

- SQLite

**O que é armazenado**

- chaves privadas e/ou seeds HD, dependendo do tipo de wallet
- descritores
- transações da wallet
- metadata (labels, timestamps)

**Interface**

```
src/wallet/walletdb.h
```

**Separação importante**

```
Memória → estado ativo (CWallet)
Disco   → persistência (WalletDatabase)
```

### Rastreamento de UTXOs e Rescan da blockchain

A Wallet não mantém um “saldo” explícito.

Ela deriva seu estado a partir de um subconjunto do UTXO set global:

```
Chainstate (global UTXOs)
          ↓
Wallet view (UTXOs pertencentes)
```

Esse subconjunto é construído analisando transações e verificando pertencimento via `IsMine`.

---

**Como a wallet constrói seu estado**

O ponto de entrada é o processamento de transações:

```cpp
for (const CTxOut& txout : tx.vout) {
    if (IsMine(txout.scriptPubKey)) {
        // adicionar como UTXO da wallet
    }
}
```

A partir disso, a wallet:

1. registra a transação em `mapWallet`
2. identifica outputs spendable
3. acompanha quando esses outputs são gastos

O saldo é então derivado dinamicamente a partir desses UTXOs.

---

**Relação com o chainstate**

O chainstate mantém o conjunto completo de UTXOs válidos.

A wallet não replica esse estado.

Ela mantém apenas:

> os outputs que ela consegue gastar
>

Essa distinção é essencial:

- **chainstate → verdade global**
- **wallet → visão local filtrada**

---

**Rescan — reconstruindo a visão da wallet**

Quando uma wallet é criada, importada ou restaurada, ela não conhece seus UTXOs imediatamente. Ela precisa reconstruir sua visão percorrendo a blockchain.

Esse processo é o **rescan**.

---

**Como funciona**

De forma simplificada:

```
para cada bloco:
    para cada transação:
        verificar outputs → IsMine
        registrar pertencimento
```

No código, isso aparece em fluxos como:

```cpp
ScanForWalletTransactions(...)
```

Que percorre blocos via `interfaces::Chain` e reaplica a lógica de pertencimento.

---

**Custo e implicações**

O rescan é uma operação:

- linear no número de blocos
- potencialmente cara (especialmente em full nodes)

Por isso, o Core tenta:

- limitar ranges de scan
- usar metadados (quando disponíveis)
- evitar rescans desnecessários

---

O modelo da wallet é **derivado, não autoritativo**. Ela não possui estado próprio “independente”. Ela reconstrói sua visão a partir de:

- blockchain validada
- regras de pertencimento (scripts)

Isso garante que:

> o saldo da wallet é sempre consistente com o estado global, nunca uma fonte paralela de verdade.
>

---

A Wallet não valida blocos nem participa do consenso.

Ela opera como uma camada observadora, conectada ao node através de `interfaces::Chain`.

O fluxo é sempre unidirecional:

```
Node (validation.cpp)
        ↓
Chainstate
        ↓
interfaces::Chain
        ↓
Wallet
```

Quando o node:

- valida um novo bloco
- atualiza o chainstate
- processa uma transação

A wallet reage:

- verifica pertencimento (`IsMine`)
- atualiza `mapWallet`
- ajusta seus UTXOs

Ela também responde a eventos mais complexos, como reorganizações, recalculando seu estado conforme necessário.

Ao longo deste artigo, vimos que a Wallet é composta por:

- `CWallet` (estado e coordenação)
- `ScriptPubKeyMan` (controle de scripts e chaves)
- `WalletDatabase` (persistência)
- `interfaces::Chain` (integração com o node)

Ela não define regras. Ela não altera o sistema. Mas define algo igualmente essencial:

> **como um usuário participa do Bitcoin**
>

No próximo artigo, avançamos para o momento em que a wallet deixa de apenas observar e passa a agir: **PSBT e Coin Selection**.

Onde veremos como o Core:

- seleciona UTXOs
- constrói transações
- realiza assinatura parcial
- e prepara o broadcast

por Rafael Santos
