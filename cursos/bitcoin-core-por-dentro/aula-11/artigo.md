# Consensus vs Policy: Validade Global e Comportamento Local

por Rafael Santos

Atualizado em: 19/02/2026 ∙ 30 min leitura

Nos artigos anteriores, exploramos como o Bitcoin Core valida blocos, executa scripts e garante que todas as regras de consenso sejam aplicadas de forma determinística. Vimos como `validation.cpp` organiza o pipeline estrutural de verificação e como a Script Engine impõe validade criptográfica e semântica às transações.

Até aqui, tudo girava em torno de uma pergunta central: **isso é válido ou inválido segundo as regras globais do protocolo?**

Mas existe uma segunda camada de decisões dentro do Bitcoin Core que não responde a essa pergunta. Ela responde outra:

> “Mesmo sendo válido, eu quero aceitar, armazenar e propagar isso?”
>

Essa é a camada chamada **Policy**.

Entender a distinção entre consensus e policy é essencial para compreender a arquitetura real do node. Sem essa distinção, muitos comportamentos da rede parecem inconsistentes, como transações válidas que não se propagam.

### Consensus: validade global obrigatória

Consensus define as regras que todos os nodes devem aplicar para manter uma única blockchain coerente. Essas regras estão principalmente em `validation.cpp`, `consensus/` e `script/`, e são executadas por funções como:

```cpp
CheckTransaction(...)
CheckBlock(...)
CheckInputScripts(...)
ConnectBlock(...)
```

Elas determinam, de forma binária e determinística, se uma transação ou bloco é válido. Se uma regra de consensus falha:

- o bloco é inválido
- a transação é inválida
- nenhum node honesto pode aceitá-lo

Consensus não é opcional, não é configurável e não varia entre nodes. Ele é a base imutável do protocolo. Essa camada é responsável por propriedades como:

- ausência de double spend
- validade criptográfica de assinaturas
- respeito ao limite de peso de bloco
- maturidade de coinbase
- integridade estrutural

Consensus decide o que pode entrar na blockchain.

### Policy: comportamento local e proteção operacional

Policy, por outro lado, não determina validade global. Ela determina o comportamento local do node. Policy responde perguntas como:

- devo aceitar essa transação na minha mempool?
- devo propagá-la para meus peers?
- devo gastar memória armazenando isso?

Essas decisões acontecem principalmente antes da inserção na mempool, dentro de:

```cpp
AcceptToMemoryPool(...)
```

O fluxo conceitual é:

```
TX recebida
   ↓
Checagens de consensus
   ↓
Checagens de policy
   ↓
Aceitação na mempool
```

A diferença arquitetural fundamental é:

> Uma transação pode ser válida por consensus, mas rejeitada por policy.
>

Isso não cria divergência de blockchain. Apenas significa que aquele node específico decidiu não armazenar ou relatar a transação.

### Onde policy está no código

A maior parte da lógica de policy está concentrada em:

```
src/policy/
```

Ali encontramos funções como:

```cpp
IsStandardTx(...)
AreInputsStandard(...)
IsDust(...)
GetVirtualTransactionSize(...)
```

Essas funções não determinam validade global. Elas determinam **standardness,** um conceito central da policy.

Durante o processamento da mempool, o Core executa algo conceitualmente semelhante a:

```cpp
if (!CheckTransaction(tx))
    reject(); // consensus

if (!IsStandardTx(tx))
    reject(); // policy

if (IsDust(tx))
    reject(); // policy

if (fee < minRelayFee)
    reject(); // policy
```

Consensus é obrigatório.

Policy é uma camada adicional.

### Standardness e a minimização da superfície de ataque

Nem toda transação válida é considerada “standard”. Standardness é um subconjunto do espaço de transações válidas:

```
Standard ⊂ Valid
```

Uma transação pode ser perfeitamente válida segundo as regras de consensus (assinaturas corretas, estrutura íntegra, nenhuma violação de regras globais) e ainda assim não seguir os padrões operacionais definidos pelo Bitcoin Core para aceitação na mempool.

É aqui que entra o conceito de *standardness*, implementado principalmente por funções como:

```cpp
IsStandardTx(...)
AreInputsStandard(...)
IsDust(...)
```

Essas funções não determinam validade global. Elas determinam se uma transação é adequada para ser armazenada e propagada.

Exemplos clássicos de transações válidas, mas não-standard, incluem:

- outputs muito pequenos (dust), que aumentam o UTXO set sem utilidade econômica real
- scripts incomuns ou raramente utilizados
- construções que elevam significativamente o custo de processamento
- combinações exóticas que exploram edge cases do interpretador

Consensus permite essas construções porque seu papel é garantir coerência global, não eficiência operacional. Policy filtra essas construções. E a razão é direta: reduzir a superfície de ataque do node.

Sem essa camada, um atacante poderia inundar a rede com grandes volumes de transações válidas, mas operacionalmente nocivas, como transações que:

- consomem CPU intensivamente
- ocupam memória da mempool
- aumentam o UTXO set desnecessariamente
- consomem largura de banda via relay

Consensus não impede esse tipo de abuso, porque consensus só se preocupa com validade estrutural e criptográfica. Ele responde “isso é válido?”. Ele não responde “isso é saudável para operar?”.

Policy introduz restrições adicionais exatamente para proteger recursos locais. Ela funciona como um firewall lógico interno do node. É importante notar a distinção: Policy não protege a blockchain. Policy protege o processo de operação do node. Essa distinção preserva a coerência global do sistema enquanto permite que cada node mantenha sua própria integridade operacional.

### Policy de Fees, Relay e Controle Econômico

Policy não regula apenas formato e complexidade de scripts. Ela também regula o comportamento econômico do relay.

O Bitcoin Core não é apenas um validador de regras, ele é um participante ativo da rede. Cada transação que ele aceita na mempool ocupa memória, consome CPU para validação e é retransmitida para peers.

Por isso, a policy introduz um filtro econômico.

Parâmetros como:

- `minrelaytxfee`
- `incrementalrelayfee`

definem o custo mínimo para que uma transação seja considerada digna de armazenamento e propagação.

Se uma transação paga uma taxa abaixo de `minrelaytxfee`, ela pode ser rejeitada pela policy mesmo sendo perfeitamente válida por consensus. Nada impede que um minerador a inclua em um bloco. Mas o node pode decidir não armazená-la nem propagá-la.

Isso transforma a mempool em um ambiente economicamente regulado.

O mesmo vale para substituições via Replace-by-Fee (RBF). Consensus permite que uma transação seja substituída por outra que gaste os mesmos inputs. Não há nada no consenso que exija uma taxa maior para a substituição.

Mas a policy impõe critérios adicionais. Para que uma substituição seja aceita, ela precisa:

- pagar taxa total maior que a original
- pagar pelo menos o `incrementalrelayfee`
- não introduzir conflitos excessivos

Essas restrições evitam spam de substituições e protegem a mempool contra churn, o fenômeno em que transações são constantemente substituídas apenas para forçar revalidação e consumo de recursos.

Mais uma vez, a distinção aparece com clareza: Consensus permite. Policy regula o custo operacional. Essa camada econômica da policy é fundamental para manter a rede saudável sob carga real.

### **Policy e Soft Forks: Preparação e Transição**

Existe um segundo papel, menos visível, mas arquiteturalmente sofisticado da policy: preparar o terreno para mudanças futuras de consenso.

Uma soft fork introduz regras mais restritivas. Ela transforma algo que antes era válido em algo inválido sob determinadas condições.

Mas ativar uma nova regra de consenso é delicado. Se a rede começar a produzir transações que exploram comportamentos que em breve se tornarão inválidos, o risco de fragmentação aumenta.

A policy ajuda a suavizar essa transição.

Antes que uma regra se torne obrigatória por consensus, nodes podem começar a rejeitar certos padrões por policy. Nesse estágio, o comportamento é:

- válido por consensus
- rejeitado por policy

Isso cria um período de adaptação natural.

Desenvolvedores, carteiras e serviços passam a evitar aquele padrão porque ele deixa de se propagar facilmente pela rede. Quando a soft fork finalmente ativa, o número de transações que dependem do comportamento antigo já é mínimo.

Arquiteturalmente, isso cria uma sequência elegante:

**Fase 1**: permitido por consensus, desincentivado por policy

**Fase 2**: proibido por consensus

Policy atua como amortecedor de mudanças.

Importante reforçar: policy nunca altera consenso histórico. Ela não pode tornar inválido algo já confirmado em bloco. Ela apenas controla o comportamento pré-confirmação, no domínio da mempool e do relay.

Essa separação garante duas propriedades simultâneas:

- estabilidade global do protocolo
- flexibilidade evolutiva da implementação

---

Podemos resumir a arquitetura assim:

Consensus é o núcleo imutável que mantém todos os nodes sincronizados.

Policy é a camada defensiva que protege cada node individualmente.

Consensus decide:

> “Isso é válido?”
>

Policy decide:

> “Mesmo sendo válido, eu aceito e propago?”
>

Policy nunca pode tornar válido algo inválido. Mas pode rejeitar algo válido. Essa assimetria é fundamental. Ela preserva a coerência global enquanto permite flexibilidade operacional local.

Até aqui, tratamos policy como conceito arquitetural. Mas na prática, policy se manifesta principalmente na mempool e no relay. É ali que decisões são tomadas em tempo real.

É ali que:

- taxas são comparadas
- conflitos são avaliados
- substituições são analisadas
- limites de memória são aplicados

No próximo artigo, mergulharemos exatamente nesse ponto: como as regras de relay funcionam, como a rede propaga transações, e como o Bitcoin Core protege sua superfície de rede.

Consensus mantém a blockchain íntegra. Policy mantém o node operacional. E é na fronteira entre policy e relay que a engenharia do sistema realmente ganha vida.

![IMG-20250722-WA0010.jpg](../assets/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
