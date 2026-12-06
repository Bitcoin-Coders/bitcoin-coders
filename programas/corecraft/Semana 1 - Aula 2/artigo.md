# O Bitcoin Core como State Machine e API de Projeções

**Programa Core Craft**

por Rafael Santos

Atualizado em: 9/01/2026 ∙ 30 min leitura

Quando você executa:

```bash
bitcoin-cli -datadir="." getblock
```

é natural pensar:

> “Estou lendo um bloco da blockchain.”
>

Você não está.

Quando um explorador mostra uma transação confirmada, parece que ele está “lendo a blockchain”.

Ele não está.

O que você vê **nunca é o Bitcoin em si**.

O que você vê são **projeções controladas do estado interno de um node Bitcoin Core**.

Entender isso é o que separa:

- integração robusta

    de

- gambiarras frágeis.

---

O Bitcoin Core não é um banco de dados acessível e não foi projetado para ser consultado diretamente. Ele é uma **máquina de estados fechada**, responsável por:

- receber dados da rede P2P
- validar blocos e transações
- manter múltiplos estados internos consistentes
- aplicar regras de consenso e políticas locais

Nada disso é exposto “cru” para o mundo externo.

E isso é **deliberado**.

---

**O Core como máquina de estados**

Internamente, o Bitcoin Core mantém vários estados simultâneos:

- estado de conexões P2P
- estado de validação
- estado do mempool
- estado do UTXO set
- estado do armazenamento de blocos

Esses estados:

- evoluem de forma assíncrona
- possuem locks internos
- têm invariantes de segurança
- não são estáveis como interface pública

Por isso, o Core **não permite acesso direto** a eles.

Em vez disso, ele oferece **projeções**.

### O que RPC e ZMQ realmente são

RPC e ZMQ não expõem o estado do Bitcoin. Eles expõem projeções do estado. Essas projeções são:

- filtradas
- agregadas
- normalizadas
- seguras para consumo externo

Essa é a verdadeira função dessas interfaces.

---

**RPC — projeções síncronas e consistentes**

Quando você usa RPC, você está pedindo ao Core:

> “Me mostre uma visão consistente do estado neste instante.”
>

Exemplo:

```bash
bitcoin-cli -datadir="." getmempoolinfo
```

O que você recebe:

- tamanho
- uso de memória
- número de transações

O que você **não recebe**:

- estrutura interna do mempool
- dependências completas
- dados intermediários

Mesmo quando você pede mais detalhes:

```bash
bitcoin-cli -datadir="." getrawmempool
```

Você recebe **IDs**, não o estado real.

Isso não é limitação. É **arquitetura**.

---

**ZMQ — projeções assíncronas e temporais**

ZMQ é outra categoria de projeção. Ele não responde perguntas. Ele **emite sinais**.

Quando uma transação entra no mempool ou um bloco é conectado, o Core diz:

> “Algo aconteceu.”
>

Esse evento:

- pode chegar antes de você consultar RPC
- pode chegar depois
- não representa estado estável
- representa **movimento**

Por isso, ZMQ é ideal para:

- indexadores
- exploradores
- sistemas reativos
- pipelines de dados

---

> RPC mostra estado consistente.
ZMQ mostra estado em movimento.
>

São duas projeções diferentes do mesmo Core.

### Demonstração prática — três visões do mesmo node

Considere um node rodando com RPC e ZMQ ativos.

**Visão 1 — RPC resumido**

```bash
bitcoin-cli -datadir="." getblockchaininfo
{
  "chain": "regtest",
  "blocks": 0,
  "headers": 0,
  "bestblockhash": "0f9188f13cb7b2c71f2a335e3a4fc328bf5beb436012afca590b1a11466e2206",
  "difficulty": 4.656542373906925e-10,
  "time": 1296688602,
  "mediantime": 1296688602,
  "verificationprogress": 1,
  "initialblockdownload": true,
  "chainwork": "0000000000000000000000000000000000000000000000000000000000000002",
  "size_on_disk": 293,
  "pruned": false,
  "warnings": [
  ]
}
```

Você vê:

- altura
- hash atual
- estado da sincronização

Uma visão estável, agregada.

---

**Visão 2 — RPC mais específico**

```bash
bitcoin-cli -datadir="." getbestblockhash
0f9188f13cb7b2c71f2a335e3a4fc328bf5beb436012afca590b1a11466e2206
```

Agora você vê:

- um identificador
- ainda sem estrutura interna
- ainda sem acesso ao storage

Outra projeção.

---

**Visão 3 — ZMQ em paralelo**

Enquanto isso, um subscriber ZMQ recebe eventos:

- nova transação
- novo bloco
- reorganização

```bash
Aguardando blocos...
Novo bloco recebido!
 - Tópico: rawblock
 - Tamanho do bloco: 248 bytes
 - Sequência: 0
```

Esses eventos **não são consultas**.

São **sinais de transição de estado**.

Você não está vendo “dados”.

Está vendo o Core **se mover**.

---

**O que você nunca vê (e nunca deve ver)**

Agora olhe para o diretório de dados:

```
~/.bitcoin/
 ├── blocks/
 └── chainstate/
```

Esses diretórios:

- não são APIs
- não têm contrato de estabilidade
- não representam consenso sozinhos
- podem mudar entre versões

Eles representam **uma implementação específica** do Bitcoin Core.

> Se o seu sistema depende desses diretórios,
>
>
> ele não está integrado com Bitcoin.
>
> Ele está acoplado a uma versão do Core.
>

Isso é o oposto de engenharia de sistemas.

---

### Por que sistemas não devem ler `blocks/` ou `chainstate/`

Ler storage interno diretamente:

- ignora concorrência
- quebra compatibilidade futura
- viola invariantes de segurança
- cria dependência frágil
- destrói a separação de responsabilidades

Por isso, o Core **não fornece nenhuma interface oficial** para isso.

RPC e ZMQ existem **exatamente para impedir esse tipo de acoplamento**.

---

**A arquitetura real do Bitcoin Core (modelo mental)**

Podemos ter como modelo mental:

```
Bitcoin Core
 ├─ Estadointerno(inacessível)
 │
 ├─ RPC → Projeções síncronas
 ├─ ZMQ → Projeções assíncronas
 └─ P2P → Consenso entre nodes
```

Nada cru sai do Core.

Tudo passa por uma fronteira.

---

> “RPC e ZMQ são as fronteiras entre o Core e o mundo externo.”
>

Cruzar essa fronteira do jeito certo é integração.

Ignorá-la é gambiarra.

---

Você não constrói sistemas **dentro** do Bitcoin Core.

Você constrói sistemas **ao redor** dele.

E isso só funciona porque:

- o Core esconde complexidade
- controla estados
- fornece projeções estáveis

Nos próximos encontros, vamos explorar:

- quando usar cada projeção
- como combiná-las corretamente
- como desenhar sistemas que escalam sem acoplamento

Mas tudo começa aqui:

**entendendo o Core como infraestrutura, não como banco de dados.**



Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
