# Aula 02 - A arquitetura da Lightning Network

Na aula anterior, partimos de uma limitação concreta. Uma transação Bitcoin precisa disputar espaço em bloco, pagar uma taxa compatível com o estado da mempool e aguardar confirmações para que sua liquidação se torne progressivamente mais difícil de reverter. Essas características são importantes para a segurança da camada base, mas tornam o uso direto da blockchain pouco adequado para pagamentos frequentes, instantâneos ou de valores muito pequenos.

No laboratório, observamos isso comparando dois pagamentos. Primeiro, enviamos uma transação on-chain pela Signet. Ela apareceu na mempool, precisou ser incluída em um bloco e alterou o conjunto de UTXOs da rede.

Depois, realizamos um pagamento Lightning de 10 satoshis entre dois nodes Core Lightning. O pagamento foi concluído quase imediatamente, sem criar uma nova transação na mempool e sem esperar pela mineração de outro bloco.

Esse segundo experimento deixou uma pergunta importante:

> Como a Lightning consegue realizar pagamentos fora da blockchain sem abandonar a segurança do Bitcoin?
>

Para responder, precisamos construir uma visão inicial da arquitetura da Lightning Network.

Nesta aula, não entraremos ainda nos detalhes das commitment transactions, dos HTLCs, do mecanismo de revogação ou do onion routing. Esses componentes são fundamentais, mas estudá-los todos de uma vez esconderia a estrutura básica que precisamos compreender primeiro.

Nosso objetivo agora é identificar as peças principais e observar como elas se relacionam:

```
Bitcoin
   |
   | ancora canais e resolve conflitos
   v
Lightning Network
   |
   +-- nodes
   +-- conexões entre peers
   +-- canais de pagamento
   +-- invoices
   +-- pagamentos
   +-- roteamento
```

Ao final da aula, devemos entender por que a Lightning é chamada de segunda camada, de onde vem o saldo de um canal, por que liquidez tem direção e como um pagamento pode atravessar nodes que não possuem um canal direto entre si.

---

### Lightning não é uma blockchain paralela

A primeira distinção importante é compreender o que a Lightning Network não é. A Lightning não é uma nova blockchain executada ao lado do Bitcoin. Ela não possui blocos Lightning, mineradores Lightning ou uma moeda própria. Os valores movimentados na Lightning continuam sendo bitcoin.

Mais precisamente, os participantes criam relações financeiras ancoradas em transações Bitcoin reais. Essas relações podem ser atualizadas fora da blockchain, mas continuam sujeitas às regras que foram estabelecidas quando os bitcoins foram presos no canal.

Podemos visualizar a arquitetura em duas camadas:

```
+-----------------------------------------------------+
|              Lightning Network                      |
|                                                     |
|  nodes, canais, invoices, pagamentos e roteamento   |
+-----------------------------------------------------+
                       |
                       | transações de abertura,
                       | fechamento e resolução
                       v
+-----------------------------------------------------+
|                  Bitcoin                            |
|                                                     |
|  UTXOs, scripts, blocos, mineração e consenso       |
+-----------------------------------------------------+
```

A Lightning depende da camada base para três funções principais:

1. criar o canal;
2. fechar o canal;
3. resolver conflitos caso os participantes não cooperem.

Enquanto o canal permanece aberto e os participantes seguem o protocolo, seus saldos podem mudar sem que cada alteração seja publicada na blockchain.

Isso não significa que as atualizações sejam apenas promessas informais. Cada atualização precisa preservar a possibilidade de os participantes recorrerem à blockchain e receberem o valor ao qual têm direito.

Na próxima aula, veremos como esse estado é representado por transações Bitcoin previamente assinadas. Por enquanto, basta guardar a seguinte ideia:

> O estado de um canal muda fora da blockchain, mas é construído de forma que possa ser imposto na blockchain quando necessário.
>

---

### A rede é formada por nodes Lightning

Assim como no Bitcoin, um node Lightning é um software que participa de um protocolo de rede.

No nosso laboratório, estamos usando o Core Lightning. Cada instância do `lightningd` é um node independente, com sua própria identidade, configuração, banco de dados, canais, invoices e histórico de pagamentos.

Temos duas instâncias:

```
Node 1: BLUECHIPMUNK
Node 2: SLIMYARTIST
```

Embora os dois nodes utilizem o mesmo Bitcoin Core como backend, eles não são o mesmo node Lightning.

Cada um possui:

- uma identidade criptográfica própria;
- um diretório de dados próprio;
- uma porta P2P própria;
- um banco de dados próprio;
- uma visão local dos canais;
- um saldo Lightning próprio.

No nosso ambiente:

```
BLUECHIPMUNK
Diretório: $HOME/.lightning-signet
Porta P2P: 39735

SLIMYARTIST
Diretório: $HOME/.lightning-signet2
Porta P2P: 39736
```

Os dois consultam o mesmo Bitcoin Core em:

```
$HOME/AreaBitcoin/BitcoinCore/signet
```

Isso pode ser representado assim:

```
             +----------------------+
             |     Bitcoin Core     |
             |        Signet        |
             +----------+-----------+
                        |
             +----------+-----------+
             |                      |
             v                      v
+------------------------+  +------------------------+
| Core Lightning         |  | Core Lightning         |
| BLUECHIPMUNK           |  | SLIMYARTIST            |
| porta 39735            |  | porta 39736            |
| .lightning-signet      |  | .lightning-signet2     |
+------------------------+  +------------------------+
```

O Bitcoin Core informa aos dois nodes o estado da camada base: blocos, transações, UTXOs e confirmações. Cada node Lightning, entretanto, mantém separadamente seu próprio estado off-chain.

---

### Inspecionando as identidades dos nodes

Podemos começar o laboratório consultando o primeiro node:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet \
  getinfo
```

O comando `getinfo` apresenta informações gerais sobre a instância do Core Lightning, incluindo o identificador público do node, seu alias, a rede utilizada e informações sobre peers e canais.

Entre os campos retornados, devemos encontrar algo semelhante a:

```json
{
  "id": "<ID_DO_BLUECHIPMUNK>",
  "alias": "BLUECHIPMUNK",
  "network": "signet",
  "num_peers": 1,
  "num_active_channels": 1
}
```

Não precisamos copiar o identificador mostrado acima. Devemos observar o valor real retornado pelo nosso node.

Agora repetimos o comando para a segunda instância:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet2 \
  getinfo
```

Trecho esperado:

```json
{
  "id": "<ID_DO_SLIMYARTIST>",
  "alias": "SLIMYARTIST",
  "network": "signet",
  "num_peers": 1,
  "num_active_channels": 1
}
```

Os aliases são nomes legíveis, escolhidos para facilitar a identificação dos nodes. A identidade efetiva utilizada pelo protocolo é o campo `id`, derivado da chave pública do node.

Temos, portanto, duas identidades independentes:

```
BLUECHIPMUNK
    id: <chave pública do Node 1>

SLIMYARTIST
    id: <chave pública do Node 2>
```

Um mesmo operador poderia executar vários nodes Lightning, mas cada instância teria sua própria identidade e seu próprio estado.

---

### Conexões entre peers

Para que dois nodes Lightning troquem mensagens diretamente, eles precisam estabelecer uma conexão P2P.

No nosso laboratório, o `BLUECHIPMUNK` está conectado ao `SLIMYARTIST`:

```
BLUECHIPMUNK <--------------------> SLIMYARTIST
                  conexão P2P
```

Essa conexão permite que eles executem o protocolo Lightning: negociem canais, troquem atualizações, encaminhem pagamentos e coordenem fechamentos.

No primeiro node, podemos observar o peer conectado com:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet \
  listpeers
```

No segundo:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet2 \
  listpeers
```

A saída deve mostrar, em cada node, a identidade do outro.

```bash
{
   "peers": [
      {
         "id": "039517cf659e973bbbe7278c9fa61f81d3c0f59eed4eb617add44097953460acf0",
         "connected": true,
         "num_channels": 1,
         "netaddr": [
            "127.0.0.1:39736"
         ],
         "features": "800898880a8a59a1"
      }
   ]
}
```

```bash
{
   "peers": [
      {
         "id": "02df0897f4308f1c1d959a6d18cd4f51056ad8533f16d722f25d712a55576139ed",
         "connected": true,
         "num_channels": 1,
         "netaddr": [
            "127.0.0.1:54100"
         ],
         "features": "800898880a8a59a1"
      }
   ]
}
```

Entretanto, existe uma distinção fundamental:

> Uma conexão entre peers não é um canal de pagamento.
>

Dois nodes podem estar conectados apenas para trocar mensagens. Essa conexão, por si só, não coloca nenhum bitcoin entre eles e não cria capacidade de pagamento.

Podemos representar esse caso assim:

```
+---------+       conexão P2P       +---------+
| Node A  | <---------------------> | Node B  |
+---------+                         +---------+

Bitcoin preso entre eles: 0 sats
Canal: inexistente
Capacidade de pagamento: inexistente
```

O comando `connect` estabelece a conexão com outro node, enquanto a abertura de um canal é uma operação separada. O próprio Core Lightning distingue as duas etapas: primeiro é possível conectar-se a um peer; depois, um canal pode ser criado com uma operação como `fundchannel`.

No nosso laboratório, além da conexão, existe um canal de pagamento:

```
+--------------+ canal de 100.000 sats +--------------+
| BLUECHIPMUNK | <===================> | SLIMYARTIST  |
+--------------+                       +--------------+
```

A linha dupla representa algo além da conexão de rede: existe um UTXO Bitcoin associado a essa relação.

---

### O que é um canal de pagamento

Um canal de pagamento é uma relação entre dois nodes na qual bitcoins são presos em uma transação on-chain e podem ter sua distribuição atualizada fora da blockchain.

No nosso laboratório, o canal possui capacidade total de:

```
100.000 sats
```

Ele foi aberto pelo `BLUECHIPMUNK` para o `SLIMYARTIST`.

O canal é identificado pelo Core Lightning de diferentes maneiras:

```
short_channel_id:
314494x98x0

channel_id:
3fe5b87f7739ee7b8c739723ddc9ef7766835ec9df782ce77ee2cd3f85241491
```

O `channel_id` é um identificador do canal no protocolo.

O `short_channel_id`, por sua vez, utiliza uma representação relacionada à posição da transação na blockchain:

```
314494x98x0
   |    |  |
   |    |  +-- índice do output
   |    +----- posição da transação no bloco
   +---------- altura do bloco
```

Assim, o identificador:

```
314494x98x0
```

indica um canal cuja transação de funding foi confirmada no bloco de altura `314494`, na posição `98`, utilizando o output de índice `0`.

Em versões e configurações atuais do protocolo, um canal também pode possuir identificadores temporários ou locais antes de sua confirmação. Para o nosso experimento, entretanto, o `short_channel_id` confirmado oferece uma ligação visível entre o canal e a blockchain.

---

### A transação de funding

Um canal não surge apenas porque dois nodes decidiram registrar um número em seus bancos de dados. Ele começa com uma transação Bitcoin real, chamada de **funding transaction**.

No nosso laboratório, a transação de funding foi:

```
911424853fcde27ee72c78dfc95e836677efc9dd2397738c7bee39777fb8e53f
```

O `BLUECHIPMUNK` utilizou fundos da sua carteira on-chain para criar essa transação.

De forma simplificada, o processo foi:

```
UTXO controlado pelo BLUECHIPMUNK
                |
                | funding transaction
                v
    output compartilhado do canal
        contendo 100.000 sats
```

A funding transaction cria um output cujo gasto é controlado pelas condições do canal. Ele não é um simples pagamento para um endereço comum pertencente exclusivamente ao `SLIMYARTIST`.

Em vez disso, esse output ancora a relação entre os dois participantes.

```
Blockchain Bitcoin

+-----------------------------------------------------+
| Funding transaction                                 |
|                                                     |
| Entrada: UTXO do BLUECHIPMUNK                       |
|                                                     |
| Saída do canal: 100.000 sats                        |
| Controle: regras compartilhadas pelos dois nodes    |
+-----------------------------------------------------+
```

O Core Lightning descreve a abertura de um canal como a criação de uma transação de funding comprometida na blockchain. Depois que ela recebe as confirmações necessárias, o canal pode passar ao estado normal de operação.

Essa é a primeira ligação essencial entre Lightning e Bitcoin:

> Para retirar bitcoins da circulação on-chain normal e colocá-los em um canal, é necessário criar uma transação on-chain.
>

Na Aula 1, foi exatamente isso que observamos. A abertura do canal apareceu na mempool e precisou ser confirmada.

---

### Inspecionando a funding transaction no Bitcoin Core

Podemos consultar a transação diretamente no Bitcoin Core. Primeiro, definimos seu identificador em uma variável:

```bash
FUNDING_TXID=911424853fcde27ee72c78dfc95e836677efc9dd2397738c7bee39777fb8e53f
```

Em seguida:

```bash
bitcoin-cli \
  -signet \
  -datadir=$HOME/AreaBitcoin/BitcoinCore/signet \
  getrawtransaction "$FUNDING_TXID" true
```

Caso o Bitcoin Core esteja configurado de forma a permitir a consulta da transação, a saída decodificada mostrará campos como:

```json
{
  "txid": "911424853fcde27ee72c78dfc95e836677efc9dd2397738c7bee39777fb8e53f",
  "vin": [
    ...
  ],
  "vout": [
    {
      "value": 0.00100000,
      "n": 0,
      "scriptPubKey": {
        ...
      }
    }
  ],
  "confirmations": ...
}
```

Como um bitcoin possui 100 milhões de satoshis:

```
0,00100000 BTC = 100.000 sats
```

O output de índice `0` corresponde à parte final do nosso `short_channel_id`:

```
314494x98x0
          ^
          output 0
```

Dependendo da configuração do Bitcoin Core, `getrawtransaction` pode exigir que a transação pertença à carteira, que ainda esteja na mempool, que o bloco seja informado ou que o node tenha sido iniciado com índice de transações.

Também podemos consultar especificamente o output ainda não gasto:

```bash
bitcoin-cli \
  -datadir="." \
  gettxout "$FUNDING_TXID" 0
```

Enquanto o canal estiver aberto e o output de funding não tiver sido gasto por uma transação de fechamento, o comando poderá retornar informações sobre esse UTXO.

```bash
{
  "bestblock": "000000065326137c50faf540f0d4bcbad80a751f12d598bd3256d5d86540754b",
  "confirmations": 123,
  "value": 0.00100000,
  "scriptPubKey": {
    "asm": "0 1ee21ed04f8b76eee663d81f5351e92b586b86cd8d55acb24553a563ca2c944b",
    "desc": "addr(tb1qrm3pa5z03dmwaenrmq04x50f9dvxhpkd3426evj92wjk8j3vj39sp90m3d)#6eh55egq",
    "hex": "00201ee21ed04f8b76eee663d81f5351e92b586b86cd8d55acb24553a563ca2c944b",
    "address": "tb1qrm3pa5z03dmwaenrmq04x50f9dvxhpkd3426evj92wjk8j3vj39sp90m3d",
    "type": "witness_v0_scripthash"
  },
  "coinbase": false
}
```

A arquitetura começa, portanto, com algo que já conhecemos:

```
Canal Lightning aberto
        =
UTXO Bitcoin ainda não gasto
        +
estado off-chain mantido pelos participantes
```

---

### Quem abriu o canal?

No nosso caso, o canal foi aberto pelo `BLUECHIPMUNK`. Isso significa que, no momento da abertura, foi ele quem selecionou fundos on-chain para criar o output de 100.000 sats.

Em um canal financiado por apenas um dos lados, a distribuição inicial tende a começar concentrada do lado de quem o abriu:

```
Capacidade total: 100.000 sats

BLUECHIPMUNK                         SLIMYARTIST
    100.000 sats                         0 sats
         |---------------------------------|
                 mesmo canal
```

Há algumas reservas e custos internos que impedem que todo o valor nominal esteja sempre disponível para pagamento. Por isso, os valores efetivamente enviáveis ou recebíveis podem ser menores do que a capacidade bruta do canal.

Antes do primeiro pagamento, observamos aproximadamente:

```
Capacidade total do canal:               100.000 sats
Saldo do SLIMYARTIST:                          0 sats
Capacidade de recebimento do SLIMYARTIST: 94.709 sats
```

A diferença entre os 100.000 sats nominais e os aproximadamente 94.709 sats recebíveis existe porque parte da capacidade precisa permanecer reservada ou disponível para custos necessários à segurança e ao eventual fechamento do canal.

Nesta aula, não calcularemos essas reservas em detalhe. O ponto importante é:

> Capacidade total não é o mesmo que valor integralmente enviável.
>

---

### Inspecionando o canal nos dois lados

No `BLUECHIPMUNK`, executamos:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet \
  listpeerchannels
```

No `SLIMYARTIST`:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet2 \
  listpeerchannels
```

O comando `listpeerchannels` apresenta os canais conhecidos pelo node e pode mostrar canais associados tanto a peers conectados quanto a peers temporariamente desconectados. Também permite filtrar por identidade do peer, `short_channel_id` ou `channel_id`.

Como a saída pode ser extensa, podemos utilizar `jq` para observar alguns campos relevantes.

No primeiro node:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet \
  listpeerchannels |
jq '.channels[] | {
  peer_id,
  state,
  opener,
  short_channel_id,
  channel_id,
  funding_txid,
  funding_outnum,
  total_msat,
  to_us_msat,
  spendable_msat,
  receivable_msat
}'
```

No segundo:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet2 \
  listpeerchannels |
jq '.channels[] | {
  peer_id,
  state,
  opener,
  short_channel_id,
  channel_id,
  funding_txid,
  funding_outnum,
  total_msat,
  to_us_msat,
  spendable_msat,
  receivable_msat
}'
```

Os nomes exatos e a disponibilidade de alguns campos podem variar entre versões do Core Lightning. Antes de filtrar, é sempre possível executar o comando sem `jq` e observar a estrutura completa retornada pela versão instalada.

Entre os elementos importantes, devemos encontrar:

```
state
    estado operacional do canal

opener
    qual lado iniciou e financiou a abertura

short_channel_id
    314494x98x0

channel_id
    3fe5b87f...

funding_txid
    91142485...

total_msat
    capacidade total, em millisatoshis

to_us_msat
    parte do saldo atualmente atribuída ao node local

spendable_msat
    valor que o node consegue enviar pelo canal

receivable_msat
    valor que o node consegue receber pelo canal
```

O mesmo canal aparece de perspectivas opostas.

Para o `BLUECHIPMUNK`, “nós” significa `BLUECHIPMUNK`.

Para o `SLIMYARTIST`, “nós” significa `SLIMYARTIST`.

Portanto, o campo `to_us_msat` não possui um significado global. Ele sempre é relativo ao node que respondeu ao comando.

```
Consulta no BLUECHIPMUNK:

"us" = BLUECHIPMUNK
"peer" = SLIMYARTIST

Consulta no SLIMYARTIST:

"us" = SLIMYARTIST
"peer" = BLUECHIPMUNK
```

Essa perspectiva local é importante em toda a Lightning Network.

---

### Satoshis e millisatoshis

O protocolo Lightning normalmente representa valores internos em millisatoshis.

Um satoshi equivale a:

```
1 sat = 1.000 msat
```

Assim:

```
10 sats = 10.000 msat
```

E:

```
100.000 sats = 100.000.000 msat
```

Millisatoshis permitem que taxas e divisões internas sejam calculadas com precisão menor do que um satoshi.

Entretanto, um millisatoshi não pode ser criado como um UTXO individual na blockchain Bitcoin. Quando valores retornam à camada base, o resultado final precisa ser expresso em satoshis inteiros.

No nosso experimento, o campo:

```
to_us_msat: 10000
```

corresponde a:

```
10.000 msat = 10 sats
```

---

### A capacidade do canal não circula para fora dele

Quando dizemos que o canal possui capacidade de 100.000 sats, estamos falando do valor preso no output de funding.

Enquanto o canal permanecer aberto, os pagamentos entre os participantes não alteram esse valor total.

Antes de qualquer pagamento, a situação simplificada era:

```
Canal: BLUECHIPMUNK <----------> SLIMYARTIST

Capacidade total: 100.000 sats

Distribuição:

BLUECHIPMUNK                         SLIMYARTIST
    100.000 sats                         0 sats
         |---------------------------------|
```

Depois de um pagamento de 10 sats do `BLUECHIPMUNK` para o `SLIMYARTIST`:

```
Canal: BLUECHIPMUNK <----------> SLIMYARTIST

Capacidade total: 100.000 sats

Distribuição:

BLUECHIPMUNK                         SLIMYARTIST
     99.990 sats                        10 sats
         |---------------------------------|
```

O que mudou?

Não foi a capacidade total:

```
Antes:  100.000 sats
Depois: 100.000 sats
```

O que mudou foi a atribuição do saldo:

```
BLUECHIPMUNK: -10 sats
SLIMYARTIST:  +10 sats
```

Podemos expressar isso como uma equação:

```
saldo de A + saldo de B = capacidade do canal
```

No exemplo simplificado:

```
Antes:

100.000 + 0 = 100.000 sats

Depois:

99.990 + 10 = 100.000 sats
```

Na saída real do Core Lightning, reservas e outros limites operacionais fazem com que `spendable_msat` e `receivable_msat` não correspondam exatamente a essa representação idealizada.

A equação continua válida para a distribuição econômica do canal, mas nem toda a capacidade poderá ser utilizada imediatamente em qualquer direção.

---

### O canal é uma contabilidade compartilhada

Podemos pensar no estado do canal como uma distribuição acordada sobre um valor fixo.

```
Estado inicial:

[ BLUECHIPMUNK: 100.000 | SLIMYARTIST: 0 ]

Após pagamento de 10 sats:

[ BLUECHIPMUNK: 99.990 | SLIMYARTIST: 10 ]
```

Na realidade, essa atualização não é apenas uma linha alterada em um arquivo. Os dois nodes executam um protocolo criptográfico para substituir o estado anterior por um novo estado.

Cada lado precisa obter garantias de que poderá recorrer à blockchain caso o outro deixe de cooperar.

Estudaremos esse mecanismo na próxima aula. Para esta visão inicial, o mais importante é entender o resultado:

> Um pagamento dentro do canal cria uma nova distribuição válida para o mesmo output de funding.
>

Não é criada uma nova funding transaction a cada pagamento. Não surge um novo UTXO para os 10 sats recebidos. Não existe uma transação de 10 sats esperando na mempool. O saldo do `SLIMYARTIST` é uma posição dentro do canal.

---

### Saldo local e saldo remoto

Em um canal, os termos **local** e **remoto** dependem do ponto de vista.

Quando consultamos o canal no `BLUECHIPMUNK`:

```
saldo local  = saldo do BLUECHIPMUNK
saldo remoto = saldo do SLIMYARTIST
```

Quando consultamos o mesmo canal no `SLIMYARTIST`:

```
saldo local  = saldo do SLIMYARTIST
saldo remoto = saldo do BLUECHIPMUNK
```

Depois do pagamento de 10 sats:

```
Perspectiva do BLUECHIPMUNK

saldo local:  aproximadamente 99.990 sats
saldo remoto: aproximadamente 10 sats
```

No outro lado:

```
Perspectiva do SLIMYARTIST

saldo local:  aproximadamente 10 sats
saldo remoto: aproximadamente 99.990 sats
```

É o mesmo estado visto de lados opostos:

```
                  canal de 100.000 sats

BLUECHIPMUNK                             SLIMYARTIST
local: 99.990                            local: 10
remoto: 10                               remoto: 99.990
```

O campo `to_us_msat` visto no `SLIMYARTIST` depois do pagamento foi:

```
to_us_msat: 10000
```

Isso mostra que 10.000 millisatoshis, ou 10 satoshis, passaram a pertencer ao lado local do `SLIMYARTIST`.

Também observamos:

```
in_payments_fulfilled: 1
in_fulfilled_msat: 10000
```

Esses campos mostram que o node recebeu e concluiu um pagamento, totalizando 10.000 millisatoshis.

---

### Observando a mudança depois do pagamento

Podemos consultar novamente o canal no `SLIMYARTIST`:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet2 \
  listpeerchannels |
jq '.channels[] | {
  short_channel_id,
  total_msat,
  to_us_msat,
  spendable_msat,
  receivable_msat,
  in_payments_fulfilled,
  in_fulfilled_msat
}'
```

Entre os valores relevantes, encontramos:

```json
{
  "short_channel_id": "314494x98x0",
  "to_us_msat": 10000,
  "in_payments_fulfilled": 1,
  "in_fulfilled_msat": 10000
}
```

Agora executamos a consulta no `BLUECHIPMUNK`:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet \
  listpeerchannels |
jq '.channels[] | {
  short_channel_id,
  total_msat,
  to_us_msat,
  spendable_msat,
  receivable_msat,
  out_payments_fulfilled,
  out_fulfilled_msat
}'
```

O pagamento deve aparecer como uma redução do saldo local do `BLUECHIPMUNK` e um aumento do saldo remoto.

O aspecto central não é memorizar todos os campos. É comparar as duas perspectivas:

```
Antes do pagamento:

BLUECHIPMUNK                         SLIMYARTIST
quase todo o saldo local             saldo local 0

Depois do pagamento:

BLUECHIPMUNK               SLIMYARTIST
saldo local diminuiu       saldo local aumentou 10 sats
```

Ao mesmo tempo:

```
funding_txid:     não mudou
channel_id:       não mudou
short_channel_id: não mudou
capacidade total: não mudou
```

Isso revela a principal propriedade arquitetural do canal:

> Pagamentos alteram a distribuição interna do saldo, não o output de funding.
>

---

### Inspecionando os fundos do node

O comando `listfunds` mostra os fundos administrados pelo Core Lightning, incluindo outputs on-chain e canais.

No primeiro node:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet \
  listfunds
```

```bash
{
   "outputs": [
      {
         "txid": "2507c84cac557ff6c69980b54be4f95cf4a3ccd0ec73d029dfd7e7cecf77e52b",
         "output": 1,
         "amount_msat": 50000000,
         "scriptpubkey": "00145e872a26564f62025d7cbe7358cf337d1be044d6",
         "address": "tb1qt6rj5fjkfa3qyhtuhee43nen05d7q3xkv9y9en",
         "status": "confirmed",
         "blockheight": 314493,
         "reserved": false
      },
      {
         "txid": "911424853fcde27ee72c78dfc95e836677efc9dd2397738c7bee39777fb8e53f",
         "output": 1,
         "amount_msat": 19834000,
         "scriptpubkey": "5120be60f7c0e222a33d628b85181786134e73cf234e851d38519bdb9bd3b31b01d3",
         "address": "tb1phes00s8zy23n6c5ts5vp0psnfeeu7g6ws5wns5vmmwda8vcmq8fsxlea8y",
         "status": "confirmed",
         "blockheight": 314494,
         "reserved": false
      }
   ],
   "channels": [
      {
         "peer_id": "039517cf659e973bbbe7278c9fa61f81d3c0f59eed4eb617add44097953460acf0",
         "connected": true,
         "state": "CHANNELD_NORMAL",
         "channel_id": "3fe5b87f7739ee7b8c739723ddc9ef7766835ec9df782ce77ee2cd3f85241491",
         "short_channel_id": "314494x98x0",
         "our_amount_msat": 99990000,
         "amount_msat": 100000000,
         "funding_txid": "911424853fcde27ee72c78dfc95e836677efc9dd2397738c7bee39777fb8e53f",
         "funding_output": 0
      },
      {
         "peer_id": "0287ccf2546008efe79796b812a951a17f0be6fd7d652632a723bb27efd0532ba8",
         "connected": false,
         "state": "CHANNELD_NORMAL",
         "channel_id": "80bddf642110a728ad19c82d0d85465e408ebf3dda254e1bb3d3e98652ab2c68",
         "short_channel_id": "310506x87x0",
         "our_amount_msat": 10000,
         "amount_msat": 100000000,
         "funding_txid": "682cab5286e9d3b31b4e25da3dbf8e405e46850d2dc819ad28a7102164dfbd80",
         "funding_output": 0
      }
   ]
}
```

No segundo:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet2 \
  listfunds
```

```bash
{
   "outputs": [],
   "channels": [
      {
         "peer_id": "02df0897f4308f1c1d959a6d18cd4f51056ad8533f16d722f25d712a55576139ed",
         "connected": true,
         "state": "CHANNELD_NORMAL",
         "channel_id": "3fe5b87f7739ee7b8c739723ddc9ef7766835ec9df782ce77ee2cd3f85241491",
         "short_channel_id": "314494x98x0",
         "our_amount_msat": 10000,
         "amount_msat": 100000000,
         "funding_txid": "911424853fcde27ee72c78dfc95e836677efc9dd2397738c7bee39777fb8e53f",
         "funding_output": 0
      }
   ]
}
```

A saída separa dois tipos de posição:

```
outputs
    UTXOs on-chain controlados pela carteira do node

channels
    saldo mantido em canais Lightning
```

Essa distinção é importante.

Depois que os 100.000 sats foram utilizados na funding transaction, eles deixaram de aparecer como um UTXO comum e passaram a fazer parte do canal.

```
Antes da abertura:

carteira on-chain do BLUECHIPMUNK
        |
        +-- UTXO disponível

Depois da abertura:

carteira on-chain
        |
        +-- valor restante ou troco

canal Lightning
        |
        +-- 100.000 sats presos no funding output
```

O saldo de um node Lightning não é uma única quantidade homogênea.

Ele pode possuir:

```
saldo on-chain
    bitcoins em UTXOs normais

saldo Lightning local
    bitcoins atribuídos ao node dentro de canais

liquidez de entrada
    capacidade disponível do outro lado dos canais

fundos pendentes
    valores envolvidos em aberturas, fechamentos ou pagamentos em trânsito
```

Por isso, dizer que um node “tem 100.000 sats” pode ser ambíguo. Precisamos perguntar onde esses satoshis estão e em que direção podem ser movimentados.

---

Até aqui, entendemos de onde vem a capacidade de um canal e como o saldo é distribuído entre seus participantes. Mas ainda falta uma característica fundamental: esse saldo não pode ser movimentado livremente em qualquer direção. Na próxima aula, vamos partir exatamente daqui para entender liquidez, invoices e como pagamentos podem atravessar mais de um canal.
