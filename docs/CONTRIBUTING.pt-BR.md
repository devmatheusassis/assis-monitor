[English](../CONTRIBUTING.md)

# Como contribuir

## Rodar sem Home Assistant
```
pip install aiohttp
python testes/simular.py
```
Abra `http://localhost:8099`. O servidor, o Home Assistant e o GitHub são de mentira.

## Testar
```
python testes/testar.py
node testes/tela.js pc
node testes/tela.js celular
node testes/tela.js ingles
node testes/tela.js ingles-celular
```
Os testes de tela precisam do Playwright (`npm i playwright && npx playwright install chromium`). Com uma pasta no fim do comando, eles também salvam os prints.

## Onde está cada coisa
| Arquivo | Função |
|---|---|
| `assis_monitor/app.py` | Servidor, agenda das medições e ações |
| `assis_monitor/coleta.py` | Processador, temperatura, memória, disco e rede, lidos do kernel |
| `assis_monitor/banco.py` | Histórico em SQLite |
| `assis_monitor/analise.py` | Picos, causas e o que fazer |
| `assis_monitor/conhecimento.py` | Erros conhecidos, com causa e solução |
| `assis_monitor/atualizacoes.py` | Novidades e parecer de cada atualização |
| `assis_monitor/casa.py` | Supervisor e Home Assistant |
| `assis_monitor/idioma.py` | Idioma das mensagens do servidor |
| `assis_monitor/web/` | Tela, sem etapa de montagem |
| `arte/` | Logo em vetor. `node arte/png.js` gera os PNG |

## Ensinar um erro novo
Acrescente uma regra em `RULES`, no `assis_monitor/conhecimento.py`: o padrão da mensagem, o título, por que acontece e o que fazer, nos dois idiomas. É o jeito mais fácil de ajudar.

## Antes de enviar
- Todo texto da tela nos dois idiomas, em frases simples: `L('texto em português', 'text in English')`, igual na tela e no servidor.
- O monitor não pode pesar no servidor: tudo que se repete precisa de motivo e de um intervalo longo.
- Tudo que muda o servidor precisa pedir confirmação.
- A cada versão, mude o número em `assis_monitor/config.yaml` e `assis_monitor/CHANGELOG.md`.
- Nunca envie registros da sua casa, endereços ou senhas.
