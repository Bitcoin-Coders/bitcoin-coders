# Aula 03 - Roteamento

Na aula anterior, vimos como dois nodes, uma conexão P2P e um funding output formam um canal Lightning. Também vimos que a capacidade total permanece fixa enquanto os pagamentos modificam a distribuição do saldo. Agora vamos dar o próximo passo: entender o que essa distribuição permite fazer. É aqui que aparecem dois conceitos fundamentais da Lightning: liquidez e direção.

---

### Liquidez tem direção

Essa é uma das ideias mais importantes da arquitetura Lightning. Um canal não oferece automaticamente a mesma capacidade para enviar e receber.

Considere novamente o estado inicial simplificado:

```
BLUECHIPMUNK                         SLIMYARTIST
    100.000 sats                         0 sats
         |---------------------------------|
```

O `BLUECHIPMUNK` possui saldo do seu lado. Portanto, consegue mover parte desse saldo para o `SLIMYARTIST`.

```
BLUECHIPMUNK ------ pagamento ------> SLIMYARTIST
```

Já o `SLIMYARTIST`, inicialmente, não possui saldo local para enviar na direção oposta:

```
BLUECHIPMUNK <------ pagamento ------ SLIMYARTIST
                         X

SLIMYARTIST possui 0 sats do seu lado
```

Isso significa que o canal possui liquidez em uma direção, mas não na outra.

---

### Liquidez de saída

A **liquidez de saída** é a capacidade que um node possui para enviar pagamentos pelos seus canais. Para enviar valor por um canal, o node precisa ter saldo local disponível.

No estado inicial:

```
BLUECHIPMUNK                         SLIMYARTIST
    100.000 sats                         0 sats
         |---------------------------------|
```

O `BLUECHIPMUNK` possui alta liquidez de saída nesse canal:

```
BLUECHIPMUNK -------> SLIMYARTIST
```

O `SLIMYARTIST` possui liquidez de saída igual ou próxima de zero:

```
BLUECHIPMUNK <------- SLIMYARTIST
                         X
```

Depois de receber 10 sats, o `SLIMYARTIST` passa a possuir uma pequena quantidade de liquidez de saída:

```
BLUECHIPMUNK                         SLIMYARTIST
     99.990 sats                        10 sats
         |---------------------------------|

BLUECHIPMUNK <------- 10 sats -------- SLIMYARTIST
```

Ele poderia, por exemplo, devolver parte ou a totalidade desses 10 sats ao `BLUECHIPMUNK`, respeitando os limites e reservas do canal.

---

### Liquidez de entrada

A **liquidez de entrada** é a capacidade que um node possui para receber pagamentos. Para que um node receba, precisa existir saldo do lado remoto que possa ser deslocado para seu lado.

No estado inicial:

```
BLUECHIPMUNK                         SLIMYARTIST
    100.000 sats                         0 sats
         |---------------------------------|
```

O `SLIMYARTIST` possui bastante liquidez de entrada, porque quase todo o saldo está do lado do `BLUECHIPMUNK`.

```
BLUECHIPMUNK -------> SLIMYARTIST
      saldo disponível para se mover
```

O `BLUECHIPMUNK`, por outro lado, possui pouca ou nenhuma liquidez de entrada nesse canal. Como praticamente todo o saldo já está do seu lado, não há valor suficiente do lado do `SLIMYARTIST` para ser deslocado até ele.

```
BLUECHIPMUNK <------- SLIMYARTIST
                         pouco ou nenhum saldo
```

Depois do pagamento de 10 sats, surge uma pequena quantidade de liquidez de entrada para o `BLUECHIPMUNK`, pois agora existem 10 sats do lado remoto.

Podemos resumir:

```
Para enviar:
    preciso de saldo do meu lado.

Para receber:
    preciso que exista saldo do outro lado.
```

Ou:

```
saldo local  -> liquidez de saída
saldo remoto -> liquidez de entrada
```

Com a ressalva de que reservas, taxas, pagamentos em andamento e outras condições podem reduzir o valor efetivamente utilizável.

---

### Um canal de 100.000 sats não permite necessariamente enviar 100.000 sats

A capacidade total do nosso canal é:

```
100.000 sats
```

Isso não significa que cada participante possa enviar 100.000 sats.

No estado inicial, o `SLIMYARTIST` não poderia enviar os 100.000 sats porque não possuía saldo local.

```
Capacidade do canal:          100.000 sats
Saldo local do SLIMYARTIST:         0 sats
Capacidade de envio: próxima de     0 sats
```

O `BLUECHIPMUNK` possuía quase toda a liquidez de saída, mas mesmo ele não poderia enviar necessariamente os 100.000 sats completos. Parte do valor precisa respeitar reservas e custos associados à segurança e ao eventual fechamento.

No laboratório, antes do pagamento, o `SLIMYARTIST` possuía capacidade aproximada de recebimento de:

```
94.709 sats
```

Portanto:

```
Capacidade nominal:        100.000 sats
Valor recebível estimado:   94.709 sats
```

Essa diferença mostra por que precisamos distinguir:

```
capacidade total do canal
saldo local
saldo remoto
valor enviável
valor recebível
```

São medidas relacionadas, mas não idênticas.

---

### O pagamento altera a liquidez futura

Todo pagamento modifica não apenas os saldos atuais, mas também as possibilidades dos pagamentos seguintes.

Antes do pagamento:

```
BLUECHIPMUNK                         SLIMYARTIST
    100.000 sats                         0 sats

BLUECHIPMUNK:
    muita liquidez de saída
    pouca liquidez de entrada

SLIMYARTIST:
    pouca liquidez de saída
    muita liquidez de entrada
```

Depois do pagamento de 10 sats:

```
BLUECHIPMUNK                         SLIMYARTIST
     99.990 sats                        10 sats

BLUECHIPMUNK:
    liquidez de saída diminuiu
    liquidez de entrada aumentou

SLIMYARTIST:
    liquidez de saída aumentou
    liquidez de entrada diminuiu
```

Assim, a liquidez se desloca com os pagamentos.

```
Pagamento A -> B

liquidez de saída de A: diminui
liquidez de entrada de A: aumenta

liquidez de saída de B: aumenta
liquidez de entrada de B: diminui
```

Essa característica ajuda a explicar por que a operação de um node Lightning envolve mais do que simplesmente abrir canais. Um node que precisa receber pagamentos deve planejar liquidez de entrada.

Um node que precisa pagar deve manter liquidez de saída. Um serviço que recebe e envia continuamente precisa administrar as duas direções.

---

### O que é uma invoice Lightning

Até agora, tratamos o pagamento de 10 sats como uma mudança de saldo.

Mas como o pagador sabe:

- quem deve receber;
- qual valor deve enviar;
- qual pagamento está quitando;
- quais condições precisa satisfazer?

Na Lightning, pagamentos tradicionais são normalmente iniciados por uma **invoice**.

Uma invoice BOLT11 é uma sequência codificada e assinada criada pelo destinatário. Ela contém informações necessárias para que o pagador tente realizar o pagamento.

O Core Lightning permite criar uma invoice com o comando:

```bash
lightning-cli invoice <valor> <label> <descrição>
```

O valor é normalmente informado em millisatoshis ou usando um sufixo de unidade aceito pela interface.

Por exemplo, no `SLIMYARTIST`, poderíamos criar uma invoice de 10 sats:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet2 \
  invoice 10000 aula2-pagamento "Pagamento de teste da Aula 2"
```

Ou, dependendo da versão e da sintaxe aceita:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet2 \
  invoice 10sat aula2-pagamento "Pagamento de teste da Aula 2"
```

O comando `invoice` registra no node a expectativa de um pagamento e retorna, entre outros dados, uma string no campo `bolt11`.

Exemplo abreviado:

```json
{
  "payment_hash": "...",
  "expires_at": 178...",
  "bolt11": "lntbs100n1..."
}
```

A invoice completa é uma sequência parecida com:

```
lntbs100n1p...
```

O prefixo indica, entre outras coisas, a rede e o valor codificado.

Uma invoice não contém bitcoins. Ela é uma solicitação de pagamento.

```
invoice
    |
    +-- identifica as condições do pagamento
    +-- pode indicar o valor
    +-- possui validade
    +-- contém dados criptográficos do destinatário
    +-- é assinada pelo node que a criou
```

O formato BOLT11 é definido pelo protocolo de invoices da Lightning Network.

---

### Decodificando uma invoice

Antes de pagar, podemos inspecionar a invoice:

```bash
lightning-cli   --network=signet   --lightning-dir=$HOME/.lightning-signet   decode "lntbs100n1p4x5sv3sp59wg4rld3wmcqpn942dxry92zdqtnj9wjzmlvnd26spjexv0fxhrspp525c7fsrnv94m3yav4hlzek2hlga8449f49aney7m7dsy3curutuqdpd2pskwctdv4h8gmeqv3jjqar9wd6x2gryvysyzatvvysryxqyjw5qcqp29qxpqysgq8r7xvv3jw7nra7rjxwz35tq6c970mkv62yz54e67cf09cfw7n8rqkrzt77y4dwxsvp4me3zmhshy700r5sgz6ckgfh3dc4550xlv5pgqut0jvc"
```

O comando `decode` reconhece diferentes objetos do ecossistema Lightning, incluindo invoices BOLT11.

A saída mostra:

```json
{
   "type": "bolt11 invoice",
   "currency": "tbs",
   "created_at": 1785348497,
   "expiry": 604800,
   "payee": "039517cf659e973bbbe7278c9fa61f81d3c0f59eed4eb617add44097953460acf0",
   "amount_msat": 10000,
   "description": "Pagamento de teste da Aula 2",
   "min_final_cltv_expiry": 10,
   "payment_secret": "2b9151fdb176f000ccb5534c32154268173915d216fec9b55a80659331e935c7",
   "features": "02024100",
   "payment_hash": "5531e4c073616bb893acadfe2cd957fa3a7ad4a9a97b3c93dbf36048e383e2f8",
   "signature": "3044022038fc66323277a63ef87233851a2c1ac17cfdd99a51054ae75ec25e5c25de99c602200b0c4bf78956b8d0606bbcc45bbc2e4f3de3a4102d62c84de2dc569479beca05",
   "valid": true
}
```

Essa inspeção mostra que uma invoice não é um endereço Lightning permanente equivalente a um endereço Bitcoin tradicional. Ela representa uma solicitação específica, criada em determinado momento, com determinadas condições.

---

### Pagamento direto

No nosso laboratório, o `BLUECHIPMUNK` possui um canal direto com o `SLIMYARTIST`. Assim, uma invoice criada pelo segundo node pode ser paga diretamente pelo primeiro:

```
BLUECHIPMUNK ======================> SLIMYARTIST
                 pagamento
```

No Core Lightning atual, uma invoice pode ser paga com `xpay`:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet \
  xpay "lntbs100n1..."
```

```bash
# ->039517cf659e973bbbe7278c9fa61f81d3c0f59eed4eb617add44097953460acf0: Success: preimage=d70f20d06494c00bc0718d4d1957989e39dd3f322258bef119fbc20425437566
{
   "payment_preimage": "d70f20d06494c00bc0718d4d1957989e39dd3f322258bef119fbc20425437566",
   "amount_msat": 10000,
   "amount_sent_msat": 10000,
   "failed_parts": 0,
   "successful_parts": 1
}
```

O Core Lightning documenta o fluxo básico como:

```
destinatário cria invoice
pagador recebe a string BOLT11
pagador utiliza xpay
```

O comando `xpay` pode pagar invoices BOLT11 e BOLT12, além de lidar com outras formas modernas de identificação de pagamentos.

No nosso caso, a rota é simples:

```
BLUECHIPMUNK
     |
     | canal 314494x98x0
     | 10 sats
     v
SLIMYARTIST
```

O estado do canal muda:

```
Antes:

BLUECHIPMUNK                         SLIMYARTIST
    100.000 sats                         0 sats

Depois:

BLUECHIPMUNK                         SLIMYARTIST
     99.990 sats                        10 sats
```

Nenhuma nova transação Bitcoin de 10 sats é criada.

---

### Nem todo pagamento exige um canal direto

Se a Lightning funcionasse apenas entre nodes que possuem um canal direto, cada usuário precisaria abrir um canal com cada pessoa ou serviço que pretendesse pagar.

Isso seria pouco eficiente.

A Lightning forma uma rede porque pagamentos podem atravessar canais intermediários.

Considere quatro nodes:

```
Alice <======> Bob <======> Carol <======> Daniel
```

Os canais são:

```
Alice  - Bob
Bob    - Carol
Carol  - Daniel
```

Alice não possui um canal direto com Daniel. Ainda assim, pode ser possível enviar um pagamento por esta rota:

```
Alice ------> Bob ------> Carol ------> Daniel
```

Para isso, precisa existir liquidez suficiente na direção correta em todos os canais:

```
Alice -> Bob      precisa de saldo do lado de Alice
Bob -> Carol      precisa de saldo do lado de Bob
Carol -> Daniel   precisa de saldo do lado de Carol
```

Uma representação simplificada:

```
Alice            Bob             Carol           Daniel
  |               |                |                |
  |---- 1000 ---->|                |                |
  |               |----- 999 ----->|                |
  |               |                |---- 998 ------>|
```

Os valores podem variar ligeiramente porque os nodes intermediários podem cobrar taxas de encaminhamento.

O importante é que o saldo se move em cada canal da rota.

---

### O intermediário não recebe a propriedade final do pagamento

Quando Bob encaminha um pagamento de Alice para Daniel, isso não significa que Alice primeiro presenteia Bob e confia que ele enviará outro pagamento por boa vontade.

O protocolo vincula os trechos da rota de modo que o pagamento completo seja concluído ou falhe segundo condições criptográficas.

Em uma visão simplificada:

```
Alice paga Bob
    somente se

Bob paga Carol
    somente se

Carol paga Daniel
    e Daniel comprova o recebimento correto
```

O mecanismo que realiza esse encadeamento utiliza contratos chamados HTLCs.

Ainda não veremos sua estrutura. Por enquanto, precisamos apenas da intuição correta:

> O intermediário encaminha valor de forma condicionada. Ele não precisa receber a propriedade definitiva do pagamento e depois decidir voluntariamente se continuará o envio.
>

Se a rota não puder ser concluída, os trechos temporariamente reservados são liberados segundo as regras do protocolo.

Na prática, pagamentos modernos também podem ser divididos em partes e tentar mais de uma rota. Esses mecanismos serão estudados posteriormente.

---

### A liquidez continua sendo local a cada canal

Em uma rota com vários nodes, não existe um único saldo global sendo transferido de ponta a ponta. Cada canal possui sua própria capacidade e sua própria distribuição.

Considere:

```
Alice <======> Bob <======> Carol <======> Daniel
```

A situação pode ser:

```
Canal Alice-Bob
Alice:  80.000 sats
Bob:    20.000 sats

Canal Bob-Carol
Bob:    50.000 sats
Carol:  50.000 sats

Canal Carol-Daniel
Carol:  30.000 sats
Daniel: 70.000 sats
```

Para Alice enviar 10.000 sats a Daniel pela rota apresentada, é necessário que:

```
Alice possua saída para Bob;
Bob possua saída para Carol;
Carol possua saída para Daniel.
```

Neste exemplo, existe capacidade suficiente:

```
Alice -> Bob:      80.000 disponíveis do lado de Alice
Bob -> Carol:      50.000 disponíveis do lado de Bob
Carol -> Daniel:   30.000 disponíveis do lado de Carol
```

Depois do pagamento simplificado de 10.000 sats:

```
Canal Alice-Bob
Alice:  70.000
Bob:    30.000

Canal Bob-Carol
Bob:    40.000
Carol:  60.000

Canal Carol-Daniel
Carol:  20.000
Daniel: 80.000
```

A capacidade de cada canal permaneceu igual.

```
Alice-Bob:     100.000 sats
Bob-Carol:     100.000 sats
Carol-Daniel:  100.000 sats
```

O que mudou foi a distribuição em cada trecho.

É por isso que encontrar uma rota não depende apenas de descobrir uma sequência de nodes conectados. A rota também precisa possuir liquidez utilizável na direção do pagamento.

---

### Uma primeira visão de roteamento

Roteamento é o processo de encontrar uma sequência de canais capaz de transportar o pagamento até o destinatário.

Em uma visão inicial, o pagador precisa responder:

```
1. Quais nodes podem levar até o destinatário?
2. Quais canais podem encaminhar o valor?
3. Quais taxas serão cobradas?
4. Quais limites e condições precisam ser respeitados?
```

Uma rota possível pode ser:

```
BLUECHIPMUNK
     |
     v
Node A
     |
     v
Node B
     |
     v
SLIMYARTIST
```

No laboratório atual, isso não é necessário porque os nodes possuem um canal direto:

```
BLUECHIPMUNK
     |
     | 314494x98x0
     v
SLIMYARTIST
```

Mas o princípio utilizado em uma rota maior é uma extensão do que já vimos.

Cada salto move saldo dentro de um canal.

```
Pagamento direto:

um canal muda de distribuição

Pagamento roteado:

vários canais mudam de distribuição
```

Os detalhes sobre como nodes anunciam canais, como o pagador constrói a rota e como as informações são protegidas pertencem a tópicos como gossip e onion routing. Eles serão estudados em aulas posteriores.

---

### Canais privados e a visão da rede

O nosso canal foi criado como privado. Isso significa que ele não é anunciado publicamente para toda a rede como uma rota disponível para pagamentos arbitrários.

Ainda assim, os dois participantes conhecem o canal e podem utilizá-lo diretamente.

```
Visão de BLUECHIPMUNK:

BLUECHIPMUNK <======> SLIMYARTIST
       canal conhecido

Visão de SLIMYARTIST:

BLUECHIPMUNK <======> SLIMYARTIST
       canal conhecido

Visão pública da rede:

o canal pode não aparecer como rota anunciada
```

Um canal privado continua sendo um canal Lightning real, ancorado em uma funding transaction.

“Privado” não significa que a transação de funding esteja invisível na blockchain. A transação continua pública como qualquer transação Bitcoin.

O que não ocorre é o anúncio público do canal como uma aresta disponível no grafo de roteamento da rede. Essa distinção será importante quando estudarmos gossip e descoberta de rotas.

---

### A blockchain não recebe cada atualização

Depois do pagamento de 10 sats, poderíamos procurar na mempool por uma nova transação correspondente. Não encontraríamos uma transação de 10 sats porque o pagamento não gastou o funding output.

Na blockchain, o estado continua parecido com:

```
Funding transaction
        |
        v
Output de 100.000 sats
        |
        +-- ainda não gasto
```

Fora da blockchain, os nodes já reconhecem uma nova distribuição:

```
BLUECHIPMUNK: aproximadamente 99.990 sats
SLIMYARTIST:  aproximadamente 10 sats
```

Temos, portanto, duas visões complementares:

```
Blockchain:

"Existe um output de canal contendo 100.000 sats."

Estado Lightning:

"Na atualização válida mais recente,
aproximadamente 99.990 pertencem ao BLUECHIPMUNK
e 10 pertencem ao SLIMYARTIST."
```

A blockchain não precisa conhecer imediatamente essa divisão. Ela só precisará processar um gasto do funding output quando o canal for fechado ou quando alguma situação exigir resolução on-chain.

---

### Como um canal termina

Um canal não existe para sempre obrigatoriamente. Em algum momento, os participantes podem decidir encerrá-lo e transformar o saldo Lightning em UTXOs on-chain.

Existem duas categorias iniciais de fechamento que precisamos conhecer:

```
fechamento cooperativo
fechamento unilateral
```

Não entraremos ainda nos diferentes casos e prazos de cada modalidade. Nosso objetivo é apenas compreender seu papel na arquitetura.

---

### Fechamento cooperativo

No fechamento cooperativo, os dois participantes estão online, concordam com o estado final e colaboram para criar uma transação que gasta o funding output.

Se o estado final simplificado for:

```
BLUECHIPMUNK: 99.990 sats
SLIMYARTIST:      10 sats
```

a transação de fechamento poderá distribuir os valores em outputs controlados pelos respectivos participantes, descontando as taxas e respeitando as condições do canal.

```
Funding output: 100.000 sats
             |
             | fechamento cooperativo
             v
+---------------------------+
| Output para BLUECHIPMUNK  |
| aproximadamente 99.990    |
+---------------------------+

+---------------------------+
| Output para SLIMYARTIST   |
| aproximadamente 10 sats   |
+---------------------------+
```

Em uma representação completa, valores muito pequenos podem não resultar em um output separado, especialmente quando ficam abaixo dos limites econômicos ou das condições utilizadas na construção da transação. O diagrama mostra apenas a ideia geral da distribuição.

O fechamento cooperativo normalmente permite que os participantes concordem diretamente sobre a transação final e a taxa apropriada.

Depois da confirmação:

```
canal deixa de existir
funding output foi gasto
novos outputs on-chain representam a liquidação
```

---

### Fechamento unilateral

Um participante não pode depender da cooperação eterna do outro.

O peer pode:

- ficar offline;
- perder conectividade;
- sofrer uma falha;
- deixar de responder;
- recusar-se a cooperar com o fechamento.

Por isso, cada lado precisa possuir um caminho para encerrar o canal unilateralmente.

```
BLUECHIPMUNK                SLIMYARTIST
     |                           X
     | peer não coopera
     |
     +---- publica estado na blockchain
```

Esse tipo de encerramento utiliza uma transação vinculada ao estado do canal, conhecida como commitment transaction. Ela permite que um participante recorra à blockchain sem precisar obter, naquele momento, uma nova assinatura do peer ausente.

Entretanto, esse processo possui condições e prazos específicos. O protocolo também precisa impedir que alguém publique um estado antigo que lhe atribua mais saldo do que deveria.

É nesse ponto que entram os mecanismos de revogação, penalidade e resolução on-chain. Esses detalhes serão o assunto central da próxima aula.

Por enquanto, basta compreender a propriedade da arquitetura:

> Um canal não pode transformar os bitcoins em reféns da disponibilidade ou da boa vontade permanente do outro participante.
>

---

### Bitcoin como camada de arbitragem

A Lightning retira pagamentos frequentes da blockchain, mas não retira a blockchain do sistema. A camada base permanece disponível como mecanismo final de execução das regras. Podemos dividir o funcionamento em dois caminhos.

**Caminho normal**

Quando tudo funciona e os participantes cooperam:

```
abre canal on-chain
        |
        v
realiza muitos pagamentos off-chain
        |
        v
fecha canal cooperativamente on-chain
```

Por exemplo:

```
1 transação de abertura
1.000 pagamentos Lightning
1 transação de fechamento
```

A blockchain processa duas transações principais, não mil e duas.

**Caminho de conflito ou indisponibilidade**

Quando um participante não coopera:

```
abre canal on-chain
        |
        v
realiza pagamentos off-chain
        |
        v
um lado publica unilateralmente
        |
        v
Bitcoin executa as condições do canal
```

A blockchain funciona como uma camada de segurança e arbitragem.

Ela não precisa acompanhar cada mudança enquanto os participantes concordam. Mas precisa estar disponível para resolver o resultado caso eles deixem de concordar.

---

### A segurança depende da possibilidade de recorrer à camada base

Podemos agora responder parcialmente à pergunta que abriu a aula. Como os pagamentos acontecem fora da blockchain sem abandonar a segurança do Bitcoin?

Porque os participantes não substituem as regras do Bitcoin por confiança pessoal. Eles criam estados off-chain vinculados a transações que podem ser executadas na camada base.

```
Pagamento Lightning
        |
        +-- não é publicado imediatamente
        |
        +-- atualiza o estado do canal
        |
        +-- preserva um caminho de execução on-chain
```

A segurança não vem de registrar cada pagamento em um bloco. Ela vem da possibilidade de fazer valer o estado correto na blockchain caso isso se torne necessário.

Essa distinção é essencial:

```
On-chain:
    consenso global sobre cada transação confirmada.

Lightning:
    acordo local e atualizado entre participantes,
    respaldado pela possibilidade de execução on-chain.
```

O Bitcoin oferece a base comum que todos reconhecem. A Lightning permite que muitas interações ocorram acima dessa base sem exigir consenso global para cada pagamento individual.

---

### Reunindo as peças do laboratório

Podemos agora reconstruir todo o experimento realizado entre nossos nodes.

**1. Existem dois nodes independentes**

```
BLUECHIPMUNK
SLIMYARTIST
```

Cada um possui identidade, diretório e banco de dados próprios.

Podemos observá-los com:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet \
  getinfo
```

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet2 \
  getinfo
```

**2. Os nodes estabeleceram uma conexão P2P**

```
BLUECHIPMUNK <--------------------> SLIMYARTIST
```

Podemos observar a conexão com:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet \
  listpeers
```

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet2 \
  listpeers
```

Essa conexão não é, por si só, um canal.

**3. O BLUECHIPMUNK abriu um canal**

```
opener: BLUECHIPMUNK
capacidade: 100.000 sats
```

Para isso, foi criada a funding transaction:

```
911424853fcde27ee72c78dfc95e836677efc9dd2397738c7bee39777fb8e53f
```

**4. A funding transaction foi confirmada**

O canal recebeu o identificador:

```
314494x98x0
```

Sua estrutura aponta para:

```
bloco:      314494
transação:  98
output:     0
```

**5. O output de funding prendeu 100.000 sats**

```
Bitcoin Core
     |
     +-- funding output: 100.000 sats
```

Esse valor passou a ser a capacidade total do canal.

**6. O saldo começou concentrado no lado do opener**

```
BLUECHIPMUNK                         SLIMYARTIST
    100.000 sats                         0 sats
```

Na prática, reservas reduziam o valor integralmente utilizável.

**7. O SLIMYARTIST criou uma invoice de 10 sats**

```
invoice BOLT11
valor: 10 sats
destinatário: SLIMYARTIST
```

**8. O BLUECHIPMUNK pagou a invoice**

Como havia um canal direto, o pagamento utilizou uma rota com um único salto:

```
BLUECHIPMUNK ------ 10 sats ------> SLIMYARTIST
```

**9. O estado do canal foi atualizado**

No `SLIMYARTIST`, observamos:

```
to_us_msat: 10000
in_payments_fulfilled: 1
in_fulfilled_msat: 10000
```

Portanto:

```
10.000 msat = 10 sats
```

**10. A capacidade total permaneceu igual**

```
Antes:

100.000 + 0 = 100.000 sats

Depois:

99.990 + 10 = 100.000 sats
```

Não surgiu uma nova funding transaction. Não foi criado um novo canal. Não apareceu uma transação de pagamento na mempool. Apenas a distribuição do saldo foi atualizada.

---

### O que o Bitcoin Core sabe e o que o Core Lightning sabe

O Bitcoin Core não precisa conhecer o histórico de pagamentos Lightning entre os dois nodes.

Ele conhece:

```
a funding transaction foi confirmada;
ela criou um determinado output;
esse output ainda não foi gasto.
```

O Core Lightning conhece informações adicionais:

```
o output pertence a um canal;
quem é o peer;
qual foi o estado mais recente;
quanto do saldo está de cada lado;
quais pagamentos foram enviados ou recebidos;
quais condições devem ser respeitadas no fechamento.
```

Podemos representar essa separação assim:

```
Bitcoin Core
    |
    +-- bloco 314494
    +-- transação de funding
    +-- output 0
    +-- valor de 100.000 sats
    +-- status: não gasto

Core Lightning
    |
    +-- channel_id
    +-- peer
    +-- opener
    +-- saldo local
    +-- saldo remoto
    +-- liquidez de entrada
    +-- liquidez de saída
    +-- pagamentos
    +-- estado operacional
```

Isso explica por que a Lightning é uma segunda camada. Ela não altera o consenso do Bitcoin para incluir novos tipos de blocos ou uma tabela global de saldos Lightning. Ela mantém estados adicionais fora da blockchain, mas ancora sua validade econômica em transações Bitcoin.

---

### A arquitetura em uma única visão

Podemos agora representar o sistema completo do laboratório:

```
                     BITCOIN SIGNET

+-----------------------------------------------------+
| Bloco 314494                                        |
|                                                     |
| Funding transaction:                                |
| 911424853fcde27ee72c78dfc95e836677efc9dd2397738c7...|
|                                                     |
| Output 0: 100.000 sats                              |
| Estado: não gasto enquanto o canal estiver aberto   |
+-----------------------------------------------------+
                          |
                          | ancora
                          v

                  LIGHTNING NETWORK

+-----------------------+   +------------------------+
| BLUECHIPMUNK          |   | SLIMYARTIST            |
|                       |   |                        |
| id próprio            |   | id próprio             |
| porta 39735           |   | porta 39736            |
| banco de dados próprio|   | banco de dados próprio |
+-----------+-----------+   +------------+-----------+
						              |                                                      |
      +================ canal ==================+
            short_channel_id: 314494x98x0
              capacidade: 100.000 sats

              estado após o pagamento:

             BLUECHIPMUNK: ~99.990 sats
             SLIMYARTIST:       10 sats
```

Se o canal continuar aberto, novos pagamentos poderão alterar novamente a distribuição:

```
Estado 0:
100.000 / 0

Estado 1:
99.990 / 10

Estado 2:
99.500 / 500

Estado 3:
99.700 / 300
```

A blockchain continua vendo o mesmo funding output enquanto nenhuma transação de fechamento for publicada.

```
Blockchain:
    output de 100.000 sats

Lightning:
    sucessão de estados acordados
```

---

### O que aprendemos

A Lightning Network não é uma blockchain paralela e não cria um novo ativo. Ela é uma rede de nodes e canais que movimenta bitcoin por meio de estados off-chain ancorados na camada base.

Dois nodes podem estabelecer uma conexão P2P sem possuir um canal. A conexão permite a troca de mensagens; o canal exige que bitcoins sejam presos em uma funding transaction.

A capacidade do canal é determinada pelo valor colocado no seu output de funding. Essa capacidade permanece constante durante os pagamentos, enquanto o que muda é a distribuição do saldo entre os participantes.

```
capacidade do canal = saldo de um lado + saldo do outro
```

O saldo é direcional. Para enviar, um node precisa possuir saldo local e, portanto, liquidez de saída. Para receber, precisa existir saldo do lado remoto que possa ser deslocado até ele, formando liquidez de entrada.

Uma invoice BOLT11 descreve uma solicitação de pagamento. Ela permite que o pagador conheça as condições necessárias para realizar o envio.

Quando existe um canal direto, o pagamento pode alterar apenas esse canal. Quando não existe, o pagamento pode atravessar uma sequência de nodes intermediários, desde que todos os canais da rota possuam liquidez na direção necessária.

Os intermediários não dependem de confiança informal. O encaminhamento é realizado de forma condicionada pelas regras do protocolo.

Finalmente, a blockchain não registra cada atualização do canal, mas continua sendo a camada final de execução. Ela cria o canal, recebe sua transação de fechamento e resolve situações nas quais os participantes não cooperam.

---

### A pergunta que ainda falta responder

Construímos uma visão da arquitetura, mas deixamos deliberadamente um mecanismo escondido.

Dissemos que:

```
BLUECHIPMUNK e SLIMYARTIST
atualizaram a distribuição do canal
sem publicar uma nova transação.
```

Mas como essa atualização é representada? Como cada participante pode ter certeza de que receberá o saldo correto se o outro desaparecer?

Se os dois já haviam concordado com um estado anterior, o que impede um deles de publicar esse estado antigo depois que o saldo mudou? E como um node consegue fechar unilateralmente um canal sem pedir uma nova assinatura ao peer? Para responder, precisaremos olhar abaixo da abstração do saldo local e remoto.

Na próxima aula, estudaremos os canais de pagamento por dentro e veremos como **commitment transactions** representam os estados sucessivos do canal.

A partir delas, começaremos a entender como a Lightning permite atualizar pagamentos fora da blockchain sem transformar esses pagamentos em simples promessas de confiança.
