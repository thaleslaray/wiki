# Conferir o tamanho do texto contra o HTML

Status: ready-for-agent
Blocked by: 01, 02

## O que é

Tirar `--only-main-content` ou comparar o tamanho do texto extraído com o do HTML, para pegar leitura que perdeu o corpo da página.

## Pronto quando

fonte com menos de uma fração do HTML é marcada `completa: nao` na ficha.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.
