# Mentoria - Aula 1 — Painel Web: RPC e backend Python

[← Voltar ao índice](../README.md)

## Sobre a aula

Construção de um painel conectado ao node.

## Vídeo

Link individual da gravação não disponível neste acervo. [Página do programa](https://bitcoincoders.org/programa/corecraft).

## Materiais

- [Arquitetura.png](Arquitetura.png)
- [Artigo da aula](artigo.md)
- [Atividade prática](atividade-pratica.pdf)

## Laboratório

Consulte o artigo e os arquivos de exemplo. Utilize um Bitcoin Core em rede de testes e adapte a configuração RPC/ZMQ ao seu ambiente. Não utilize credenciais de produção.

## Orientações dos exemplos

O projeto está dividido em backend Python e frontend web.

- Configure as variáveis RPC_HOST, RPC_PORT e BTC_NETWORK.
- Utilize autenticação RPC por cookie ou RPC_USER e RPC_PASS.
- Instale as dependências descritas em backend/requirements.txt.
- Consulte o artigo e a atividade prática para acompanhar
  a integração entre o backend e o frontend.

## Código-fonte

- [backend/app.py](backend/app.py)
- [backend/rpc.py](backend/rpc.py)
- [frontend/app.js](frontend/app.js)
- [frontend/index.html](frontend/index.html)
- [frontend/styles.css](frontend/styles.css)
