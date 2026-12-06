# Semana 1 - Aula 2 — O Bitcoin Core como State Machine e API de Projeções

[← Voltar ao índice](../README.md)

## Sobre a aula

Consultas ao estado do node e integração por RPC e ZMQ.

## Vídeo

Link individual da gravação não disponível neste acervo. [Página do programa](https://bitcoincoders.org/programa/corecraft).

## Materiais

- [Artigo da aula](artigo.md)
- [ex_rpc_bitcoin.php](ex_rpc_bitcoin.php)
- [ex_zmq_Aula1_block.py](ex_zmq_Aula1_block.py)
- [ex_zmq_Aula1_tx.py](ex_zmq_Aula1_tx.py)
- [Material de leitura (PDF)](material.pdf)
- [Slides](slides.pdf)

## Laboratório

Consulte o artigo e os arquivos de exemplo. Utilize um Bitcoin Core em rede de testes e adapte a configuração RPC/ZMQ ao seu ambiente. Não utilize credenciais de produção.

## Orientações dos exemplos

- `ex_rpc_bitcoin.php`: exemplo de integração JSON-RPC com PHP.
- `ex_zmq_Aula1_block.py`: observação de eventos de blocos via ZMQ.
- `ex_zmq_Aula1_tx.py`: observação de eventos de transações via ZMQ.

Os exemplos Python de ZMQ requerem a biblioteca `pyzmq`.
Confira os endpoints configurados nos scripts antes de utilizá-los.
