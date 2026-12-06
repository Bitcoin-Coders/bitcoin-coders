# O problema que Lightning resolve

Aula 1 - Curso Lightning para Desenvolvedores

Até aqui, o Bitcoin já nos ensinou uma coisa importante: ele não é apenas “dinheiro digital”. Ele é um sistema distribuído de liquidação, com regras de validação, escassez verificável, resistência à censura e uma camada base que qualquer node pode auditar por conta própria.

Isso dá ao Bitcoin propriedades muito fortes. Mas também impõe limites.

Se toda transferência de valor precisasse acontecer diretamente nessa camada base, o sistema rapidamente esbarraria em um problema prático: blocos são escassos, espaço em bloco é disputado, confirmações levam tempo e taxas variam de acordo com a demanda. Isso não significa que o Bitcoin “não funciona”. Significa que a camada base do Bitcoin foi desenhada para priorizar segurança, verificabilidade e descentralização, não para processar cada pagamento pequeno do mundo em tempo real.

É exatamente nesse ponto que a Lightning Network entra.

Nesta primeira aula, o objetivo não é explicar ainda como canais, HTLCs ou roteamento funcionam por dentro. Antes disso, precisamos construir a pergunta certa:

> por que a Lightning existe?
>

A resposta passa por entender o que a camada base do Bitcoin faz muito bem, quais são seus limites naturais e por que certos tipos de pagamento, especialmente pagamentos pequenos, frequentes e que exigem confirmação imediata, não se encaixam bem diretamente on-chain.

Ao longo da aula, vamos olhar para esse problema em duas frentes. Primeiro, do ponto de vista conceitual: throughput, taxas, mempool, tempo de confirmação e micropagamentos. Depois, do ponto de vista prático: vamos comparar a experiência de um pagamento on-chain com a de um pagamento Lightning, para que a diferença entre os dois mundos fique concreta desde já.

---

### A camada base do Bitcoin não foi feita para tudo

Quando alguém faz a primeira transação com Bitcoin, é fácil formar uma intuição simplificada demais do sistema.

A lógica parece ser esta: se eu consigo enviar bitcoin de um endereço para outro, então basta que todos façam isso o tempo todo. Um café, uma assinatura mensal, uma gorjeta, um pagamento entre aplicativos, uma compra em loja, um repasse entre serviços, tudo viraria simplesmente “mais uma transação no blockchain”.

Mas a camada base do Bitcoin não foi desenhada com essa ambição operacional. Ela foi desenhada para ser uma base de liquidação segura, auditável e difícil de alterar arbitrariamente. E isso muda completamente a forma como devemos pensar seu papel.

Uma transação on-chain não é apenas uma mensagem de pagamento. Ela precisa ser propagada pela rede, validada por nodes, competir por espaço escasso na mempool, entrar em um bloco produzido por um minerador e depois acumular confirmações. Tudo isso acontece dentro de um sistema em que milhares de participantes independentes precisam concordar sobre o mesmo estado.

Essa arquitetura tem um custo inevitável: a camada base não é um ambiente de pagamentos instantâneos e ilimitados. Ela é um ambiente de liquidação global com capacidade escassa e alto valor de segurança.

Em outras palavras: o Bitcoin base não foi desenhado para que cada café do mundo, cada compra de dois reais e cada pagamento entre máquinas vire uma transação gravada diretamente no blockchain.

Isso não é um defeito acidental. É uma consequência do que o sistema tenta preservar.

---

### Espaço em bloco é escasso por definição

Para entender por que pagamentos frequentes não escalam bem diretamente on-chain, o primeiro ponto é lembrar que blocos têm capacidade limitada.

O Bitcoin não produz um fluxo contínuo e infinito de espaço para transações. O que existe é um novo bloco, em média, a cada dez minutos, e esse bloco comporta apenas uma quantidade finita de dados. Hoje essa capacidade é medida em weight units, mas a ideia central continua a mesma: existe um teto de espaço disponível, e todas as transações da rede precisam disputar esse recurso.

Quando a demanda é baixa, essa disputa quase não incomoda. Há espaço sobrando, taxas tendem a ficar mais comportadas e a confirmação pode acontecer sem muito atrito.

Quando a demanda aumenta, a dinâmica muda. A mempool começa a encher, mineradores passam a priorizar as transações que pagam mais fee por unidade de peso, e o simples ato de “mandar um pagamento” deixa de ser uma operação trivial. Agora esse pagamento precisa vencer uma fila.

Isso significa que a capacidade de processamento da camada base não cresce automaticamente com o número de usuários. Se dez pessoas usam Bitcoin, funciona de um jeito. Se milhões de pessoas tentam usar a camada base para pagamentos frequentes, a disputa por espaço explode.

Esse é o primeiro ponto de ruptura da intuição.

A pergunta deixa de ser “o Bitcoin consegue registrar transações?” e passa a ser “quantas transações o sistema consegue acomodar diretamente no blockchain sem transformar cada pagamento em uma disputa por um recurso escasso?”.

---

### Throughput não é só “quantas transações por segundo”

É comum resumir esse problema dizendo que o Bitcoin tem baixo throughput (taxa de transferência). A ideia está certa, mas vale refinar o que isso significa.

Throughput é, em essência, a capacidade de um sistema processar operações ao longo do tempo. No contexto do Bitcoin, isso depende de fatores como:

- o tamanho efetivo dos blocos;
- o intervalo médio entre blocos;
- o peso e o formato das transações;
- a quantidade de usuários tentando usar a camada base ao mesmo tempo.

Se tentarmos traduzir isso em “transações por segundo”, já entramos em uma simplificação. Nem toda transação tem o mesmo tamanho. Uma transação com um input e duas saídas ocupa um espaço diferente de uma transação com múltiplos inputs, múltiplas saídas ou scripts mais complexos. Então o throughput real não é um número mágico fixo; ele depende do tipo de transação que está sendo produzido.

Mas a intuição principal é simples: a camada base do Bitcoin tem uma vazão deliberadamente limitada.

Isso é consequência direta das escolhas de design do protocolo. Se blocos fossem muito maiores ou surgissem rápido demais, o custo de rodar um node completo subiria, a propagação de blocos ficaria mais pesada, a sincronização do sistema se tornaria mais exigente e a descentralização poderia ser afetada. Aumentar brutalmente a capacidade da camada base não é uma alteração neutra. Você ganha de um lado e pressiona propriedades importantes do outro.

Por isso, quando dizemos que o Bitcoin não foi desenhado para que cada pagamento do mundo seja on-chain, não estamos falando de uma limitação “temporária” que será simplesmente removida por um patch qualquer. Estamos falando de um equilíbrio arquitetural.

A camada base não é estreita por acidente. Ela é conservadora porque precisa continuar auditável e replicável por qualquer participante que queira validar o sistema de forma soberana.

---

### O problema das taxas não aparece só quando a rede “está cara”

Mesmo quando alguém entende que blocos são escassos, ainda pode restar uma dúvida: tudo bem, mas isso só vira problema quando a rede está congestionada, certo? Não exatamente.

A taxa de uma transação on-chain não é um percentual do valor enviado. Ela é, em linhas gerais, um pagamento pelo espaço que aquela transação ocupa no bloco. Isso muda completamente a conta econômica de pagamentos pequenos.

Imagine duas transações com estrutura parecida. Uma envia o equivalente a R$ 50.000 e outra envia R$ 8. O espaço consumido por ambas pode ser semelhante. Se a pressão por espaço estiver alta, as duas terão de competir com uma taxa compatível com o mercado daquele momento. Só que, no caso do pagamento pequeno, a fee pode representar uma fração absurda do valor transferido.

É aqui que micropagamentos começam a entrar em conflito com a camada base.

Se eu quero pagar um café, uma matéria lida, alguns minutos de API, uma gorjeta, um conteúdo avulso ou qualquer valor muito pequeno, o custo de registrar esse pagamento diretamente na blockchain pode destruir a viabilidade econômica da operação. Não porque o Bitcoin “proíbe” pagamentos pequenos, mas porque o custo de liquidação final na camada base não combina com transações de baixo valor e alta frequência.

Esse ponto é importante porque a Lightning não nasce apenas para “deixar o Bitcoin mais rápido”. Ela nasce também para mudar a granularidade econômica do sistema de pagamentos.

On-chain, cada pagamento compete por um recurso global escasso: espaço em bloco. Off-chain, a proposta é outra: usar a segurança da base para ancorar relações de pagamento, mas sem exigir que cada pequena troca de valor vire uma nova transação gravada na blockchain.

---

### Esperar confirmação é ótimo para liquidação. Nem sempre é ótimo para pagar

Agora chegamos ao outro lado do problema: o tempo.

Uma transação Bitcoin não é considerada liquidada no momento em que você clica em “enviar”. Ela primeiro entra na mempool e, depois, precisa ser incluída em um bloco. Esse intervalo pode ser curto ou longo, dependendo da taxa oferecida e da competição na mempool. Depois disso, ainda existe a prática comum de esperar ao menos uma confirmação (ou mais, dependendo do contexto) para reduzir risco de reversão por reorg ou double spend.

Em vários cenários, isso é perfeitamente aceitável. Transferir um valor alto entre custodiantes, consolidar fundos, fazer uma liquidação mais importante, rebalancear reservas ou encerrar uma posição on-chain são operações em que esperar alguns minutos faz parte do jogo.

Mas esse modelo entra em atrito com pagamentos do dia a dia.

Se um pagamento precisa ser aceito na hora, a experiência muda completamente. Um caixa de cafeteria não quer lidar com “aguarde a confirmação do próximo bloco”. Um serviço digital que cobra centavos por uso não quer transformar cada chamada em uma espera de vários minutos. Uma integração entre máquinas não quer depender de janela de bloco para concluir uma cobrança.

É claro que existem contextos em que comerciantes aceitam transações zero-conf. Mas isso é uma decisão de risco operacional, não liquidação final. A transação ainda está na mempool, ainda pode sofrer substituição em certos cenários e ainda não foi consolidada em bloco.

Então o problema não é apenas “o Bitcoin demora dez minutos”. O problema é mais específico:

> a experiência de pagamentos frequentes e instantâneos não combina bem com um sistema em que a liquidação final depende de competir por espaço em bloco e esperar confirmação.
>

Esse é o tipo de atrito que a Lightning tenta remover.

---

### O Bitcoin base é um excelente sistema de liquidação. Isso não o torna um mau sistema

Vale fazer uma pausa aqui porque existe uma tentação comum: interpretar esses limites como se fossem um fracasso do Bitcoin. Não são.

A camada base do Bitcoin faz exatamente o tipo de trabalho para o qual ela foi construída. Ela fornece um registro compartilhado, verificável e extremamente difícil de falsificar, com um modelo monetário previsível e um processo de validação que qualquer participante pode reproduzir localmente. Isso é um feito enorme.

O ponto é outro: uma base de liquidação global e um sistema de pagamentos instantâneos para o dia a dia não precisam ser a mesma camada. Aliás, em sistemas monetários complexos, raramente são.

A intuição correta aqui é pensar o Bitcoin base como o chão de segurança e liquidação do sistema. A pergunta então deixa de ser “como forçar tudo a caber on-chain?” e passa a ser “como construir uma camada de pagamentos acima disso, que preserve a segurança da base sem exigir que cada interação toque a blockchain?”.

É essa mudança de pergunta que abre espaço para a Lightning.

---

### Lightning começa como uma mudança de estratégia

A forma mais simples de apresentar a Lightning nesta aula é a seguinte:

em vez de registrar cada pagamento individual diretamente na blockchain, duas partes podem travar uma relação financeira ancorada no Bitcoin e atualizar o saldo entre elas fora da cadeia, de forma rápida e barata. A blockchain continua existindo como camada de segurança e liquidação final, mas o fluxo cotidiano de pagamentos deixa de depender de um novo bloco para cada transferência.

Ainda não precisamos entrar nos detalhes de como isso é feito. Isso fica para as próximas aulas. Por enquanto, o importante é entender a mudança de estratégia.

No modelo puramente on-chain, cada pagamento consome um pedaço do recurso mais caro do sistema: espaço em bloco.

No modelo Lightning, a ideia é usar transações on-chain apenas quando faz sentido abrir, fechar ou resolver estados, enquanto o dia a dia dos pagamentos acontece fora da cadeia, com liquidação prática quase instantânea entre os participantes da rede.

Isso muda duas coisas ao mesmo tempo:

1. o custo marginal de pagamentos pequenos cai drasticamente;
2. o tempo de experiência do pagamento deixa de depender da espera por confirmação em bloco.

Essa é a promessa operacional da Lightning. E é por isso que ela é tão importante para casos de uso que envolvem pagamentos pequenos, frequentes e imediatos.

Mas antes de falar da solução com mais detalhes, vale tornar o problema concreto olhando o sistema funcionar.

---

### Comparando os dois mundos na prática

Até aqui, falamos da camada base como um ambiente de liquidação com espaço escasso, taxas variáveis e confirmação em bloco. Agora vamos materializar isso com um laboratório simples.

A ideia desta prática não é ainda ensinar Lightning em profundidade. O objetivo é colocar lado a lado duas experiências diferentes de pagamento:

- um pagamento on-chain, que entra na mempool e depende de confirmação;
- um pagamento Lightning, que pode ser concluído praticamente na hora.

Se você já fez os cursos anteriores, pode enxergar esta prática como uma ponte entre o universo do `bitcoin-cli` e o laboratório Lightning que vamos construir ao longo do curso.

---

### Experimento 1 — Um pagamento on-chain de verdade

Vamos começar pelo caminho tradicional: uma transação Bitcoin na camada base.

Para este experimento, vamos assumir que você tem um ambiente de laboratório com um Bitcoin Core em `regtest` ou `signet`, uma wallet carregada e saldo disponível. A lógica do experimento é a mesma nos dois casos, mas em `regtest` temos controle total sobre o momento da confirmação.

**1) Gerando um endereço de destino**

No node ou wallet que vai receber os fundos, geramos um endereço:

```bash
bitcoin-cli -datadir="." getnewaddress
```

Exemplo de retorno:

```bash
tb1qmxsz9nngkrs45ht329kec5h7g4hecylxm8axhl
```

Agora, no lado pagador, enviamos uma pequena quantia para esse endereço.

**2) Criando o pagamento**

```bash
bitcoin-cli -datadir="." sendtoaddress tb1qmxsz9nngkrs45ht329kec5h7g4hecylxm8axhl 0.001
49e9848e2a79a03d440c00728edaa312e743a28279309e456c96398f19496153
```

O comando retorna o `txid` da transação. Nesse momento, muita gente tende a pensar: “pronto, o pagamento aconteceu”.

Mas, do ponto de vista do protocolo, o que aconteceu até agora foi outra coisa: criamos uma transação válida e a entregamos à rede. Ela ainda precisa entrar no fluxo de propagação, ser aceita na mempool e, depois, ser minerada.

**3) Observando a mempool**

Podemos consultar a mempool imediatamente:

```bash
bitcoin-cli -datadir="." getrawmempool
```

Algo como:

```json
[
  "49e9848e2a79a03d440c00728edaa312e743a28279309e456c96398f19496153",
  ...
  "3d2aee68921a481f88e73ed419e5a1b7f0ff53a9e32f4833bd6ffdd5b197c35c",
  "ac44afd293469d97b77fc4714e0bdbe057712ba2400fabaa987e154d2151013d"
]
```

A transação já existe para o sistema, mas ainda não foi confirmada. Ela está “na fila”.

Se quisermos inspecioná-la melhor:

```bash
bitcoin-cli -datadir="." getmempoolentry 49e9848e2a79a03d440c00728edaa312e743a28279309e456c96398f19496153
```

A saída mostra informações como taxa, peso e ancestralidade na mempool. Em um ambiente de laboratório, talvez a fila esteja vazia e nada pareça dramático. Mas a mecânica é a mesma da mainnet: enquanto a transação não entra em um bloco, ela continua em estado pendente.

**4) Verificando a transação na wallet receptora**

No lado recebedor, já é possível ver a transação chegando, muitas vezes com zero confirmações. Dependendo da wallet ou da forma de consulta, ela aparecerá como “unconfirmed”.

Se usarmos:

```bash
bitcoin-cli -datadir="." listtransactions
```

podemos ver algo do tipo:

```json
[
...
  {
    "address": "tb1qmxsz9nngkrs45ht329kec5h7g4hecylxm8axhl",
    "parent_descs": [
      "wpkh(tpubD6NzVbkrYhZ4XADCXgGJ9rQ9YVc68BrmKNuBQpqw6peyXNnG8u8gdGCb3JsNyNPJppSphx7DojNG2YkAPzSLebPfkW66iQrGVFghYaK3HRY/84h/1h/0h/0/*)#msw9qyju"
    ],
    "category": "receive",
    "amount": 0.00100000,
    "label": "",
    "vout": 0,
    "abandoned": false,
    "confirmations": 0,
    "trusted": true,
    "txid": "49e9848e2a79a03d440c00728edaa312e743a28279309e456c96398f19496153",
    "wtxid": "adf32adea6aa07c388c5a565610cde0beb054834611d0ed73ab284a8ddd90e97",
    "walletconflicts": [
    ],
    "mempoolconflicts": [
    ],
    "time": 1784832942,
    "timereceived": 1784832942,
    "bip125-replaceable": "yes"
  },
  {
    "address": "tb1qmxsz9nngkrs45ht329kec5h7g4hecylxm8axhl",
    "category": "send",
    "amount": -0.00100000,
    "label": "",
    "vout": 0,
    "fee": -0.00002080,
    "confirmations": 0,
    "trusted": true,
    "txid": "49e9848e2a79a03d440c00728edaa312e743a28279309e456c96398f19496153",
    "wtxid": "adf32adea6aa07c388c5a565610cde0beb054834611d0ed73ab284a8ddd90e97",
    "walletconflicts": [
    ],
    "mempoolconflicts": [
    ],
    "time": 1784832942,
    "timereceived": 1784832942,
    "bip125-replaceable": "yes",
    "abandoned": false
  }
]

```

O pagamento foi percebido. Mas ainda não foi liquidado on-chain.

**5) Aguardando a confirmação**

Como estamos usando a Signet, não podemos simplesmente gerar um bloco sob demanda. A transação precisa aguardar até ser incluída em um dos próximos blocos da rede.

Podemos acompanhar seu estado consultando diretamente a wallet:

```bash
bitcoin-cli -datadir="." gettransaction 49e9848e2a79a03d440c00728edaa312e743a28279309e456c96398f19496153
```

Enquanto a transação ainda estiver na mempool, o resultado continuará indicando:

```json
{
  "confirmations": 0
}
```

Também podemos verificar se ela continua presente na mempool:

```bash
bitcoin-cli -datadir="." getmempoolentry 49e9848e2a79a03d440c00728edaa312e743a28279309e456c96398f19496153
```

Se o comando retornar os dados da transação, ela ainda está aguardando confirmação.

Depois que um novo bloco da Signet for encontrado e a transação for incluída, podemos executar novamente:

```bash
bitcoin-cli -datadir="." gettransaction 49e9848e2a79a03d440c00728edaa312e743a28279309e456c96398f19496153
```

Agora o campo `confirmations` deverá apresentar um valor maior que zero:

```json
{
  "confirmations": 1
}
```

Também podemos consultar novamente a mempool:

```bash
bitcoin-cli -datadir="." getrawmempool
```

O `txid` da transação não deve mais aparecer na lista. Ela deixou de ser uma transação pendente e passou a fazer parte de um bloco.

Pronto: o pagamento agora está efetivamente ancorado na blockchain.

O tempo necessário para isso pode variar. Mesmo na Signet, não sabemos exatamente quando o próximo bloco será produzido nem se nossa transação entrará nele. Essa espera faz parte do funcionamento de uma rede baseada em blocos.

---

**O que esse experimento mostrou de verdade**

O ponto central não é que tenha sido difícil enviar bitcoin. O ponto é observar que enviar a transação e confirmá-la são acontecimentos diferentes.

Ao executar o `sendtoaddress`, criamos e transmitimos uma transação válida. A wallet receptora conseguiu percebê-la quase imediatamente, mas ela ainda estava com zero confirmações. Durante esse período, a transação permanecia na mempool, aguardando espaço em um bloco.

O fluxo que observamos foi:

1. a transação foi criada e transmitida;
2. os nodes a validaram e a armazenaram na mempool;
3. a wallet receptora identificou o pagamento ainda não confirmado;
4. a transação aguardou a produção de um novo bloco;
5. depois de incluída, passou a ter uma confirmação e deixou a mempool.

O uso da Signet torna esse comportamento mais próximo do que acontece em uma rede pública. Diferentemente do `regtest`, não controlamos o relógio da blockchain. Não podemos decidir que um novo bloco seja produzido imediatamente apenas porque queremos concluir o experimento.

A transação fica submetida ao ritmo da rede.

Na mainnet, há ainda uma variável adicional: a competição por espaço em bloco. Uma transação com uma taxa muito baixa pode esperar vários blocos, enquanto outras que pagam taxas maiores são confirmadas antes. A chegada do próximo bloco, portanto, não garante por si só que determinada transação será incluída.

Isso revela uma distinção importante.

O recebedor pode enxergar uma transação com zero confirmações e considerar que um pagamento foi anunciado ou detectado. Mas a liquidação on-chain depende de sua inclusão em um bloco. Dependendo do valor e do risco envolvido, pode ser necessário esperar uma ou mais confirmações antes de tratar o pagamento como definitivo.

Um pagamento on-chain, portanto, não é apenas uma mensagem enviada entre duas wallets. Ele disputa espaço em um recurso global, precisa ser incorporado ao histórico compartilhado da rede e depende do processo de consenso para acumular confirmações.

Para transferências importantes, essa espera pode ser perfeitamente aceitável. É justamente a camada base executando seu papel de liquidação segura.

Para um café, uma gorjeta, o desbloqueio de um conteúdo ou uma cobrança de poucos satoshis por uma requisição de API, a experiência começa a parecer pesada demais. O pagamento pode ter sido percebido em segundos, mas sua confirmação continua dependendo de um bloco que nenhuma das partes controla.

---

### Experimento 2 — Um pagamento, agora pela Lightning

Agora vamos olhar para a experiência do outro lado.

Nesta primeira aula, não vamos montar toda a infraestrutura Lightning desde o início. A criação dos nodes, a conexão entre peers, a abertura de canais e a distribuição de liquidez serão estudadas nas próximas aulas.

Por enquanto, vamos partir de um laboratório já preparado. Temos dois nodes Core Lightning rodando na Signet:

- `BLUECHIPMUNK`: será o pagador;
- `SLIMYARTIST`: será o recebedor.

Os dois estão conectados diretamente e possuem um canal privado de 100.000 satoshis entre eles. O canal já recebeu a confirmação necessária na blockchain e está pronto para uso.

Podemos verificar isso no node recebedor com:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet2 \
  listpeerchannels
```

Entre as informações retornadas, encontramos:

```json
{
  "state": "CHANNELD_NORMAL",
  "total_msat": 100000000,
  "to_us_msat": 0,
  "receivable_msat": 94709000,
  "status": [
    "CHANNELD_NORMAL:Channel ready for use."
  ]
}
```

O estado `CHANNELD_NORMAL` indica que o canal pode transportar pagamentos.

O campo `total_msat` mostra a capacidade total do canal:

```
100000000 msat = 100.000 satoshis
```

Como o canal foi aberto pelo outro node, o recebedor ainda não possui saldo do seu lado:

```json
"to_us_msat": 0
```

Mesmo assim, ele possui capacidade de entrada suficiente para receber aproximadamente 94.709 satoshis:

```json
"receivable_msat": 94709000
```

Agora podemos realizar o pagamento.

**1) O recebedor cria uma invoice**

No node `SLIMYARTIST`, executamos:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet2 \
  invoice 10000 aula1-demo "Pagamento de teste"
```

O valor solicitado é informado em millisatoshis:

```
10000 msat = 10 satoshis
```

O comando retorna:

```json
{
  "payment_hash": "bef6434435ab0a350e57d376f4b2f75ee4bfb6e7daf421f18433599fe31ff27c",
  "expires_at": 1785458029,
  "bolt11": "lntbs100n1p4x9vhdsp5eps3xnhj28vvx5srl5mfkvk0zwp032agkw4h9607ff2y60zvcurspp5hmmyx3p44v9r2rjh6dm0fvhhtmjtldh8mt6zruvyxdvelccl7f7qdqa2pskwctdv4h8gmeqv3jjqar9wd6x2xqyjw5qcqp29qxpqysgq7dcc59rmk9ppq5m3k6sulsw744y9dkzhypwjs05r9e6nz5yw6pvpn49f6u7fqt7an25lefxhvxa6xpxach90kjtffvljy2h9u99l8dsqew0l6t",
  "payment_secret": "c861134ef251d8c35203fd369b32cf1382f8aba8b3ab72e9fe4a544d3c4cc707",
  "created_index": 1
}
```

O campo `bolt11` contém a invoice que deve ser entregue ao pagador.

Ela não é uma transação Bitcoin. Não possui um `txid`, não está na mempool e não aguarda inclusão em bloco. É uma solicitação de pagamento criada dentro da Lightning Network.

Antes do pagamento, podemos consultar seu estado:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet2 \
  listinvoices aula1-demo
```

Nesse momento, a invoice aparece como não paga:

```json
{
  "label": "aula1-demo",
  "amount_msat": 10000,
  "status": "unpaid",
  "description": "Pagamento de teste"
}
```

**2) O pagador paga a invoice**

No node `BLUECHIPMUNK`, executamos:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet \
  xpay "lntbs100n1p4x9vhdsp5eps3xnhj28vvx5srl5mfkvk0zwp032agkw4h9607ff2y60zvcurspp5hmmyx3p44v9r2rjh6dm0fvhhtmjtldh8mt6zruvyxdvelccl7f7qdqa2pskwctdv4h8gmeqv3jjqar9wd6x2xqyjw5qcqp29qxpqysgq7dcc59rmk9ppq5m3k6sulsw744y9dkzhypwjs05r9e6nz5yw6pvpn49f6u7fqt7an25lefxhvxa6xpxach90kjtffvljy2h9u99l8dsqew0l6t"
```

O pagamento é concluído imediatamente:

```
->039517cf659e973bbbe7278c9fa61f81d3c0f59eed4eb617add44097953460acf0:
Success: preimage=17e6eaca91a1611dd180558c19292b94155fdfce0a4211bf7bc876b72753b3cb
```

E o comando retorna:

```json
{
  "payment_preimage": "17e6eaca91a1611dd180558c19292b94155fdfce0a4211bf7bc876b72753b3cb",
  "amount_msat": 10000,
  "amount_sent_msat": 10000,
  "failed_parts": 0,
  "successful_parts": 1
}
```

O campo `amount_msat` mostra que foram pagos 10.000 millisatoshis.

O campo `amount_sent_msat` também mostra 10.000 millisatoshis. Como os nodes estavam conectados diretamente por um canal, não houve taxa adicional de roteamento.

O pagamento foi realizado em uma única parte:

```json
"successful_parts": 1
```

E nenhuma tentativa falhou:

```json
"failed_parts": 0
```

O `payment_preimage` funciona como a prova criptográfica de que o pagamento foi concluído. Ele está relacionado ao `payment_hash` presente na invoice e só é revelado quando o recebedor aceita o pagamento.

O mais importante, porém, é observar o que não aconteceu. Não foi criada uma nova transação Bitcoin. Nenhum novo `txid` foi produzido. Nada entrou na mempool. Não foi necessário aguardar a produção de outro bloco da Signet.

**3) O recebedor confirma o pagamento**

No node `SLIMYARTIST`, consultamos novamente a invoice:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet2 \
  listinvoices aula1-demo
```

Agora ela aparece como paga:

```json
{
  "invoices": [
    {
      "label": "aula1-demo",
      "payment_hash": "bef6434435ab0a350e57d376f4b2f75ee4bfb6e7daf421f18433599fe31ff27c",
      "amount_msat": 10000,
      "status": "paid",
      "pay_index": 1,
      "amount_received_msat": 10000,
      "paid_at": 1784853472,
      "payment_preimage": "17e6eaca91a1611dd180558c19292b94155fdfce0a4211bf7bc876b72753b3cb",
      "description": "Pagamento de teste"
    }
  ]
}
```

A principal mudança está no campo:

```json
"status": "paid"
```

O node também confirma o valor recebido:

```json
"amount_received_msat": 10000
```

A invoice deixou de ser uma solicitação pendente e passou a representar um pagamento concluído.

**4) Observando a mudança no canal**

Podemos verificar novamente o estado do canal no node recebedor:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet2 \
  listpeerchannels
```

Antes do pagamento, o saldo do recebedor era:

```json
"to_us_msat": 0
```

Depois do pagamento, passou a ser:

```json
"to_us_msat": 10000
```

Ou seja, o node recebedor agora possui 10 satoshis do seu lado do canal. Os contadores do canal também registram o pagamento:

```json
{
  "in_payments_offered": 1,
  "in_offered_msat": 10000,
  "in_payments_fulfilled": 1,
  "in_fulfilled_msat": 10000
}
```

Um pagamento foi oferecido e um pagamento foi concluído. O valor total recebido foi de 10.000 millisatoshis.

A capacidade de recebimento também mudou:

```json
"receivable_msat": 94684000
```

Antes, ela era de 94.709.000 millisatoshis. Depois do pagamento, diminuiu porque uma pequena parte do saldo foi transferida para o lado do recebedor.

O valor não caiu exatamente apenas 10.000 millisatoshis porque os limites exibidos pelo canal também consideram reservas, taxas de compromisso e outras restrições operacionais. Esses detalhes serão estudados mais adiante.

Por enquanto, basta observar o movimento principal:

```
Antes do pagamento

BLUECHIPMUNK                      SLIMYARTIST
~100.000 sats  ─── canal ───>     0 sats
```

Depois do pagamento:

```
BLUECHIPMUNK                      SLIMYARTIST
~99.990 sats   ─── canal ───>     10 sats
```

O bitcoin não foi criado nem destruído. O que mudou foi a distribuição do saldo dentro do canal.

---

**O que esse experimento mostrou de verdade**

No experimento on-chain, a transação foi criada, transmitida e armazenada na mempool. O recebedor conseguiu enxergá-la rapidamente, mas a liquidação ainda dependia da inclusão em um bloco.

O fluxo foi:

1. criação da transação;
2. propagação pela rede;
3. entrada na mempool;
4. espera por um bloco;
5. confirmação on-chain.

No experimento Lightning, o fluxo foi diferente:

1. o recebedor criou uma invoice;
2. o pagador enviou 10 satoshis;
3. o pagamento foi concluído pelo canal já existente;
4. a invoice mudou para o estado `paid`;
5. o saldo interno do canal foi atualizado.

Não foi necessário registrar esse pagamento individual na blockchain.

A transação on-chain já havia acontecido antes, quando o canal foi aberto. Essa abertura exigiu uma transação de funding e precisou aguardar confirmação na Signet. O canal só ficou disponível depois de alcançar o estado:

```
CHANNELD_NORMAL
```

A Lightning, portanto, não elimina a camada base. Ela utiliza a camada base para criar uma estrutura dentro da qual muitos pagamentos podem acontecer.

Podemos representar o processo completo assim:

```
Transação on-chain para abrir o canal
                |
                v
      canal Lightning disponível
                |
                +--> pagamento de 10 sats
                +--> outro pagamento
                +--> outro pagamento
                +--> muitos outros pagamentos
                |
                v
eventual transação on-chain de fechamento
```

A diferença está justamente no espaço entre a abertura e o fechamento.

Cada pagamento feito nesse intervalo não precisa disputar espaço em bloco individualmente. Ele pode ser concluído pela atualização do estado do canal.

No pagamento on-chain, a conclusão dependia do ritmo da blockchain.

No pagamento Lightning, a conclusão dependeu da comunicação entre os nodes e da existência de liquidez no canal. Como essas condições estavam disponíveis, o pagamento aconteceu praticamente no mesmo instante em que o comando foi executado.

Para uma transferência importante que precisa ser registrada diretamente na camada base, esperar confirmações pode ser apropriado.

Para uma gorjeta de 10 satoshis, uma cobrança por requisição de API, uma compra rápida ou uma sequência de pagamentos frequentes, criar uma nova transação on-chain a cada operação seria caro e lento demais.

É nesse contraste que o problema resolvido pela Lightning deixa de ser apenas uma ideia abstrata e passa a ser visível no funcionamento do sistema.

---

### Comparando os dois mundos com mais cuidado

A esta altura, é tentador resumir tudo assim:

- on-chain é lento;
- Lightning é rápida.

Mas essa frase, embora tenha um fundo de verdade, ainda é superficial demais. A diferença real entre os dois mundos é mais interessante.

**1) O recurso escasso é diferente**

No pagamento on-chain, cada transferência disputa espaço em bloco. Isso significa que o custo e o tempo do pagamento dependem de um recurso global escasso e compartilhado por toda a rede.

No pagamento Lightning, a maior parte do fluxo acontece fora da cadeia. O blockchain continua sendo a base de segurança, mas não é acionado a cada pagamento. O recurso escasso deixa de ser “um lugar no próximo bloco” e passa a ser, entre outras coisas, liquidez e conectividade na rede de canais.

Ou seja: Lightning não elimina restrições. Ela troca o tipo de restrição.

**2) O tempo do pagamento muda de natureza**

No on-chain, a noção de “pagamento concluído” está ligada à confirmação em bloco.

Na Lightning, o pagamento pode ser aceito e concluído operacionalmente em segundos ou menos, porque a atualização de saldo acontece dentro da segunda camada.

Isso muda completamente os casos de uso possíveis.

**3) O custo marginal do micropagamento muda**

No on-chain, pagar centavos pode ser economicamente absurdo em muitos momentos, porque a fee da transação não escala de forma amigável com o valor do pagamento.

Na Lightning, pagamentos muito pequenos passam a fazer sentido. Isso abre espaço para modelos que simplesmente não funcionam bem na camada base: gorjetas pequenas, cobrança por evento, APIs pagas por requisição, conteúdo destravado por centavos, streaming de pagamentos e assim por diante.

**4) A camada base continua sendo a âncora de segurança**

Talvez esse seja o ponto mais importante de todos: Lightning não substitui o Bitcoin base. Ela depende dele.

A camada base continua sendo o ambiente de liquidação final, o lugar onde canais podem ser abertos e fechados, onde disputas podem ser resolvidas e onde a segurança última do sistema continua ancorada. A Lightning não existe “ao lado” do Bitcoin como um sistema independente; ela existe sobre ele.

Por isso, pensar Lightning corretamente exige abandonar duas caricaturas:

- a caricatura de que “o Bitcoin falhou e precisou ser consertado”;
- a caricatura de que “Lightning é só um jeito de esconder pagamentos fora da blockchain”.

Nenhuma das duas descreve bem o que está acontecendo. O que existe é uma separação de funções entre camadas.

A camada base continua sendo o livro-razão duro, escasso e altamente seguro. A Lightning tenta ser a camada de pagamentos rápidos construída em cima dessa fundação.

---

### Então por que não “deixar o Bitcoin mais rápido” e pronto?

Essa pergunta aparece cedo ou tarde, e vale responder desde já.

Se o problema é throughput, taxa e tempo de confirmação, por que não resolver isso diretamente no protocolo base? Por que não aumentar blocos indefinidamente, reduzir agressivamente o intervalo entre blocos ou transformar a camada base em um sistema otimizado para pagamentos instantâneos?

Porque isso mudaria o tipo de sistema que o Bitcoin é.

A camada base do Bitcoin não precisa apenas “funcionar”. Ela precisa continuar sendo verificável por participantes independentes, propagável em uma rede aberta e sustentável em termos de custo operacional para quem roda um node. Quando aumentamos a pressão de throughput diretamente na base, mexemos em trade-offs sensíveis: largura de banda, armazenamento, custo de validação, propagação de blocos, centralização de infraestrutura e assim por diante.

Isso não quer dizer que melhorias de camada base sejam inúteis. Muito pelo contrário: SegWit, Taproot, melhorias de relay, compressão, políticas mais eficientes e outros avanços são extremamente importantes.

Mas existe uma diferença entre melhorar a base e tentar transformá-la em uma camada universal de micropagamentos instantâneos.

A estratégia do Bitcoin, historicamente, foi outra: preservar uma base conservadora e construir camadas complementares acima dela.

A Lightning é a expressão mais importante dessa estratégia para pagamentos.

---

### A imagem mental correta para levar desta aula

Não é que o Bitcoin “precisou de um remendo” porque a blockchain era lenta. Também não é que Lightning seja apenas uma wallet mais moderna, uma UX melhorada ou um modo alternativo de copiar o mesmo pagamento.

A forma mais útil de pensar é esta:

- a camada base do Bitcoin é escassa, lenta de propósito e extremamente valiosa como ambiente de liquidação e segurança;
- pagamentos pequenos, frequentes e instantâneos entram em atrito com esse modelo se forem feitos diretamente on-chain;
- a Lightning surge como uma segunda camada para deslocar esse fluxo de pagamentos para fora da blockchain, sem abrir mão da segurança ancorada no Bitcoin.

Quando colocamos isso em termos operacionais, o contraste fica claro:

**On-chain**

- cada pagamento é uma transação na blockchain;
- depende de mempool, fee e bloco;
- serve muito bem para liquidação final e movimentações mais importantes;
- não escala bem para pagamentos pequenos e frequentes.

**Lightning**

- pagamentos podem acontecer sem uma nova transação on-chain a cada envio;
- a experiência é praticamente instantânea;
- o custo marginal de pagamentos pequenos cai muito;
- a camada base continua por baixo, como garantia final do sistema.

Essa é a base conceitual que precisamos antes de seguir se aprofundando na rede Lightning.

---

### Fechando a aula

Nesta primeira aula, nosso foco não foi aprender comandos Lightning em profundidade nem montar toda a arquitetura da rede. O objetivo foi anterior a isso: entender o problema.

Vimos que a camada base do Bitcoin é um sistema de liquidação extremamente forte, mas que carrega limites naturais. Blocos são escassos, espaço em bloco é disputado, taxas variam conforme a demanda e a confirmação em blockchain não foi desenhada para a experiência de pagamentos instantâneos do dia a dia. Isso pesa especialmente quando falamos de micropagamentos.

Também vimos que a resposta do ecossistema não foi “acelerar o Bitcoin a qualquer custo”, e sim preservar a base como camada de segurança e construir uma segunda camada de pagamentos acima dela.

Na prática, a comparação entre os dois experimentos deixou isso visível:

- no pagamento on-chain, o fluxo passou por mempool e confirmação;
- no pagamento Lightning, o pagamento foi concluído quase imediatamente, sem depender de uma nova transação em bloco naquele instante.

Essa diferença de experiência é justamente o sinal de que estamos lidando com duas camadas com papéis distintos.

A partir daqui, a pergunta natural deixa de ser “por que Lightning existe?” e passa a ser:

> como ela consegue fazer isso sem abandonar a segurança do Bitcoin?
>

Essa é a ponte para a próxima aula.

Na Aula 2, vamos abrir a arquitetura da Lightning e entender as peças fundamentais que tornam esse modelo possível: nodes Lightning, canais de pagamento, liquidez, invoices e a ideia de manter saldo fora da blockchain sem perder a capacidade de recorrer à camada base quando necessário.


Escrito por:  

Rafael Santos
