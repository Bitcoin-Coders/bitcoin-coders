# Indexes no Bitcoin Core

Quando pensamos em um node Bitcoin, normalmente imaginamos apenas validação de blocos, manutenção do chainstate e propagação de transações. Porém, existe uma camada adicional que permite consultas rápidas sobre dados específicos da blockchain: os indexes.

Os indexes não participam do consenso. Um node com ou sem indexes continuará validando exatamente os mesmos blocos e transações. O objetivo deles é outro: facilitar consultas que seriam lentas ou inviáveis utilizando apenas as estruturas básicas mantidas pelo Core.

Em outras palavras, os indexes criam visões especializadas dos dados já validados pela blockchain.

### Por que indexes existem?

O Bitcoin Core foi projetado principalmente para validar a rede e manter o conjunto de UTXOs. Muitas consultas úteis para aplicações, exploradores de blocos e carteiras não fazem parte desse objetivo principal.

Por exemplo:

- localizar uma transação qualquer a partir do seu txid;
- descobrir rapidamente quais blocos podem conter uma determinada chave pública;
- oferecer mecanismos eficientes para clientes leves.

Sem indexes, essas consultas exigiriam percorrer grandes volumes de dados da blockchain.

Por isso o Core oferece alguns indexes opcionais.

### txindex

O txindex é o index mais conhecido do Bitcoin Core.

Seu objetivo é permitir localizar rapidamente uma transação confirmada a partir do seu txid, independentemente da wallet do usuário.

Sem ele, o node conhece apenas as transações relevantes para suas próprias carteiras e para o estado atual dos UTXOs. Consultar uma transação arbitrária da blockchain exigiria percorrer blocos até encontrá-la.

Por padrão o txindex vem desabilitado porque aumenta o tempo de sincronização, o uso de disco e exige que todos os blocos permaneçam armazenados.

Em troca, oferece consultas globais por transação de forma extremamente eficiente.

### blockfilterindex

Outro index importante é o blockfilterindex. Ele foi introduzido para suportar os filtros compactos definidos pelos BIPs 157 e 158.

A ideia é permitir que clientes leves descubram quais blocos podem conter informações relevantes sem precisar consultar servidores centralizados.

Em vez de baixar blocos inteiros, o cliente pode baixar filtros compactos e verificar localmente quais blocos merecem investigação adicional.

Isso reduz tráfego de rede e melhora a privacidade.

**BIP157 e BIP158**

Os BIPs 157 e 158 definem o protocolo conhecido como compact block filters.

O node mantém filtros associados aos blocos da blockchain e pode disponibilizá-los para clientes leves.

O fluxo simplificado é:

```
Node completo
    ↓
Filtros compactos
    ↓
Cliente leve
    ↓
Possível correspondência
    ↓
Download do bloco
```

O cliente recebe apenas pequenas estruturas de dados e decide localmente quais blocos parecem relevantes.

Essa abordagem reduz a dependência de servidores especializados e evita o modelo tradicional utilizado por muitas SPV wallets.

### Por que indexes são opcionais?

Uma característica importante do Bitcoin Core é que indexes não fazem parte da validação.

Eles existem apenas para acelerar consultas.

Por isso:

- podem ser habilitados ou desabilitados;
- podem consumir espaço adicional;
- podem exigir processamento extra;
- não alteram consenso.

Essa separação mantém o núcleo de validação simples e garante que cada operador execute apenas os componentes de que realmente precisa.

**Indexes como camada de leitura**

Uma forma útil de enxergar a arquitetura é separar validação e consulta.

```
Blockchain
      ↓
Validação
      ↓
Chainstate
      ↓
Indexes (opcionais)
      ↓
Consultas especializadas
```

O chainstate responde à pergunta:

> Quais moedas podem ser gastas agora?
>

Já os indexes respondem perguntas diferentes:

> Onde está essa transação?
>

> Quais blocos podem conter este script?
>

> Como um cliente leve pode localizar informações relevantes?
>

---

Os indexes adicionam capacidades de consulta ao Bitcoin Core sem alterar sua função principal como validador da rede. O txindex permite buscas globais por transações, enquanto o blockfilterindex fornece a base para os filtros compactos dos BIPs 157 e 158. Neste artigo vimos quais indexes existem e quais problemas eles resolvem. No próximo artigo vamos abrir o código do txindex para entender como funciona a infraestrutura de indexação do Core e como o framework BaseIndex permite criar novos indexadores sem alterar as regras de consenso.

![IMG-20250722-WA0010.jpg](../assets/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
