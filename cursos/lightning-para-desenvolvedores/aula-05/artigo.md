# Revogação, penalidades e segurança do estado

Aula 5 - Curso Lightning para Desenvolvedores

Na aula anterior, acompanhamos diferentes estados de um canal de 100.000 sats entre os nodes `BLUECHIPMUNK` e `SLIMYARTIST`.

O último estado observado foi:

```
Estado atual

BLUECHIPMUNK: 97.700 sats
SLIMYARTIST:   2.300 sats
```

Antes dele, o canal apresentava esta distribuição:

```
Estado anterior

BLUECHIPMUNK: 97.500 sats
SLIMYARTIST:   2.500 sats
```

O estado anterior era mais vantajoso para o `SLIMYARTIST`: nele, o node possuía 200 sats a mais.

A Aula 3 terminou justamente com a pergunta que surge dessa situação:

```
O que aconteceria se o SLIMYARTIST publicasse
a commitment transaction do estado anterior?
```

A resposta não é que a transação antiga tenha sido apagada, cancelada ou tornada inválida para o Bitcoin. Ela pode continuar sendo uma transação perfeitamente válida segundo as regras de consenso.

A proteção do canal vem de outro lugar: das condições de gasto existentes nos outputs da commitment transaction e das informações de revogação trocadas pelos participantes a cada atualização do canal. Esse é o mecanismo que estudaremos nesta aula.

### O problema dos estados antigos

Um canal Lightning pode passar por milhares de atualizações sem que cada uma seja publicada na blockchain.

Em nosso laboratório, o funding output continuou representando 100.000 sats, enquanto a distribuição econômica mudou diversas vezes:

| Estado | BLUECHIPMUNK | SLIMYARTIST |
| --- | --- | --- |
| Estado 0 | 100.000 sats | 0 sats |
| Estado inicial do laboratório | 99.980 sats | 20 sats |
| Estado 2 | 99.500 sats | 500 sats |
| Estado 3 | 97.500 sats | 2.500 sats |
| Estado 4 | 97.700 sats | 2.300 sats |

Cada estado concluído é representado por novas commitment transactions assinadas.

Isso significa que um participante pode guardar uma transação correspondente a uma distribuição anterior. Enquanto o funding output ainda não tiver sido gasto, essa transação poderá continuar satisfazendo as regras normais do Bitcoin:

- ela gasta um UTXO existente;
- possui as assinaturas necessárias;
- respeita os scripts do funding output;
- não conflita com nenhuma transação já confirmada.

Os nodes Bitcoin não participam das atualizações internas do canal. Eles não sabem qual distribuição Alice e Bob consideram atual.

Para o consenso, existem apenas várias transações concorrentes tentando gastar o mesmo funding output:

```
Funding output
      |
      +-- commitment do Estado 0
      |
      +-- commitment do Estado 1
      |
      +-- commitment do Estado 2
      |
      +-- commitment do Estado 3
      |
      +-- commitment do Estado 4
```

A primeira transação válida a ser confirmada gastará o funding output. As demais passarão a conflitar com um UTXO que já não existe.

O protocolo Lightning, portanto, não pode depender de a blockchain distinguir um estado atual de um estado antigo. Ele precisa fazer com que a publicação de um estado antigo seja perigosa para quem a realiza. As especificações tratam a commitment transaction como permanentemente gastável e estabelecem outro mecanismo para punir a publicação de uma versão revogada.

### Estado antigo e estado revogado

Antes de continuar, precisamos separar dois conceitos.

Um **estado antigo** é simplesmente uma versão anterior da distribuição do canal.

Um **estado revogado** é um estado antigo para o qual o peer já recebeu as informações necessárias para utilizar o caminho de penalidade.

```
Estado antigo
    versão anterior do canal

Estado revogado
    versão anterior do canal
    +
    peer possui a informação de revogação
```

Durante uma atualização ainda incompleta, as duas ideias não são rigorosamente idênticas: o protocolo troca assinaturas e confirmações em etapas.

Nesta aula, porém, consideraremos estados plenamente concluídos e sincronizados. Nesse cenário, quando um novo estado substitui o anterior, o anterior passa a ser revogado.

### A perspectiva de quem publica

Vamos simplificar o canal e imaginar que Alice publique sua commitment transaction.

Sem HTLCs pendentes e ignorando temporariamente taxas e limites de dust, sua estrutura pode ser representada assim:

```
Commitment transaction publicada por Alice

Funding output
        |
        +-- saída to_local de Alice
        |
        +-- saída to_remote de Bob
```

Os nomes `to_local` e `to_remote` são definidos a partir da perspectiva da commitment transaction que está sendo analisada.

Nesse exemplo:

```
to_local
    saldo destinado à publicadora Alice

to_remote
    saldo destinado ao peer Bob
```

Isso não significa que `to_local` seja sempre o saldo do node no qual executamos um comando.

Se estivermos observando a commitment transaction de Bob, as perspectivas se invertem:

```
Commitment transaction publicada por Bob

to_local
    saldo de Bob

to_remote
    saldo de Alice
```

Uma forma mais segura de interpretar esses nomes é:

```
to_local  = saldo do proprietário daquela commitment transaction
to_remote = saldo do outro participante
```

As duas commitment transactions representam aproximadamente a mesma distribuição econômica, mas não são transações idênticas. Cada uma favorece a resolução segura do ponto de vista de um publicador diferente.

### A assimetria que protege o canal

Quando Alice publica sua commitment transaction, o output que devolve fundos a Alice não pode ser gasto imediatamente pelo caminho normal.

O output destinado a Bob, por outro lado, segue um caminho mais direto.

```
Commitment publicada por Alice

Funding output
        |
        +-- to_local de Alice
        |      gasto normal com atraso
        |
        +-- to_remote de Bob
               gasto mais direto por Bob
```

Nos tipos tradicionais de canal, o `to_remote` pode ser um output simples para Bob. Alguns tipos modernos de canal acrescentam um pequeno atraso técnico a determinados outputs, mas isso não altera o princípio central: o saldo do publicador é submetido a um atraso significativamente maior, criando uma janela para que o peer reaja.

Essa assimetria não existe para prejudicar quem fecha o canal unilateralmente de forma legítima. Ela existe porque a blockchain não sabe se a commitment transaction publicada é atual ou revogada.

O atraso oferece tempo para que o outro participante examine a transação e, se necessário, apresente a prova criptográfica de que aquele estado já havia sido abandonado.

### A saída `to_local`

A saída `to_local` possui dois caminhos diferentes de gasto:

```
Saída to_local de Alice
        |
        +-- caminho normal
        |      Alice apresenta sua assinatura
        |      e espera o to_self_delay
        |
        +-- caminho de revogação
               Bob apresenta a assinatura
               correspondente à chave de revogação
               sem esperar o atraso de Alice
```

Podemos representar a lógica de maneira conceitual:

```
SE a chave de revogação for apresentada:
    permitir o gasto pelo peer
SENÃO:
    exigir a chave do publicador
    e aguardar o atraso relativo
```

Essa representação não é o script Bitcoin completo. Ela apenas destaca as duas condições que nos interessam nesta aula.

A estrutura real da saída `to_local` utiliza uma chave de revogação em um ramo e uma chave atrasada do publicador no outro. O caminho normal é protegido por `OP_CHECKSEQUENCEVERIFY`; o caminho de penalidade pode ser usado imediatamente por quem consegue produzir uma assinatura válida para a chave de revogação.

### O atraso relativo

O atraso aplicado ao publicador é chamado de `to_self_delay`.

Ele é relativo porque a contagem depende da idade do output que será gasto. Em outras palavras, ela começa quando a commitment transaction é confirmada e cria o output `to_local`.

```
Commitment confirmada
        |
        +-- inicia a contagem do atraso
        |
        +-- após o número exigido de blocos
               caminho normal do publicador
               pode ser utilizado
```

O mecanismo utiliza `OP_CHECKSEQUENCEVERIFY`, em conjunto com as regras de relative locktime associadas ao campo `nSequence`.

Não se trata apenas de um temporizador mantido pelo software Lightning. É uma condição validada pelos nodes Bitcoin quando a transação que tenta gastar o output é verificada.

Antes que o atraso relativo seja satisfeito, uma transação usando o caminho normal do publicador não pode ser incluída validamente em um bloco. O outro ramo do script, baseado na chave de revogação, não está sujeito ao mesmo `to_self_delay`.

### Observando o atraso no Core Lightning

O Core Lightning expõe os atrasos negociados para cada canal por meio de `listpeerchannels`.

No node usado em nosso laboratório, podemos executar:

```bash
lightning-cli \
  --network=signet \
  --lightning-dir=$HOME/.lightning-signet \
  listpeerchannels \
| jq '.channels[] | {
    peer_id,
    state,
    total_msat,
    to_us_msat,
    our_to_self_delay,
    their_to_self_delay
  }'
```

Os valores variam conforme o canal, mas os dois campos devem ser interpretados assim:

```
our_to_self_delay
    número de blocos que nós precisamos esperar
    para gastar nosso saldo se publicarmos
    nossa commitment transaction

their_to_self_delay
    número de blocos que o peer precisa esperar
    para gastar o saldo dele se publicar
    a commitment transaction dele
```

O próprio Core Lightning descreve esses campos como a quantidade de blocos que cada lado precisa esperar para recuperar seus fundos após um fechamento unilateral. A configuração `watchtime-blocks` é usada na negociação para informar ao peer quanto tempo ele deverá esperar, permitindo que o node detecte uma tentativa de fechamento com estado ultrapassado.

### Revocation secrets

Cada commitment transaction utiliza informações de revogação específicas daquele compromisso.

Enquanto um estado permanece atual, o peer ainda não possui tudo o que precisa para derivar a chave privada de revogação correspondente.

Podemos representar o processo assim:

```
Estado N é atual

peer conhece os dados públicos do compromisso
peer ainda não possui o segredo necessário
para penalizar esse estado
```

Quando um novo compromisso válido é estabelecido, o participante revela a informação secreta correspondente ao compromisso anterior:

```
Estado N+1 é concluído

segredo relacionado ao Estado N é revelado

Estado N torna-se revogado
Estado N+1 torna-se atual
```

No protocolo Lightning, essa etapa aparece na troca da mensagem `revoke_and_ack`. Depois de validar que possui uma nova commitment transaction assinada, o participante envia o `per_commitment_secret` referente ao compromisso anterior. Com esse segredo e seu próprio material privado, o peer consegue derivar a chave privada correspondente à chave pública de revogação daquele estado.

O ponto importante para esta aula não é a fórmula de derivação. O ponto importante é a mudança de capacidade:

```
Antes da revelação
    peer não consegue usar o caminho de revogação

Depois da revelação
    peer consegue usar o caminho de revogação
    se a transação antiga aparecer na blockchain
```

Revelar o segredo não altera a commitment transaction antiga. Ela continua com as mesmas assinaturas, os mesmos inputs e os mesmos outputs. O que mudou foi o conjunto de informações possuído pelo peer.

### O exemplo de Alice e Bob

Vamos trabalhar com uma distribuição mais simples.

O estado atual é:

```
Estado atual

Alice: 70.000 sats
Bob:   30.000 sats
```

O estado anterior era:

```
Estado antigo

Alice: 90.000 sats
Bob:   10.000 sats
```

Alice teria um incentivo aparente para publicar o estado antigo, pois ele lhe atribui 20.000 sats a mais.

Suponha que Alice ainda possua a commitment transaction correspondente a esse estado e decida publicá-la.

A transação antiga de Alice criaria, de forma simplificada:

```
Commitment antiga publicada por Alice

Funding output: 100.000 sats
        |
        +-- to_local de Alice: 90.000 sats
        |      caminho normal:
        |      Alice precisa esperar
        |
        |      caminho de revogação:
        |      Bob pode gastar
        |
        +-- to_remote de Bob: 10.000 sats
               destinado diretamente a Bob
```

A sequência seria:

```
1. Alice publica sua commitment transaction antiga.

2. A transação gasta o funding output
   e é confirmada na blockchain.

3. Alice ainda não pode gastar normalmente
   seu output de 90.000 sats.

4. Bob reconhece que a transação corresponde
   a um estado revogado.

5. Bob deriva a chave privada de revogação
   usando o segredo recebido anteriormente.

6. Bob cria e publica uma transação que gasta
   o output to_local de Alice pelo caminho
   de revogação.

7. A transação de Bob é confirmada antes
   que Alice possa usar o caminho atrasado.
```

Bob já possui o output de 10.000 sats que lhe era destinado na commitment antiga.

Ao usar a revogação contra o output de 90.000 sats de Alice, ele pode recuperar economicamente quase todo o valor do canal, descontando taxas e outros detalhes on-chain.

Alice não arrisca apenas devolver os 20.000 sats que tentou recuperar indevidamente. Ela arrisca perder também o saldo que legitimamente lhe pertencia.

A especificação é explícita: um node não deve publicar uma commitment transaction revogada, pois isso permite que o outro participante tome os fundos do canal.

### A transação de penalidade

Chamaremos a transação de resposta de **justice transaction**, ou transação de penalidade.

Em nosso exemplo simplificado, ela gasta o output `to_local` do participante que publicou o estado revogado:

```
Commitment antiga de Alice
        |
        +-- to_local de Alice
                 |
                 +-- justice transaction de Bob
                         usa a chave de revogação
```

Em um canal real, a resolução pode envolver mais de um output e mais de uma transação, especialmente quando existem HTLCs pendentes.

Não precisamos tratar esses casos nesta aula. O mecanismo central já pode ser compreendido observando o output de saldo concluído do publicador.

A penalidade também não surge automaticamente apenas porque a transação antiga foi publicada.

É necessário que:

1. Bob detecte o gasto do funding output;
2. identifique que o compromisso é revogado;
3. recupere os dados necessários;
4. construa ou localize a transação de resposta;
5. publique essa transação;
6. consiga confirmá-la a tempo.

O software de um node Lightning normalmente automatiza essas etapas, mas a automação continua dependendo de monitoramento, dados preservados e acesso funcional à rede Bitcoin.

### A janela de reação

O `to_self_delay` cria um período no qual Bob possui uma vantagem exclusiva.

Alice não pode usar o caminho normal, mas Bob já pode usar o caminho de revogação.

```
Commitment antiga confirmada
       |
       |  janela protegida pelo to_self_delay
       |
       |  Alice não pode gastar pelo caminho normal
       |  Bob pode gastar pelo caminho de revogação
       |
       +-- fim do atraso
               Alice passa a poder usar
               o caminho normal
```

Depois que o atraso termina, a chave de revogação não deixa de funcionar. Bob ainda poderá tentar usar o caminho de penalidade caso o output continue intacto.

A diferença é que Alice também poderá construir uma transação válida usando seu caminho normal. A situação deixa de ser uma janela exclusiva e pode se transformar em uma disputa entre gastos conflitantes.

Por isso, a segurança operacional exige que a transação de resposta seja publicada e confirmada antes que o publicador consiga retirar os fundos pelo caminho atrasado.

### Honestidade baseada em incentivos

A Lightning não presume que Alice seja honesta. Ela também não torna fisicamente impossível transmitir uma transação antiga.

O protocolo muda os incentivos econômicos:

```
Alice age honestamente
        |
        +-- fecha o canal com o estado correto
        +-- recebe aproximadamente 70.000 sats
```

```
Alice publica estado antigo
        |
        +-- tenta receber 90.000 sats
        |
        +-- Bob reage
               Alice pode perder o saldo inteiro
```

Podemos resumir:

| Comportamento | Resultado esperado |
| --- | --- |
| Publicar o estado atual | cada participante recupera seu saldo correto |
| Fechar cooperativamente | fundos distribuídos sem a penalidade do publicador |
| Publicar um estado revogado | peer pode utilizar o caminho de penalidade |
| Peer honesto permanece offline além da janela de reação | publicador pode conseguir gastar o output após o atraso |

A segurança não vem da promessa de que ninguém tentará trapacear. Ela vem da relação entre ganho e risco:

```
possível ganho com a fraude
        menor que
risco de perder os fundos do canal
```

Esse incentivo é muito forte, mas não é uma garantia mágica. Ele depende da capacidade do participante honesto de fazer valer as condições que já estão na blockchain.

### Prática: representando as condições de gasto

Em vez de provocar deliberadamente uma violação em um node Core Lightning, construiremos uma representação controlada.

Forçar a publicação de um estado revogado normalmente exige manipular dados antigos, restaurar backups inconsistentes ou utilizar ferramentas específicas de desenvolvimento.

Além do risco operacional, isso desviaria a aula do mecanismo que queremos compreender.

**1. Registrando os estados**

Começamos com:

| Situação | Alice | Bob |
| --- | --- | --- |
| Estado atual | 70.000 | 30.000 |
| Estado antigo | 90.000 | 10.000 |

O estado antigo oferece a Alice um ganho aparente de:

```
90.000 - 70.000 = 20.000 sats
```

**2. Construindo a commitment antiga de Alice**

```
Funding output
    100.000 sats
        |
        +-- to_local de Alice
        |      90.000 sats
        |
        +-- to_remote de Bob
               10.000 sats
```

Agora acrescentamos as condições de gasto:

```
to_local de Alice: 90.000 sats
        |
        +-- caminho normal
        |      assinatura de Alice
        |      +
        |      espera de D blocos
        |
        +-- caminho de revogação
               assinatura para a chave de revogação
               derivável por Bob
               sem esperar D blocos
```

O valor `D` representa o `to_self_delay` negociado para aquele lado do canal.

**3. Simulando os resultados**

| Situação | Alice | Bob | Consequência |
| --- | --- | --- | --- |
| Estado atual | 70.000 sats | 30.000 sats | distribuição correta |
| Estado antigo | 90.000 sats | 10.000 sats | vantajoso para Alice |
| Alice publica estado atual | recebe após o atraso aplicável | recebe seu output | fechamento normal |
| Alice publica estado antigo e Bob reage | seu `to_local` pode ser tomado | usa a chave de revogação | tentativa punida |
| Alice publica estado antigo e Bob não reage | pode retirar após o atraso | perde a janela protegida | falha operacional |

**4. A pergunta decisiva**

Por que Bob pode usar o caminho de revogação no estado antigo, mas não no estado atual?

```
Estado atual
    segredo ainda não revelado
    Bob não consegue derivar a chave de revogação

Estado antigo
    segredo já revelado
    Bob consegue derivar a chave de revogação
```

É essa diferença que transforma um mesmo tipo de output em duas situações completamente distintas:

```
commitment atual publicada
    fechamento unilateral legítimo

commitment revogada publicada
    violação punível
```

### Por que o node precisa observar a blockchain

Enquanto o canal está funcionando normalmente, o funding output permanece intacto.

Assim que ele é gasto, alguma forma de encerramento começou.

```
Canal aberto
    |
    +-- funding output continua intacto
    |      canal permanece off-chain
    |
    +-- funding output foi gasto
           examinar a transação publicada
```

O node precisa verificar se o gasto corresponde a:

- um fechamento cooperativo;
- sua própria commitment transaction atual;
- a commitment transaction atual do peer;
- uma commitment transaction revogada;
- outra situação que exija resolução on-chain.

A especificação de tratamento on-chain exige monitoramento dos outputs ainda não resolvidos. A justificativa é direta: uma vez que há fundos em risco, observar a blockchain é necessário para lidar com fechamentos unilaterais e tentativas de uso de compromissos revogados.

Isso não significa que ficar offline por alguns minutos provoque automaticamente perda de fundos.

O risco depende de vários fatores:

```
tempo offline
+
to_self_delay negociado
+
tempo de detecção
+
condições da rede Bitcoin
+
taxa da transação de resposta
```

O problema ocorre quando o node permanece incapaz de reagir por tempo suficiente para que o peer confirme o gasto normal do output atrasado.

O participante também precisa preservar os dados necessários para reconhecer estados antigos e derivar as respectivas chaves de revogação. Monitorar a blockchain sem possuir as informações do canal não é suficiente.

### Watchtowers

Uma watchtower é um serviço que observa a blockchain em nome de um participante Lightning.

Sua função é detectar a publicação de uma commitment transaction revogada e transmitir uma transação de penalidade caso o node protegido esteja offline.

```
Node Lightning
        |
        +-- fornece dados limitados sobre
        |   estados que precisam ser protegidos
        |
        +-- Watchtower
                |
                +-- observa a blockchain
                |
                +-- detecta uma violação
                |
                +-- publica a resposta
```

Uma watchtower não precisa ser custodiante.

Em um desenho adequado, ela não recebe a seed da carteira nem controle genérico sobre os fundos do usuário. Ela recebe somente as informações necessárias para reconhecer determinadas violações e publicar uma resposta previamente autorizada ou limitada pelas condições da transação.

As chaves específicas de cada commitment transaction também ajudam a permitir que o trabalho de monitoramento seja terceirizado sem revelar indiscriminadamente o conteúdo e os saldos de todos os compromissos. Os detalhes exatos dependem do protocolo e da implementação da watchtower, mas o objetivo é oferecer capacidade de reação, não custódia da carteira.

Watchtowers são especialmente relevantes para:

- carteiras móveis;
- dispositivos que ficam desligados por longos períodos;
- nodes domésticos sujeitos a falhas de energia;
- usuários que não conseguem garantir monitoramento contínuo.

Elas não eliminam todas as responsabilidades operacionais.

A watchtower também precisa estar disponível, receber dados atualizados e conseguir publicar uma transação com taxa suficiente. Ela reduz o risco associado à indisponibilidade do node, mas não transforma o canal em um sistema sem necessidades de monitoramento.

### O que realmente impede a fraude?

Podemos agora responder à pergunta deixada pela Aula 3.

> Se os estados anteriores continuam representados por transações assinadas, o que impede um participante de publicar uma versão antiga que lhe atribui mais saldo?
>

Nada impede que ele tente publicar a transação. A transação antiga pode continuar válida para o consenso Bitcoin. O que impede que essa seja uma estratégia segura é a combinação de três elementos:

```
segredo de revogação
        +
atraso na saída do publicador
        +
monitoramento da blockchain
```

O segredo dá ao participante honesto acesso ao caminho de revogação. O atraso impede que o publicador retire imediatamente o saldo que aparece na commitment transaction. O monitoramento permite detectar a violação e publicar a transação de resposta dentro da janela disponível.

```
Estado antigo publicado
        |
        +-- publicador precisa esperar
        |
        +-- peer pode reagir imediatamente
        |
        +-- tentativa de ganho
               pode resultar na perda
               dos fundos do canal
```

A revogação, portanto, não apaga o passado. Ela faz com que tentar reutilizá-lo seja economicamente perigoso.

### Conclusão

Nesta aula, vimos que as commitment transactions antigas não desaparecem quando o canal avança para um novo estado. Elas podem continuar tecnicamente publicáveis e válidas segundo o consenso Bitcoin.

A segurança vem das condições construídas nos outputs:

- o saldo do publicador aparece em uma saída `to_local`;
- o caminho normal dessa saída possui um atraso relativo;
- cada estado utiliza informações próprias de revogação;
- quando o estado é substituído, o peer recebe o segredo correspondente;
- se o estado revogado for publicado, o peer pode usar o caminho de penalidade;
- essa resposta precisa ser efetivamente publicada e confirmada.

Com isso, o protocolo protege a sequência de estados enquanto o canal permanece aberto. Mas um canal não permanece aberto para sempre.

Ele pode ser encerrado cooperativamente, fechado unilateralmente com o estado atual ou levado a diferentes formas de resolução on-chain.

Na próxima aula, acompanharemos o ciclo de vida do canal e estudaremos como fechamentos cooperativos e unilaterais transformam novamente o saldo off-chain em outputs controlados diretamente na blockchain.


Escrito por:  

Rafael Penna
