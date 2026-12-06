# Fuzzing, Sanitizers e Segurança Preventiva no Bitcoin Core

Testes tradicionais partem de um pressuposto simples: sabemos o que queremos testar. Unit tests validam funções específicas. Functional tests validam comportamentos esperados do sistema.

Mas existe um problema estrutural:

> tudo isso cobre apenas o que já conseguimos imaginar
>

No contexto de um software comum, isso já é limitante. No contexto de um sistema de consenso, pode ser mais perigoso.

Um bug não previsto pode causar:

- divergência entre nodes
- invalidação incorreta de blocos
- aceitação de estados inválidos

Ou seja: **quebrar o consenso.**

Nesse cenário entra uma terceira abordagem:

> testar o sistema fora dos caminhos normais
>

É exatamente isso que o Bitcoin Core faz com fuzzing e sanitizers.

### O que é fuzzing no contexto do Bitcoin Core

No Core, fuzzing é uma ferramenta prática:

> gerar entradas inesperadas e observar como o sistema reage
>

Essas entradas podem ser:

- bytes aleatórios
- estruturas parcialmente válidas
- combinações raras de estados

A ideia não é validar comportamento correto. É tentar fazer o sistema **falhar**.

Mais especificamente, detectar:

- crashes
- inconsistências internas
- comportamento indefinido

Ou, em termos arquiteturais:

> explorar caminhos de execução que nenhum desenvolvedor pensou explicitamente
>

### Estrutura de fuzzing no repositório

O suporte a fuzzing está concentrado em:

```bash
src/test/fuzz/
```

Ali estão os **fuzz targets:** pequenos programas que conectam dados arbitrários a partes internas do Core.

Cada arquivo normalmente testa uma área específica:

- parsing de transações
- scripts
- mensagens P2P
- estruturas de dados internas

Um exemplo interessante está em `src/test/fuzz/deserialize.cpp`.

Esse arquivo reúne vários fuzz targets voltados a um ponto muito sensível do Bitcoin Core: **desserialização**.

Ou seja, pegar uma sequência de bytes e tentar interpretá-la como alguma estrutura interna do sistema.

```cpp
FUZZ_TARGET_DESERIALIZE(block_filter_deserialize, {
    BlockFilter block_filter;
    DeserializeFromFuzzingInput(buffer, block_filter);
})

FUZZ_TARGET(addr_info_deserialize, .init = initialize_deserialize)
{
    FuzzedDataProvider fdp{buffer.data(), buffer.size()};
    (void)ConsumeDeserializable<AddrInfo>(
        fdp,
        ConsumeDeserializationParams<CAddress::SerParams>(fdp)
    );
}

FUZZ_TARGET_DESERIALIZE(out_point_deserialize, {
    COutPoint out_point;
    DeserializeFromFuzzingInput(buffer, out_point);
    AssertEqualAfterSerializeDeserialize(out_point);
})
```

A lógica é simples, mas poderosa.

No primeiro caso, o Core tenta interpretar o input como um `BlockFilter`. No segundo, tenta consumir os dados como um `AddrInfo`, estrutura relacionada a endereços de peers. No terceiro, tenta desserializar um `COutPoint`, que representa a referência a uma saída de transação.

O ponto importante é que o fuzz target não está perguntando:

> “esse input representa um objeto válido?”
>

Ele está perguntando algo mais fundamental:

> “o Core consegue lidar com esse input sem quebrar?”
>

O foco principal continua sendo expor o código a inputs inesperados. O fuzzing tenta atravessar caminhos estranhos do parser, combinações incompletas, tamanhos incomuns e formatos que talvez nunca apareceriam em um teste escrito manualmente.

### Como um fuzz target funciona

O padrão de um fuzz target no Core segue sempre a mesma lógica:

```cpp
FUZZ_TARGET(nome)
{
    // recebe dados arbitrários (buffer)
    // transforma em stream ou estrutura
    // executa código interno do Core
}
```

O ponto mais importante aqui é o que **não existe**:

- não há verificações
- não há validação explícita de resultado
- não há “esperado vs obtido”

Porque o objetivo não é verificar corretude.

> o objetivo é detectar falhas de execução
>

Se o código:

- acessar memória inválida
- entrar em estado inconsistente
- gerar comportamento indefinido

e o processo quebrar, isso já é suficiente.

Ou seja:

> no fuzzing, erro = crash (ou comportamento inválido detectado externamente)
>

### Integração com o Core

Os fuzz targets não são isolados. Eles chamam diretamente partes críticas do sistema. Na prática, fuzzing atinge áreas como:

- **parsing de transações** (`CTransaction`, `Deserialize`)
- **script engine** (`EvalScript`, verificação de witness)
- **validação estrutural**
- **mensagens P2P** (`ProcessMessage`-level parsing)

Isso é essencial, porque esses são exatamente os pontos onde dados externos entram no sistema.

Arquiteturalmente:

> fuzzing atua na fronteira entre input externo e lógica interna
>

Ou seja, ele testa o Core no lugar mais vulnerável possível:

- antes da validação completa
- antes da proteção por regras de consenso
- antes da filtragem por policy

### Sanitizers — detectando erros invisíveis

Fuzzing por si só encontra crashes. Mas nem todo bug gera um crash imediato. É aqui que entram os **sanitizers**.

Os principais usados no Core são:

**AddressSanitizer (ASan)**

Detecta problemas de memória:

- buffer overflow
- use-after-free
- double free

Exemplo típico:

> acesso a memória já liberada → pode funcionar “por acaso” em testes normais
>

Com ASan:

> vira erro imediato
>

---

**UndefinedBehaviorSanitizer (UBSan)**

Detecta comportamento indefinido em C++:

- overflow de inteiros
- shifts inválidos
- uso incorreto de tipos

Esses problemas são especialmente perigosos porque:

> podem produzir resultados diferentes em máquinas diferentes
>

No contexto de consenso:

> isso é inaceitável
>

### Fuzzing + Sanitizers juntos

Separadamente, essas ferramentas já são úteis. Mas o poder real está na combinação:

- fuzzing → gera inputs inesperados
- sanitizers → detectam falhas internas invisíveis

Isso cria um ciclo:

```
input aleatório
    ↓
execução do Core
    ↓
sanitizer detecta violação
    ↓
bug encontrado
```

Arquiteturalmente:

> fuzzing expande o espaço de estados
>
>
> sanitizers validam a execução dentro desse espaço
>

Essa combinação permite encontrar bugs que:

- nunca apareceriam em testes determinísticos
- dependem de condições específicas de memória
- surgem apenas em caminhos raros de execução

### Relação com testes tradicionais e visão geral

Com isso, fica claro como cada camada contribui:

- **unit tests** → validam lógica conhecida
- **functional tests** → validam comportamento do sistema
- **fuzzing** → explora caminhos desconhecidos

Eles não competem, eles se complementam.

> cobertura total não vem de um tipo de teste
>
>
> vem da composição deles
>

Enquanto os testes tradicionais perguntam:

> “isso funciona como esperado?”
>

O fuzzing pergunta:

> “o que acontece se eu quebrar todas as expectativas?”
>

---

Se olharmos o sistema como um todo, surge uma arquitetura clara de segurança:

- unit tests → garantem invariantes locais
- functional tests → garantem coerência do sistema
- fuzzing → explora estados não previstos
- sanitizers → detectam falhas internas silenciosas

Isso forma uma defesa em camadas. E mais importante:

> cada camada assume que as outras não são suficientes
>

O Core não confia apenas em validação formal. Ele assume explicitamente que:

> bugs existem e precisam ser encontrados antes da produção
>

### Segurança como processo ativo

O Bitcoin Core não trata segurança como algo passivo.

Não é apenas:

- escrever código correto
- testar cenários esperados

É também:

> atacar o próprio sistema continuamente
>

Fuzzing e sanitizers não são ferramentas auxiliares. Eles são parte da arquitetura de segurança. Eles existem para responder uma pergunta crítica:

> “o que acontece quando tudo sai do previsto?”
>

E a resposta precisa ser sempre a mesma:

> o sistema continua seguro
>

Com isso, o modelo completo se fecha:

- validação garante regras
- testes garantem comportamento
- fuzzing encontra o desconhecido
- sanitizers expõem o invisível

Esse é o nível de rigor exigido por um sistema de consenso global.

![IMG-20250722-WA0010.jpg](../assets/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
