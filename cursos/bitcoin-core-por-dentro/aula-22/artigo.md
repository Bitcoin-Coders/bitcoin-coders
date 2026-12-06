# REST e ZMQ no Bitcoin Core

No artigo anterior, vimos que o **RPC** é a interface principal de controle do Bitcoin Core. Ele segue um modelo clássico:

```
cliente → requisição → resposta → cliente
```

Mas o Core expõe **duas outras interfaces**, com propósitos bem diferentes:

- **REST** → leitura simplificada de estado
- **ZMQ** → fluxo de eventos em tempo real

Conceitualmente:

| Interface | Modelo | Papel |
| --- | --- | --- |
| RPC | request/response | controle e operações |
| REST | request/response | leitura direta de dados |
| ZMQ | publish/subscribe | eventos assíncronos |

A distinção fundamental:

- **REST → fotografia do estado**
- **ZMQ → fluxo contínuo do sistema**

### REST no Bitcoin Core

O REST também usa HTTP e também segue o modelo requisição-resposta. Por isso, à primeira vista, ele pode parecer com o RPC. A diferença está no **papel arquitetural** de cada interface.

O RPC é a interface principal de **controle** do Bitcoin Core. É por ele que sistemas externos executam comandos mais completos, consultam a wallet, enviam transações, controlam mineração em regtest, acessam informações detalhadas do node e interagem com categorias diferentes de funcionalidades.

O REST, por outro lado, é uma interface bem mais simples. Ele expõe alguns dados do node em URLs específicas, principalmente para leitura direta de informações como blocos, transações, mempool, headers e UTXOs. Ele não foi desenhado para substituir o RPC, nem para oferecer a mesma flexibilidade.

A diferença pode ser resumida assim:

```
RPC  → “execute este comando no node”
REST → “me entregue este dado do node”
```

No código, REST está em:

```
src/rest.cpp
src/rest.h
```

Ele é implementado como uma camada HTTP leve, registrada sobre o servidor HTTP interno:

```cpp
RegisterHTTPHandler("/rest/...", handler)
```

Ou seja, REST não é um subsistema independente. Ele é um conjunto de handlers HTTP que expõem leituras específicas do estado interno do node.

Os endpoints são definidos diretamente no código:

```cpp
{"/rest/tx/", rest_tx},
{"/rest/block/", rest_block_extended},
{"/rest/mempool/", rest_mempool},
{"/rest/headers/", rest_headers},
{"/rest/getutxos", rest_getutxos},
```

A própria URI define o formato da resposta:

```cpp
enum class RESTResponseFormat {
    UNDEF,
    BINARY,
    HEX,
    JSON,
};
```

Assim, uma consulta pode pedir o mesmo dado em formatos diferentes:

```
/rest/block/<hash>.json
/rest/block/<hash>.hex
/rest/block/<hash>.bin
```

Para que esses endpoints funcionem, a interface REST precisa estar habilitada no `bitcoin.conf`:

```
rest=1
```

No nosso exemplo em `regtest`, o node estava usando o RPC/HTTP na porta `28451`. Por isso, a consulta REST ao bloco foi feita assim:

```bash
curl --user teste:teste \
http://127.0.0.1:28451/rest/block/4cc6a24c33be3ddd92400a62dd9ecebf16827b94d3017294b6dce9f8531ea599.json
```

A resposta mostra que o REST devolve uma representação direta do bloco em JSON:

```json
{
  "hash": "4cc6a24c33be3ddd92400a62dd9ecebf16827b94d3017294b6dce9f8531ea599",
  "confirmations": 1,
  "height": 101,
  "version": 536870912,
  "merkleroot": "8bbf50eb082ce29e90e885f6d1edc385c971c7d916a078dc4fdf33653be5d2f8",
  "time": 1780925855,
  "nTx": 1,
  "previousblockhash": "78641f158bd6d7c922ec66603eb48adc68e6e0fbcc8e66350d7bcf7bb932d805",
  "size": 249,
  "weight": 888,
  "tx": [
    {
      "txid": "8bbf50eb082ce29e90e885f6d1edc385c971c7d916a078dc4fdf33653be5d2f8",
      "vin": [
        {
          "coinbase": "016500"
        }
      ],
      "vout": [
        {
          "value": 50.00000000,
          "scriptPubKey": {
            "address": "bcrt1q8haacpalx68njrff0znzj35m0u6r73n3qv62dl",
            "type": "witness_v0_keyhash"
          }
        },
        {
          "value": 0.00000000,
          "scriptPubKey": {
            "type": "nulldata"
          }
        }
      ]
    }
  ]
}
```

O ponto importante é que nada foi “executado” no node. O REST apenas recebeu uma requisição HTTP, localizou o bloco pelo hash, leu os dados já existentes no armazenamento do Core e devolveu uma representação em JSON.

Internamente, o fluxo é:

```
HTTP request
   ↓
ParseDataFormat
   ↓
uint256::FromHex
   ↓
LookupBlockIndex
   ↓
ReadRawBlock
   ↓
Deserialize
   ↓
blockToJSON
   ↓
HTTP response
```

Esse pequeno experimento deixa clara a diferença para o RPC: o REST funciona como uma janela HTTP para leitura de objetos específicos do node. Já o RPC continua sendo a interface mais ampla para comandos, operações e controle do Bitcoin Core.

O REST é útil quando uma aplicação externa quer buscar rapidamente um bloco, uma transação, informações da mempool ou headers por HTTP. Mas, para controlar o node, executar comandos completos ou acessar funcionalidades mais ricas, a interface principal continua sendo o RPC.

### ZMQ no Bitcoin Core

Enquanto REST permite consultar o estado atual do node, o ZMQ resolve um problema diferente: permitir que sistemas externos sejam notificados quando algo acontece dentro do Core.

Em vez de receber requisições e devolver respostas, como ocorre no RPC e no REST, o ZMQ opera em um modelo de publicação de eventos. O Bitcoin Core publica mensagens e aplicações externas interessadas podem se inscrever para recebê-las.

Conceitualmente:

```
Bitcoin Core
     ↓
Publica evento
     ↓
Subscribers recebem
```

A implementação está concentrada em:

```
src/zmq/
  zmqnotificationinterface.*
  zmqpublishnotifier.*
  zmqabstractnotifier.*
```

A arquitetura é organizada em camadas. Na base existe a classe:

```cpp
class CZMQAbstractNotifier
```

Ela define a interface comum utilizada pelos diversos tipos de notificadores. Entre os métodos disponíveis estão notificações relacionadas a blocos, transações e eventos da mempool.

Sobre essa camada abstrata são construídas implementações concretas como:

```cpp
CZMQPublishHashBlockNotifier
CZMQPublishHashTransactionNotifier
CZMQPublishRawBlockNotifier
CZMQPublishRawTransactionNotifier
CZMQPublishSequenceNotifier
```

Cada uma delas é responsável por publicar um tipo específico de informação. Algumas enviam apenas hashes, enquanto outras enviam blocos ou transações completos serializados.

O ponto mais interessante é que o ZMQ não monitora a blockchain por conta própria. Em vez disso, ele se conecta ao mecanismo de notificações já existente dentro do Core.

Isso ocorre através da classe:

```cpp
class CZMQNotificationInterface : public CValidationInterface
```

Ao herdar de `CValidationInterface`, o ZMQ passa a receber eventos gerados pelo subsistema de validação. Entre eles estão:

```cpp
TransactionAddedToMempool(...)
BlockConnected(...)
BlockDisconnected(...)
UpdatedBlockTip(...)
```

Na prática, isso significa que o ZMQ acompanha exatamente os mesmos eventos utilizados por outros componentes internos do Core.

Quando uma nova transação é aceita na mempool, por exemplo, o fluxo simplificado é:

```
AcceptToMemoryPool
       ↓
TransactionAddedToMempool
       ↓
CZMQNotificationInterface
       ↓
NotifyTransaction
       ↓
SendZmqMessage
```

De forma semelhante, quando um bloco é conectado à cadeia ativa:

```
ActivateBestChain
       ↓
BlockConnected
       ↓
NotifyBlock
       ↓
SendZmqMessage
```

O envio propriamente dito acontece através de:

```cpp
SendZmqMessage(command, data, size)
```

Internamente, a mensagem é enviada em múltiplas partes contendo:

```
[topic][data][sequence]
```

O tópico identifica o tipo de evento publicado. Os principais tópicos definidos no código são:

```cpp
"hashblock"
"hashtx"
"rawblock"
"rawtx"
"sequence"
```

A inicialização dos notificadores ocorre durante o startup do node. O Core lê argumentos como:

```bash
-zmqpubhashtx=...
-zmqpubhashblock=...
```

e cria automaticamente os notificadores correspondentes. Cada um deles abre um socket do tipo `ZMQ_PUB` e fica aguardando subscribers interessados nas mensagens publicadas.

O resultado é uma arquitetura bastante desacoplada. O subsistema de validação continua responsável por processar blocos e transações, enquanto o ZMQ atua apenas como um observador que transforma eventos internos em mensagens consumíveis por aplicações externas.

Essa separação é importante porque mantém o consenso isolado. O funcionamento do Bitcoin não depende de haver subscribers conectados. O ZMQ apenas expõe acontecimentos que já ocorreram dentro do node.

### REST vs ZMQ — diferença estrutural

|  | REST | ZMQ |
| --- | --- | --- |
| Modelo | request/response | publish/subscribe |
| Direção | pull | push |
| Natureza | estado | eventos |
| Tempo | sob demanda | tempo real |

---

- REST = leitura do estado atual
- ZMQ = reação ao que acabou de acontecer

### Integração com aplicações externas

Arquitetura típica:

```
Bitcoin Core
   ↓
ZMQ (eventos)
   ↓
Backend
   ↓
Frontend
```

E:

```
Backend → REST/RPC → estado
```

### Exemplo prático

**Gerar bloco**

```bash
bitcoin-cli -regtest generatetoaddress 1 <addr>
```

Resultado:

```bash
ZMQ → hashblock
```

---

**Enviar transação**

```
bitcoin-cli sendtoaddress <addr> 0.1
```

Resultado:

```
ZMQ → hashtx
```

---

**Consultar via REST**

```bash
/rest/block/<hash>.json
```

---

**Por que REST é limitado?**

- apenas leitura
- sem autenticação robusta
- sem lógica complexa

---

**Por que ZMQ não substitui RPC?**

- não permite requisições
- não fornece estado completo
- apenas mudança de estado

---

**Por que ambos coexistem?**

Porque resolvem problemas diferentes:

```
estado → REST/RPC
eventos → ZMQ
```

---

Essas interfaces revelam um problema:

👉 como consultar dados de forma eficiente? Isso leva a próxima aula: Indexes no Bitcoin Core.

Escrito por: Rafael Santos
