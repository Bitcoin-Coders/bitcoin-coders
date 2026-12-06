# Handshake: VERSION / VERACK no Bitcoin Core

por Rafael Santos

Atualizado em: 26/01/2026

Até aqui, vimos como o Bitcoin Core **abre conexões** (`net`) e **escolhe endereços** (`addrman`).

Agora entramos no ponto onde uma conexão TCP deixa de ser apenas um socket e passa a ser um **peer Bitcoin válido**. Esse salto acontece durante o **handshake VERSION/VERACK**.

Este artigo apresenta exatamente esse processo **no código real**.

---

### Onde o handshake acontece no fluxo P2P e no código

No Bitcoin Core, **estabelecer uma conexão TCP não significa aceitar um peer**.

Esses dois conceitos estão em camadas diferentes da arquitetura:

- a camada **`net`** é responsável por abrir sockets, gerenciar buffers e manter conexões ativas
- a camada **`net_processing`** decide se essa conexão fala **o protocolo Bitcoin** de forma compatível e segura

O **handshake VERSION / VERACK** é exatamente o mecanismo que faz essa transição.

---

**Conexão TCP ≠ peer protocolarmente aceito**

Quando um socket TCP é estabelecido:

- o Core cria um `CNode`
- a conexão passa a existir do ponto de vista de transporte
- bytes já podem fluir pela rede

Mas, nesse momento:

- o peer **ainda não foi aceito**
- nenhuma mensagem de estado ou dados pode ser processada
- a conexão pode ser descartada a qualquer instante

A aceitação só acontece após a **conclusão bem-sucedida do handshake**.

---

**O papel do `net_processing`**

Assim que o `CNode` é criado, ele passa a ser observado pelo **PeerManager**, que impõe as regras de protocolo:

- exige a troca de `VERSION`
- valida compatibilidade, serviços e sanidade
- protege contra self-connection e peers obsoletos
- só então libera o fluxo normal de mensagens

Essa separação fica explícita no código:

```cpp
if (!pfrom.fSuccessfullyConnected) {
    LogDebug(BCLog::NET,
        "Unsupported message \"%s\" prior to verack from peer=%d\n",
        SanitizeString(msg_type),
        pfrom.GetId()
    );
    return;
}
```

Enquanto `fSuccessfullyConnected` for falso:

- apenas mensagens relacionadas ao **handshake** são aceitas
- qualquer tentativa de enviar mensagens de estado ou dados é ignorada

---

**O momento em que o peer “passa a existir”**

O divisor de águas acontece quando o handshake é concluído e o Core marca o peer como aceito:

```cpp
pfrom.fSuccessfullyConnected = true;
```

A partir desse ponto:

- o peer passa a ser considerado **protocolarmente válido**
- mensagens além de `VERSION` / `VERACK` são permitidas
- processos como sincronização e relay podem iniciar

Em outras palavras:

> `net` **cria conexões**.
>

> `net_processing` **decide quais conexões merecem virar peers Bitcoin**.
>

---

O handshake acontece principalmente em:

- `net_processing.cpp`
- dentro do **PeerManagerImpl**
- no tratamento da mensagem `NetMsgType::VERSION`

O ponto de entrada lógico é o processamento de mensagens recebidas:

```cpp
if (msg_type == NetMsgType::VERSION) {
    // processamento do VERSION
}
```

Esse bloco pode ser considerado a **entrada protocolar** do peer.

### Envio da mensagem VERSION (outbound)

Para conexões outbound, o Bitcoin Core **inicia ativamente o handshake** enviando a mensagem `VERSION` assim que o socket TCP é estabelecido e o `CNode` é registrado no PeerManager.

Esse envio acontece em `PushNodeVersion()`:

```cpp
void PeerManagerImpl::PushNodeVersion(CNode& pnode, const Peer& peer)
{
    MakeAndPushMessage(
        pnode,
        NetMsgType::VERSION,
        PROTOCOL_VERSION,
        my_services,
        nTime,
        your_services,
        CNetAddr::V1(addr_you),
        my_services,
        CNetAddr::V1(CService{}),
        nonce,
        strSubVersion,
        nNodeStartingHeight,
        tx_relay
    );
}
```

Esse trecho revela três aspectos centrais do design do protocolo.

**(a) VERSION é uma declaração de compatibilidade**

O Core anuncia explicitamente:

- a **versão máxima de protocolo** que suporta (`PROTOCOL_VERSION`)
- o conjunto de **serviços oferecidos** (`my_services`)
- se aceita ou não **relay de transações** (`tx_relay`)

Com isso, o handshake já estabelece **o teto do que pode ser falado** naquela conexão.

O peer remoto pode:

- aceitar essa proposta
- negociar uma versão comum menor
- ou encerrar a conexão por incompatibilidade

**(b) VERSION carrega estado inicial mínimo**

Além de capacidades, o Core envia informações operacionais:

- `nNodeStartingHeight`: indica o estado aproximado da chain local
- `strSubVersion`: identifica a implementação e versão do software
- endereços (`addr_you`, `CService{}`) usados para contexto de rede

Nada disso é usado como autoridade ou identidade, mas tudo influencia **heurísticas de seleção e comportamento** nos estágios seguintes.

**(c) VERSION é também um mecanismo de autoproteção**

O envio inclui um `nonce` aleatório, que será usado para detectar **self-connections** quando o `VERSION` remoto for recebido.

Ou seja, o Core já prepara, na mensagem inicial, os dados necessários para **invalidar conexões ruins** sem etapas adicionais.

---

> VERSION não é um “hello”.
>
>
> É uma proposta explícita de protocolo, capacidade e intenção —
>
> e o primeiro filtro de segurança da camada P2P.
>

Essa proposta ainda não significa aceitação mútua.

A conexão só avança quando o Core **recebe, valida e responde** ao `VERSION` do peer remoto.

### **Recebimento do VERSION: parsing e validações iniciais**

Quando um peer envia a mensagem `VERSION`, o Bitcoin Core inicia o processamento fazendo o **parsing explícito dos campos iniciais do payload**:

```cpp
int nVersion;
vRecv >> nVersion
      >> Using<CustomUintFormatter<8>>(nServices)
      >> nTime;
```

Esse trecho já impõe duas garantias importantes:

- o formato do payload é respeitado exatamente como definido no protocolo
- o campo `services` é lido com largura fixa (8 bytes), evitando ambiguidade ou leitura parcial

Antes de qualquer negociação ou resposta, o Core precisa decidir uma coisa fundamental:

> vale a pena continuar essa conversa?
>

**Verificação da versão mínima suportada**

A primeira decisão crítica responde exatamente a essa pergunta:

```cpp
if (nVersion < MIN_PEER_PROTO_VERSION) {
    LogDebug(BCLog::NET,
        "peer using obsolete version %i, %s\n",
        nVersion,
        pfrom.DisconnectMsg(fLogIPs)
    );
    return false;
}
```

Peers que anunciam uma versão abaixo do mínimo aceito são **desconectados imediatamente**, sem tentativa de fallback.

Isso não é apenas uma escolha de compatibilidade, é uma **decisão de segurança e sanidade do protocolo**.

**Por que essa verificação acontece tão cedo**

Esse check ocorre logo após o parsing inicial porque:

- versões antigas podem **não reconhecer mensagens obrigatórias**
- diferenças sutis de semântica podem gerar **estados inconsistentes**
- permitir downgrade implícito aumenta a superfície para **DoS e exploração de bugs históricos**

Ao encerrar a conexão nesse ponto, o Core:

- economiza recursos
- mantém invariantes internas simples
- garante que todo peer ativo fala, no mínimo, um subconjunto conhecido do protocolo

---

> Antes de negociar serviços, relay ou sincronização,
>
>
> o Core garante que **existe um idioma comum confiável**.
>

Essa validação abre caminho para as verificações seguintes, campos adicionais, detecção de self-connection e negociação da versão efetiva da conversa.

### **Consolidação do VERSION: campos adicionais, autoproteção e negociação**

Após validar os campos iniciais do `VERSION`, o Bitcoin Core passa para uma segunda fase do processamento:

**extrair informações úteis, proteger-se contra conexões patológicas e negociar os parâmetros finais da conversa.**

**Campos adicionais: informação útil, não confiável**

Os campos seguintes do `VERSION` são consumidos com limites explícitos:

```cpp
vRecv >> LIMITED_STRING(strSubVer, MAX_SUBVERSION_LENGTH);
```

Eles incluem, entre outros:

- `user_agent` (`strSubVer`)
- `start_height`
- flags como `relay`

Esses dados **não são tratados como identidade nem prova de comportamento correto**.

Seu papel é exclusivamente **informativo e heurístico**:

- ajustar decisões futuras (sync, relay, preferência de peers)
- facilitar diagnóstico e observabilidade
- preservar compatibilidade entre implementações

Nada aqui concede privilégios ao peer.

**Autoproteção: detecção de self-connection (nonce)**

Antes de avançar, o Core verifica se não está conectado a si mesmo:

```cpp
if (nonce == peer->m_local_nonce) {
    LogDebug(BCLog::NET, "connected to self\n");
    pfrom.fDisconnect = true;
    return false;
}
```

Esse check elimina imediatamente conexões patológicas que poderiam:

- criar loops de rede
- desperdiçar slots outbound
- introduzir estados incoerentes no PeerManager

É uma segurança simples, mas essencial para a estabilidade da topologia P2P.

**Negociação da versão efetiva da conversa**

Com os dados validados, o Core estabelece a **versão comum do protocolo** que será usada naquela conexão:

```cpp
const int greatest_common_version =
    std::min(nVersion, PROTOCOL_VERSION);

pfrom.SetCommonVersion(greatest_common_version);
pfrom.nVersion = nVersion;
```

Esse passo é fundamental:

- o peer pode anunciar uma versão maior ou menor
- o Core nunca “assume” a versão do outro lado
- toda a conversa acontece na **maior versão suportada por ambos**

Isso garante compatibilidade sem downgrade implícito e mantém o protocolo evolutivo.

---

> O processamento do VERSION não é apenas validação sintática.
>
>
> É o momento em que o Core decide **quem é o peer**, **quão útil ele pode ser**
>
> e **em que idioma a conversa vai acontecer**.
>

Com esses parâmetros definidos, o handshake pode avançar para sua etapa final: a confirmação mútua via `VERACK`.

### Conclusão do handshake: resposta inbound, VERACK e ativação do peer

Até aqui, vimos como o Core **envia**, **recebe** e **valida** a mensagem `VERSION`.

O passo seguinte é **fechar o handshake** e decidir se a conexão passa a existir, de fato, como um peer Bitcoin.

**Fluxo inbound: resposta simétrica com VERSION**

Para conexões inbound, o fluxo inicial se inverte.

O próprio código deixa isso explícito:

```cpp
// Inbound peers send us their version message when they connect.
// We send our version message in response.
PushNodeVersion(pfrom, *peer);
```

Ou seja:

- o peer inbound envia `VERSION`
- o Core valida o conteúdo
- se tudo estiver correto, responde com **seu próprio `VERSION`**

O handshake é **simétrico**: ambos os lados anunciam capacidades e negociam compatibilidade antes de qualquer aceitação.

**VERACK: confirmação mútua**

Após a troca de `VERSION`, cada lado envia um `VERACK`, sinalizando:

> “Eu recebi e aceitei o seu VERSION.”
>

Quando essa etapa se completa, o código marca explicitamente o fim do handshake:

```cpp
// version handshake is completed
pfrom.fSuccessfullyConnected = true;
```

Esse flag representa o **divisor de águas protocolar** da conexão.

| Antes | Depois |
| --- | --- |
| socket TCP aberto | peer protocolarmente aceito |
| mensagens restritas ao handshake | mensagens permitidas |
| sem sincronização | sync pode iniciar |

A partir desse ponto, o peer passa a existir plenamente para o restante do sistema.

**Proteção estrutural: nada fora do handshake antes da hora**

Enquanto `fSuccessfullyConnected` não for verdadeiro, o Core mantém uma regra rígida:

```cpp
if (pfrom.nVersion == 0) {
    LogDebug(BCLog::NET,
        "non-version message before version handshake. Message \"%s\" from peer=%d\n",
        SanitizeString(msg_type),
        pfrom.GetId()
    );
    return false;
}
```

Qualquer mensagem enviada **antes do `VERSION`** resulta em encerramento imediato da conexão.

Essa proteção garante que:

- o peer não “pule etapas” do protocolo
- implementações bugadas não contaminem o estado interno
- mensagens só sejam processadas após compatibilidade negociada

É um **mecanismo simples**, mas essencial para manter a camada P2P determinística e segura.

---

> O handshake termina quando ambos os lados
>
>
> **declaram compatibilidade** e **confirmam aceitação mútua**.
>
> Só então o peer passa a fazer parte da rede de fato.
>

Com isso, o Core está pronto para o próximo estágio.

---

O handshake `VERSION/VERACK` é o ponto em que as camadas do P2P se encontram.

A camada **`net`** faz o trabalho mecânico:

- abre o socket TCP
- cria o `CNode`
- garante que bytes possam fluir

A camada **`net_processing`** faz o trabalho protocolar:

- valida compatibilidade
- negocia versões e serviços
- protege contra conexões patológicas
- decide se aquele `CNode` **merece existir como peer Bitcoin**

O handshake é o filtro que separa:

> “alguém conectado”
>
>
> de
>
> **“alguém com quem eu converso Bitcoin”**
>

Esse momento também tem impacto direto no **`addrman`**.

Antes do handshake, um endereço é apenas um **palpite de rede,** algo que *talvez* exista do outro lado.

Após um handshake bem-sucedido, esse endereço passa a ser:

- observável
- confiável dentro das heurísticas do Core
- promovível e reutilizável em conexões futuras

Ou seja, o handshake não apenas aceita um peer:

ele **qualifica endereços** e melhora a topologia da rede ao longo do tempo.

---

Com o handshake concluído:

- o peer é **protocolarmente aceito**
- versões e serviços estão negociados
- o Core libera o fluxo normal de mensagens

Mas, propositalmente, **nada além disso foi tratado aqui**.

Não entramos em:

- `INV`
- `TX`
- `BLOCK`
- pipeline de relay
- `ProcessMessage()` genérico

Tudo isso só faz sentido **depois** que o peer existe.

> Agora temos peers conectados e aceitos protocolarmente.
O próximo passo é entender como o Core processa e encaminha mensagens.
>

Esse é exatamente o ponto de partida do próximo artigo.

Escrito por:  

![IMG-20250722-WA0010.jpg](../assets/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
