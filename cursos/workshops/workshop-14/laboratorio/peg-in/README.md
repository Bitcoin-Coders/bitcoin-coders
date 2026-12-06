# Laboratório de peg-in

Ambiente utilizado na demonstração de integração
entre Bitcoin Core e Elements.

## Arquivos

- [Dockerfile](Dockerfile)
- [Docker Compose](compose.yaml)

## Requisitos

- Bitcoin Core em Regtest.
- RPC local na porta 18443.
- Docker e Docker Compose.

Para reproduzir o ambiente:

    docker compose up -d --build

Para encerrar:

    docker compose down

O laboratório utiliza uma profundidade de confirmação
de peg-in de 10 blocos.
