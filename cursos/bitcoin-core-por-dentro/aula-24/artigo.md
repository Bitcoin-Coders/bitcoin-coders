# txindex e indexers customizados no Bitcoin Core

No artigo anterior, vimos os indexes como uma camada opcional de leitura sobre o estado validado do Bitcoin Core.

Agora, o foco muda:

- não é mais *o que* o txindex faz
- é *como* ele é implementado no código

O `txindex` é o primeiro exemplo completo de index no Core:

- cobre toda a blockchain
- resolve lookup global por `txid`
- mantém estado persistente em LevelDB
- acompanha reorgs corretamente

Mas o ponto mais importante não o `txindex` em si, ele é apenas uma implementação de um padrão maior: o `BaseIndex`.

### Estrutura interna do txindex

O `txindex` está em:

```bash
src/index/txindex.h
src/index/txindex.cpp
```

A definição principal é direta:

```cpp
class TxIndex final : public BaseIndex
```

Isso já revela a arquitetura:

- `TxIndex` não implementa sincronização, threading ou integração com o Core
- ele herda tudo isso de `BaseIndex`

**Banco interno**

O index mantém um banco próprio:

```cpp
class DB : public BaseIndex::DB
```

Esse DB é um wrapper sobre LevelDB e armazena:

```
(txid) → CDiskTxPos
```

Ou seja:

- chave: hash da transação
- valor: posição no disco

Nada além disso.

### Escrita — como o index é construído

A escrita acontece dentro do hook principal:

```cpp
bool TxIndex::CustomAppend(const interfaces::BlockInfo& block)
```

Esse método é chamado pelo `BaseIndex` sempre que um bloco é conectado.

**Fluxo real**

O pipeline é:

```
BaseIndex::Sync / BlockConnected
    → CustomAppend(block)
        → iterar transações
        → calcular posições no disco
        → batch write no LevelDB
```

Vamos ao trecho central:

```cpp
CDiskTxPos pos({block.file_number, block.data_pos}, ...);

for (const auto& tx : block.data->vtx) {
    vPos.emplace_back(tx->GetHash(), pos);
    pos.nTxOffset += GetSerializeSize(...);
}
```

Para cada transação:

1. O Core já sabe onde o bloco está no disco:
    - `file_number`
    - `data_pos`
2. O index calcula o offset da transação dentro do bloco:
    - `nTxOffset`
3. Monta um ponteiro:

```
(txid) → (arquivo, posição do bloco, offset da tx)
```

1. Armazena em batch:

```cpp
m_db->WriteTxs(vPos);
```

- o txindex não entende transações
- ele só entende *bytes no disco*

Ele depende diretamente do layout físico dos blocos.

### Leitura — como uma transação é recuperada

A leitura acontece em:

```cpp
bool TxIndex::FindTx(...)
```

Esse método implementa o caminho completo de recuperação de uma transação a partir de um `txid`.

---

**Fluxo completo**

```
txid
  ↓
LevelDB lookup
  ↓
CDiskTxPos
  ↓
OpenBlockFile
  ↓
seek(offset)
  ↓
deserialize transaction
```

Esse fluxo mostra claramente que o index não contém a transação, ele apenas sabe **onde encontrá-la**.

---

**Lookup no index (LevelDB)**

```cpp
if (!m_db->ReadTxPos(tx_hash, postx)) {
    return false;
}
```

Aqui o index faz uma busca direta no LevelDB usando o `txid` como chave.

Se não encontrar, significa simplesmente que a transação não foi indexada, não que ela seja inválida ou inexistente na blockchain.

---

**Abrindo o arquivo de bloco**

```cpp
AutoFile file{m_chainstate->m_blockman.OpenBlockFile(postx, true)};
```

Com a posição recuperada, o Core delega ao `BlockManager` a abertura do arquivo físico (`blk*.dat`) onde o bloco está armazenado.

Esse passo conecta o index com o armazenamento real da blockchain.

---

**Lendo o header do bloco**

```
file>>header;
```

O arquivo não contém apenas a transação, mas o bloco completo.

Por isso, a leitura começa pelo header, avançando o cursor do arquivo até o ponto onde começam os dados relevantes.

---

**Avançando até a transação**

```
file.seek(postx.nTxOffset,SEEK_CUR);
```

Aqui ocorre o salto dentro do arquivo: o offset armazenado no index indica exatamente quantos bytes devem ser pulados para chegar à transação.

Esse é o momento em que o ponteiro lógico vira um acesso físico preciso.

---

**Desserializando a transação**

```cpp
file >> TX_WITH_WITNESS(tx);
```

A partir da posição correta, o Core reconstrói a transação em memória, desserializando os bytes conforme o formato definido (incluindo witness, se houver).

---

**Validação final**

```
if (tx->GetHash() != tx_hash) {
    return false;
}
```

Mesmo após encontrar e ler a transação, o Core valida se o hash corresponde ao solicitado.

Isso protege contra inconsistências de disco ou corrupção de dados.

---

Toda leitura é, na prática:

> “vá até esse arquivo, nessa posição, e reconstrua a transação”
>

### Impactos de performance

O custo do `txindex` vem de três pontos principais.

**Escrita massiva**

Durante sync inicial:

- cada transação de cada bloco é indexada
- bilhões de writes ao longo da cadeia

Mesmo com batch:

```cpp
WriteBatch(batch)
```

isso é pesado.

---

**Tempo de sincronização**

O `BaseIndex` faz sync sequencial:

```cpp
while (...) {
    ReadBlock(...)
    CustomAppend(...)
}
```

Ou seja: o index percorre toda a blockchain novamente

---

**Uso de disco**

O index armazena:

```
~ (txid → posição)
```

Isso cresce linearmente com o número de transações.

---

**Dependência de blocos completos**

O método:

```cpp
AllowPrune() const override { return false; }
```

Significa:

- o txindex precisa dos blocos no disco
- não funciona com pruning

Porque:

- ele depende de offsets físicos
- se o bloco some, o ponteiro quebra

### Limitações e decisões de design

As limitações não são acidentais, elas refletem decisões arquiteturais bem específicas do Core.

---

**Não é padrão**

```cpp
DEFAULT_TXINDEX{false}
```

O `txindex` vem desabilitado porque não faz parte da validação, ele é apenas uma camada auxiliar de leitura.

Ativar por padrão significaria impor custo de CPU, disco e tempo de sync para todos os nodes, mesmo aqueles que nunca farão consultas por `txid`.

---

**Ponteiros em vez de duplicação**

Design central: armazenar localização, não dados

Na prática, o index salva apenas `CDiskTxPos`, e a leitura depende de:

```cpp
OpenBlockFile → seek → deserialize
```

Isso evita duplicar todas as transações no banco do index, mantendo o Core com uma única fonte de verdade (os arquivos `blk*.dat`).

O trade-off é que cada leitura exige acesso ao disco, em vez de um simples lookup em memória ou DB.

---

**Consistência acima de flexibilidade**

Essas três decisões juntas mostram o objetivo do design:

- evitar redundância de dados
- manter o modelo simples (ponteiros → disco)
- garantir consistência mesmo após reorgs

O resultado é um index eficiente em armazenamento e correto do ponto de vista do consenso, mas com custo explícito de I/O e menor flexibilidade operacional.

### Extensibilidade — criando novos indexers

O `txindex` só implementa uma parte mínima:

```cpp
CustomAppend(...)
```

Mas toda a infraestrutura vem de:

```cpp
class BaseIndex : public CValidationInterface
```

---

**O que o BaseIndex já resolve**

O `BaseIndex` encapsula toda a complexidade operacional:

- sincronização sequencial da blockchain (inclusive IBD)
- integração com o fluxo de validação (`BlockConnected`)
- tratamento correto de reorgs (`Rewind`)
- persistência consistente com checkpoints (`Commit`)

Ou seja:

- ele transforma “blocos sendo validados” em um fluxo linear confiável para indexação

---

**Hooks principais**

O que um index precisa definir é apenas:

```cpp
CustomInit(...)
CustomAppend(...)
CustomCommit(...)
CustomRewind(...)
```

Cada hook tem um papel claro:

- `CustomAppend`: como extrair dados de um bloco novo
- `CustomCommit`: como persistir esse estado
- `CustomRewind`: como desfazer alterações em reorgs
- `CustomInit`: como reconstruir estado inicial

---

**Fluxo genérico de qualquer index**

```
bloco validado
    ↓
BaseIndex recebe evento
    ↓
CustomAppend (lógica do index)
    ↓
DB própria
```

O index nunca participa da validação, ele apenas observa e deriva dados.

---

👉 o `BaseIndex` define um padrão: *“derive qualquer estrutura a partir da blockchain validada”*

Isso significa que o `txindex` é só um caso específico:

- ele indexa por `txid`
- outro index poderia indexar por endereço, script ou qualquer padrão

Sem alterar consenso, sem impactar validação, apenas adicionando uma nova visão de leitura sobre os mesmos dados.

---

O `txindex` mostra, na prática, como o Bitcoin Core implementa um index completo baseado em ponteiros para o disco, evitando duplicação de dados e mantendo consistência com a blockchain validada, mas seu papel vai além do caso específico: ele revela o `BaseIndex` como um verdadeiro framework interno de extensibilidade, permitindo derivar novas estruturas de leitura sem alterar o consenso ou a lógica de validação; com isso, o Core se posiciona não apenas como um validador, mas como uma base sobre a qual diferentes visões da blockchain podem ser construídas.

A partir daqui, o curso avança para seu último subsistema, onde saímos da arquitetura funcional e entramos na robustez do sistema, explorando como o Bitcoin Core garante sua confiabilidade por meio de testes e segurança, começando no próximo artigo com a **Arquitetura de Testes no Bitcoin Core**.

![IMG-20250722-WA0010.jpg](../assets/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
