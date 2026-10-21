# De um timestamp à curva P-256: reproduzindo um mistério criptográfico de décadas e sua relação com o Bitcoin

Durante décadas, uma sequência aparentemente aleatória acompanhou uma das curvas elípticas mais utilizadas do mundo:

```
C49D360886E704936A6678E1139D26B7819F7E90
```

Ela aparece na especificação da curva **NIST P-256**, também conhecida como **secp256r1**, e é apresentada como a *seed* usada no processo de geração de um dos parâmetros da curva.

O problema era simples de formular e difícil de responder:

**de onde veio essa seed?**

As seeds haviam sido fornecidas pela NSA durante o processo de padronização das curvas, mas a origem da seed nunca havia sido explicada publicamente. Isso alimentou por mais de duas décadas uma discussão recorrente na comunidade criptográfica: se não sabemos como determinado número foi escolhido, como podemos descartar a possibilidade de que ele tenha sido cuidadosamente selecionado para produzir alguma propriedade escondida?

Em outubro de 2026, pesquisadores da Anthropic, usando Claude, encontraram uma resposta surpreendentemente simples.

A seed da P-256 não veio de uma frase secreta, de um hash misterioso ou de algum sofisticado processo criptográfico.

Ela pode ser reproduzida a partir de:

**`um timestamp Unix, o antigo gerador pseudoaleatório lrand48() e 1.842 candidatos.`**

E podemos refazer todo o processo em nosso próprio computador.

### Antes de tudo: o que é a P-256?

Curvas elípticas usadas em criptografia podem ser descritas por equações da forma:

$$
y^2 = x^3 + ax + b \pmod p
$$

Os números (p), (a), (b), além de um ponto gerador (G), sua ordem (n) e outros parâmetros, definem o domínio no qual as operações criptográficas acontecem.

Na P-256, o coeficiente (a) é escolhido como:

$a=-3$

e o coeficiente (b) é o número hexadecimal:

```
5AC635D8AA3A93E7B3EBBD55769886BC
651D06B0CC53B0F63BCE3C3E27D2604B
```

O padrão também publica a seed:

```
C49D360886E704936A6678E1139D26B7819F7E90
```

O próprio SEC 2 descreve a secp256r1 como uma curva com parâmetros **“verifiably random”** e registra tanto esse valor de (b) quanto a seed acima.

A ideia de uma seed é justamente permitir alguma verificabilidade.

Conhecendo a seed, podemos executar um procedimento definido no padrão e verificar que ela produz os parâmetros publicados.

Mas havia uma pergunta anterior a essa:

> Quem escolheu a própria seed?
> 

Saber que o parâmetro (b) deriva corretamente de uma seed não explica como aquela sequência de 160 bits apareceu em primeiro lugar.

Era essa a peça que faltava.

### Uma história que durou décadas

Durante anos circulou uma história de que a seed poderia ter sido produzida a partir do hash de uma frase humorística usada pelos pesquisadores envolvidos na criação das curvas.

Jerry Solinas, criptógrafo da NSA que participou desse trabalho, chegou a recordar algo na linha de “Give Bob and Jerry a raise” ou “Bob and Jerry rule”.

O problema é que ninguém conseguia encontrar uma frase que reproduzisse os números publicados.

Em 2026, a investigação da Anthropic seguiu por outro caminho.

Em vez de perguntar qual frase poderia produzir aquela seed, Claude considerou como um programa escrito nos anos 1990 provavelmente geraria números pseudoaleatórios.

Uma das possibilidades era a família de funções `drand48`, disponível em bibliotecas C da época.

E aí surgiu uma pista importante.

### O `lrand48()`

O `lrand48()` é baseado em um **Linear Congruential Generator**, ou LCG.

Seu estado interno possui 48 bits e evolui segundo uma equação extremamente simples:

$X_{n+1}=(aX_n+c)\bmod 2^{48}$

com:

$a=\texttt{0x5DEECE66D}$

e:

$c=\texttt{0xB}$

Em código:

```
estado = (0x5DEECE66D * estado + 0xB) % (2**48)
```

Um LCG não produz aleatoriedade verdadeira.

Se conhecemos seu estado em determinado momento, todas as saídas seguintes são completamente determinadas. E, por possuir uma estrutura matemática simples, geradores desse tipo também podem deixar características detectáveis em suas saídas.

Foi justamente isso que tornou possível reconhecer a assinatura do `lrand48()` nas antigas seeds.

Para as curvas NIST sobre corpos primos, incluindo a P-256, a investigação encontrou um padrão equivalente a:

```
lrand48() >> 23
```

Para entender o que isso significa, precisamos olhar rapidamente para o funcionamento do `lrand48()`.

O gerador mantém internamente um estado de **48 bits**. A cada chamada, esse estado é atualizado pela equação do LCG e o `lrand48()` devolve apenas os **31 bits mais significativos** desse novo estado.

Podemos imaginar assim:

```
estado interno: 48 bits

┌───────────────────────────────┬─────────────────┐
│      31 bits retornados       │ 17 descartados  │
└───────────────────────────────┴─────────────────┘
```

Mas, no processo usado para gerar as seeds, nem esses 31 bits eram aproveitados por inteiro.

A operação:

```
lrand48() >> 23
```

desloca esses 31 bits 23 posições para a direita, deixando somente os **8 bits mais significativos**:

```
saída do lrand48(): 31 bits

┌──────────┬─────────────────────────────┐
│  8 bits  │        23 descartados       │
└──────────┴─────────────────────────────┘
     ↑
   usados
```

Como esses 31 bits já eram a parte superior do estado original de 48 bits, o processo inteiro equivale simplesmente a pegar os **8 bits mais altos do estado interno** após cada atualização:

```
byte = estado >> 40
```

Ou seja, cada chamada ao gerador fornece um único byte para a futura seed.

O processo é repetido 20 vezes:

```
chamada 1  → 1 byte
chamada 2  → 1 byte
chamada 3  → 1 byte
...
chamada 20 → 1 byte
```

Concatenando esses 20 bytes, obtemos:

$20 \times 8 = 160\text{ bits}$

que formam um **candidato a seed**.

Depois o gerador continua do estado em que parou, produz mais 20 bytes e forma o candidato seguinte:

```
20 chamadas → candidato #1
20 chamadas → candidato #2
20 chamadas → candidato #3
...
20 chamadas → candidato #1842
```

Foi justamente o candidato número **1.842** dessa sequência que produziu a seed publicada da P-256.

### E onde entra o timestamp?

A função `srand48()` inicializa o estado interno utilizando o valor fornecido como seed.

Quando esse valor é um timestamp Unix (t), o estado inicial pode ser reproduzido como:

```
estado = (t << 16) | 0x330E
```

A grande descoberta ocorreu quando os pesquisadores conseguiram recuperar estados internos do gerador e fazê-lo andar para trás.

Os estados compatíveis com inicializações do `srand48()` correspondiam a **timestamps Unix reais**, concentrados entre 1997 e 1998.

No caso da P-256:

```
1997-08-16 01:52:34 UTC
```

que corresponde a:

```
871696354
```

segundos desde o início da época Unix.

A partir desse timestamp, o processo pode ser repetido exatamente.

### Vamos reproduzir a seed da P-256

Foi exatamente o que fizemos.

Inicializamos o estado:

```
estado = (timestamp << 16) | 0x330E
```

e executamos sucessivamente:

```
estado = (0x5DEECE66D * estado + 0xB) % (2**48)
```

A cada atualização, conservamos um byte:

```
byte = estado >> 40
```

Vinte bytes formam um candidato.

O começo da sequência foi:

```
Candidato #1:
B07E97A8DDF8E1C20DFCCF8C8D57333496F01787

Candidato #2:
25DB4B53FC4C098DD87DD062204FFBB96DD8EC37

Candidato #3:
6F5224FA4F2948D452B476DDC32A1CC0D1D9EC84
```

Nada particularmente interessante aparece nesses valores.

Então continuamos.

Depois de mais de 1.800 candidatos:

```
Candidato #1840:
9E1375DC8AC4131E87CE5E2984C73EDA97E9EB9D

Candidato #1841:
E5DF50DD797F1C951C06F58FF57146B4D91F9517

Candidato #1842:
C49D360886E704936A6678E1139D26B7819F7E90
```

E aqui acontece algo bastante impressionante.

A última sequência é exatamente:

```
C49D360886E704936A6678E1139D26B7819F7E90
```

a seed oficial da P-256.

Nosso script confirmou:

```
Seed encontrada: C49D360886E704936A6678E1139D26B7819F7E90
Seed oficial:    C49D360886E704936A6678E1139D26B7819F7E90
Confere?         True
```

A Anthropic publicou o mesmo procedimento de reprodução. Para a P-256, o timestamp de 16 de agosto de 1997 e o candidato número 1.842 levam exatamente à seed padronizada.

Temos, portanto:

```
1997-08-16 01:52:34 UTC
             ↓
        Unix timestamp
          871696354
             ↓
          srand48
             ↓
          lrand48
             ↓
     20 bytes por candidato
             ↓
          ...
             ↓
      candidato #1842
             ↓
C49D360886E704936A6678E1139D26B7819F7E90
```

Todo esse processo pode ser reproduzido com um pequeno script em Python:

```python
from datetime import datetime, timezone

DATA = "1997-08-16 01:52:34"

SEED_OFICIAL = (
    "C49D360886E704936A6678E1139D26B7819F7E90"
)

# Converte a data para um timestamp Unix
timestamp = int(
    datetime.fromisoformat(DATA)
    .replace(tzinfo=timezone.utc)
    .timestamp()
)

# Estado inicial equivalente a srand48(timestamp)
estado = (timestamp << 16) | 0x330E

bytes_por_candidato = 20

seed = None

# Geramos os candidatos de 1 até 1842
for numero in range(1, 1843):

    candidato = bytearray()

    for _ in range(bytes_por_candidato):

        # Atualiza o estado de 48 bits do LCG
        estado = (
            0x5DEECE66D * estado + 0xB
        ) % (2**48)

        # Conserva os 8 bits superiores do estado
        candidato.append(estado >> 40)

    if numero == 1842:
        seed = candidato.hex().upper()

print("Data UTC:        ", DATA)
print("Unix timestamp:  ", timestamp)
print("Candidato:       ", 1842)
print("Seed encontrada: ", seed)
print("Seed oficial:    ", SEED_OFICIAL)
print("Confere?         ", seed == SEED_OFICIAL)
```

Executando:

```bash
python3 reproduz_p256.py
```

obtemos:

```
Data UTC:         1997-08-16 01:52:34
Unix timestamp:   871696354
Candidato:        1842
Seed encontrada:  C49D360886E704936A6678E1139D26B7819F7E90
Seed oficial:     C49D360886E704936A6678E1139D26B7819F7E90
Confere?          True
```

O ponto importante é que não estamos apenas comparando dois valores publicados.

Estamos partindo de um **instante específico de 1997**, reconstruindo o estado inicial do gerador, executando exatamente a mesma sequência pseudoaleatória e chegando, depois de 1.842 candidatos, à seed oficial da P-256.

Mas ainda podemos ir além. A seed não é a própria curva. Ela é utilizada por um procedimento padronizado para chegar a um dos parâmetros da curva. Nosso próximo passo será acompanhar esse processo e chegar ao coeficiente (b).

### Da seed ao parâmetro da curva

Essa parte não é uma descoberta nova.

O procedimento já fazia parte do padrão e foi justamente criado para permitir que qualquer pessoa verificasse a relação entre a seed publicada e a curva.

O FIPS 186-2 descreve como usar SHA-1 para transformar uma seed de 160 bits em um valor intermediário (c), e depois verificar sua relação com o coeficiente (b).

Para P-256, começamos aplicando SHA-1 à seed:

```
SHA1(seed):

3F07C5EAC96ECC0BFEFBA1662985BE9403CB055C
```

Depois incrementamos a seed em uma unidade:

```
seed + 1:

C49D360886E704936A6678E1139D26B7819F7E91
```

e calculamos novamente SHA-1:

```
SHA1(seed + 1):

75D4F7E0CE8D84A9C5114ABCAF3177680104FA0D
```

Como estamos trabalhando com uma curva de 256 bits, o procedimento do padrão utiliza os 95 bits inferiores do primeiro hash e os concatena com os 160 bits do segundo.

Do primeiro hash obtemos:

```
7EFBA1662985BE9403CB055C
```

Concatenando:

```
7EFBA1662985BE9403CB055C
75D4F7E0CE8D84A9C5114ABCAF3177680104FA0D
```

chegamos a:

```
c =
7EFBA1662985BE9403CB055C75D4F7E0
CE8D84A9C5114ABCAF3177680104FA0D
```

Nosso script novamente comparou o resultado com o valor oficial:

```
Confere? True
```

O NIST publica exatamente esse valor de (c) para a P-256.

### De `c` para `b`

Agora entra uma relação definida no procedimento de geração das curvas.

O padrão parte da relação:

$cb^2 \equiv a^3 \pmod p$

Na P-256:

$a=-3$

portanto:

$a^3=(-3)^3=-27$

e temos:

$b^2c\equiv-27\pmod p$

O FIPS 186-2 define essa igualdade como parte do procedimento de verificação de que o coeficiente $(b)$ está relacionado à seed publicada.

Como $p$ é primo e $c \neq 0 \pmod p$, $c$ possui um inverso módulo $p$, denotado por $c^{-1}$.

Multiplicando os dois lados da congruência por esse inverso:

$b^2c\cdot c^{-1}\equiv -27c^{-1}\pmod p$
e, como:

$c\cdot c^{-1}\equiv1\pmod p$
obtemos:

$b^2\equiv -27c^{-1}\pmod p$
Podemos então definir:

$r=(-27c^{-1})\bmod p$
e nosso problema passa a ser simplesmente:

$b^2\equiv r\pmod p$
Ou seja, precisamos encontrar uma **raiz quadrada modular** de $r$.

Para a P-256, o primo do campo é:

$p=2^{256}-2^{224}+2^{192}+2^{96}-1$
e esse primo possui uma propriedade conveniente:

$p\equiv3\pmod4$
Quando isso acontece, uma raiz quadrada modular de $r$ pode ser obtida diretamente por:

$b\equiv r^{(p+1)/4}\pmod p$
No nosso script, isso corresponde a:

```python
rhs = (-27 * pow(c, -1, p)) % p
b = pow(rhs,(p + 1) // 4,p)
```

A primeira linha calcula:

$r=(-27c^{-1})\bmod p$
e a segunda calcula:

$b=r^{(p+1)/4}\bmod p$
O resultado é:

```
5AC635D8AA3A93E7B3EBBD55769886BC
651D06B0CC53B0F63BCE3C3E27D2604B
```

que é exatamente o coeficiente $b$ publicado para a P-256.

Existe ainda um detalhe matemático: se $b$ é uma raiz de $r$ módulo $p$, então

$-b\bmod p$
também é. Portanto, existem duas raízes possíveis. A exponenciação acima fornece uma delas, e, neste caso, é justamente a que coincide com o coeficiente publicado para a P-256.

Mais uma vez:

```
b calculado:
5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B

b oficial:
5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B

Confere? True
```

E podemos verificar diretamente a relação original:

```
b² * c ≡ -27 (mod p)? True
```

Chegamos, portanto, ao coeficiente oficial da curva.

### Reproduzindo todo o processo

Até aqui mostramos cada etapa separadamente. Mas todo o caminho, do timestamp de 1997 até o coeficiente (b) da P-256, pode ser reproduzido em um único script.

O código abaixo:

1. converte a data recuperada em um timestamp Unix;
2. reproduz o estado inicial do `srand48`;
3. executa o gerador `lrand48`;
4. encontra a seed da P-256 no candidato 1.842;
5. aplica SHA-1 à seed e à seed incrementada;
6. reconstrói o valor (c);
7. calcula o coeficiente (b);
8. compara cada resultado com os valores oficiais.

```python
from datetime import datetime, timezone
import hashlib

DATA = "1997-08-16 01:52:34"

SEED_OFICIAL = (
    "C49D360886E704936A6678E1139D26B7819F7E90"
)

C_OFICIAL = (
    "7EFBA1662985BE9403CB055C75D4F7E0"
    "CE8D84A9C5114ABCAF3177680104FA0D"
)

B_OFICIAL = (
    "5AC635D8AA3A93E7B3EBBD55769886BC"
    "651D06B0CC53B0F63BCE3C3E27D2604B"
)

# ==================================================
# 1. TIMESTAMP
# ==================================================

timestamp = int(
    datetime.fromisoformat(DATA)
    .replace(tzinfo=timezone.utc)
    .timestamp()
)

print("=== 1. TIMESTAMP ===")
print("Data UTC:       ", DATA)
print("Unix timestamp: ", timestamp)
print()

# ==================================================
# 2. REPRODUZINDO O LRAND48
# ==================================================

estado = (timestamp << 16) | 0x330E

mostrar = {1, 2, 3, 1840, 1841, 1842}
candidatos = {}

for numero in range(1, 1843):

    candidato = bytearray()

    for _ in range(20):
        estado = (
            0x5DEECE66D * estado + 0xB
        ) % (2**48)

        candidato.append(estado >> 40)

    if numero in mostrar:
        candidatos[numero] = candidato.hex().upper()

print("=== 2. ALGUNS CANDIDATOS ===")

for numero in sorted(candidatos):

    marca = ""

    if numero == 1842:
        marca = "  <-- P-256"

    print(
        f"Candidato #{numero:4}: "
        f"{candidatos[numero]}{marca}"
    )

print()

seed = candidatos[1842]

print("Seed encontrada:", seed)
print("Seed oficial:   ", SEED_OFICIAL)
print("Confere?        ", seed == SEED_OFICIAL)
print()

# ==================================================
# 3. SHA-1 DA SEED
# ==================================================

seed_bytes = bytes.fromhex(seed)

hash_seed = hashlib.sha1(seed_bytes).digest()

print("=== 3. SHA-1 DA SEED ===")
print("SHA1(seed):")
print(hash_seed.hex().upper())
print()

# ==================================================
# 4. SEED + 1
# ==================================================

seed_int = int.from_bytes(seed_bytes, "big")

seed_mais_1 = (
    (seed_int + 1) % (2**160)
).to_bytes(20, "big")

hash_seed_mais_1 = hashlib.sha1(seed_mais_1).digest()

print("=== 4. SEED + 1 ===")
print("seed + 1:")
print(seed_mais_1.hex().upper())

print()

print("SHA1(seed + 1):")
print(hash_seed_mais_1.hex().upper())
print()

# ==================================================
# 5. CONSTRUINDO c
# ==================================================

# P-256 possui 256 bits.
#
# Do primeiro SHA-1 usamos os 95 bits menos significativos.
# Depois concatenamos os 160 bits de SHA1(seed + 1).

parte_1 = (
    int.from_bytes(hash_seed[-12:], "big")
    & ((1 << 95) - 1)
)

parte_2 = int.from_bytes(
    hash_seed_mais_1,
    "big"
)

c = (
    parte_1 << 160
) | parte_2

c_hex = f"{c:064X}"

print("=== 5. VALOR c ===")

print("Primeiros 95 bits:")
print(f"{parte_1:024X}")

print()

print("c:")
print(c_hex)

print()

print("c oficial:")
print(C_OFICIAL)

print()

print("Confere?", c_hex == C_OFICIAL)
print()

# ==================================================
# 6. CALCULANDO b
# ==================================================

# Primo da P-256:
#
# p = 2^256 - 2^224 + 2^192 + 2^96 - 1

p = (
    2**256
    - 2**224
    + 2**192
    + 2**96
    - 1
)

# O padrão exige:
#
#       b² * c ≡ -27  (mod p)
#
# Logo:
#
#       b² ≡ -27 * c⁻¹ (mod p)

rhs = (
    -27 * pow(c, -1, p)
) % p

# Como p ≡ 3 (mod 4),
# a raiz quadrada modular pode ser obtida por:
#
#       b = rhs^((p+1)/4) mod p

b = pow(
    rhs,
    (p + 1) // 4,
    p
)

b_hex = f"{b:064X}"

print("=== 6. COEFICIENTE b ===")

print("b calculado:")
print(b_hex)

print()

print("b oficial:")
print(B_OFICIAL)

print()

print("Confere?", b_hex == B_OFICIAL)
print()

# ==================================================
# 7. VERIFICAÇÃO FINAL
# ==================================================

verificacao = (
    (b * b * c) % p
    ==
    (-27) % p
)

print("=== 7. VERIFICAÇÃO ===")

print(
    "b² * c ≡ -27 (mod p)?",
    verificacao
)

print()

print("Curva resultante:")
print()
print("y² = x³ - 3x + b  (mod p)")
print()
print("b =", b_hex)
```

Ao executá-lo, os três pontos principais da reprodução terminam com:

```
Seed encontrada: C49D360886E704936A6678E1139D26B7819F7E90
Seed oficial:    C49D360886E704936A6678E1139D26B7819F7E90
Confere?         True

c:
7EFBA1662985BE9403CB055C75D4F7E0CE8D84A9C5114ABCAF3177680104FA0D

c oficial:
7EFBA1662985BE9403CB055C75D4F7E0CE8D84A9C5114ABCAF3177680104FA0D

Confere? True

b calculado:
5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B

b oficial:
5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B

Confere? True

b² * c ≡ -27 (mod p)? True
```

Em outras palavras, começamos apenas com uma **data de 1997** e terminamos no mesmo coeficiente (b) publicado para a P-256.

Todo o caminho que reproduzimos foi:

```
16/08/1997 01:52:34
        ↓
Unix timestamp
871696354
        ↓
srand48
        ↓
lrand48
        ↓
candidato #1842
        ↓
C49D3608...819F7E90
        ↓
SHA-1
        ↓
c = 7EFBA166...0104FA0D
        ↓
b²c ≡ -27 mod p
        ↓
b = 5AC635D8...27D2604B
        ↓
P-256
```

Uma sequência que durante décadas parecia ter origem desconhecida agora pode ser reproduzida, do timestamp ao parâmetro da curva, com um pequeno programa em Python.

### Mas como Claude encontrou o timestamp?

Aqui é importante separar duas coisas.

**Reproduzir a descoberta**, como acabamos de fazer, é relativamente simples.

**Descobri-la sem conhecer o timestamp é outra história.**

Os pesquisadores primeiro identificaram características compatíveis com o `lrand48()`. Para algumas seeds, foi possível recuperar estados do gerador testando os bits internos que não apareciam na saída.

As curvas sobre corpos primos eram mais difíceis porque apenas uma parte menor de cada saída havia sido preservada.

Nesse caso, Claude tratou a recuperação do estado de um LCG truncado como um problema de reticulados e utilizou o algoritmo **LLL — Lenstra–Lenstra–Lovász**.

Depois de reconstruído o estado de 48 bits, o LCG podia ser executado ao contrário até encontrar estados com o formato produzido por `srand48()`.

E esses estados levaram aos timestamps.

As cinco curvas primas do NIST investigadas — P-192, P-224, P-256, P-384 e P-521 — seguiram o mesmo padrão.

Os timestamps encontrados foram:

| Curva | Data UTC | Candidato |
| --- | --- | --- |
| P-192 | 18/05/1997 14:45:34 | 139 |
| P-521 | 08/08/1997 01:12:04 | 1.136 |
| P-256 | 16/08/1997 01:52:34 | 1.842 |
| P-384 | 30/08/1997 14:50:08 | 2.688 |
| P-224 | 03/04/1998 12:52:07 | 7.026 |

Todos podem ser reproduzidos diretamente a partir do código publicado pela Anthropic.

### Então estava provado que não havia backdoor?

Não. E essa diferença é importante. A descoberta não constitui uma prova matemática de que nenhum processo de seleção malicioso poderia ter ocorrido.

O que ela faz é fornecer uma explicação extremamente simples e reproduzível para números que antes pareciam arbitrários.

Segundo os próprios pesquisadores, isso torna a hipótese de parâmetros deliberadamente enfraquecidos **muito menos plausível**.

Também não foi encontrada nenhuma vulnerabilidade nova na P-256. Não existe um ataque novo contra ECDSA decorrente dessa descoberta, e ninguém precisa abandonar a curva por causa dela.

Ainda restam perguntas interessantes.

No caso da P-256, por exemplo, o candidato número **876** da mesma sequência também parece gerar uma curva de ordem prima com as características esperadas.

Mesmo assim, o processo continuou até o candidato 1.842. Não se sabe por quê. Pode ter existido algum critério adicional que não foi recuperado.

Além disso, a Anthropic ainda não conseguiu explicar a origem do **ponto-base (G)** das curvas P-224, P-256, P-384 e P-521. Ou seja, grande parte do mistério foi resolvida, mas não absolutamente tudo.

### E o que isso tem a ver com Bitcoin?

O Bitcoin **não usa P-256**.

Bitcoin utiliza outra curva de 256 bits:

**secp256k1**.

Essa diferença é particularmente interessante neste contexto.

No padrão SEC 2 aparecem lado a lado duas curvas de 256 bits:

- `secp256r1`, que é a P-256;
- `secp256k1`, utilizada pelo Bitcoin.

A própria especificação classifica a secp256r1 como uma curva de parâmetros *verifiably random*, enquanto a secp256k1 aparece associada a uma curva do tipo Koblitz.

A equação geral continua sendo:

$y^2=x^3+ax+b$

Mas, na secp256k1:

$a=0$

e:

$b=7$

Portanto:

$\boxed{y^2=x^3+7}$

O SEC 2 publica exatamente esses valores para a secp256k1.

Compare.

**P-256**

```
a = -3

b =
5AC635D8AA3A93E7B3EBBD55769886BC
651D06B0CC53B0F63BCE3C3E27D2604B
```

e existe uma seed de 160 bits envolvida no processo de derivação desse (b).

**secp256k1**

```
a = 0
b = 7
```

ou simplesmente:

$y^2=x^3+7$

Não existe na especificação da secp256k1 uma seed análoga àquela usada para justificar o coeficiente (b) da secp256r1.

Esse é um exemplo muito bom do conceito conhecido como **nothing-up-my-sleeve numbers**: parâmetros cuja escolha é simples o suficiente para reduzir o espaço para suspeitas de que algum número tenha sido cuidadosamente ajustado para possuir uma propriedade secreta.

Isso não significa que “a secp256k1 é segura porque usa o número 7”, nem que parâmetros mais complexos sejam automaticamente suspeitos.

Mas torna a origem de determinados parâmetros muito mais fácil de inspecionar.

### Foi por isso que Satoshi escolheu secp256k1?

Não sabemos. Seria tentador olhar para essa história e concluir:

> Satoshi desconfiava das curvas NIST e por isso escolheu secp256k1.
> 

Não temos evidência histórica suficiente para afirmar isso. Devemos separar uma característica interessante da curva de uma motivação que não foi documentada.

O que podemos afirmar é que Bitcoin utiliza secp256k1 e que a simplicidade de seus coeficientes $a$ e $b$ contrasta fortemente com o processo usado para obter o coeficiente $b$ da P-256.

O projeto Bitcoin Core mantém atualmente uma biblioteca dedicada e altamente otimizada para operações criptográficas nessa curva, incluindo ECDSA e as assinaturas Schnorr usadas pelo BIP340.

Portanto, investigar como outras curvas de 256 bits tiveram seus parâmetros escolhidos é diretamente relevante para quem quer entender mais profundamente a criptografia usada no Bitcoin.

### Um mistério que virou um experimento reproduzível

Talvez a parte mais interessante dessa história seja a mudança de perspectiva.

Durante décadas tínhamos:

```
NSA
 ↓
???
 ↓
seed
 ↓
P-256
```

Agora conseguimos preencher uma parte essencial desse espaço:

```
relógio do computador
        ↓
timestamp Unix
        ↓
srand48()
        ↓
lrand48()
        ↓
candidatos sucessivos
        ↓
candidato #1842
        ↓
seed da P-256
        ↓
SHA-1
        ↓
c
        ↓
coeficiente b
        ↓
P-256
```

Um valor que parecia opaco deixa de ser apenas uma sequência hexadecimal publicada em um padrão.

Podemos gerar os mesmos bytes no nosso próprio computador. Podemos aplicar SHA-1. Podemos reconstruir (c). Podemos calcular (b). E podemos terminar exatamente na curva publicada pelo NIST.

Ao mesmo tempo, a história oferece uma boa oportunidade para olhar novamente para a secp256k1 usada pelo Bitcoin.

De um lado:

```
P-256

seed → SHA-1 → c → b
```

Do outro:

```
secp256k1

a = 0
b = 7

y² = x³ + 7
```

Duas curvas de 256 bits, duas histórias bastante diferentes para seus parâmetros.

E um mistério criptográfico de mais de duas décadas que, no fim, começou com algo extremamente mundano:

**a hora marcada pelo relógio de um computador em 1997.**

![IMG-20250722-WA0010.jpg](De%20um%20timestamp%20%C3%A0%20curva%20P-256%20reproduzindo%20um%20mist/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Escrito por:  

Rafael Santos
