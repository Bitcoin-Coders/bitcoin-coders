# Arquitetura de Testes no Bitcoin Core

O Bitcoin Core não é apenas um software distribuído, ele é uma implementação de **regras de consenso global**.

Qualquer erro pode causar:

- divergência de cadeia (chain split)
- invalidação de blocos válidos
- aceitação de blocos inválidos

Em um sistema assim, **bugs não são apenas bugs, são falhas de consenso**.

Por isso, o projeto assume uma premissa fundamental:

> 👉 bugs vão acontecer, então o sistema precisa detectá-los antes que afetem a rede
>

Os testes no Bitcoin Core são parte da **arquitetura de segurança do sistema**.

### Visão geral da estrutura de testes

A organização dos testes reflete diretamente a arquitetura do Core:

```
src/test/           → unit tests (C++)
test/functional/    → testes funcionais (Python)
src/bench/          → benchmarks
```

Essa separação é conceitual:

- **unit tests → lógica isolada**
- **functional tests → comportamento emergente**
- **bench → performance e limites operacionais**

Cada camada responde a uma pergunta diferente:

- Isso funciona? (unit)
- Isso funciona em conjunto? (functional)
- Isso escala corretamente? (bench)

### Unit tests — validação de componentes internos

Os unit tests do Bitcoin Core não são “testes de função isolada” no sentido clássico. Eles operam diretamente sobre **as estruturas internas do sistema**, muitas vezes executando partes reais do pipeline de validação, mas em um ambiente controlado.

O ponto de entrada típico dos unit tests é a criação de um ambiente de execução controlado, usando estruturas como:

```cpp
struct MinerTestingSetup : public RegTestingSetup
```

Esse `MinerTestingSetup` é uma classe auxiliar do teste que herda de `RegTestingSetup`, responsável por inicializar um ambiente completo do Bitcoin Core em modo regtest. Isso inclui estruturas internas como chainstate, mempool e o gerenciador da cadeia (`chainman`).

Na prática, isso significa que, antes mesmo do teste rodar, já existe um “mini node” do Bitcoin Core instanciado diretamente na memória do processo de teste.

No Boost.Test, esse tipo de estrutura é usado como *fixture*:

```cpp
BOOST_FIXTURE_TEST_SUITE(validation_block_tests, MinerTestingSetup)
```

Ou seja, cada teste é executado sobre um ambiente previamente configurado e isolado, que é criado no início e descartado ao final.

A consequência mais importante dessa abordagem é que os unit tests não interagem com um `bitcoind` externo via RPC. Em vez disso, eles chamam diretamente funções internas do Core em C++, como:

```cpp
m_node.chainman->ProcessNewBlock(...)
```

Isso permite testar o sistema “por dentro”, validando invariantes que não são visíveis externamente, como a consistência do chainstate, a ordem de eventos de validação e o comportamento sob concorrência.

---

**Ambiente controlado: um node dentro do teste**

Esse `RegTestingSetup` inicializa:

- chainstate
- mempool
- parâmetros de rede (regtest)
- estruturas globais (`chainman`, `validation_signals`, etc.)

Ou seja:

👉 o teste cria um **node completo em memória**, sem rede real, sem disco real

Isso permite acessar diretamente partes como:

```cpp
m_node.chainman->ActiveChainstate()
m_node.mempool
```

---

**Construção manual de cenários (não simulação via RPC)**

Diferente dos functional tests, aqui os cenários são construídos manualmente.

Exemplo real: criação de um bloco

```cpp
auto pblock = std::make_shared<CBlock>(ptemplate->block);
pblock->hashPrevBlock = prev_hash;
pblock->nTime = ++time;
```

Depois, o bloco é **finalizado artificialmente**:

```cpp
while (!CheckProofOfWork(pblock->GetHash(), pblock->nBits, Params().GetConsensus())) {
    ++(pblock->nNonce);
}
```

Ou seja:

👉 o teste controla completamente o estado do sistema, inclusive o PoW

---

**Testando concorrência real**

Um dos pontos mais importantes (e pouco óbvios):

os unit tests simulam **concorrência interna do Core**

```cpp
threads.emplace_back([&]() {
    Assert(m_node.chainman)->ProcessNewBlock(block, true, true, &ignored);
});
```

Aqui, múltiplas threads:

- processam blocos aleatórios
- criam forks
- forçam reorgs

Enquanto isso, um subscriber valida a consistência dos eventos.

👉 Isso não é teste simples, é validação de **propriedades emergentes internas**

---

**Exemplo crítico: atomicidade da mempool em reorg**

Outro teste importante verifica:

> 👉 se a mempool nunca fica em estado intermediário durante reorg
>

A lógica é:

- uma thread faz reorg
- outra thread consulta a mempool continuamente
- o teste garante que o estado **só muda uma vez**

Isso garante uma propriedade fundamental:

👉 RPC nunca vê estado inconsistente

---

**Ideia central da camada**

Unit tests no Bitcoin Core garantem:

- invariantes de consenso (indiretamente)
- consistência de estado interno
- comportamento sob concorrência

Não são testes de “entrada/saída”.

São testes de:

> 👉 **integridade estrutural do sistema por dentro**
>

---

Você pode conectar com o resto do Core:

- `validation.cpp` → testado diretamente
- `chainstate` → manipulado diretamente
- `mempool` → validado internamente
- `validationinterface` → invariantes de eventos

👉 Isso só é possível porque o Core é projetado de forma modular o suficiente para ser testado “por dentro”.

---

Os unit tests do Bitcoin Core existem para garantir algo muito específico:

> que as regras internas do sistema permaneçam corretas mesmo sob condições extremas
>

Eles são a primeira linha de defesa contra:

- regressões silenciosas
- bugs de concorrência
- inconsistências internas

E principalmente:

> 👉 bugs que não aparecem via RPC, mas quebrariam consenso
>

### Functional tests — o Core como sistema

Os testes em `test/functional/*.py` são escritos em **Python** e tratam o Bitcoin Core como um sistema distribuído completo, executando instâncias reais do `bitcoind` e interagindo via RPC e P2P.

O ponto central é a classe base:

```python
class BitcoinTestFramework(metaclass=BitcoinTestMetaClass):
```

Ela define uma estrutura obrigatória:

```python
def set_test_params(self):
def run_test(self):
```

Aqui, o teste não acessa estruturas internas diretamente. Em vez disso, ele:

- sobe múltiplos nodes
- conecta esses nodes via P2P
- executa ações via RPC
- observa o estado resultante

Um exemplo simples de setup de rede:

```python
for i in range(self.num_nodes - 1):
    self.connect_nodes(i + 1, i)
```

O fluxo típico é:

```
setup dos nodes
↓
execução de ações (RPC / P2P)
↓
verificação do estado global
```

Exemplo real:

```python
txid = self.nodes[0].sendrawtransaction(tx_hex)
```

E validação do efeito:

```python
assert txid in self.nodes[0].getrawmempool()
```

A diferença fundamental em relação aos unit tests é:

> aqui o Core é testado como um sistema externo observável, não como código interno
>

Isso permite validar propriedades que só emergem na integração entre componentes:

- regras de mempool (RBF, limites)
- propagação de transações
- reorgs e reorganização de estado
- comportamento da interface RPC

### Relação com a arquitetura interna

Os testes no Bitcoin Core não são genéricos, eles seguem diretamente a divisão dos subsistemas internos do projeto. Cada camada de teste cobre uma parte específica da arquitetura.

No caso do núcleo de consenso (`validation.cpp`), os unit tests validam invariantes internas, como a consistência do chainstate e a ordem de eventos emitidos durante a validação de blocos. Já os functional tests exercitam esses mesmos fluxos como sistema, simulando reorgs e verificando a aceitação ou rejeição de blocos via RPC.

Na mempool, os testes funcionais exploram regras de policy, como Replace-By-Fee (RBF), limites de ancestors e rejeições por taxa insuficiente. Um exemplo direto é a verificação de falhas por taxa inadequada:

```python
reject_reason = "insufficient fee"
```

No subsistema P2P, os testes simulam peers reais e validam comportamentos como handshake, service flags e desconexão de nós inválidos:

```python
node.add_outbound_p2p_connection(...)
```

Essa correspondência não é acidental.

> os testes espelham a arquitetura do Core, garantindo que cada subsistema permaneça consistente ao longo da evolução do código
>

### Determinismo e estratégia de cobertura

Uma propriedade fundamental dos testes no Bitcoin Core é que eles são **determinísticos e reproduzíveis**.

Isso é garantido por:

- uso de regtest
- controle explícito de tempo (`setmocktime`)
- seeds determinísticos
- ambientes isolados (datadirs temporários)

Exemplo:

```python
random.seed(seed)
```

Esse controle permite reproduzir cenários complexos com precisão, incluindo reorgs, concorrência e condições específicas de mempool.

Mas determinismo sozinho não é suficiente. O projeto combina diferentes camadas de teste para cobrir tipos distintos de risco.

**Unit tests (C++)** validam invariantes internas e comportamento de componentes isolados.

**Functional tests (Python)** validam o comportamento do sistema completo sob interação real entre nodes.

**Benchmarks (`src/bench`)** detectam regressões de performance em partes críticas do sistema:

```cpp
BENCHMARK(AssembleBlock, benchmark::PriorityLevel::HIGH);
```

Essas camadas são complementares.

> cada tipo de teste cobre uma dimensão diferente do sistema: lógica interna, integração entre componentes e performance sob carga
>

---

Os testes no Bitcoin Core não são uma etapa final de validação, mas parte integrante da arquitetura do sistema, garantindo que regras de consenso, invariantes internas e comportamentos emergentes permaneçam corretos ao longo do tempo. Essa base permite que o projeto evolua com segurança, mesmo em um ambiente onde qualquer erro pode ter impacto global. No próximo e último artigo do curso, avançamos além dos testes tradicionais e exploramos **Fuzzing, Sanitizers e Segurança Preventiva,** técnicas que buscam identificar automaticamente falhas desconhecidas antes que elas possam afetar o sistema em produção.

![IMG-20250722-WA0010.jpg](../assets/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
