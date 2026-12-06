# Mentoria - Aula 3 — Do Fluxo à Ação

[← Voltar ao índice](../README.md)

## Sobre a aula

Construção de aplicações que reagem a eventos do node.

## Vídeo

Link individual da gravação não disponível neste acervo. [Página do programa](https://bitcoincoders.org/programa/corecraft).

## Materiais

- [Artigo da aula](artigo.md)
- [Atividade prática](atividade-pratica.pdf)
- [backend.py](backend.py)
- [frontend.html](frontend.html)
- [rpc.py](rpc.py)
- [state.py](state.py)
- [tx_builder.py](tx_builder.py)
- [wallet.py](wallet.py)
- [zmq_listener.py](zmq_listener.py)

## Laboratório

Consulte o artigo e os arquivos de exemplo. Utilize um Bitcoin Core em rede de testes e adapte a configuração RPC/ZMQ ao seu ambiente. Não utilize credenciais de produção.

## Orientações dos exemplos

O projeto combina consultas RPC, eventos ZMQ, gerenciamento
de estado e construção de transações.

- backend.py: integração dos componentes.
- rpc.py: comunicação JSON-RPC.
- state.py: gerenciamento de estado.
- wallet.py: operações relacionadas à carteira.
- tx_builder.py: construção de transações.
- zmq_listener.py: acompanhamento de eventos.
- frontend.html: interface web.

Utilize uma carteira descartável em rede de testes.
Confira os parâmetros RPC e ZMQ antes de utilizar o código.
