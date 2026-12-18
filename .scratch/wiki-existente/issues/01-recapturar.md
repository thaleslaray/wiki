# Recapturar as fontes cortadas e os repositórios poluídos

Status: resolved
Blocked by: captura/01, captura/02, captura/04

## O que é

Depois da frente A, recapturar as 8 fontes cortadas e os repositórios poluídos num arquivo novo (raw é imutável). Mexe no wiki real: só com o dono.

## Pronto quando

as fontes recapturadas passam pela ficha com `completa: sim`.

## Como medir

Como medir: benchmark em `~/Projetos/llmwiki/bench` contra o baseline e a versão atual, 2 rodadas, régua escrita antes de rodar, juiz cego separado (ver `bench/README.md`). Entra no plugin só se ganhar por mais que a variação.

## Comments

Resolvida em 18/12/2026 com a captura 1.3.1: 9 repositórios recapturados pela cópia do código (antes ~20 mil caracteres cortados ou com a interface do GitHub; agora 120 a 660 mil, sem corte e sem interface) e o PDF da pasta do Drive. O artigo do X segue sem captura (formato não suportado). Commit 9ae5df5 no wiki real. As páginas ainda citam as fontes antigas: isso é a tarefa 02.
