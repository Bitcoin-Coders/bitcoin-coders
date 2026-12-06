# Regras de Relay e Proteções de Rede

por Rafael Santos

Atualizado em: 19/02/2026 ∙ 30 min leitura

Nos artigos anteriores, estabelecemos uma separação fundamental: **consensus define o que é válido para o protocolo**, enquanto **policy define o que cada node está disposto a aceitar e compartilhar**.

Essa distinção ganha sua forma operacional mais concreta na camada de relay.

O relay é o mecanismo que decide se uma transação será propagada pela rede. Ele não determina validade absoluta. Ele determina algo igualmente importante: **se aquela transação merece consumir recursos da rede e dos nodes que a compõem**.

Essa decisão envolve CPU, memória, largura de banda e, sobretudo, a integridade operacional do node.

Neste artigo, vamos explorar como o Bitcoin Core implementa essa camada de defesa e propagação.

### Relay no Bitcoin Core: validação não implica propagação

Quando um node recebe uma transação, existem duas decisões distintas:

1. Ela é válida sob consensus?
2. Ela deve ser propagada para outros peers?

Essas decisões são independentes. Uma transação pode ser perfeitamente válida sob consensus e ainda assim não ser propagada. O relay é uma decisão local, baseada em policy.

O fluxo conceitual no Core é:

```
TX recebida da rede
    ↓
ProcessMessage(TX)        net_processing.cpp
    ↓
Validação estrutural inicial
    ↓
AcceptToMemoryPool(...)   validation.cpp
    ↓
Consensus checks
    ↓
Policy checks
    ↓
Aceitação na mempool
    ↓
Relay para peers
```

O relay só ocorre após a aceitação na mempool.

A função `AcceptToMemoryPool`, definida em `validation.cpp`, é responsável por:

- validar a transação sob regras de consensus
- aplicar regras de policy
- inserir a transação na mempool

Ela **não realiza propagação na rede**.

A decisão de relay ocorre posteriormente, no subsistema de rede, dentro do:

```bash
net_processing.cpp
```

Mais especificamente, no `PeerManagerImpl`.

---

Após a aceitação na mempool, o `PeerManagerImpl` agenda a propagação da transação para outros peers.

No código, isso não aparece como um único bloco explícito do tipo:

```cpp
if (AcceptToMemoryPool(...)) {
    RelayTransaction(...);
}
```

Esse trecho é uma **simplificação conceitual**.

Na implementação real:

- `AcceptToMemoryPool` retorna sucesso
- a transação passa a existir na mempool
- o `PeerManagerImpl` utiliza estruturas internas (como `m_tx_relay`) para:
    - registrar a transação para anúncio
    - decidir quando e para quem anunciar

A propagação ocorre via:

- anúncios (`INV`)
- seguidos de requisições (`GETDATA`)

### Relay como extensão natural da Policy

Policy define o que um node aceita na sua mempool. Relay propaga apenas aquilo que foi aceito. Isso cria uma relação direta:

```
Mempool acceptance → Relay eligibility
```

A função central nesse processo é:

```cpp
bool AcceptToMemoryPool(...)
```

Ela executa tanto verificações de consensus quanto verificações de policy.

Internamente, ela chama funções como:

```cpp
IsStandardTx(tx, reason);
IsDust(txout, dustRelayFee);
GetTransactionWeight(tx);
GetSigOpCost(tx);
```

Se qualquer uma dessas verificações falhar, a transação não entra na mempool. E, consequentemente, não é relayada. Isso significa que o relay não propaga tudo que é válido. Ele propaga tudo que é válido **e aceitável sob policy local**. Esse é um mecanismo essencial de defesa.

### Dust: protegendo o UTXO set contra crescimento abusivo

Um dos mecanismos mais importantes de policy é o conceito de dust. Dust refere-se a outputs tão pequenos que o custo de gastá-los no futuro seria maior do que seu valor.

Por exemplo:

```
output: 100 satoshis
custo futuro de gasto: 150 satoshis em fee

resultado: economicamente irracional
```

Outputs assim tendem a permanecer permanentemente no UTXO set. Isso cria um problema estrutural. O UTXO set precisa ser mantido em memória ou armazenamento rápido para validação eficiente. Seu crescimento impacta diretamente o custo operacional de todos os nodes. Dust é, portanto, um vetor potencial de ataque.

Um atacante poderia criar milhões de outputs pequenos, inflando o UTXO set e degradando a rede. O Core previne isso usando a função:

```cpp
bool IsDust(const CTxOut& txout, const CFeeRate& dustRelayFee);
```

Essa função estima o custo futuro de gastar o output e compara com seu valor. Se o output for considerado dust, a transação é rejeitada pela policy.

Importante:

- Dust não é inválido por consensus.
- Um minerador pode incluí-lo em um bloco.
- Mas nodes padrão não propagam transações contendo dust.

Isso impede que o spam se propague pela rede. O relay, portanto, atua como filtro econômico.

### Limites operacionais: tamanho, peso e custo computacional

Consensus define limites máximos absolutos. Policy define limites mais restritivos.

Isso protege os nodes contra transações que, embora válidas, sejam operacionalmente perigosas.

Por exemplo, o peso da transação é verificado usando:

```cpp
int64_t weight = GetTransactionWeight(tx);
```

Policy impõe limites padrão para relay. Transações excessivamente grandes são rejeitadas antes de entrarem na mempool. O mesmo ocorre com SigOps, que representam o custo computacional de validação de assinaturas:

```cpp
int64_t sigops = GetSigOpCost(tx, ...);
```

Assinaturas são uma das operações mais caras do ponto de vista de CPU. Uma transação com muitas operações de assinatura pode ser usada para criar ataques de exaustão de CPU. Policy limita esse custo antes que a transação seja aceita. Isso cria uma camada de proteção preventiva. Consensus impede blocos inválidos. Policy impede ataques operacionais antes que eles cheguem a esse ponto.

### Proteções contra DoS na camada de relay

Relay é um dos principais pontos de defesa contra ataques de negação de serviço.

Cada transação recebida consome recursos:

- CPU para validação
- memória para armazenamento
- largura de banda para propagação

Sem proteções, um atacante poderia saturar nodes com transações inúteis. O Core implementa múltiplos mecanismos de defesa. Primeiro, há validação antecipada. Transações são analisadas antes de qualquer relay:

```cpp
if (!CheckTransaction(tx, state))
    return false;
```

Depois, há verificações de standardness:

```cpp
if (!IsStandardTx(tx, reason))
    return false;
```

Isso bloqueia construções incomuns ou potencialmente abusivas. Além disso, o relay depende de taxa mínima. Transações com fee abaixo do mínimo configurado não são aceitas:

```cpp
if (txFeeRate < minRelayTxFee)
    return false;
```

Isso impede spam gratuito.

Outro mecanismo importante é o controle de substituições (RBF). Transações que tentam substituir outras precisam cumprir regras específicas. Isso evita churn excessivo na mempool e na rede. Esses mecanismos atuam como filtros progressivos. Cada filtro reduz a superfície de ataque. O relay é o ponto onde esses filtros convergem.

### Relay e o papel central da mempool

A mempool é o repositório de transações candidatas a mineração. Mas ela também desempenha outro papel: Ela define o universo de transações relayáveis. Uma transação só é relayada se estiver na mempool.

Isso cria um vínculo direto:

```
AcceptToMemoryPool → RelayTransaction → INV → GETDATA → TX propagation
```

Nem toda transação recebida entra na mempool. E nem toda transação válida é relayada. Cada node mantém sua própria mempool e toma decisões locais. Isso cria diversidade na rede.

Essa diversidade é uma propriedade de segurança. Ela impede que ataques se propaguem uniformemente. Relay é, portanto, um mecanismo emergente da interação entre policy, mempool e rede.

### Relay como mecanismo de defesa e propagação

Relay não é apenas um mecanismo de propagação. Ele é um mecanismo de defesa.

Ele protege:

- a mempool
- o UTXO set
- a CPU do node
- a memória
- a largura de banda
- a estabilidade da rede

Consensus garante que blocos inválidos não sejam aceitos. Policy garante que transações abusivas não sejam propagadas. Relay é a materialização operacional dessa policy. Ele é o elo entre validação e rede. Ele determina o que se torna parte do fluxo econômico ativo do sistema.

Sem relay, não haveria coordenação eficiente entre nodes. Sem policy, relay se tornaria um vetor de ataque. Juntos, eles criam um sistema resiliente.

---

Até aqui, vimos como relay concretiza a policy no domínio da rede. Ao decidir o que entra na mempool e o que será propagado a peers, o node transforma critérios locais de aceitabilidade em circulação econômica efetiva. Esse mecanismo atua na fronteira entre validação e distribuição, protegendo recursos computacionais, limitando superfícies de ataque e impondo disciplina operacional antes mesmo da mineração.

Mas o relay é apenas o ponto de entrada.

Uma vez aceita, a transação passa a integrar uma estrutura interna complexa e altamente organizada: a mempool. É nela que conflitos são resolvidos, dependências são rastreadas, taxas são comparadas e substituições são avaliadas. A mempool não é apenas um buffer temporário, ela é o ambiente onde prioridades econômicas são calculadas e onde a próxima composição de bloco começa a tomar forma.

Compreender relay é entender o filtro.
Compreender a mempool é entender o mecanismo.

No próximo artigo, abriremos essa estrutura em detalhes. Vamos explorar como o Bitcoin Core organiza internamente sua mempool, como mantém consistência sob concorrência e conflitos, e como prepara transações para se tornarem parte permanente da blockchain.

![IMG-20250722-WA0010.jpg](../assets/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
