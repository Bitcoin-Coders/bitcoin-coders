# 📖 Artigos — Bitcoin Coders

> Explorações técnicas sobre o funcionamento do Bitcoin utilizando **Bitcoin Core**, **bitcoin-cli** e experimentos práticos em redes de teste.

---

# 🧠 Visão Geral

A seção **Artigos do Bitcoin Coders** reúne textos técnicos que exploram o funcionamento do Bitcoin **na prática**, utilizando diretamente o **Bitcoin Core**.

Os artigos combinam:

- experimentos com **bitcoin-cli**
- análise de **transações e UTXOs**
- exploração de **carteiras e endereços**
- testes em **signet, testnet e regtest**

O objetivo é permitir que desenvolvedores entendam o protocolo **operando um node real**, observando como o Bitcoin funciona de dentro para fora.

---

# ⚙️ Série — Bitcoin na Prática com Bitcoin-cli

Uma série de artigos progressivos que exploram os fundamentos do Bitcoin utilizando diretamente o **Bitcoin-cli** e sua interface de linha de comando.

---

## 🧱 Nó Bitcoin com Bitcoin Core: instalação, bitcoind e bitcoin-cli (primeiros passos)

[**Acesse o artigo aqui**](./artigo01-no-bitcoin.md)

**Resumo**

Introdução ao Bitcoin Core e ao funcionamento de um node Bitcoin. O artigo mostra como instalar o software, iniciar o daemon `bitcoind` e interagir com o node usando `bitcoin-cli`.

**O que você aprende**

- O que é um node Bitcoin
- Diferença entre Bitcoin Core e outras implementações
- Instalação do Bitcoin Core
- Uso do `bitcoind`
- Primeiros comandos com `bitcoin-cli`

---

## 🌐 Mainnet, Testnet, Signet e Regtest: o universo das redes Bitcoin

[**Acesse o artigo aqui**](./artigo02-redes-bitcoin.md)

**Resumo**

Explora as diferentes redes do ecossistema Bitcoin e suas aplicações para desenvolvimento, testes e experimentação.

**O que você aprende**

- Diferença entre **mainnet, testnet, signet e regtest**
- Quando usar cada rede
- Como iniciar um node em cada ambiente
- Vantagens da **signet para experimentação**

---

## 💼 Como funciona uma carteira no Bitcoin Core: chaves, endereços e UTXOs

[**Acesse o artigo aqui**](./artigo03-carteira-bitcoin.md)

**Resumo**

Explora como o Bitcoin Core gerencia fundos internamente, mostrando como chaves, endereços e UTXOs se relacionam dentro de uma carteira.

**O que você aprende**

- Estrutura de uma carteira Bitcoin
- Relação entre **chaves privadas, chaves públicas e endereços**
- Modelo **UTXO**
- Como o Bitcoin Core rastreia saldos

---

## 🧾 Explorando os tipos de endereços no Bitcoin Core (Parte 1): Legacy

[**Acesse o artigo aqui**](./artigo04-endereços-bitcoin.md)

**Resumo**

Analisa os primeiros formatos de endereços utilizados no Bitcoin e como eles aparecem na prática dentro do Bitcoin Core.

**O que você aprende**

- Endereços **Legacy (P2PKH)**
- Estrutura Base58
- Scripts associados aos endereços
- Compatibilidade com nodes e carteiras

---

## 🔑 HD Wallets e Descriptor Wallets: a evolução da geração de endereços das carteiras do Bitcoin Core

[**Acesse o artigo aqui**](./artigo05-HD-Wallets.md)

**Resumo**

Explora a evolução das carteiras no Bitcoin Core, da geração simples de chaves até o modelo moderno baseado em **descriptors**.

**O que você aprende**

- HD Wallets e derivação de chaves
- Seeds e árvores de derivação
- Descriptor Wallets
- Como o Bitcoin Core gerencia endereços modernos

---

## ⚡ SegWit: teoria e prática na Signet

[**Acesse o artigo aqui**](./artigo06-segwit.md)

**Resumo**

Introduz o SegWit e mostra como ele altera a estrutura das transações, além de demonstrar sua utilização em uma rede de teste.

**O que você aprende**

- O que é **Segregated Witness**
- Estrutura de transações SegWit
- Witness e weight
- Benefícios do SegWit
- Experimentos em **signet**

---

## 🔎 Explorando Transações no Bitcoin Core

[**Acesse o artigo aqui**](./artigo07-explorando-transações.md)

**Resumo**

Analisa a estrutura de uma transação Bitcoin e como ela pode ser observada diretamente pelo node.

**O que você aprende**

- Estrutura de uma transação
- Inputs e outputs
- Scripts envolvidos
- Relação com o modelo UTXO

---

## 🧪 Construindo Transações no Bitcoin Core

[**Acesse o artigo aqui**](./artigo08-construindo-transações.md)

**Resumo**

Mostra como criar transações manualmente usando o Bitcoin Core, permitindo controle detalhado sobre inputs, outputs e taxas.

**O que você aprende**

- Criação de **transações brutas**
- Uso de `createrawtransaction`
- Assinatura de transações
- Envio manual de transações

---

## 💰 Taxas, Mempool e Estratégias de Confirmação

[**Acesse o artigo aqui**](./artigo09-taxas-mempool.md)

**Resumo**

Explora o papel das taxas no Bitcoin e como a mempool influencia o tempo de confirmação das transações.

**O que você aprende**

- Como as taxas são calculadas
- Funcionamento da **mempool**
- Estratégias de confirmação
- RBF e CPFP

---

## 🔐 Transferências Avançadas e Segurança

[**Acesse o artigo aqui**](./artigo10-transferências-avançadas.md)

**Resumo**

Explora mecanismos avançados de segurança e controle de gastos no Bitcoin. O artigo apresenta ferramentas que permitem construir transações mais seguras e flexíveis, incluindo **PSBT**, **multisig** e **timelocks**, mostrando como esses recursos são usados para coordenação entre múltiplos participantes, proteção de fundos e criação de políticas de gasto mais sofisticadas.

**O que você aprende**

- O que são **PSBTs (Partially Signed Bitcoin Transactions)** e quando utilizá-las
- Como funciona o modelo **multisig** e suas aplicações em segurança
- Diferença entre assinaturas parciais e finais em transações
- Como funcionam **timelocks** (`CLTV` e `CSV`)
- Como essas ferramentas permitem criar políticas de gasto mais seguras

---

## 🔐 Introdução a Scripts e Assinaturas

[**Acesse o artigo aqui**](./artigo11-Introdução-a-Scripts-e-Assinaturas.md)

**Resumo**

Apresenta os fundamentos que permitem ao Bitcoin verificar quem está autorizado a gastar fundos. O artigo introduz o **Bitcoin Script**, explica o papel das **chaves públicas e privadas**, e mostra como as **assinaturas digitais** são usadas para provar a autorização de uma transação. Ao final, um exemplo prático com **bitcoin-cli** demonstra como esses elementos aparecem na validação real de uma transação.

**O que você aprende**

- O que é o **Bitcoin Script** e qual seu papel nas regras de gasto
- Como funcionam **chaves privadas e chaves públicas** no Bitcoin
- Como as **assinaturas digitais** provam a autorização de uma transação
- Como o node valida uma transação utilizando scripts e assinaturas
- Como observar esses elementos na prática usando **bitcoin-cli**

---

## ⚙️ Bitcoin Script: Máquina de Execução e Pilha

[**Acesse o artigo aqui**](./artigo12-Bitcoin-Script.md)

**Resumo**

Explora como o Bitcoin realmente executa scripts durante a validação de uma transação. O artigo apresenta a **máquina de execução do Bitcoin Script**, explicando como a pilha é utilizada para processar dados e opcodes. A partir da anatomia da pilha principal e da pilha alternativa, você acompanha como as operações são avaliadas passo a passo e como diferentes instruções transformam o estado da execução. Ao final, exemplos em **simuladores de script** ajudam a visualizar o comportamento real dos scripts.

**O que você aprende**

- Como funciona a **máquina de execução do Bitcoin Script**
- A estrutura da **pilha principal**
- Como os **opcodes** manipulam dados e controlam o fluxo de execução
- Como os scripts são avaliados durante a validação de transações
- Como explorar e testar scripts usando **simuladores de Bitcoin Script**

---

## 🔐 Scripts Condicionais e Contratos Base

[**Acesse o artigo aqui**](./artigo13-Scripts-Condicionais-e-Contratos-Base.md)

**Resumo**

Explora como o Bitcoin permite construir regras de gasto mais sofisticadas utilizando **Bitcoin Script**. O artigo mostra como a pilha pode representar diferentes condições de validação, introduzindo estruturas como **multisig**, **timelocks** e fluxos condicionais. A partir disso, você entende como o Bitcoin implementa contratos básicos sem estado, incluindo exemplos como **scripts duais**, onde múltiplos caminhos de gasto são possíveis dependendo das condições atendidas.

**O que você aprende**

- Como a **pilha representa regras de gasto** no Bitcoin Script
- Como funciona o **multisig** com `OP_CHECKMULTISIG`
- O que são **timelocks** e como restringem o gasto no tempo
- Uso de `OP_CHECKLOCKTIMEVERIFY (CLTV)` para bloqueio de transações
- Estruturas condicionais com `OP_IF`, `OP_ELSE` e `OP_ENDIF`
- Como construir **scripts duais** com múltiplos caminhos de validação

---

## 🔑 Como os Scripts se transformam em Endereços no Bitcoin

[**Acesse o artigo aqui**](./artigo14-Como-os-Scripts-se-transformam-em-Endereços-no-Bitcoin.md)

**Resumo**

Explica como os endereços Bitcoin são derivados de scripts e representam, na prática, **condições de gasto**. O artigo percorre o caminho completo: da definição do “cadeado” (a regra de gasto), passando pela construção do `scriptPubKey`, até o processo de “envelopar” esse script em um endereço. Também mostra como decodificar um endereço para entender qual script ele representa, finalizando com um exemplo prático no **Bitcoin Core**.

**O que você aprende**

- Como definir a **condição de gasto** (o “cadeado”) de um script
- Como o `scriptPubKey` representa essa condição em código
- Como scripts são **convertidos em endereços** (Base58, Bech32)
- Como **interpretar e decodificar** um endereço Bitcoin
- Como observar todo esse processo na prática usando **bitcoin-cli**

---

## 🔐 Assinaturas no Bitcoin: o elo entre posse e gasto

[**Acesse o artigo aqui**](./artigo15-Assinaturas-no-Bitcoin.md)

**Resumo**

Explica como as assinaturas digitais conectam a posse de uma chave à autorização de gasto no Bitcoin. O artigo mostra onde a assinatura aparece dentro de uma transação, como ocorre o ciclo completo de validação e o que exatamente é assinado durante esse processo. Ao final, exemplos práticos com **bitcoin-cli** permitem observar essas estruturas diretamente no funcionamento real do node.

**O que você aprende**

- Onde a **assinatura digital aparece** na estrutura de uma transação
- Como funciona o **ciclo de validação** no Bitcoin
- O que é **efetivamente assinado** (SIGHASH e partes da transação)
- Como o node verifica a autorização de gasto
- Como explorar assinaturas na prática usando **bitcoin-cli**

---

## 🔐 ECDSA no Bitcoin: anatomia da assinatura

[**Acesse o artigo aqui**](./artigo16-ECDSA-no-Bitcoin.md)

**Resumo**

Explora em profundidade como funcionam as assinaturas digitais no Bitcoin a partir do algoritmo **ECDSA**. O artigo apresenta o propósito fundamental de uma assinatura, provar a posse de uma chave privada sem revelá-la, e explica como isso é possível usando criptografia de curva elíptica. A partir da curva **secp256k1**, você entende como o ECDSA gera e valida assinaturas, finalizando com um exemplo prático em **Python**.

**O que você aprende**

- O propósito de uma **assinatura digital** no Bitcoin
- Como funciona a curva elíptica **secp256k1**
- Como o algoritmo **ECDSA** gera e valida assinaturas
- Como a posse da chave privada é provada sem revelá-la
- Como implementar e observar assinaturas na prática com **Python**

---

## 🔐 O formato DER e o SIGHASH nas assinaturas Bitcoin

[**Acesse o artigo aqui**](./artigo17-formato-DER-e-SIGHASH.md)

**Resumo**

Explora como o Bitcoin padroniza e valida assinaturas digitais através do **formato DER** e do mecanismo de **SIGHASH**. O artigo mostra por que o uso de DER é essencial para garantir consistência e segurança, detalha a estrutura interna das assinaturas e explica como o Bitcoin calcula o **hash (preimage)** que será efetivamente assinado. Também aborda regras de consenso como **low-S** e finaliza com a análise de um **scriptSig real**, desmontando cada componente da assinatura.

**O que você aprende**

- Por que o Bitcoin utiliza o **formato DER** para assinaturas
- A **estrutura interna** de uma assinatura DER
- Como o Bitcoin constrói o **hash (preimage)** que será assinado
- O papel do **SIGHASH** na definição do que está sendo assinado
- Regras de consenso como **assinaturas canônicas (low-S)**
- Como analisar uma assinatura real a partir de um **scriptSig**

---

## 🔐 Schnorr e Taproot: a nova era das assinaturas

[**Acesse o artigo aqui**](./artigo18-Schnorr-e-Taproot.md)

**Resumo**

Explora a evolução das assinaturas no Bitcoin com a introdução do **Schnorr** e do **Taproot**. O artigo mostra por que o ECDSA possuía limitações e como o Schnorr (BIP340) traz simplicidade, eficiência e novas possibilidades. A partir disso, você entende como o Taproot unifica saídas, incorpora **MAST** para scripts mais eficientes e introduz o **Tapscript (BIP342)** como base para o futuro do protocolo. Ao final, um exemplo prático na **Signet** mostra como um gasto Taproot aparece no Bitcoin real.

**O que você aprende**

- Por que o Bitcoin evoluiu além do **ECDSA**
- O que muda com o **Schnorr (BIP340)**
- Como o **Taproot** unifica saídas (Pay-to-Pubkey)
- O papel do **MAST** (Merkle Abstract Syntax Tree)
- Como são estruturados o **scriptPubKey** e o **witness** no Taproot
- Como ocorre a **verificação de uma transação Taproot**
- O que é o **Tapscript (BIP342)** e por que ele é mais flexível
- Como um gasto Taproot aparece na prática (Signet)

---

## ⛓️ Blocos Bitcoin

[**Acesse o artigo aqui**](./artigo19-Blocos-Bitcoin.md)

**Resumo**

Apresenta a estrutura e o papel dos blocos no funcionamento do Bitcoin. O artigo explica o que é um bloco, como ele organiza transações e como é validado pelos nodes. A partir da análise do **header de 80 bytes**, você entende como funcionam elementos como **nonce, target e bits**, que sustentam a **Proof of Work**. Também mostra por que minerar é, na prática, encontrar um hash válido e como blocos são construídos antes de serem propagados pela rede, incluindo exemplos com **bitcoin-cli**.

**O que você aprende**

- O que é um **bloco Bitcoin** e qual seu papel na rede
- Como explorar blocos usando **bitcoin-cli**
- Estrutura completa do **block header (80 bytes)**
- Como funcionam **nonce, target e bits**
- Por que minerar é encontrar um **hash válido**
- Como ocorre a **construção de blocos** pelos mineradores

---

## ⛏️ Mineração na prática: minerando blocos na regtest com bitcoin-cli

[**Acesse o artigo aqui**](./artigo20-Mineração-na-prática.md)

**Resumo**

Mostra na prática como funciona o processo de mineração no Bitcoin utilizando o ambiente **regtest** e o **bitcoin-cli**. O artigo percorre todo o fluxo de construção de um bloco: desde a verificação do estado da blockchain, passando pela obtenção do template, montagem da **coinbase**, construção do header e execução da Proof of Work. Ao final, um minerador em **Python** demonstra como encontrar um hash válido e submeter o bloco com `submitblock`.

**O que você aprende**

- Como funciona a **mineração em regtest** com controle total do ambiente
- Como verificar o estado atual da blockchain via **bitcoin-cli**
- Como obter e interpretar o **getblocktemplate**
- Como construir uma **transação coinbase**
- Como montar o **header do bloco**
- Como implementar um minerador simples em **Python**
- Como enviar e validar um bloco com `submitblock`

---

## 🌐 P2P Bitcoin: como nodes conversam

[**Acesse o artigo aqui**](./artigo21-P2P-Bitcoin.md)

**Resumo**

Explora como os nodes Bitcoin se comunicam diretamente na rede **P2P**, sem intermediários. O artigo mostra que cada node atua simultaneamente como cliente, servidor, validador e retransmissor, e explica por que o **RPC não faz parte da rede Bitcoin**. A partir das mensagens do protocolo (`version`, `inv`, `tx`, `block`, etc.), você entende como dados são anunciados, solicitados e propagados em um grafo dinâmico de conexões. Também são apresentados exemplos práticos de conexão entre nodes e observação do tráfego real com ferramentas como **tcpdump**.

**O que você aprende**

- Os diferentes papéis de um **node Bitcoin** na rede
- Por que o **RPC não faz parte da rede P2P**
- Quais são as principais **mensagens do protocolo Bitcoin**
- Como funciona a **topologia dinâmica da rede**
- Por que a propagação ocorre por **anúncio (inv) e não envio direto**
- Como o modelo de **confiança zero** exige validação completa
- Como estabelecer **conexões P2P entre nodes**
- Como observar o tráfego real da rede com **tcpdump**

---

## ⚖️ Chainstate, validação e políticas

[**Acesse o artigo aqui**](artigo22-Chainstate-validação-e-políticas.md)

**Resumo**

Explora como o Bitcoin Core mantém o estado da blockchain e toma decisões sobre o que aceitar ou rejeitar. O artigo apresenta o **chainstate** como o estado vivo do sistema, explica como a **validação incremental** ocorre à medida que novos blocos e transações chegam e mostra como forks e reorgs são tratados. Também destaca o papel da **mempool** e da **policy layer**, evidenciando que nem toda transação válida pelo consenso é necessariamente aceita pelo node. Ao final, um experimento prático demonstra esse comportamento na prática.

**O que você aprende**

- O que é o **chainstate** e como ele representa o estado atual do Bitcoin
- Como funciona a **validação incremental** de blocos e transações
- Como verificar a **saúde da blockchain** com bitcoin-cli
- O que são **forks, reorgs e pontas da chain**
- O papel da **mempool** no fluxo das transações
- Diferença entre **regras de consenso e políticas locais (policy)**
- Por que uma transação válida pode ser **rejeitada pelo node**
- Como observar esse comportamento em um **experimento prático**

---

## 🚀 Bitcoin Core v31 na prática: o que mudou (com bitcoin-cli)

[**Acesse o artigo aqui**](artigo23-Bitcoin-Core-v31-na-prática.md)

**Resumo**

Explora as principais novidades da versão 31 do Bitcoin Core através de experimentos práticos com **bitcoin-cli**. O artigo compara diretamente a v31 com a v30, mostrando como a nova versão passa a expor conceitos mais avançados da mempool, como **clusters**, **chunks** e a competição econômica por espaço em bloco. Também apresenta novos RPCs e melhorias em comandos existentes, permitindo observar mudanças reais no comportamento do node.

**O que você aprende**

- Como comparar o comportamento do **Bitcoin Core v30 e v31**
- O que são **clusters de transações** e como explorá-los com `getmempoolcluster`
- Como interpretar **chunks**, `chunkweight` e `fees.chunk`
- Como visualizar a **coinbase diretamente** com o novo campo `coinbase_tx`
- Como rastrear quem gastou um output usando `gettxspendingprevout`
- Como interpretar o **getmempoolfeeratediagram** e a competição por espaço em bloco
- O impacto das mudanças da v31 na organização da mempool
- Como a nova versão expõe melhor a estrutura econômica do Bitcoin

---

## 📖 10 blocos marcantes da história do Bitcoin (e o que eles ensinam)

[**Acesse o artigo aqui**](artigo24-10-blocos-marcantes.md)

**Resumo**

Explora dez blocos reais da blockchain que ajudam a entender momentos importantes da evolução do Bitcoin. Em vez de apresentar apenas teoria, o artigo utiliza blocos históricos como portas de entrada para conceitos fundamentais do protocolo, incluindo emissão monetária, UTXOs, halving, consenso, SegWit, Taproot, mineração e taxas. Cada bloco é analisado diretamente na blockchain, com exemplos usando exploradores e **bitcoin-cli**, mostrando como a história do Bitcoin pode ser observada através dos próprios dados da rede.

**O que você aprende**

- O significado do **Genesis Block** e da primeira coinbase
- Como ocorreu a **primeira transação entre pessoas** (Satoshi → Hal Finney)
- O que foi o bug dos **184 bilhões de bitcoins** e como a rede reagiu
- Como funciona o **halving** e a política monetária programada
- O impacto do **BIP66** e das assinaturas DER no consenso
- Como o **SegWit** alterou a estrutura das transações
- Por que um bloco pode ser válido mesmo sem criar novos bitcoins
- O papel das **taxas de transação** na segurança futura da rede
- Como a mineração é um processo probabilístico, mesmo para mineradores solo

---

## 🌐 Erlay: a proposta que pode tornar a rede Bitcoin mais eficiente

[**Acesse o artigo aqui**](artigo25-Erlay.md)

**Resumo**

Explora a proposta **Erlay**, uma melhoria para a camada P2P do Bitcoin que busca reduzir significativamente o tráfego necessário para a propagação de transações. O artigo apresenta como os nodes anunciam transações atualmente através das mensagens `inv`, `getdata` e `tx`, explica as limitações desse modelo e mostra como técnicas de **Set Reconciliation** e **Minisketch** podem permitir que nodes sincronizem suas mempools trocando apenas as diferenças entre elas. Ao final, laboratórios em regtest e exemplos práticos ajudam a visualizar tanto o modelo atual quanto a proposta do Erlay.

**O que você aprende**

- Como funciona a propagação de transações na rede **P2P do Bitcoin**
- O papel das mensagens `inv`, `getdata` e `tx`
- Por que a propagação atual gera tráfego redundante
- O conceito de **Set Reconciliation**
- Como funciona o **Minisketch** e a recuperação eficiente de diferenças
- Como observar a propagação de transações em um laboratório com múltiplos nodes
- Como o Erlay pode reduzir o consumo de banda sem alterar o consenso
- Por que muitos desenvolvedores consideram o Erlay uma das propostas mais importantes para a escalabilidade da camada P2P

---

## 🧪 Por que já estão discutindo uma Testnet5 para o Bitcoin?

[**Acesse o artigo aqui**](./artigo26-Testnet5.md)

**Resumo**

Explora a proposta de criação da **Testnet5**, uma nova rede de testes para o Bitcoin que busca substituir a Testnet4. O artigo apresenta os problemas causados pela regra de dificuldade mínima da testnet atual, discute os desafios de reproduzir o comportamento da mainnet em um ambiente de testes e analisa as principais mudanças propostas para a nova rede. Além dos aspectos técnicos, a discussão revela como incentivos econômicos, mineração e governança aberta continuam influenciando até mesmo as redes destinadas exclusivamente ao desenvolvimento.

**O que você aprende**

- O papel de **Regtest, Signet e Testnet** no ecossistema Bitcoin
- Por que a **Testnet4** apresenta problemas de estabilidade
- Como a exceção de **dificuldade mínima** afeta a rede
- Quais são os objetivos da proposta **Testnet5**
- O que é a **BIP54** e por que ela faz parte da discussão
- Como incentivos econômicos podem surgir até em moedas de teste
- O risco de um **"premine sem premine"** em novas redes
- Como funciona o processo aberto de discussão e evolução das BIPs
- Quais são os principais parâmetros técnicos propostos para a Testnet5

---

## 🔌 O futuro das interfaces do Bitcoin Core: RPC, REST, ZMQ e IPC

[**Acesse o artigo aqui**](./artigo27-interfaces-do-Bitcoin-Core.md)

**Resumo**

Explora as principais interfaces utilizadas por aplicações para interagir com o Bitcoin Core e discute como essa arquitetura pode evoluir nos próximos anos. O artigo apresenta o papel do **JSON-RPC**, **REST**, **ZMQ** e das notificações por shell, mostrando como wallets, exploradores, indexadores e sistemas Lightning dependem dessas camadas de integração. Também analisa a nova **IPC Interface**, suas vantagens, desafios e o debate atual sobre como reduzir duplicação de código sem comprometer a compatibilidade com o ecossistema existente.

**O que você aprende**

- Como aplicações externas se comunicam com o **Bitcoin Core**
- O papel do **JSON-RPC** como interface principal do node
- Quando utilizar **REST** em vez de RPC
- Como o **ZMQ** fornece notificações em tempo real
- Como funcionam as notificações por shell (`blocknotify` e `walletnotify`)
- O que é a nova **IPC Interface** e por que ela está sendo desenvolvida
- O problema da duplicação entre diferentes interfaces
- Como a arquitetura do Bitcoin Core pode evoluir sem quebrar o ecossistema existente
- Os desafios de compatibilidade envolvendo RPC, REST, ZMQ e IPC

---

## 📦 O futuro do Package Relay

[**Acesse o artigo aqui**](./artigo28-Package-Relay.md)

**Resumo**

Explora a evolução das discussões sobre o **Package Relay**, uma proposta para permitir que o Bitcoin Core propague e avalie **conjuntos de transações relacionadas** em vez de tratá-las isoladamente. O artigo apresenta os desafios envolvendo **CPFP**, **Replace-by-Fee (RBF)** e topologias complexas de transações, mostrando por que os desenvolvedores passaram a priorizar casos práticos, como o modelo **1 Parent 1 Child (1p1c)**. Ao final, um laboratório em **regtest** demonstra na prática a construção de um pacote pai + filho utilizando **bitcoin-cli**.

**O que você aprende**

- O que é o **Package Relay** e qual problema ele busca resolver
- Por que validar e substituir **pacotes arbitrários** é um desafio
- Como o **Replace-by-Fee (RBF)** influencia o tratamento de pacotes
- Por que o modelo **1 Parent 1 Child (1p1c)** se tornou o foco atual
- O papel do **CPFP (Child Pays For Parent)** na confirmação de transações
- Como construir e analisar um pacote **pai + filha** em **regtest**
- Como a evolução do Package Relay reflete a busca por soluções mais simples e previsíveis no Bitcoin

---


## 🔐 A falha de entropia da COLDCARD: quando a aleatoriedade aparente engana

[**Acesse o artigo aqui**](./artigo29-entropia-coldcard.md)

**Resumo**

Explora a falha de entropia identificada em versões antigas da COLDCARD Mk3 e mostra por que uma saída que parece aleatória pode, na prática, ter sido gerada a partir de um espaço interno muito menor do que o esperado. O artigo usa um laboratório sintético em **Python** para comparar diferentes níveis de entropia e demonstrar como colisões podem revelar o tamanho efetivo do espaço de estados de um gerador.

**O que você aprende**

- O que significa uma seed ter **128 bits de entropia**
- Por que uma saída de **256 bits** não garante 256 bits de entropia
- Como uma falha no gerador pode reduzir drasticamente o espaço real de possibilidades
- O que são **colisões** e como elas ajudam a estimar o tamanho de um espaço aleatório
- Como interpretar métricas como entropia de Shannon, distância de Hamming e correlação serial
- Como um laboratório controlado em **Python** pode demonstrar o problema sem trabalhar com seeds ou carteiras reais
- Por que a qualidade da fonte de aleatoriedade é crítica para a segurança de uma carteira Bitcoin

---

## 🌿 Stale Tip Relay: a proposta para enxergar blocos que perderam a corrida

[**Acesse o artigo aqui**](./artigo30-Stale-Tip-Relay.md)

**Resumo**

Explora a proposta **Stale Tip Relay**, apresentada para permitir que nodes Bitcoin compartilhem informações sobre branches recentes que perderam a disputa pela cadeia com mais trabalho. O artigo mostra, por meio de um laboratório com três nodes em **regtest**, como dois nodes podem concordar perfeitamente sobre a blockchain ativa e ainda assim conhecer históricos diferentes de blocos stale. A partir disso, apresenta a nova mensagem P2P `staletip` e discute seus possíveis benefícios e custos.

**O que você aprende**

- O que é um **stale block** e como ele surge
- Por que nem todos os nodes necessariamente conhecem os mesmos blocos stale
- Como criar branches concorrentes em um laboratório com múltiplos nodes em **regtest**
- Como usar `getchaintips` para observar uma `valid-fork`
- Qual problema a proposta **Stale Tip Relay** tenta resolver
- Como funcionaria a nova mensagem P2P `staletip`
- Como a proposta pode melhorar a observabilidade da rede sem alterar o consenso
- Quais preocupações existem envolvendo **DoS, fingerprinting e complexidade adicional**

---

## 🔑 Sua chave pública já apareceu na blockchain?

[**Acesse o artigo aqui**](./artigo31-chave-pública-na-blockchain.md)

**Resumo**

Explora uma diferença importante entre tipos de outputs Bitcoin: em alguns casos, a chave pública já está visível na blockchain; em outros, apenas um hash ou compromisso com ela aparece até o momento do gasto. O artigo mostra como isso funciona em outputs **P2WPKH**, discute o impacto do reuso de endereços e apresenta uma proposta recente para padronizar a classificação de outputs conforme o nível de exposição de suas chaves públicas, tema que ganhou relevância com as discussões sobre segurança pós-quântica.

**O que você aprende**

- Quando uma **chave pública** aparece na blockchain
- Como um output **P2WPKH** esconde a chave pública até o momento do gasto
- Por que o **reuso de endereços** pode expor a chave pública de outros UTXOs
- A diferença entre uma chave pública conhecida e apenas seu hash conhecido
- Por que essa distinção importa nas discussões sobre **computação quântica**
- O significado das classificações `EXPOSED_AT_REST`, `EXPOSED_ON_SPEND`, `NOT_EXPOSED` e `UNDETERMINED`
- Por que outputs **Taproot (P2TR)** já expõem uma chave pública no `scriptPubKey`
- Por que uma classificação padronizada pode ser importante para futuras estratégias de migração pós-quântica

---

## 📊 Implementando métricas on-chain com Bitcoin Core

[**Acesse o artigo aqui**](./artigo32-métricas-on-chain.md)

**Resumo**

Mostra como métricas on-chain podem ser construídas diretamente a partir dos dados expostos pelo **Bitcoin Core**. O artigo implementa, em **Python**, duas métricas simples (utilização dos blocos e fee rate mediano das transações) e aplica o coletor aos últimos 144 blocos da **mainnet**, mostrando como diferentes indicadores ajudam a interpretar o comportamento da rede.

**O que você aprende**

- Como dados brutos da blockchain podem ser transformados em **métricas on-chain**
- Como calcular a **utilização de um bloco** a partir do `weight`
- Como calcular o **fee rate** de uma transação usando `fee` e `vsize`
- Como construir um pequeno coletor de métricas utilizando **Bitcoin Core e Python**
- Como analisar os últimos **144 blocos da mainnet** e construir uma série temporal
- Por que **bloco cheio não significa necessariamente fee rate alto**
- Como o mesmo processo pode ser generalizado para métricas como **idade de UTXOs, Coin Days Destroyed e realized cap**

---

## 🧠 O que acontece quando a mempool do Bitcoin fica cheia?

[**Acesse o artigo aqui**](./artigo33-mempool-cheia.md)

**Resumo**

Investiga na prática o que acontece quando a mempool de um node Bitcoin atinge seu limite de memória. Em um laboratório com **Bitcoin Core em regtest**, o artigo limita a mempool a 5 MB, preenche o espaço com transações de diferentes fee rates e observa como o node começa a remover transações menos competitivas e elevar dinamicamente o `mempoolminfee`.

**O que você aprende**

- Como limitar o tamanho da **mempool** com `maxmempool`
- A diferença entre `bytes`, `usage` e `maxmempool`
- Como gerar muitos UTXOs independentes para um experimento em **regtest**
- Como construir transações com diferentes **fee rates**
- O que acontece quando a mempool atinge seu limite de memória
- Como o Bitcoin Core remove transações de menor fee rate para liberar espaço
- Como e por que o `mempoolminfee` aumenta quando há pressão sobre a mempool
- Por que uma nova transação pode ser rejeitada mesmo quando ainda existem transações antigas com fee rate menor dentro da mempool

---

# 🧭 Como Usar os Artigos

Você pode:

- ler artigos individualmente
- acompanhar a série completa **Bitcoin na Prática com Bitcoin Core**
- usar os artigos como material complementar para os **Cursos**

Os artigos incluem:

- comandos completos com **bitcoin-cli**
- experimentos em **signet e regtest**
- análise de dados reais do node

---

© 2026 Bitcoin Coders — artigos técnicos open source sobre Bitcoin.

## Artigos dos cursos e programas


### Lightning para Desenvolvedores

- [O problema que Lightning resolve](../cursos/lightning-para-desenvolvedores/aula-01/artigo.md)
- [Aula 02 - A arquitetura da Lightning Network](../cursos/lightning-para-desenvolvedores/aula-02/artigo.md)
- [Aula 03 - Roteamento](../cursos/lightning-para-desenvolvedores/aula-03/artigo.md)
- [Estado dos canais](../cursos/lightning-para-desenvolvedores/aula-04/artigo.md)
- [Revogação, penalidades e segurança do estado](../cursos/lightning-para-desenvolvedores/aula-05/artigo.md)

### CoreCraft

- [Mentoria Prática 01 — Painel Web (RPC → Backend Python → Frontend)](../programas/corecraft/Mentoria%20-%20Aula%201/artigo.md)
- [Mentoria Prática 02 — Do Estado ao Fluxo: Integrando Bitcoin Core com RPC, ZMQ e VPS](../programas/corecraft/Mentoria%20-%20Aula%202/artigo.md)
- [Mentoria Prática 03 — Do Fluxo à Ação](../programas/corecraft/Mentoria%20-%20Aula%203/artigo.md)
- [Rodar um Node Bitcoin: soberania, infraestrutura e primeiras integrações práticas](../programas/corecraft/Semana%201%20-%20Aula%201/artigo.md)
- [O Bitcoin Core como State Machine e API de Projeções](../programas/corecraft/Semana%201%20-%20Aula%202/artigo.md)
- [Mempool, políticas e comportamento do node](../programas/corecraft/Semana%201%20-%20Aula%203/artigo.md)
- [Interfaces, APIs e padrões reais de integração com Bitcoin Core](../programas/corecraft/Semana%201%20-%20Aula%204/artigo.md)

### Bitcoin Core por Dentro

- [01 — Build System do Bitcoin Core: como o software nasce](../cursos/bitcoin-core-por-dentro/aula-01/artigo.md)
- [02 — Ciclo de Inicialização do Bitcoin Core: do main() ao loop principal](../cursos/bitcoin-core-por-dentro/aula-02/artigo.md)
- [03 — Arquitetura da Camada P2P no Bitcoin Core](../cursos/bitcoin-core-por-dentro/aula-03/artigo.md)
- [04 — Gerenciamento de Peers (addrman)](../cursos/bitcoin-core-por-dentro/aula-04/artigo.md)
- [05 — Handshake: VERSION / VERACK no Bitcoin Core](../cursos/bitcoin-core-por-dentro/aula-05/artigo.md)
- [06 — Pipeline de Mensagens no Bitcoin Core](../cursos/bitcoin-core-por-dentro/aula-06/artigo.md)
- [07 — Regras de Consenso no Bitcoin Core](../cursos/bitcoin-core-por-dentro/aula-07/artigo.md)
- [08 — validation.cpp: o pipeline crítico “Check → Accept → Activate”](../cursos/bitcoin-core-por-dentro/aula-08/artigo.md)
- [09 — Máquina de Execução do Script (stack machine)](../cursos/bitcoin-core-por-dentro/aula-09/artigo.md)
- [10 — SegWit, Witness e Taproot na Script Engine](../cursos/bitcoin-core-por-dentro/aula-10/artigo.md)
- [11 — Consensus vs Policy: Validade Global e Comportamento Local](../cursos/bitcoin-core-por-dentro/aula-11/artigo.md)
- [12 — Regras de Relay e Proteções de Rede](../cursos/bitcoin-core-por-dentro/aula-12/artigo.md)
- [13 — Estrutura Interna do Mempool](../cursos/bitcoin-core-por-dentro/aula-13/artigo.md)
- [14 — RBF, CPFP e o Grafo Ancestor/ Descendant](../cursos/bitcoin-core-por-dentro/aula-14/artigo.md)
- [15 — LevelDB, CoinsView e o Cache do UTXO Set](../cursos/bitcoin-core-por-dentro/aula-15/artigo.md)
- [16 — Reorgs, Activation e Initial Block Download](../cursos/bitcoin-core-por-dentro/aula-16/artigo.md)
- [17 — Estruturas internas do Core (CBlock, CTransaction)](../cursos/bitcoin-core-por-dentro/aula-17/artigo.md)
- [18 — Árvores de Merkle e validação estrutural no Bitcoin Core](../cursos/bitcoin-core-por-dentro/aula-18/artigo.md)
- [19 — Arquitetura da Wallet no Bitcoin Core (HD, Keys, DB)](../cursos/bitcoin-core-por-dentro/aula-19/artigo.md)
- [20 — PSBT e Coin Selection no Bitcoin Core](../cursos/bitcoin-core-por-dentro/aula-20/artigo.md)
- [21 — Arquitetura RPC no Bitcoin Core](../cursos/bitcoin-core-por-dentro/aula-21/artigo.md)
- [22 — REST e ZMQ no Bitcoin Core](../cursos/bitcoin-core-por-dentro/aula-22/artigo.md)
- [23 — Indexes no Bitcoin Core](../cursos/bitcoin-core-por-dentro/aula-23/artigo.md)
- [24 — txindex e indexers customizados no Bitcoin Core](../cursos/bitcoin-core-por-dentro/aula-24/artigo.md)
- [25 — Arquitetura de Testes no Bitcoin Core](../cursos/bitcoin-core-por-dentro/aula-25/artigo.md)
- [26 — Fuzzing, Sanitizers e Segurança Preventiva no Bitcoin Core](../cursos/bitcoin-core-por-dentro/aula-26/artigo.md)
