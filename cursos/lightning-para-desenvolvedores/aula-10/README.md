# Aula 10 — Desenvolvendo com a API do Core Lightning

[← Voltar ao índice](../README.md)

## Sobre a aula

Consultas RPC com Python e monitoramento de canais.

## Vídeo

Gravação aguardando publicação pela equipe do Bitcoin Coders.

## Materiais

- [monitor.py](monitor.py)
- [Dependências Python](requirements.txt)
- [teste1.py](teste1.py)

## Executar os exemplos

Com um Core Lightning de laboratório em execução:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export RPC=/caminho/do/node/regtest/lightning-rpc
python teste1.py
python monitor.py "$RPC"
```

Ajuste o caminho do socket RPC ao seu ambiente.
