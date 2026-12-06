# Rodar um Node Bitcoin: soberania, infraestrutura e primeiras integrações práticas

**Programa Core Craft**

por Rafael Santos

Atualizado em: 7/01/2026 ∙ 30 min leitura

Quando se fala em Bitcoin, é comum associar o aprendizado a carteiras, exchanges ou aplicações prontas. Mas **todo o ecossistema Bitcoin existe porque milhares de nodes independentes estão rodando o mesmo software, validando regras e expondo dados confiáveis**.

Este curso começa exatamente aí.

Não porque rodar um node seja apenas “legal”, mas porque **qualquer sistema sério que integra Bitcoin (exchanges, exploradores, wallets, indexadores e serviços financeiros) depende de nodes Bitcoin Core**.

> Se você quer construir sistemas sobre Bitcoin,
>
>
> **o node é o seu backend raiz.**
>

Um node Bitcoin não é um “cliente” da rede. Ele é:

- um **validador independente**
- um **replicador completo do estado do sistema**
- uma **fonte primária de dados**
- um **aplicador local de regras de consenso e políticas**

Cada node decide, localmente:

- quais blocos aceita
- quais transações propaga
- quais regras econômicas impõe

Não existe servidor central.

Não existe API global oficial.

O Bitcoin funciona porque **cada node executa essas decisões de forma soberana**.

### **Node como decisão de arquitetura de software**

Do ponto de vista de engenharia de sistemas, rodar um node é uma **decisão arquitetural**.

**Duas abordagens possíveis**

**1️⃣ Depender de APIs de terceiros**

- rápido para prototipar
- baixo custo inicial
- dependência externa
- risco de censura, falhas e mudanças de política

**2️⃣ Operar sua própria infraestrutura Bitcoin**

- controle total dos dados
- validação independente
- previsibilidade
- escalabilidade real
- soberania técnica

Exchanges, exploradores e grandes wallets **não confiam em terceiros**. Eles rodam **seus próprios nodes**, muitas vezes vários.

**O que exatamente um node fornece?**

Um node Bitcoin Core mantém localmente:

- a blockchain completa (ou parcialmente, em modo pruned)
- o **UTXO set** (estado atual do dinheiro)
- a mempool (transações não confirmadas)
- conexões P2P com outros nodes
- interfaces de comunicação para sistemas externos

Ou seja:

> dados + validação + rede + APIs
>

É por isso que o node é a base de todo o ecossistema.

---

**O node NÃO é apenas armazenamento**

Um erro comum de quem está começando é pensar:

> “Posso ler direto os arquivos da pasta blocks/ ou chainstate/?”
>

Não.

Esses arquivos:

- são binários
- seguem formatos internos
- mudam entre versões
- **não são uma API**

O Bitcoin Core separa claramente:

- **storage interno** → `blocks/`, `chainstate/`
- **interfaces externas** → RPC, ZMQ, P2P

Essa separação é deliberada e fundamental.

### **Interfaces do node: como sistemas conversam com o Bitcoin**

O Bitcoin Core expõe três grandes interfaces:

**RPC — Request / Response**

- modelo clássico de backend
- consultas e comandos síncronos
- usado por exchanges, wallets e sistemas web

Exemplos:

- `getblockchaininfo`
- `getpeerinfo`
- `getrawmempool`
- `sendrawtransaction`

---

**ZMQ — Event streaming**

- comunicação em tempo real
- modelo orientado a eventos
- usado por exploradores e indexadores

Eventos típicos:

- nova transação recebida
- novo bloco minerado

---

**P2P — Protocolo Bitcoin**

- comunicação direta entre nodes
- mensagens binárias (version, inv, tx, block)
- usado por outros nodes e implementações alternativas

Neste programa, o foco principal será **RPC e ZMQ**, pois são as pontes naturais entre o node e aplicações modernas.

### **Primeiro contato prático: rodando um node**

Antes de aprofundar arquitetura e código, vamos fazer algo simples e essencial:

> rodar um node e falar com ele como um sistema externo faria.
>

Para desenvolvimento, usamos **regtest (no bitcoin.conf)**, pois ele permite controle total do ambiente.

```bash
bitcoind -datadir="." -daemon
```

Confirmando que o node está ativo:

```bash
bitcoin-cli -datadir="." getblockchaininfo
```

Esse comando já é uma **chamada RPC real**, idêntica à usada por:

- exploradores
- exchanges
- backends de wallets

A diferença é apenas *quem* está chamando.

---

### **O node como API: primeiro uso real de RPC (HTTP)**

Até aqui, usamos `bitcoin-cli`, que é apenas um **cliente RPC de conveniência**.

Agora vamos dar um passo mais próximo de sistemas reais:

> fazer uma requisição HTTP diretamente para a API RPC do Bitcoin Core.
>

Esse é exatamente o modelo usado em produção.

---

**O fluxo de uma integração real**

```
Navegador
   ↓
Servidor web(backend)
   ↓
HTTP JSON-RPC
   ↓
Bitcoin Core
```

O navegador **não fala diretamente com o node**.

Ele fala com um backend, que fala com o node.

**Mini-exemplo didático: backend → navegador (HTTP RPC)**

Este exemplo é simples, apenas para mostrar o fluxo completo.

```php
<?php
$url  ="http://127.0.0.1:18443/";
$user ="rpcuser";
$pass ="rpcpassword";

$payload =json_encode([
"jsonrpc" =>"1.0",
"id"      =>"corecraft",
"method"  =>"getblockchaininfo",
"params"  => []
]);

$ch =curl_init($url);
curl_setopt($ch, CURLOPT_RETURNTRANSFER,true);
curl_setopt($ch, CURLOPT_HTTPAUTH, CURLAUTH_BASIC);
curl_setopt($ch, CURLOPT_USERPWD,"$user:$pass");
curl_setopt($ch, CURLOPT_POSTFIELDS,$payload);

$response =curl_exec($ch);
curl_close($ch);

$data =json_decode($response,true);

echo"<h1>Status do Node Bitcoin</h1>";
echo"<p>Chain: " .$data["result"]["chain"] ."</p>";
echo"<p>Altura: " .$data["result"]["blocks"] ."</p>";
```

Ao manter o nó rodando e abrir isso no navegador, você já tem:

- uma requisição HTTP real
- um payload JSON-RPC
- autenticação básica
- dados vindos diretamente do seu node

📌 **Isso já é um mini-explorador rudimentar.**

---

**⚠️ Nota importante: rodando exemplos em PHP no Linux**

Os exemplos em PHP deste artigo **não funcionam apenas abrindo o arquivo no navegador**. Isso é esperado e faz parte da arquitetura de sistemas web.

Por quê?

O navegador **não executa PHP**.

O código PHP precisa ser executado por um **servidor**, que gera HTML e devolve esse HTML ao navegador.

---

**Instalando o PHP (Ubuntu / Linux)**

Na maioria das distribuições Linux, o PHP **não vem instalado por padrão**. Para rodar os exemplos deste curso, basta instalar o PHP em modo linha de comando:

```bash
sudo apt update
sudo apt install php-cli php-curl
```

Isso instala:

- o interpretador PHP
- o servidor web embutido (`php -S`)
- suporte a requisições HTTP (cURL)

Nenhum Apache ou Nginx é necessário para os exemplos iniciais.

---

**Rodando o servidor PHP**

Coloque o arquivo `.php` na pasta desejada e, **dentro dessa pasta**, execute:

```bash
php -S localhost:8000
```

A pasta onde o comando é executado passa a ser o **document root** do servidor.

No navegador, acesse:

```
http://localhost:8000/nome_do_arquivo.php
```


> Ilustração original indisponível. Consulte também o [material complementar](material.pdf).


Assim, já temos nossa página acessando os dados do node bitcoin core via RPC.

### **Um primeiro contato com eventos em tempo real (ZMQ)**

Até agora, vimos como sistemas **consultam** o node usando RPC.

Mas muitos sistemas do ecossistema Bitcoin não ficam perguntando o tempo todo *“mudou algo?”*.

Eles precisam **reagir imediatamente** quando algo acontece.

É para isso que o Bitcoin Core expõe a interface **ZMQ (ZeroMQ)**.

---

**RPC vs ZMQ (a distinção fundamental)**

- **RPC** → o sistema pergunta algo ao node (request/response)
- **ZMQ** → o node emite eventos em tempo real (publish/subscribe)

Exploradores, indexadores e serviços de monitoramento usam ZMQ para:

- detectar novas transações assim que entram na mempool
- detectar novos blocos no instante em que são recebidos
- evitar polling constante via RPC

---

**Ativando ZMQ no Bitcoin Core**

Para habilitar a publicação de eventos, basta adicionar no `bitcoin.conf`:

```
zmqpubrawtx=tcp://127.0.0.1:28332
zmqpubrawblock=tcp://127.0.0.1:28333
```

Após reiniciar o node, ele passa a **emitir eventos automaticamente** sempre que:

- uma nova transação é recebida (`rawtx`)
- um novo bloco é recebido ou minerado (`rawblock`)

---

**Escutando transações em tempo real (`rawtx`)**

O exemplo abaixo é propositalmente simples.

Ele **não interpreta Bitcoin**, apenas mostra que eventos estão chegando.

```python
import zmq

context = zmq.Context()
socket = context.socket(zmq.SUB)

socket.connect("tcp://127.0.0.1:28332")
socket.setsockopt_string(zmq.SUBSCRIBE,"rawtx")

print("Aguardando transações...")

while True:
    topic, payload, sequence = socket.recv_multipart()
    print("Nova transação recebida!")
    print(" - Tópico:", topic.decode())
    print(" - Tamanho do payload:",len(payload),"bytes")
    print(" - Sequência:",int.from_bytes(sequence,"little"))
```

Ao enviar uma transação no regtest, o script reage **instantaneamente**, sem chamadas RPC.

```bash
bitcoin-cli -datadir="." sendtoaddress bcrt1quvx8eemvzp7gaj3936t0usmlwn53x8r5fuf28l 1
```

```bash
Aguardando transações...
Nova transação recebida!
 - Tópico: rawtx
 - Tamanho do payload: 370 bytes
 - Sequência: 122
```

---

## Escutando novos blocos (`rawblock`)

O mesmo padrão pode ser usado para blocos.

Basta mudar o tópico e a porta.

```python
import zmq

context = zmq.Context()
socket = context.socket(zmq.SUB)

socket.connect("tcp://127.0.0.1:28333")
socket.setsockopt_string(zmq.SUBSCRIBE,"rawblock")

print("Aguardando blocos...")

while True:
    topic, payload, sequence = socket.recv_multipart()
    print("Novo bloco recebido!")
    print(" - Tópico:", topic.decode())
    print(" - Tamanho do bloco:",len(payload),"bytes")
    print(" - Sequência:",int.from_bytes(sequence,"little"))
```

Ao minerar um bloco em regtest:

```bash
bitcoin-cli -datadir="." generatetoaddress 1 bcrt1quvx8eemvzp7gaj3936t0usmlwn53x8r5fuf28l
```

o evento é recebido imediatamente pelo script.

```bash
Aguardando blocos...
Novo bloco recebido!
 - Tópico: rawblock
 - Tamanho do bloco: 841 bytes
 - Sequência: 106
```

---

**⚠️ Nota técnica: formato das mensagens ZMQ do Bitcoin Core**

As mensagens ZMQ publicadas pelo Bitcoin Core são **multipart** e contêm **três frames**:

1. **Tópico** (`rawtx`, `rawblock`, etc.)
2. **Payload binário** (transação ou bloco)
3. **Número de sequência** (contador incremental)

Por isso, o código deve sempre usar:

```python
topic, payload, sequence = socket.recv_multipart()
```

O campo de sequência é usado por sistemas reais para:

- manter ordenação
- detectar eventos perdidos
- aumentar a confiabilidade do processamento em tempo real

---

**Ligação com o mundo real**

Esse modelo é exatamente o usado por:

- exploradores de blocos
- indexadores
- serviços de monitoramento
- dashboards em tempo real

Esses sistemas:

1. escutam eventos via ZMQ
2. processam os dados recebidos
3. armazenam em banco
4. atualizam interfaces web

Neste primeiro contato, você viu apenas o **primeiro passo** desse fluxo, direto do node, sem abstrações.

Mesmo sem decodificar transações ou blocos, este exemplo mostra que:

- o Bitcoin Core é um **sistema ativo**, não apenas um banco de dados
- eventos são emitidos em tempo real
- sistemas externos podem reagir imediatamente
- RPC e ZMQ se complementam

Esses conceitos serão aprofundados nas próximas aulas, quando vamos:

- decodificar dados
- correlacionar tx → bloco
- construir feeds e exploradores completos

---

**O que vem a seguir no programa**

Nas próximas aulas, vamos:

- aprofundar a inicialização do node
- entender como ele se conecta à rede
- explorar peers, mempool e validação
- consumir RPC e ZMQ de forma estruturada
- construir um **explorador funcional**

Este primeiro vídeo existe para deixar claro:

> você já está desenvolvendo para Bitcoin desde a aula 1.
>



Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
