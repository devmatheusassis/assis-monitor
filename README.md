<p align="center"><img src="assis_monitor/logo.png" alt="Assis Monitor" width="260"></p>

<p align="center">Lightweight server monitor for Home Assistant. It shows what is happening, why, and what to do.<br>In English and Portuguese, for phone and desktop.</p>

<p align="center"><img src="docs/images/pc-inicio.jpg" width="74%" alt="Overview on desktop"> <img src="docs/images/cel-inicio.jpg" width="22%" alt="Overview on a phone"></p>

**English** · [Português](README.pt-BR.md)

## What it does
- **Summarizes:** the state of the server in one sentence and a list of what to do, most serious first.
- **Measures:** CPU, temperature, memory, disk, network and Home Assistant response time, with up to one year of history.
- **Explains spikes:** which app was using the server, how far from its usual, and which automations had just been triggered.
- **Finds gaps:** power cuts, freezes, overheating, a filling disk, missing or local-only backups, and apps that don’t come back if they crash.
- **Translates errors:** groups repeated errors from Home Assistant, the apps and the system, with the cause and the solution.
- **Reviews updates:** reads the release notes, points out security fixes and breaking changes, and tells you whether the new version seems to fix an error happening on your server.
- **Manages:** logs, backups, apps, updates, history database and restarts, always asking first.
- **Alerts** once for each new problem, in Home Assistant or on your phone.

It reads the system every 10 seconds, directly from the kernel. In our tests it used about 0.1% of one CPU core and 40 MB of memory with the screen closed.

## Install
Click the button, confirm adding the repository to your Home Assistant and tap **Install**:

[![Open Assis Monitor in my Home Assistant](https://my.home-assistant.io/badges/supervisor_app.svg)](https://my.home-assistant.io/redirect/supervisor_app/?app=731e0ce2_assis_monitor&repository_url=https%3A%2F%2Fgithub.com%2Fdevmatheusassis%2Fassis-monitor)

Then start the app and open it. The first time, it offers to appear in the Home Assistant **sidebar**. The language is in **Settings → Language**.

<details>
<summary>Button didn’t work? Install manually</summary>

1. Open **Settings → Apps → App store** (**Add-ons** in older versions).
2. In the **⋮ → Repositories** menu, add `https://github.com/devmatheusassis/assis-monitor`.
3. Search for **Assis Monitor** and install it.

Or use this button, which only adds the repository:

[![Add the repository to my Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fdevmatheusassis%2Fassis-monitor)
</details>

Requires Home Assistant OS, on amd64 or aarch64.

## Screenshots

| | |
|---|---|
| ![Performance](docs/images/pc-desempenho.jpg) | ![Spikes](docs/images/pc-picos.jpg) |
| CPU, temperature, memory, disk and network | What caused each spike |
| ![Errors](docs/images/pc-problemas.jpg) | ![Updates](docs/images/pc-atualizacoes.jpg) |
| Errors with cause and solution | Which updates are worth installing |

<p align="center"><img src="docs/images/cel-desempenho.jpg" width="30%" alt="Performance on a phone"> <img src="docs/images/cel-problemas.jpg" width="30%" alt="Problems on a phone"> <img src="docs/images/cel-atualizacoes.jpg" width="30%" alt="Updates on a phone"></p>

The images show a fictional home, created for the tests.

## More
- [How to use](assis_monitor/DOCS.md)
- [Security and privacy](SECURITY.md)
- [Contributing](CONTRIBUTING.md)
- [Report a problem](https://github.com/devmatheusassis/assis-monitor/issues)

## Author
Developed by **Matheus Henrique de Assis** · [LinkedIn](https://www.linkedin.com/in/matheusdeassis)

## License
[MIT](LICENSE). Third-party components follow [their own licenses](assis_monitor/web/vendor/LICENCAS.txt). Independent project, not affiliated with Home Assistant.
