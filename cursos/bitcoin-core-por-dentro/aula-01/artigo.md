# Build System do Bitcoin Core: como o software nasce

por Rafael Santos

Atualizado em: 31/12/2025 ∙ 30 min leitura

Quando você roda um node Bitcoin, você não está apenas executando um programa. Você está confiando em um **binário** que valida blocos, rejeita transações e impõe regras econômicas globais. Essa confiança começa **antes da primeira linha de código rodar**. Ela começa no **processo de build**.

O Bitcoin Core trata a compilação como **parte do seu modelo de segurança**. Por isso, ele não delega esse processo ao sistema operacional do desenvolvedor nem às bibliotecas “padrão” da máquina.

Neste artigo, vamos entender **como o Bitcoin Core é construído hoje**, por que isso importa e como o projeto garante **builds auditáveis e verificáveis.** Vamos fazer isso **na prática**, compilando o Core localmente.

### O problema: compilar software crítico não é trivial

Em projetos comuns, compilar um programa C++ costuma significar:

```bash
sudo apt install libssl-dev libevent-dev
./configure
make
```

Isso funciona, mas **não é aceitável** para um software como o Bitcoin Core.

Por quê?

- bibliotecas do sistema variam
- distribuições aplicam patches próprios
- toolchains diferem
- o ambiente influencia o binário final

Em um sistema monetário descentralizado, isso vira **vetor de ataque**.

O Bitcoin Core parte de uma premissa clara:

> Não confie no ambiente. Construa o seu próprio.
>

### **Visão geral do build system do Bitcoin Core**

No repositório do Bitcoin Core, o build não é detalhe. Ele é um **subsistema explícito**. Os principais componentes são:

```
depends/
cmake/
CMakeLists.txt
CMakePresets.json
src/
```

Antes de estudar consenso, rede ou scripts, precisamos entender **como o software nasce**.

O diretório `depends/` é uma das partes mais importantes do Bitcoin Core.

Ele é um **sistema próprio de build de dependências**. Em vez de confiar nas bibliotecas do sistema, o Core:

- baixa o código-fonte das dependências
- compila tudo localmente
- fixa versões e hashes
- controla flags e opções

Entre as dependências compiladas estão:

- OpenSSL
- libevent
- leveldb
- libsecp256k1
- Boost
- ZeroMQ
- Qt (se GUI estiver habilitada)

Tudo isso acontece **antes** do Bitcoin Core em si ser compilado.

---

**Por que isso importa?**

Porque permite:

- builds reproduzíveis
- auditoria independente
- verificação de releases
- mitigação de supply-chain attacks

O `depends/` não é conveniência, é **segurança**.

---

**Nota importante: binário pronto ≠ build**

Quando você baixa o Bitcoin Core em:

```
https://bitcoincore.org/en/download/
```

você **não está compilando nada**.

Você está baixando **binários já compilados** pelos maintainers, usando exatamente o processo que estamos estudando aqui.

Aprender o build system é entender **por que essa confiança é possível**.

---

### **Preparando o ambiente (Linux)**

Mesmo com o `depends/`, ainda precisamos das **ferramentas de build**:

```bash
sudo apt update
sudo apt install -y \
  build-essential \
  pkg-config \
  curl \
  git \
  python3 \
  automake \
  libtool \
  bsdmainutils \
  cmake \
  ninja-build \
  bison \
  flex
```

> bison e flex são usados por algumas dependências (veremos isso adiante).
>

### **Baixando o código e fixando a versão**

Sempre compile a partir de uma **tag oficial**:

```bash
git clone https://github.com/bitcoin/bitcoin.git
cd bitcoin
git checkout v29.0
```

O Git informa que você está em **detached HEAD** (isso é esperado).

> Estar em detached HEAD aqui é desejável: garante que estamos compilando exatamente o código do release oficial, sem commits extras.
>

Confirme:

```bash
git describe --tags --always
# v29.0
```

### **Compilando as dependências com `depends/`**

Agora o coração do processo:

```bash
cd depends
make -j"$(nproc)"
```

Isso pode levar vários minutos.

Ao final, será criado um diretório como:

```
depends/x86_64-pc-linux-gnu/
```

Esse diretório contém **um ambiente completo e controlado de build**.

### **Um erro real (e comum): `yacc` não encontrado**

Durante o build do `depends/`, podem ocorrer erros de dependência, como o seguinte:

```
./build-aux/ylwrap: linha 176: yacc: comando não encontrado
make: *** [libxkbcommon] Erro 127
```

Nesse exemplo de nossos testes, isso aconteceu ao compilar `libxkbcommon`, uma dependência usada pelo stack gráfico (Qt).

**O que aconteceu?**

- o build precisou gerar código a partir de gramáticas
- isso exige um gerador de parser (`yacc`)
- no Ubuntu, `yacc` é fornecido por `bison`

**Solução**

```bash
sudo apt install -y bison flex
```

Após isso, o build do `depends/` prosseguiu normalmente.

> Esse tipo de ajuste é normal em builds reais e faz parte do aprendizado: o depends/ controla bibliotecas, mas ainda depende de ferramentas básicas do sistema.
>

### Configurando o build com CMake + depends

Criamos um diretório fora da árvore:

```bash
cd ..
mkdir build
cd build
```

E configuramos o projeto apontando para o toolchain do `depends/`:

```bash
cmake .. \
  -DCMAKE_TOOLCHAIN_FILE=../depends/x86_64-pc-linux-gnu/toolchain.cmake \
  -DCMAKE_BUILD_TYPE=Release
```

O *summary* exibido pelo CMake mostra exatamente **o que será construído**:

- `bitcoind`
- `bitcoin-cli`
- wallet
- ZMQ
- GUI (Qt)
- testes

Essa transparência é essencial.

### **Compilando o Bitcoin Core**

Agora, de fato, compilamos:

```bash
cmake --build . -j"$(nproc)"
```

O processo constrói:

- bibliotecas
- executáveis
- testes

Os binários finais são colocados em:

```
build/bin/
```

**Validando o resultado**

Teste o daemon:

```bash
./bin/bitcoind --version
```

Resultado:

```
Bitcoin Core daemon version v29.0
```

Isso confirma que **o build local foi bem-sucedido**.

### Evidência do build local e comparação com binários oficiais

Após a compilação, os executáveis gerados localmente pelo CMake são colocados no diretório `build/bin/`. No ambiente utilizado neste artigo, os hashes SHA-256 dos binários compilados localmente foram:

```bash
sha256sum ./bin/bitcoind
sha256sum ./bin/bitcoin-cli
```

Resultado:

```
e3d01fdabc6a7e0218648c6bc7f117d1533235ba1a482ca2d0c6be0213b15f1a  ./bin/bitcoind
4c99ac3d2670fd741b739b0667714bb18652ea8b713fad4ac87e8abd9aa7d77c  ./bin/bitcoin-cli
```

Esses hashes representam **os artefatos produzidos localmente** a partir do código-fonte do Bitcoin Core v29.0, utilizando o ambiente determinístico do `depends/`.

---

**Comparação com o binário oficial do Bitcoin Core v29.0 (Linux x86_64)**

Para uma comparação válida, é essencial utilizar **o mesmo sistema operacional, a mesma arquitetura e a mesma versão**. O binário oficial utilizado foi obtido diretamente do repositório de releases do Bitcoin Core:

```
bitcoin-29.0-x86_64-linux-gnu.tar.gz
```

Após a extração, os hashes dos executáveis oficiais foram calculados:

```bash
sha256sum ~/Downloads/bitcoin-29.0-x86_64-linux-gnu/bitcoin-29.0/bin/bitcoind
sha256sum ~/Downloads/bitcoin-29.0-x86_64-linux-gnu/bitcoin-29.0/bin/bitcoin-cli
```

Resultado:

```
e91640d84f5dbaaa0934831dc21e9e72434cec57359cb83cb75b877a81bf2794  bitcoind
58df490e9c98e802c8165a88e794c0abcd8f9dcc8439a2b46eac62b2875fecbe  bitcoin-cli
```

Como esperado, os hashes **não coincidem** com os binários compilados localmente.

---

**O que essa diferença realmente significa**

A divergência entre os hashes **não indica erro** nem falha no processo.

Ela ocorre porque:

- os binários oficiais são construídos em **pipelines de release controlados**
- utilizam **toolchains específicas**
- aplicam **flags e ambientes rigorosamente padronizados**
- eliminam variáveis como caminhos locais, versões de compilador e metadados do sistema

Reproduzir byte a byte o binário oficial exige um ambiente **idêntico ao usado pelos maintainers**, o que foge ao escopo deste artigo introdutório.

O ponto central demonstrado aqui é outro:

> Os binários do Bitcoin Core são artefatos verificáveis, derivados de um processo de build explícito e auditável, não executáveis opacos distribuídos por autoridade central.
>

---

Neste artigo, vimos que o Bitcoin Core não começa no consenso, na rede ou nas transações. Ele começa **no build**. Antes de validar blocos, o node valida o próprio software: bibliotecas, toolchains, flags e ambiente. Compilar o Core localmente deixa claro que os binários oficiais não são objetos mágicos, mas artefatos verificáveis derivados de um processo explícito e auditável. Essa transparência é parte essencial do modelo de segurança do Bitcoin.

No próximo artigo, vamos dar o passo seguinte e acompanhar **o nascimento do node em tempo de execução**. Saímos do build e entramos no código: do `main()` ao loop principal, passando pelo carregamento de parâmetros, inicialização de threads, configuração de logging e arquitetura de startup do Bitcoin Core. É ali que o binário que acabamos de construir começa, de fato, a se comportar como um node Bitcoin.

![IMG-20250722-WA0010.jpg](../assets/7d12c3ef-1d0d-4c45-8cf9-96c904b1cb21.png)

Escrito por:  

Rafael Santos

[A Maior Escola de Bitcoin do Mundo | Area Bitcoin](https://www.areabitcoin.com.br/)

[Instagram (@area.bitcoin)](https://www.instagram.com/area.bitcoin/)

[Area Bitcoin](https://www.youtube.com/c/AreaBitcoin)
