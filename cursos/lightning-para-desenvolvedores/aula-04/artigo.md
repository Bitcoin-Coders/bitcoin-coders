# Estado dos canais

Aula 4 - Curso Lightning para Desenvolvedores

Na aula anterior, construímos uma abstração simples para entender um canal Lightning:

```
capacidade fixa
+
distribuição variável
```

O canal entre os nodes BLUECHIPMUNK e SLIMYARTIST foi aberto com uma capacidade de 100.000 sats.

Inicialmente, toda essa capacidade estava do lado do BLUECHIPMUNK:

```
Estado 0

BLUECHIPMUNK: 100.000 sats
SLIMYARTIST:        0 sats
```

Depois de um pagamento de 10 sats, a distribuição passou a ser:

```
Estado 1

BLUECHIPMUNK: 99.990 sats
SLIMYARTIST:       10 sats
```

A capacidade total do canal continuou sendo 100.000 sats. O que mudou foi apenas a forma como esse valor estava distribuído entre os dois participantes.

Essa explicação é útil, mas ainda deixa uma pergunta importante: **onde essa distribuição fica registrada?**

A blockchain contém o output de funding de 100.000 sats. Entretanto, esse output não muda depois de cada pagamento. Ele também não passa a mostrar automaticamente que 99.990 sats pertencem a um participante e 10 sats pertencem ao outro.

Para entender como o canal funciona por dentro, precisamos observar a diferença entre o output que existe na blockchain e os estados que os participantes mantêm fora dela.

### O que existe na blockchain

O canal foi criado por meio de uma funding transaction. Essa transação produziu um output de 100.000 sats, associado ao canal entre os dois nodes.

Podemos representar esse resultado assim:

```
Funding transaction
        |
        +-- funding output: 100.000 sats
```

Enquanto o canal permanece aberto, esse output continua sem ser gasto.

Do ponto de vista da blockchain, existe apenas um output com determinado valor e determinadas condições de gasto. A blockchain não mantém uma coluna para o saldo do BLUECHIPMUNK e outra para o saldo do SLIMYARTIST.

Ela não enxerga diretamente isto:

```
BLUECHIPMUNK: 99.990 sats
SLIMYARTIST:       10 sats
```

Ela enxerga apenas isto:

```
Funding output: 100.000 sats
```

A divisão interna do canal é mantida pelos participantes por meio do protocolo Lightning.

### Um output sob controle compartilhado

O funding output não pode ser gasto livremente por apenas um dos participantes.

Ele é criado de forma que o controle sobre os fundos seja compartilhado. Em uma descrição simplificada, os dois participantes precisam colaborar para construir os gastos válidos relacionados ao canal.

Isso não significa, porém, que os dois precisarão estar online e cooperar no momento exato em que o canal for encerrado.

Uma das propriedades importantes da Lightning é que cada participante mantém uma transação previamente assinada que pode ser publicada unilateralmente.

Assim, caso o outro lado desapareça, fique offline ou se recuse a cooperar, os fundos não permanecem presos para sempre. Essa transação é chamada de **commitment transaction**.

### A commitment transaction

Uma commitment transaction é uma transação Bitcoin que gasta o funding output e distribui os fundos de acordo com um estado específico do canal.

Para o estado após o pagamento de 10 sats, podemos construir o seguinte modelo conceitual:

```
Funding output: 100.000 sats
        |
        +-- 99.990 sats associados ao BLUECHIPMUNK
        |
        +--     10 sats associados ao SLIMYARTIST
```

Essa transação representa o compromisso atual entre os participantes.

Em outras palavras, os dois lados concordam que, se o canal fosse encerrado naquele momento, a distribuição econômica deveria ser de 99.990 sats para o BLUECHIPMUNK e 10 sats para o SLIMYARTIST.

É importante perceber que essa transação não é criada apenas quando alguém decide fechar o canal.

Commitment transactions fazem parte do funcionamento normal do protocolo. Elas são construídas e atualizadas à medida que o estado do canal muda.

O que normalmente não acontece é a publicação dessas transações depois de cada pagamento. Elas permanecem fora da blockchain, prontas para serem utilizadas caso seja necessário encerrar o canal unilateralmente.

### O pagamento não altera a funding transaction

Quando o BLUECHIPMUNK enviou 10 sats ao SLIMYARTIST, a funding transaction não foi modificada. Isso nem sequer seria possível: uma transação já confirmada na blockchain é imutável.

O funding output também não foi parcialmente gasto e recriado com novos valores. Ele continuou sendo o mesmo output de 100.000 sats.

O que mudou foi a forma como os participantes concordam em gastá-lo. Antes do pagamento, o compromisso representava:

```
BLUECHIPMUNK: 100.000 sats
SLIMYARTIST:        0 sats
```

Depois do pagamento, um novo compromisso passou a representar:

```
BLUECHIPMUNK: 99.990 sats
SLIMYARTIST:      10 sats
```

Podemos visualizar essa relação assim:

```
Funding output: 100.000 sats
        |
        +-- Estado 0
        |     100.000 / 0
        |
        +-- Estado 1
              99.990 / 10
```

Esses estados não são outputs separados existentes simultaneamente na blockchain. Eles são versões sucessivas de como o mesmo funding output poderia ser gasto. O Estado 1 substitui o Estado 0 como estado atual do canal.

### Cada participante possui sua própria commitment transaction

Até aqui, poderíamos imaginar que os participantes mantêm uma única transação compartilhada e idêntica. Não é isso que acontece. Cada participante possui sua própria commitment transaction.

Para o estado de 99.990 sats e 10 sats, podemos representar a situação assim:

```
Funding output: 100.000 sats
        |
        +-- compromisso do BLUECHIPMUNK
        |       99.990 para BLUECHIPMUNK
        |       10 para SLIMYARTIST
        |
        +-- compromisso do SLIMYARTIST
                99.990 para BLUECHIPMUNK
                10 para SLIMYARTIST
```

As duas transações representam a mesma distribuição econômica. Nos dois casos, o resultado final deve atribuir 99.990 sats ao BLUECHIPMUNK e 10 sats ao SLIMYARTIST.

Entretanto, elas não são necessariamente iguais byte a byte. A transação mantida pelo BLUECHIPMUNK é construída da perspectiva do BLUECHIPMUNK. A transação mantida pelo SLIMYARTIST é construída da perspectiva do SLIMYARTIST.

Essa diferença é essencial para o mecanismo de segurança da Lightning.

### Perspectiva local e remota

No protocolo Lightning, os termos **local** e **remoto** dependem de quem está observando.

Do ponto de vista do BLUECHIPMUNK:

```
local  = BLUECHIPMUNK
remote = SLIMYARTIST
```

Do ponto de vista do SLIMYARTIST:

```
local  = SLIMYARTIST
remote = BLUECHIPMUNK
```

Por isso, quando falamos em commitment transaction local, não estamos nos referindo a uma transação universalmente local. Estamos falando da transação pertencente ao participante cuja perspectiva estamos usando.

A commitment transaction local do BLUECHIPMUNK é a transação que o BLUECHIPMUNK mantém e pode publicar. A commitment transaction local do SLIMYARTIST é a transação que o SLIMYARTIST mantém e pode publicar.

A mesma lógica aparece nos comandos do Core Lightning. Quando executamos `listpeerchannels`, o campo `to_us_msat` é sempre relativo ao node que executou o comando. No BLUECHIPMUNK, `to_us_msat` mostra quanto do estado econômico está atribuído ao BLUECHIPMUNK. No SLIMYARTIST, `to_us_msat` mostra quanto está atribuído ao SLIMYARTIST.

Depois do pagamento de 10 sats, portanto, esperamos observar perspectivas aproximadamente complementares:

```
BLUECHIPMUNK:
to_us_msat ≈ 99.990.000 msat

SLIMYARTIST:
to_us_msat = 10.000 msat
```

O valor exato apresentado em alguns campos pode ser afetado por taxas, reservas e características do estado do canal, mas a perspectiva relativa permanece a mesma.

### A mesma distribuição, transações diferentes

Por que não manter duas cópias exatamente iguais da mesma transação?

Porque a saída pertencente ao participante que publica a transação precisa ter condições diferentes da saída pertencente ao outro lado.

Em uma commitment transaction publicada pelo BLUECHIPMUNK, a saída associada ao próprio BLUECHIPMUNK pode ficar sujeita a condições adicionais.

Na commitment transaction publicada pelo SLIMYARTIST, é a saída associada ao SLIMYARTIST que ocupa essa posição especial.

De forma simplificada:

```
Commitment transaction do BLUECHIPMUNK

Funding output
     |
     +-- saída do BLUECHIPMUNK
     |      condições aplicadas ao publicador
     |
     +-- saída do SLIMYARTIST
            condições do peer
```

```
Commitment transaction do SLIMYARTIST

Funding output
     |
     +-- saída do BLUECHIPMUNK
     |      condições do peer
     |
     +-- saída do SLIMYARTIST
            condições aplicadas ao publicador
```

Os valores econômicos representados continuam sendo os mesmos. O que muda são as condições concretas de gasto das saídas.

Essa assimetria permitirá introduzir atrasos e mecanismos de revogação. Por enquanto, basta compreender que cada participante possui uma transação diferente, construída para ser publicada por ele próprio.

Os scripts completos dessas saídas serão estudados na próxima aula.

### Estado econômico e transação concreta

É útil separar duas ideias. O **estado econômico** descreve quanto pertence a cada participante:

```
BLUECHIPMUNK: 99.990 sats
SLIMYARTIST:       10 sats
```

A **transação concreta** é uma transação Bitcoin específica que pode realizar essa distribuição na blockchain.

Um mesmo estado econômico pode ser representado por duas commitment transactions diferentes:

```
Estado econômico
99.990 / 10
        |
        +-- commitment transaction do BLUECHIPMUNK
        |
        +-- commitment transaction do SLIMYARTIST
```

Isso evita uma confusão comum.

Quando dizemos que o canal possui um estado atual, não estamos dizendo que existe uma única transação universal que ambos armazenam de forma idêntica.

Estamos dizendo que os dois lados concordaram com uma mesma distribuição econômica e mantêm transações compatíveis com essa distribuição.

### Uma saída unilateral

A commitment transaction funciona também como uma saída de emergência.

Em um fechamento cooperativo, os dois participantes constroem juntos uma nova transação de fechamento. Como ambos estão cooperando, podem escolher uma estrutura mais simples e eficiente.

Em um fechamento unilateral, um dos participantes publica sua commitment transaction. Ele não precisa obter uma nova assinatura do peer naquele momento, porque a transação já faz parte do estado acordado anteriormente.

Assim:

```
Fechamento cooperativo
    nova cooperação entre os dois participantes

Fechamento unilateral
    publicação de uma commitment transaction já assinada
```

Essa possibilidade é o que impede que um participante dependa indefinidamente da disponibilidade do outro para recuperar seus fundos.

Ao mesmo tempo, ela cria um problema que ainda precisamos resolver.

Se cada participante mantém transações assinadas de estados anteriores, o que impede que alguém publique uma versão antiga que lhe atribui um saldo maior?

Antes de enfrentar essa pergunta, precisamos observar como o canal passa de um estado para outro.

### Estados sucessivos do canal

Um canal Lightning não possui apenas um estado durante toda a sua existência. Cada pagamento concluído altera a distribuição dos fundos entre os participantes e produz um novo estado econômico.

No canal entre BLUECHIPMUNK e SLIMYARTIST, podemos representar uma sequência assim:

```
Estado 0
BLUECHIPMUNK: 100.000 sats
SLIMYARTIST:        0 sats
```

Depois de um pagamento de 10 sats:

```
Estado 1
BLUECHIPMUNK: 99.990 sats
SLIMYARTIST:       10 sats
```

Mais tarde, novos pagamentos poderiam produzir:

```
Estado 2
BLUECHIPMUNK: 99.500 sats
SLIMYARTIST:      500 sats
```

E, depois de um pagamento na direção contrária:

```
Estado 3
BLUECHIPMUNK: 99.700 sats
SLIMYARTIST:      300 sats
```

A capacidade total continua sendo 100.000 sats em todos os casos.

O que muda é apenas a distribuição:

```
Funding output: 100.000 sats
      |
      +-- Estado 0: 100.000 / 0
      |
      +-- Estado 1:  99.990 / 10
      |
      +-- Estado 2:  99.500 / 500
      |
      +-- Estado 3:  99.700 / 300  <- estado atual
```

Esse diagrama não representa quatro outputs distintos na blockchain.

Todos os estados se referem ao mesmo funding output. Eles são versões sucessivas de como esse output poderia ser gasto caso o canal fosse encerrado.

Em um determinado momento, apenas um deles é considerado o estado atual pelo protocolo Lightning.

### O funding output permanece o mesmo

Quando o canal passa do Estado 1 para o Estado 2, nenhuma alteração acontece na funding transaction.

O funding output continua:

```
Funding output: 100.000 sats
```

A mudança ocorre fora da blockchain.

Os participantes substituem o conjunto de compromissos que representava o estado anterior por outro conjunto, correspondente à nova distribuição.

Assim, cada pagamento pode ser entendido como uma atualização da resposta à seguinte pergunta:

> Se o canal precisasse ser fechado agora, quanto deveria ser atribuído a cada participante?
>

No Estado 1, a resposta seria:

```
99.990 sats para BLUECHIPMUNK
10 sats para SLIMYARTIST
```

No Estado 2:

```
99.500 sats para BLUECHIPMUNK
500 sats para SLIMYARTIST
```

A blockchain só verá uma dessas distribuições caso alguma transação de fechamento seja realmente publicada.

### Atualização de compromisso

A mudança de estado não acontece apenas porque um node altera um número em seu banco de dados local.

Os dois participantes precisam concordar com o novo estado e trocar as informações necessárias para que ele possa ser imposto on-chain.

Em uma visão simplificada, uma atualização envolve quatro passos:

```
1. Os participantes calculam a nova distribuição.
2. Cada lado constrói a nova commitment transaction do peer.
3. Os participantes trocam assinaturas.
4. O novo estado passa a substituir o anterior.
```

Suponha que o canal esteja no Estado 1:

```
BLUECHIPMUNK: 99.990 sats
SLIMYARTIST:       10 sats
```

O BLUECHIPMUNK envia mais 490 sats ao SLIMYARTIST.

A nova distribuição será:

```
BLUECHIPMUNK: 99.500 sats
SLIMYARTIST:      500 sats
```

Os nodes não publicam uma transação Bitcoin com esses valores. Em vez disso, atualizam as commitment transactions mantidas fora da blockchain.

Podemos representar a transição assim:

```
Compromissos do Estado 1
        |
        | pagamento de 490 sats
        v
Compromissos do Estado 2
```

Ao final do processo, cada lado possui uma transação correspondente ao novo estado que pode publicar sem precisar de nova cooperação.

### As assinaturas são trocadas entre os participantes

O funding output está sob controle compartilhado. Por isso, um participante não consegue construir sozinho qualquer transação que gaste esse output.

Para que cada lado possua uma commitment transaction unilateralmente publicável, o outro participante precisa fornecer previamente a assinatura necessária.

O BLUECHIPMUNK recebe do SLIMYARTIST uma assinatura que permite completar sua commitment transaction. O SLIMYARTIST recebe do BLUECHIPMUNK uma assinatura que permite completar a sua.

Em uma representação simplificada:

```
BLUECHIPMUNK
   constrói a commitment transaction do SLIMYARTIST
   assina
   envia a assinatura ao SLIMYARTIST
```

```
SLIMYARTIST
  constrói a commitment transaction do BLUECHIPMUNK
  assina
  envia a assinatura ao BLUECHIPMUNK
```

Isso pode parecer invertido à primeira vista.

Cada participante fornece ao peer a assinatura necessária para que o peer possa publicar sua própria versão da commitment transaction.

Ao final da atualização:

```
BLUECHIPMUNK possui:
    sua commitment transaction publicável

SLIMYARTIST possui:
    sua commitment transaction publicável
```

Essa troca é importante porque o fechamento unilateral precisa continuar possível mesmo que um dos nodes desapareça logo depois.

### Por que cada lado mantém sua própria transação

Cada participante precisa possuir uma commitment transaction porque nenhum deles deve depender da cooperação futura do outro para recuperar os fundos.

Imagine que existisse apenas uma transação armazenada pelo BLUECHIPMUNK.

Se o SLIMYARTIST perdesse a conexão com o peer ou o BLUECHIPMUNK se recusasse a cooperar, o SLIMYARTIST não teria uma forma independente de encerrar o canal.

A Lightning evita essa dependência. Cada lado conserva uma saída unilateral:

```
BLUECHIPMUNK pode publicar
    a commitment transaction do BLUECHIPMUNK

SLIMYARTIST pode publicar
    a commitment transaction do SLIMYARTIST
```

As duas representam o mesmo estado econômico:

```
BLUECHIPMUNK: 99.500 sats
SLIMYARTIST:     500 sats
```

Mas possuem estruturas diferentes porque foram construídas da perspectiva de publicadores diferentes.

Na transação do BLUECHIPMUNK, o BLUECHIPMUNK é o lado que tomou a iniciativa de publicar. Na transação do SLIMYARTIST, o SLIMYARTIST é o publicador.

Essa diferença permite aplicar condições especiais à saída de quem publicou a commitment transaction.

### Estado atual e estado anterior

Quando o canal passa do Estado 1 para o Estado 2, o Estado 1 deixa de ser o compromisso atual.

Isso não significa que os dados do Estado 1 sejam apagados de todos os computadores ou que a transação antiga deixe de obedecer às regras de consenso do Bitcoin.

Uma commitment transaction antiga pode continuar sendo uma transação Bitcoin tecnicamente publicável. A diferença é que ela deixa de ser segura para quem a publica.

Podemos separar as duas ideias:

```
Estado atual
    é o estado que os participantes reconhecem como vigente

Estado anterior
    é um compromisso substituído por uma atualização posterior
```

O Bitcoin não conhece essa distinção por conta própria. Para a camada base, cada commitment transaction é apenas uma transação tentando gastar o mesmo funding output.

A distinção entre estado atual e antigo é criada pelo protocolo Lightning.

### O problema dos estados antigos

Considere esta sequência:

```
Estado 1
BLUECHIPMUNK: 99.990 sats
SLIMYARTIST:       10 sats
```

```
Estado 2
BLUECHIPMUNK: 99.500 sats
SLIMYARTIST:      500 sats
```

No Estado 1, o BLUECHIPMUNK possuía um saldo maior.

Se ele ainda conservar sua commitment transaction desse estado, poderia tentar publicá-la para receber 99.990 sats, em vez dos 99.500 sats que lhe pertencem no Estado 2.

A pergunta central é:

```
O que impede a publicação do Estado 1?
```

A resposta não pode ser simplesmente que a transação antiga foi apagada. Também não pode depender de um servidor central que informe à blockchain qual é o estado mais recente.

A Lightning precisa resolver o problema usando apenas transações, assinaturas e condições de gasto compatíveis com o Bitcoin.

### Introdução à revogação

Durante a passagem para um novo estado, os participantes não apenas trocam novas assinaturas. Eles também revelam informações que tornam o estado anterior perigoso para quem tentar publicá-lo.

Em uma visão inicial:

```
Estado 1 é criado
        |
Estado 2 é negociado
        |
Estado 1 é revogado
        |
Estado 2 passa a ser o estado atual
```

Revogar um estado não significa cancelar sua transação no consenso Bitcoin. Significa entregar ao outro participante informações que podem ser usadas contra quem publicar aquele compromisso antigo.

Por isso, uma transação anterior pode continuar tecnicamente válida, mas deixa de ser uma alternativa segura. A combinação de condições de gasto e atrasos cria uma janela na qual o participante honesto pode reagir.

De forma simplificada:

```
Participante publica estado atual
     |
     +-- recebe os fundos conforme o estado vigente
```

```
Participante publica estado antigo
        |
        +-- expõe-se ao mecanismo de penalidade
```

Os detalhes ainda não são necessários aqui.

Por enquanto, o ponto principal é este:

> A Lightning não impede fisicamente a publicação de todos os estados antigos. Ela transforma essa publicação em uma ação detectável e economicamente perigosa.
>

Esse mecanismo depende da diferença entre a saída do publicador e a saída do peer, da troca de segredos de revogação e de um atraso relativo antes que parte dos fundos possa ser gasta.

Esses elementos serão aprofundados na próxima aula.

Antes disso, vamos observar no laboratório como diferentes pagamentos alteram o estado econômico do canal enquanto o funding output continua exatamente o mesmo.

### Laboratório: acompanhando os estados do canal

Agora vamos observar o canal entre BLUECHIPMUNK e SLIMYARTIST enquanto novos pagamentos alteram a distribuição dos fundos.

Não tentaremos extrair as commitment transactions diretamente do banco de dados do Core Lightning. Esse procedimento seria dependente da implementação e desviaria o foco da arquitetura que queremos compreender.

Nosso objetivo será:

1. registrar o estado econômico atual;
2. realizar pagamentos em direções alternadas;
3. acompanhar a mudança dos valores atribuídos a cada node;
4. confirmar que o funding output continua sendo o mesmo;
5. representar conceitualmente as commitment transactions associadas aos estados observados.

O canal utilizado no laboratório possui:

```
Capacidade:        100.000 sats
short_channel_id:  314494x98x0
channel_id:        3fe5b87f7739ee7b8c739723ddc9ef7766835ec9df782ce77ee2cd3f85241491
funding_txid:      911424853fcde27ee72c78dfc95e836677efc9dd2397738c7bee39777fb8e53f
```

O canal foi aberto pelo BLUECHIPMUNK para o SLIMYARTIST.

**Observação:** entre o exemplo inicial de 99.990/10 e o início deste laboratório, foi realizado outro pagamento de 10 sats. Por isso, o estado encontrado no início da prática era 99.980/20. A numeração usada no laboratório passa a considerar esse estado como ponto inicial da observação.

**Registrando o estado inicial do laboratório**

Começamos consultando o canal no BLUECHIPMUNK:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet \
  listpeerchannels |
jq '.channels[] |
  select(.short_channel_id == "314494x98x0") |
  {
    short_channel_id,
    channel_id,
    funding_txid,
    state,
    opener,
    total_msat,
    to_us_msat,
    spendable_msat,
    receivable_msat
  }'
```

O resultado foi:

```json
{
  "short_channel_id": "314494x98x0",
  "channel_id": "3fe5b87f7739ee7b8c739723ddc9ef7766835ec9df782ce77ee2cd3f85241491",
  "funding_txid": "911424853fcde27ee72c78dfc95e836677efc9dd2397738c7bee39777fb8e53f",
  "state": "CHANNELD_NORMAL",
  "opener": "local",
  "total_msat": 100000000,
  "to_us_msat": 99980000,
  "spendable_msat": 94674000,
  "receivable_msat": 0
}
```

Realizamos a mesma consulta no SLIMYARTIST:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet2 \
  listpeerchannels |
jq '.channels[] |
  select(.short_channel_id == "314494x98x0") |
  {
    short_channel_id,
    channel_id,
    funding_txid,
    state,
    opener,
    total_msat,
    to_us_msat,
    spendable_msat,
    receivable_msat
  }'
```

O segundo node apresentou:

```json
{
  "short_channel_id": "314494x98x0",
  "channel_id": "3fe5b87f7739ee7b8c739723ddc9ef7766835ec9df782ce77ee2cd3f85241491",
  "funding_txid": "911424853fcde27ee72c78dfc95e836677efc9dd2397738c7bee39777fb8e53f",
  "state": "CHANNELD_NORMAL",
  "opener": "remote",
  "total_msat": 100000000,
  "to_us_msat": 20000,
  "spendable_msat": 0,
  "receivable_msat": 94674000
}
```

Os dois nodes enxergam o mesmo canal, mas os campos relativos ao participante local mudam de perspectiva.

No BLUECHIPMUNK:

```
opener: local
```

No SLIMYARTIST:

```
opener: remote
```

Isso acontece porque o BLUECHIPMUNK abriu o canal. Para ele, o opener é o lado local. Para o SLIMYARTIST, o mesmo participante é o lado remoto.

O campo `to_us_msat` também é relativo ao node que executou o comando:

```
BLUECHIPMUNK
to_us_msat: 99.980.000 msat = 99.980 sats

SLIMYARTIST
to_us_msat:     20.000 msat =     20 sats
```

Portanto, o estado econômico inicial deste laboratório era:

```
Estado 1

BLUECHIPMUNK: 99.980 sats
SLIMYARTIST:       20 sats
Capacidade:   100.000 sats
```

A soma dos valores atribuídos aos dois participantes corresponde à capacidade nominal do canal:

```
99.980 sats + 20 sats = 100.000 sats
```

**Saldo econômico não é o mesmo que valor enviável**

Os campos `spendable_msat` e `receivable_msat` não devem ser tratados como sinônimos exatos de saldo local e saldo remoto.

No BLUECHIPMUNK, observamos:

```
to_us_msat:      99.980 sats
spendable_msat:  94.674 sats
receivable_msat:      0 sats
```

Embora 99.980 sats estivessem economicamente atribuídos ao BLUECHIPMUNK, apenas 94.674 sats apareciam como disponíveis para envio naquele momento.

No SLIMYARTIST:

```
to_us_msat:          20 sats
spendable_msat:       0 sats
receivable_msat: 94.674 sats
```

O SLIMYARTIST possuía 20 sats do ponto de vista econômico, mas ainda não conseguia enviar nenhum valor.

A interpretação correta é:

```
to_us_msat
    valor economicamente atribuído ao participante local

spendable_msat
    valor que o participante local consegue enviar naquele momento

receivable_msat
    valor que o participante local consegue receber naquele momento
```

Reservas do canal, taxas e outros limites de segurança explicam por que esses campos não são iguais.

**Criando o Estado 2**

Para produzir uma distribuição simples de 99.500 sats para o BLUECHIPMUNK e 500 sats para o SLIMYARTIST, enviamos mais 480 sats ao segundo node.

Criamos uma invoice no SLIMYARTIST:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet2 \
  invoice 480000 aula3_estado2_$(date +%s) \
  "Segundo estado do laboratório da Aula 3"
```

O valor é informado em millisatoshis:

```
480.000 msat = 480 sats
```

Copiamos o campo `bolt11` retornado e realizamos o pagamento pelo BLUECHIPMUNK:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet \
  xpay "<BOLT11>"
```

Depois do pagamento, o SLIMYARTIST apresentou:

```
total_msat:       100000000
to_us_msat:          500000
spendable_msat:           0
receivable_msat:    94194000
```

Convertendo `to_us_msat`:

```
500.000 msat = 500 sats
```

O Estado 2 foi, portanto:

```
Estado 2

BLUECHIPMUNK: 99.500 sats
SLIMYARTIST:      500 sats
Capacidade:   100.000 sats
```

A transição foi:

```
Estado anterior

BLUECHIPMUNK: 99.980 sats
SLIMYARTIST:       20 sats
```

```
Pagamento

BLUECHIPMUNK → SLIMYARTIST: 480 sats
```

```
Novo estado

BLUECHIPMUNK: 99.500 sats
SLIMYARTIST:      500 sats
```

A capacidade nominal permaneceu constante:

```
99.500 sats + 500 sats = 100.000 sats
```

Também observamos que o `receivable_msat` do SLIMYARTIST diminuiu em 480 sats:

```
Antes:
receivable_msat: 94.674.000

Depois:
receivable_msat: 94.194.000

Diferença:
480.000 msat = 480 sats
```

Mesmo com 500 sats economicamente atribuídos ao SLIMYARTIST, seu `spendable_msat` ainda era zero. Isso significa que ainda não havia liquidez de saída utilizável nesse lado do canal.

**Criando liquidez de saída no SLIMYARTIST**

Para que o SLIMYARTIST pudesse realizar um pagamento na direção contrária, enviamos mais 2.000 sats para ele.

Criamos outra invoice no SLIMYARTIST:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet2 \
  invoice 2000000 aula3_estado3_$(date +%s) \
  "Terceiro estado do laboratório da Aula 3"
```

O valor corresponde a:

```
2.000.000 msat = 2.000 sats
```

Pagamos a invoice pelo BLUECHIPMUNK:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet \
  xpay "<BOLT11>"
```

O pagamento foi concluído com sucesso:

```
amount_msat:      2000000
amount_sent_msat: 2000000
failed_parts:     0
successful_parts: 1
```

Depois do pagamento, o BLUECHIPMUNK apresentou:

```
to_us_msat:      97500000
spendable_msat:  92194000
receivable_msat:  1500000
```

No SLIMYARTIST:

```
to_us_msat:       2500000
spendable_msat:   1500000
receivable_msat: 92194000
```

Convertendo os valores de `to_us_msat`:

```
97.500.000 msat = 97.500 sats
 2.500.000 msat =  2.500 sats
```

O novo estado econômico foi:

```
Estado 3

BLUECHIPMUNK: 97.500 sats
SLIMYARTIST:   2.500 sats
Capacidade:  100.000 sats
```

Agora o SLIMYARTIST apresentava:

```
spendable_msat: 1.500.000
```

Ou seja:

```
1.500.000 msat = 1.500 sats
```

Embora seu saldo econômico fosse de 2.500 sats, apenas 1.500 sats estavam disponíveis para envio.

Esse resultado reforça que:

```
to_us_msat ≠ spendable_msat
```

O primeiro representa a atribuição econômica ao node. O segundo representa quanto ele consegue efetivamente enviar naquele estado.

**Realizando um pagamento na direção contrária**

Com liquidez de saída disponível no SLIMYARTIST, criamos uma invoice de 200 sats no BLUECHIPMUNK:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet \
  invoice 200000 aula3_estado4_$(date +%s) \
  "Pagamento de retorno no laboratório da Aula 3"
```

O valor informado corresponde a:

```
200.000 msat = 200 sats
```

Pagamos a invoice pelo SLIMYARTIST:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet2 \
  xpay "<BOLT11>"
```

O pagamento também foi concluído com sucesso:

```
amount_msat:      200000
amount_sent_msat: 200000
failed_parts:     0
successful_parts: 1
```

Após o pagamento, o BLUECHIPMUNK apresentou:

```
to_us_msat:      97700000
spendable_msat:  92394000
receivable_msat:  1300000
```

No SLIMYARTIST:

```
to_us_msat:       2300000
spendable_msat:   1300000
receivable_msat: 92394000
```

Convertendo `to_us_msat`:

```
97.700.000 msat = 97.700 sats
 2.300.000 msat =  2.300 sats
```

O Estado 4 passou a ser:

```
Estado 4

BLUECHIPMUNK: 97.700 sats
SLIMYARTIST:   2.300 sats
Capacidade:  100.000 sats
```

A transição ocorreu na direção contrária:

```
Estado anterior

BLUECHIPMUNK: 97.500 sats
SLIMYARTIST:   2.500 sats
```

```
Pagamento

SLIMYARTIST → BLUECHIPMUNK: 200 sats
```

```
Novo estado

BLUECHIPMUNK: 97.700 sats
SLIMYARTIST:   2.300 sats
```

Nenhuma capacidade foi criada ou destruída. Os 200 sats apenas retornaram para o lado do BLUECHIPMUNK.

**Construindo a tabela de estados**

Podemos agora reunir todos os estados observados:

| Estado | BLUECHIPMUNK | SLIMYARTIST | Capacidade total |
| --- | --- | --- | --- |
| Estado 0 — abertura | 100.000 sats | 0 sats | 100.000 sats |
| Estado 1 — início do laboratório | 99.980 sats | 20 sats | 100.000 sats |
| Estado 2 — envio de 480 sats | 99.500 sats | 500 sats | 100.000 sats |
| Estado 3 — envio de 2.000 sats | 97.500 sats | 2.500 sats | 100.000 sats |
| Estado 4 — retorno de 200 sats | 97.700 sats | 2.300 sats | 100.000 sats |

Em forma de sequência:

```
Estado 0: 100.000 / 0
Estado 1:  99.980 / 20
Estado 2:  99.500 / 500
Estado 3:  97.500 / 2.500
Estado 4:  97.700 / 2.300  <- estado atual
```

Cada linha representa uma versão sucessiva da distribuição dos mesmos 100.000 sats.

**O funding output continua intacto**

Depois dos pagamentos, consultamos novamente o funding output no Bitcoin Core:

```bash
bitcoin-cli \
  -signet \
  -datadir=$HOME/AreaBitcoin/BitcoinCore/signet \
  gettxout \
  911424853fcde27ee72c78dfc95e836677efc9dd2397738c7bee39777fb8e53f \
  0
```

```bash
{
  "bestblock": "00000002702a2d829d7166d58c1edb13198334a399c32ca2a07687a1b2bd79e0",
  "confirmations": 1584,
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

Enquanto o canal estiver aberto e o índice do output estiver correto, o comando continuará retornando o mesmo UTXO.

Nenhuma destas distribuições:

```
100.000 / 0
99.980 / 20
99.500 / 500
97.500 / 2.500
97.700 / 2.300
```

modificou a funding transaction ou criou um novo funding output.

Também podemos consultar a mempool:

```bash
bitcoin-cli \
  -signet \
  -datadir=$HOME/AreaBitcoin/BitcoinCore/signet \
  getrawmempool
```

A mempool pode conter outras transações da Signet. Por isso, uma lista não vazia não seria suficiente para concluir que os pagamentos Lightning produziram transações on-chain.

O que importa é que nenhuma nova transação gastando o funding output foi publicada após cada pagamento.

A blockchain continuou enxergando:

```
Funding output: 100.000 sats
```

Enquanto os nodes Lightning atualizaram sucessivamente a distribuição interna do canal.

**Representando as commitment transactions**

Vamos usar o Estado 4, atualmente vigente, para construir os diagramas conceituais.

A distribuição econômica é:

```
BLUECHIPMUNK: 97.700 sats
SLIMYARTIST:   2.300 sats
```

A commitment transaction mantida pelo BLUECHIPMUNK pode ser representada assim:

```
Commitment transaction do BLUECHIPMUNK

Funding output: 100.000 sats
| +-- saída associada ao BLUECHIPMUNK:  97.700 sats
| +-- saída associada ao SLIMYARTIST:    2.300 sats
```

A commitment transaction mantida pelo SLIMYARTIST representa a mesma distribuição:

```
Commitment transaction do SLIMYARTIST

Funding output: 100.000 sats
| +-- saída associada ao BLUECHIPMUNK:  97.700 sats
| +-- saída associada ao SLIMYARTIST:    2.300 sats
```

Esses diagramas não são reconstruções byte a byte das transações reais. Eles mostram apenas a distribuição econômica que cada commitment transaction precisa representar.

As condições concretas das saídas diferem conforme quem publica a transação:

```
Commitment do BLUECHIPMUNK

saída associada ao BLUECHIPMUNK
    saída do publicador

saída associada ao SLIMYARTIST
    saída do peer
```

```
Commitment do SLIMYARTIST

saída associada ao BLUECHIPMUNK
    saída do peer

saída associada ao SLIMYARTIST
    saída do publicador
```

Portanto, as duas transações representam o mesmo estado econômico, mas não são transações idênticas.

**O que o laboratório mostrou**

Durante o experimento:

- o funding output permaneceu com capacidade de 100.000 sats;
- os pagamentos alteraram `to_us_msat` nos dois nodes;
- a soma dos valores atribuídos continuou igual à capacidade nominal;
- `spendable_msat` não correspondeu exatamente ao saldo econômico local;
- pagamentos nas duas direções produziram novos estados;
- nenhum pagamento precisou publicar uma nova transação de liquidação;
- cada estado poderia ser representado por duas commitment transactions, uma para cada participante.

A blockchain continuou enxergando apenas o funding output. Os nodes Lightning, por sua vez, passaram sucessivamente pelos Estados 0, 1, 2, 3 e 4.

O Estado 4 é agora o compromisso atual do canal. Os estados anteriores, entretanto, não deixaram simplesmente de existir como transações potencialmente publicáveis.

Precisamos então compreender o que significa substituir um compromisso anterior e por que sua publicação passa a ser perigosa.

### Estado atual e estado antigo

Ao final do laboratório, o canal chegou ao seguinte estado:

```
Estado 4

BLUECHIPMUNK: 97.700 sats
SLIMYARTIST:   2.300 sats
Capacidade:  100.000 sats
```

Esse é o **estado atual** do canal.

Ele representa a distribuição que os dois participantes reconhecem como vigente e que deve ser respeitada caso o canal seja encerrado naquele momento.

Os estados anteriores foram:

```
Estado 0: 100.000 / 0
Estado 1:  99.980 / 20
Estado 2:  99.500 / 500
Estado 3:  97.500 / 2.500
Estado 4:  97.700 / 2.300  <- estado atual
```

Quando o Estado 4 foi concluído, o Estado 3 deixou de ser o compromisso vigente. Isso não significa, porém, que o Estado 3 tenha sido apagado da blockchain. Ele nunca chegou a ser publicado. Também não significa que sua commitment transaction tenha deixado de ser uma transação Bitcoin tecnicamente válida.

A diferença entre os estados é criada pelo protocolo Lightning:

```
Estado atual
    compromisso reconhecido como vigente pelos participantes

Estado antigo
    compromisso que foi substituído por uma atualização posterior
```

A camada base não mantém um registro dizendo qual deles é o mais recente. Para o Bitcoin, uma commitment transaction é apenas uma tentativa de gastar o funding output.

### O mesmo output, diferentes versões de gasto

Todos os estados observados durante o laboratório se referem ao mesmo funding output:

```
Funding output: 100.000 sats
        |
        +-- Estado 0: 100.000 / 0
        |
        +-- Estado 1:  99.980 / 20
        |
        +-- Estado 2:  99.500 / 500
        |
        +-- Estado 3:  97.500 / 2.500
        |
        +-- Estado 4:  97.700 / 2.300  <- atual
```

Esse diagrama não representa cinco outputs existentes ao mesmo tempo. Ele representa cinco versões sucessivas de como o mesmo output poderia ser gasto.

Como todas tentam gastar o mesmo UTXO, apenas uma delas poderá ser confirmada na blockchain. A questão não é, portanto, qual transação o Bitcoin considera mais recente. A questão é qual delas o protocolo Lightning torna segura para publicação.

### Por que um estado antigo pode ser vantajoso

Observe os dois últimos estados:

```
Estado 3
BLUECHIPMUNK: 97.500 sats
SLIMYARTIST:   2.500 sats
```

```
Estado 4
BLUECHIPMUNK: 97.700 sats
SLIMYARTIST:   2.300 sats
```

Para o SLIMYARTIST, o Estado 3 é mais vantajoso. Ele lhe atribui 2.500 sats, enquanto o estado atual lhe atribui 2.300 sats.

Se ainda existir uma commitment transaction assinada correspondente ao Estado 3, surge uma pergunta inevitável:

```
O que impede o SLIMYARTIST de publicar o Estado 3?
```

A resposta não pode depender da honestidade do participante. Também não pode depender de um servidor central que informe aos mineradores qual estado deve ser aceito. O mecanismo precisa funcionar usando apenas as regras do Bitcoin.

### Estados antigos não são cancelados pelo consenso

É importante evitar uma interpretação incorreta. Quando um estado é revogado, sua commitment transaction não é adicionada a uma lista de transações proibidas.

Os nodes Bitcoin não sabem que ela pertence a um estado antigo de um canal Lightning. Se estiver corretamente assinada e ainda puder gastar o funding output, ela poderá ser transmitida e confirmada.

Por isso, não devemos dizer:

```
O estado antigo se torna inválido para o Bitcoin.
```

A formulação correta é:

```
O estado antigo deixa de ser seguro para quem o publica.
```

Essa diferença é fundamental.

A Lightning não altera as regras de consenso para distinguir compromissos atuais e antigos. Ela constrói as transações de forma que a tentativa de usar um estado revogado possa ser detectada e punida.

### A função da revogação

Quando um novo estado é concluído, os participantes revelam informações relacionadas ao compromisso anterior. Essas informações permitem que o outro lado reaja caso aquele estado antigo seja publicado.

Em uma visão simplificada, a atualização funciona assim:

```
Estado 3 é o estado atual
        |
        | novo pagamento
        v
Estado 4 é negociado
        |
        | assinaturas são trocadas
        | informações do Estado 3 são reveladas
        v
Estado 3 torna-se revogado
Estado 4 torna-se atual
```

A revogação não destrói a transação anterior. Ela altera as consequências de sua publicação. Se o participante publicar o estado vigente, poderá recuperar seus fundos de acordo com as condições normais daquele compromisso.

Se publicar um estado revogado, o peer poderá usar as informações recebidas para acionar um caminho de gasto mais severo.

```
Publicação do estado atual
        |
        +-- fechamento unilateral normal
```

```
Publicação de estado revogado
        |
        +-- possibilidade de reação e penalidade
```

### Por que existe um atraso para o publicador

Para que o participante honesto tenha tempo de detectar a publicação de um estado antigo e reagir, a saída do lado que publica a commitment transaction não fica necessariamente disponível de forma imediata.

Em uma descrição inicial:

```
Participante publica sua commitment transaction
        |
        +-- saída do peer:
        |      pode seguir seu caminho normal
        |
        +-- saída do publicador:
               permanece sujeita a um atraso
```

Esse atraso cria uma janela de reação.

Durante esse período, o peer pode observar a blockchain e verificar se a transação publicada corresponde ao estado atual ou a um estado revogado.

Caso seja um compromisso antigo, as informações de revogação permitem utilizar um caminho alternativo de gasto.

Ainda não precisamos analisar os scripts completos. O importante, nesta aula, é compreender por que a assimetria entre as duas commitment transactions é necessária.

Na commitment transaction do BLUECHIPMUNK, o BLUECHIPMUNK é o publicador e sua saída ocupa essa posição especial.

Na commitment transaction do SLIMYARTIST, o SLIMYARTIST é o publicador.

### A blockchain como camada de arbitragem

Enquanto os dois nodes estão funcionando normalmente, os estados são atualizados fora da blockchain. Não há necessidade de publicar cada pagamento.

A blockchain passa a ser necessária quando ocorre uma disputa ou quando um dos participantes decide encerrar unilateralmente o canal.

Podemos resumir a relação assim:

```
Operação normal do canal
    atualização de compromissos fora da blockchain

Fechamento cooperativo
    nova transação construída em conjunto

Fechamento unilateral
    publicação de uma commitment transaction

Tentativa de usar estado antigo
   reação baseada em revogação e condições de gasto
```

A camada base não acompanha cada pagamento, mas permanece disponível como sistema final de liquidação e arbitragem.

Essa é a combinação que permite à Lightning manter pagamentos fora da blockchain sem retirar dos participantes a possibilidade de recuperar seus fundos unilateralmente.

### O que aprendemos nesta aula

Começamos com a abstração construída na Aula 2:

```
capacidade fixa
+
distribuição variável
```

Nesta aula, vimos como essa distribuição variável pode ser representada tecnicamente.

O canal começa com um funding output compartilhado:

```
Funding output: 100.000 sats
```

Esse output não informa sozinho quanto pertence a cada participante.

A distribuição atual é representada por commitment transactions mantidas fora da blockchain.

Cada participante possui sua própria transação:

```
commitment transaction do BLUECHIPMUNK

commitment transaction do SLIMYARTIST
```

As duas representam a mesma distribuição econômica, mas são construídas a partir de perspectivas diferentes.

Também observamos que cada pagamento:

- não modifica a funding transaction;
- não cria um novo funding output;
- produz um novo estado econômico;
- substitui o conjunto anterior de compromissos;
- mantém para cada lado uma saída unilateral.

No laboratório, acompanhamos a seguinte sequência:

| Estado | BLUECHIPMUNK | SLIMYARTIST |
| --- | --- | --- |
| Estado 0 | 100.000 sats | 0 sats |
| Estado 1 | 99.980 sats | 20 sats |
| Estado 2 | 99.500 sats | 500 sats |
| Estado 3 | 97.500 sats | 2.500 sats |
| Estado 4 | 97.700 sats | 2.300 sats |

Todos esses estados se referiam ao mesmo funding output.

A blockchain continuou enxergando apenas o UTXO de 100.000 sats, enquanto os nodes Lightning atualizaram a distribuição internamente.

### A pergunta que permanece

O mecanismo estudado resolve uma parte importante do problema. Cada participante possui uma transação assinada que pode publicar sem depender da cooperação futura do peer. Isso garante que os fundos não fiquem presos caso o outro lado desapareça.

Mas essa propriedade cria o principal problema de segurança do canal:

> Se os estados anteriores continuam representados por transações assinadas, o que impede um participante de publicar uma versão antiga que lhe atribui mais saldo?
>

Nesta aula, introduzimos a resposta:

- estados antigos são revogados;
- a saída do publicador pode ficar sujeita a atraso;
- o peer monitora a blockchain;
- a tentativa de publicar um compromisso revogado pode abrir um caminho de penalidade.

Na próxima aula, deixaremos de tratar esses elementos apenas de forma conceitual.

### Aula 5 — Revogação, penalidades e segurança do estado

Vamos aprofundar:

- como um estado anterior é revogado;
- o papel dos revocation secrets;
- por que a saída do publicador possui um atraso relativo;
- como funciona o caminho de penalidade;
- como o participante honesto reage a uma publicação antiga;
- por que o monitoramento da blockchain é necessário;
- qual problema as watchtowers tentam resolver.

Até aqui, vimos como dois participantes conseguem atualizar um canal sem publicar cada pagamento. O próximo passo é entender por que eles podem confiar que apenas o estado mais recente será usado com segurança.


Escrito por:  

Rafael Penna
