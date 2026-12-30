[Português](docs/CONTRIBUTING.pt-BR.md)

# Contributing

## Run without Home Assistant
```
pip install aiohttp
python testes/simular.py
```
Open `http://localhost:8099`. The server, Home Assistant and GitHub are simulated.

## Test
```
python testes/testar.py
node testes/tela.js pc
node testes/tela.js celular
node testes/tela.js ingles
node testes/tela.js ingles-celular
```
The screen tests need Playwright (`npm i playwright && npx playwright install chromium`). With a folder at the end of the command, they also save screenshots.

## Where things are
| File | Purpose |
|---|---|
| `assis_monitor/app.py` | Server, measuring schedule and actions |
| `assis_monitor/coleta.py` | CPU, temperature, memory, disk and network, read from the kernel |
| `assis_monitor/banco.py` | History in SQLite |
| `assis_monitor/analise.py` | Spikes, causes and what to do |
| `assis_monitor/conhecimento.py` | Known errors, with cause and solution |
| `assis_monitor/atualizacoes.py` | Release notes and advice on each update |
| `assis_monitor/casa.py` | Supervisor and Home Assistant |
| `assis_monitor/idioma.py` | Language of the server messages |
| `assis_monitor/web/` | Interface, no build step |
| `arte/` | Vector logo. `node arte/png.js` generates the PNGs |

## Teach it a new error
Add a rule to `RULES` in `assis_monitor/conhecimento.py`: the message pattern, the title, why it happens and what to do, in both languages. It is the easiest way to help.

## Before submitting
- Every text on screen in both languages, in simple sentences: `L('texto em português', 'text in English')`, the same in the interface and the server.
- The monitor must not weigh on the server: anything that repeats needs a reason and a long interval.
- Anything that changes the server must ask first.
- For each version, change the number in `assis_monitor/config.yaml` and `assis_monitor/CHANGELOG.md`.
- Never submit logs from your home, addresses or passwords.
