# PSBT e Coin Selection no Bitcoin Core

No artigo anterior, exploramos como a wallet do Bitcoin Core organiza sua visão de mundo: chaves derivadas via HD, UTXOs rastreados via `ScriptPubKeyMan`, estado persistido em banco e atualizado via rescan.

Mas uma wallet que apenas observa não participa do sistema.

Ela precisa agir.

E agir, no Bitcoin Core, significa construir transações válidas, respeitando simultaneamente:

- restrições de consenso
- regras de policy
- eficiência econômica (fees)
- estrutura interna da própria wallet

Esse processo não é um passo único. É um pipeline interno bem definido, que começa com um conjunto de UTXOs e termina com uma transação propagada na rede.

De forma simplificada:

```
UTXOs
  ↓
Coin Selection
  ↓
Construção da transação
  ↓
PSBT
  ↓
Assinatura
  ↓
Broadcast
```

O coração desse fluxo está dentro do `CWallet`.

### O problema fundamental: escolher UTXOs

A wallet não tem um saldo contínuo. Ela tem um conjunto discreto de UTXOs.

Antes de qualquer assinatura ou montagem de transação, existe uma decisão crítica:

> quais UTXOs usar?
>

Essa decisão impacta diretamente:

- a taxa paga (mais inputs → maior peso → mais fee)
- a necessidade de troco (change)
- a fragmentação futura da wallet
- a privacidade

No código, essa etapa começa com a coleta de candidatos:

```cpp
AvailableCoins(...)
```

Essa função percorre o estado interno da wallet e retorna outputs gastáveis, considerando:

- confirmações
- spendability
- flags de coin control

O resultado não é uma escolha. É apenas o universo de possibilidades.

A escolha real acontece em:

```cpp
SelectCoins(...)
```

definido em `src/wallet/coinselection.cpp`.

### Coin selection como problema de otimização

O objetivo não é apenas atingir o valor alvo. É atingir o valor alvo **com o menor custo estrutural possível**.

Isso inclui:

- evitar troco quando possível
- minimizar número de inputs
- manter outputs úteis para o futuro

O Core implementa isso como uma tentativa estruturada de encontrar soluções ideais, antes de recorrer a heurísticas mais simples.

---

**Branch and Bound (BnB): evitando change**

O primeiro algoritmo tentado é o **Branch and Bound**, implementado em:

```cpp
SelectCoinsBnB(...)
```

A ideia é buscar uma combinação de UTXOs cuja soma seja próxima o suficiente do valor alvo **sem gerar change**.

Isso é importante porque:

- change cria novos UTXOs
- aumenta o tamanho da transação
- pode prejudicar privacidade

O algoritmo realiza uma busca combinatória com poda (bound), explorando subconjuntos possíveis.

Conceitualmente:

```
UTXOs → combinações possíveis → solução exata (ou quase)
```

Mas com restrições:

- limite de tentativas
- poda de caminhos inviáveis
- ordenação por valor efetivo (já considerando fee)

O resultado é:

- se encontrar solução válida → usa
- se não → fallback

Essa escolha revela uma decisão clara de design:

> o Core prioriza evitar change, mas não a qualquer custo computacional
>

---

**SRD: o fallback pragmático**

Quando o BnB falha, o Core usa uma abordagem mais simples:

```cpp
SelectCoinsSRD(...)
```

Single Random Draw.

Aqui, os UTXOs são embaralhados e adicionados até atingir o valor necessário.

Sem tentativa de otimização combinatória.

Trade-offs:

- ✔ simples e rápido
- ✔ sempre encontra solução (se houver fundos)
- ✖ geralmente gera change
- ✖ pode produzir transações menos eficientes

Essa dualidade BnB → SRD é central:

> primeiro tenta solução ótima
>
>
> depois garante solução viável
>

### Construindo a transação

Com os inputs definidos, o Core passa a montar a transação.

Isso acontece dentro de:

```cpp
CWallet::CreateTransaction(...)
```

que delega para lógica interna (como `CreateTransactionInternal`).

A estrutura usada é:

```cpp
CMutableTransaction tx;
```

Os inputs selecionados viram:

```cpp
tx.vin.push_back(CTxIn(...));
```

Os outputs são definidos com base no destino:

```cpp
tx.vout.push_back(CTxOut(value, scriptPubKey));
```

Mas ainda falta algo essencial: **a taxa**.

O cálculo de fee depende de:

- estimativa de feerate
- peso estimado da transação
- número de inputs/outputs

Isso cria um ciclo iterativo:

1. seleciona coins
2. estima tamanho
3. calcula fee
4. ajusta seleção se necessário

Se houver excesso de valor, o Core cria um output de troco:

- com script derivado do keypool
- gerenciado pelo `ScriptPubKeyMan`

### PSBT: separando criação e assinatura

Até aqui, temos uma transação estruturalmente definida, mas ainda não assinada.

O Bitcoin Core não acopla diretamente construção e assinatura.

Ele usa uma abstração intermediária:

```cpp
PartiallySignedTransaction
```

definida em:

```cpp
src/psbt.h
```

A PSBT encapsula:

- a transação base
- dados adicionais por input (UTXO, scripts, etc.)
- campos necessários para assinatura

Isso permite separar responsabilidades:

- construção → wallet
- assinatura → wallet (ou externo)
- finalização → qualquer participante

No fluxo interno, funções como:

```cpp
FillPSBT(...)
```

preparam a estrutura com tudo que será necessário para assinar.

### Assinatura: interação com a wallet

A assinatura não acontece diretamente sobre `CTransaction`.

Ela acontece via PSBT.

O processo envolve:

- localizar a chave correta via `ScriptPubKeyMan`
- aplicar `ProduceSignature`
- preencher campos de assinatura no input

No código, isso aparece em chamadas como:

```cpp
SignTransaction(...)
```

ou via pipeline de PSBT.

A wallet usa suas estruturas internas (HD + keypool) para resolver:

> qual chave assina este input?
>

Essa decisão depende do tipo de script:

- P2PKH
- P2WPKH
- scripts mais complexos

### Finalização e broadcast

Após todas as assinaturas estarem presentes, a PSBT é finalizada:

- scripts são montados (`scriptSig` / witness)
- estrutura vira uma `CTransaction` completa

Então o Core executa:

```cpp
CommitTransaction(...)
```

que:

- atualiza o estado interno da wallet
- marca UTXOs como gastos
- registra a transação

E finalmente:

```cpp
BroadcastTransaction(...)
```

envia a transação para a rede via camada P2P.

### Entrada no mempool

O broadcast não garante aceitação.

A transação ainda precisa passar pelo pipeline do node:

- validação estrutural
- policy checks (mempool)
- verificação de conflitos

Essa etapa conecta diretamente com subsistemas anteriores:

- `validation.cpp`
- mempool
- policy layer

A wallet cria. O node decide se aceita.

---

A criação de uma transação no Bitcoin Core não é um passo simples, é um pipeline cuidadosamente projetado.

A wallet:

- coleta UTXOs (`AvailableCoins`)
- resolve um problema de otimização (`SelectCoins`)
- constrói uma estrutura mutável (`CMutableTransaction`)
- encapsula em PSBT
- assina usando suas próprias chaves
- e finalmente transmite para a rede

No centro disso tudo está o coin selection. Não como detalhe, mas como decisão econômica fundamental. E a PSBT surge como a abstração moderna que permite desacoplar criação, assinatura e finalização, sem quebrar o modelo de segurança da wallet. Com isso, a wallet deixa de ser apenas um banco de dados de chaves. Ela se torna um agente ativo no sistema.

No próximo subsistema, saímos do mundo interno da wallet e abrimos o Core para o exterior:

👉 RPC, REST e ZMQ, as interfaces que transformam o node em backend de sistemas reais.

por Rafael Santos
