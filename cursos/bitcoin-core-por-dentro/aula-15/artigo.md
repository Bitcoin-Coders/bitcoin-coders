# LevelDB, CoinsView e o Cache do UTXO Set

por Rafael Santos

Atualizado em: 28/02/2026 ∙ 30 min leitura

Até aqui acompanhamos transações entrando pela rede, sendo validadas, organizadas na mempool e eventualmente incluídas em blocos. Mas todo esse fluxo é apenas o mecanismo de transição. O que realmente importa para o consenso é o estado resultante.

No Bitcoin, o estado não é uma tabela de contas. É um conjunto explícito de moedas existentes: o **UTXO set**. Esse conjunto é o estado global do sistema. Ele responde à única pergunta que realmente importa durante a validação:

> Este input referencia uma moeda que existe e ainda não foi gasta?
>

Se a resposta for não, a transação falha. Não importa o resto. Esse estado está no **chainstate**.

### O UTXO set como estado canônico

Internamente, cada moeda existente é representada por:

```cpp
class Coin {
public:
    CTxOut out;
    uint32_t nHeight;
    bool fCoinBase;
};
```

Essa estrutura não representa uma transação inteira nem um histórico de movimentações. Ela representa apenas uma **moeda atualmente existente**.

Cada campo carrega uma informação mínima necessária para validar futuros gastos:

- `out` → o próprio output da transação (`CTxOut`), contendo principalmente **valor** e **condições de gasto** (`scriptPubKey`);
- `nHeight` → altura do bloco onde essa moeda foi criada, usada em regras contextuais como maturidade de coinbase;
- `fCoinBase` → indica se a moeda veio de mineração, já que outputs coinbase possuem regras específicas antes de poderem ser gastos.

Essa moeda é indexada por um `COutPoint`:

```cpp
class COutPoint {
public:
    uint256 hash;
    uint32_t n;
};
```

O `COutPoint` funciona como um endereço interno do UTXO set:

- `hash` → identifica a transação que criou os outputs;
- `n` → indica qual output daquela transação está sendo referenciado.

Por exemplo:

```
txid = abcd...
vout = 2
```

significa:

> “usar o terceiro output da transação `abcd...`”
>

Juntos, `hash + n` identificam unicamente uma moeda dentro do sistema.

Por isso, conceitualmente, o estado inteiro do Bitcoin pode ser descrito como:

```
COutPoint → Coin
```

Ou seja:

```
(txid, vout)
      ↓
(valor, regras de gasto, altura, coinbase?)
```

Nada além disso é necessário para validar transações confirmadas.

Esse mapa representa todas as moedas existentes na rede. Não as que já existiram. Não as que estão na mempool. Apenas as que ainda podem ser gastas.

Essa estrutura é consultada constantemente durante a validação:

```cpp
bool CCoinsView::GetCoin(const COutPoint& outpoint, Coin& coin) const;
```

Se o `GetCoin` falha, o input é inválido. Se o coinbase não respeita maturidade, falha. Se o output já foi gasto, falha. O UTXO set é, portanto, o estado canônico do protocolo.

Mas como ele é organizado?

### CCoinsView — a definição semântica do estado

O ponto de partida é a interface:

```cpp
class CCoinsView {
public:
    virtual bool GetCoin(const COutPoint&, Coin&) const;
    virtual bool HaveCoin(const COutPoint&) const;
    virtual uint256 GetBestBlock() const;
};
```

Essa classe não sabe onde os dados estão armazenados. Ela define apenas a semântica da consulta ao estado. Essa abstração é fundamental. Ela desacopla consenso de persistência.

`validation.cpp` depende apenas de uma “visão” do estado. Não importa se os dados estão:

- em memória
- no LevelDB
- em um cache temporário
- em uma view simulada para testes

Sem `CCoinsView`, o código de consenso estaria acoplado ao mecanismo de armazenamento.

Essa separação permite que o estado seja empilhado, simulado e temporariamente modificado.

### CCoinsViewBacked — o mecanismo de empilhamento

A próxima camada é frequentemente ignorada, mas é estrutural:

```cpp
class CCoinsViewBacked : public CCoinsView {
protected:
    CCoinsView* base;
};
```

Essa classe implementa delegação. Quando um método não é sobrescrito, ele é encaminhado para a view base. Isso permite empilhar camadas:

```
view A → view B → view C → banco
```

Sem `CCoinsViewBacked`, cada camada teria que reimplementar manualmente toda a delegação. Essa classe transforma a arquitetura em uma cadeia de responsabilidade. É ela que permite múltiplas visões coexistirem simultaneamente.

Durante validação de bloco, por exemplo:

```cpp
CCoinsViewCache view(&m_coinsdbview);
```

Durante validação de mempool:

```cpp
CCoinsViewCache viewMemPool(&active_chainstate.CoinsTip());
```

Cada contexto cria sua própria “visão” sobre o mesmo estado base. Isso é arquitetura de composição, não herança monolítica.

### CCoinsViewCache — a camada ativa do estado

A classe central do chainstate é:

```cpp
class CCoinsViewCache : public CCoinsViewBacked
```

Ela mantém um mapa interno de entradas:

```cpp
std::unordered_map<COutPoint, CCoinsCacheEntry> cacheCoins;
```

Quando um bloco é aplicado, as chamadas:

```cpp
AddCoin(...)
SpendCoin(...)
```

não escrevem no banco. Elas modificam apenas o cache.

Cada entrada possui flags internas:

- DIRTY — precisa ser persistida
- FRESH — não existia na camada inferior

Isso permite acumular alterações durante a validação completa de um bloco. Somente após a ativação consistente da chain é que o estado é persistido.

Esse design tem três propriedades essenciais:

1. Performance — evita I/O a cada operação.
2. Atomicidade — permite persistir todas as alterações de um bloco como unidade.
3. Determinismo — cada bloco gera uma transição de estado bem definida.

O cache é a representação ativa do estado durante execução.

### CCoinsViewDB — persistência via LevelDB

A camada inferior é:

```cpp
class CCoinsViewDB : public CCoinsView
```

Ela implementa armazenamento em LevelDB. Cada entrada é armazenada como chave-valor.

Conceitualmente:

```
'C' + serialized COutPoint → serialized Coin
```

A serialização usa os mecanismos padrão do Core, garantindo consistência binária.

Durante flush, o Core executa:

```cpp
bool CCoinsViewDB::BatchWrite(...)
{
    leveldb::WriteBatch batch;
    ...
    db->Write(writeOptions, &batch);
}
```

O uso de `WriteBatch` é crucial. Ele garante que todas as modificações associadas a um bloco sejam aplicadas atomicamente. Ou todas entram. Ou nenhuma entra. Isso significa que o banco nunca fica em estado intermediário.

### FlushStateToDisk — consistência como decisão arquitetural

A persistência do UTXO set não ocorre a cada `SpendCoin` ou `AddCoin`. Ela é controlada centralmente pelo mecanismo:

```cpp
bool FlushStateToDisk(...)
```

Esse método aparece no contexto do `Chainstate` e é invocado a partir de pontos estratégicos do pipeline de validação, principalmente durante `ActivateBestChain`. O flush não é um detalhe operacional. Ele é uma decisão arquitetural.

O `CCoinsViewCache` acumula modificações ao longo da validação de blocos. Essas modificações permanecem apenas em memória até que o sistema determine que é seguro e desejável persistir.

O momento do flush depende de múltiplos fatores:

- crescimento do cache além de limites configurados
- transições críticas de estado (ex.: avanço da tip)
- encerramento do node
- checkpoints de segurança durante IBD

Quando o flush é acionado, o fluxo é conceitualmente:

```
cache (DIRTY entries)
   ↓
BatchWrite
   ↓
LevelDB atomic commit
```

O método `BatchWrite` cria um `leveldb::WriteBatch`, insere apenas entradas marcadas como DIRTY e executa uma única operação de escrita.

Isso garante duas propriedades fundamentais:

1. O estado persistente sempre corresponde a um bloco completo validado.
2. Nunca existe estado intermediário parcialmente aplicado.

Se ocorrer um crash antes do `Write`, nada foi comprometido. Se ocorrer depois, todas as modificações daquele lote estão garantidamente duráveis. Essa atomicidade não é apenas conveniência. Ela protege o consenso. O banco nunca representa um estado inválido da chain ativa.

### Mempool vs Chainstate — duas visões, dois níveis de verdade

A mempool também utiliza `CCoinsViewCache` para validar transações. Mas essa view é construída sobre o estado confirmado, sem tocar no banco persistente.

Durante validação de transação não confirmada, o fluxo é aproximadamente:

```
Chainstate CoinsTip()
   ↓
CCoinsViewCache (mempool context)
   ↓
validação
```

Essa view permite simular o gasto de moedas confirmadas mais outputs criados na própria mempool. Mas essas alterações vivem apenas nesse contexto transitório.

Quando uma transação é removida da mempool, seja por RBF, conflito ou expiração, nenhuma modificação precisa ser revertida no chainstate. Porque nunca houve modificação persistente.

A distinção é clara:

- O chainstate representa o estado confirmado do consenso.
- A mempool representa hipóteses de transição ainda não confirmadas.

Somente durante `ActivateBestChain`, quando um bloco é efetivamente conectado via `ConnectBlock`, é que o UTXO set confirmado é alterado.

Esse ponto de transição é crítico. Ele é a fronteira entre política e consenso. Tudo antes disso é especulação econômica. Tudo depois disso é estado canônico.

### Determinismo emergente da arquitetura

A pilha completa:

```
CCoinsView
   ↓
CCoinsViewBacked
   ↓
CCoinsViewCache
   ↓
CCoinsViewDB
```

não é apenas organização de código. Ela é a forma pela qual o Bitcoin Core transforma uma sequência de blocos em um estado determinístico.

Durante o Initial Block Download, milhões de transações são aplicadas sequencialmente através dessa pilha. Cada `ConnectBlock` produz uma transição bem definida do UTXO set.

Durante uma reorganização, o processo é invertido via `DisconnectBlock`, revertendo alterações no cache antes de reescrever o estado persistente.

Em ambos os casos, a propriedade essencial é:

> Dado o mesmo histórico de blocos válidos, o UTXO set resultante é idêntico em todos os nodes honestos.
>

Isso não depende de timing. Não depende de ordem de escrita no disco. Não depende de concorrência. Depende exclusivamente da sequência determinística de transições aplicadas sobre o estado.

- O cache fornece performance.
- O LevelDB fornece durabilidade.
- O BatchWrite fornece atomicidade.
- A separação de camadas fornece desacoplamento.
- O design inteiro fornece determinismo.

O UTXO set é, portanto, mais do que um banco de dados. Ele é a representação concreta do consenso. Mas o consenso não é estático. Blocos podem ser reorganizados. A chain ativa pode mudar. O estado pode precisar ser revertido e reaplicado. Durante o IBD, o estado é construído do zero, sob pressão de memória e disco.

Agora que entendemos como o estado é armazenado e persistido, precisamos entender como ele evolui, inclusive quando precisa retroceder. No próximo artigo veremos como o estado sobrevive às mudanças (Reorgs, Activation e Initial Block Download).

![IMG-20250722-WA0010.jpg](../assets/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
