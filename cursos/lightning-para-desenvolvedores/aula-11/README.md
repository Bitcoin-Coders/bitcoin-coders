# Aula 11 — Criando e pagando invoices via código

[← Voltar ao índice](../README.md)

## Sobre a aula

Criação, consulta e pagamento de invoices por RPC.

## Vídeo

Gravação aguardando publicação pela equipe do Bitcoin Coders.

## Materiais

- [pagamento.py](pagamento.py)
- [Dependências Python](requirements.txt)

## Executar o exemplo

Use dois nodes de teste com liquidez suficiente.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export ALICE_RPC=/caminho/alice/regtest/lightning-rpc
export BOB_RPC=/caminho/bob/regtest/lightning-rpc
AMOUNT_MSAT=1000000 python pagamento.py
```

O exemplo cria uma invoice em Bob e tenta pagá-la por Alice. Não utilize nodes mainnet.
