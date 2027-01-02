# Assis Monitor

Lightweight server monitor for Home Assistant.

[Português](https://github.com/devmatheusassis/assis-monitor/blob/main/assis_monitor/DOCS.pt-BR.md)

## Getting started
1. Start the app and open it.
2. Accept **Show in sidebar**, or turn it on later in **Settings**.
3. The first analysis takes about a minute. Usual values and causes get better after a day of measurements.

**Language:** English or Portuguese, in **Settings → Language**. It applies to everyone who uses the app.

## Screens
At the top, the button with the time shows when the data on screen was read. Tap it to read again.

- **Overview:** the state of the server and what to do now. Tap an item to see why it happens and the button that solves it. **Hide** removes what doesn’t matter to you.
- **Performance:** charts from 1 hour to 1 year. Tap a point to see who was using the server at that time. Red bands mark the spikes.
- **Problems:** repeated errors grouped, with cause and solution, and the spikes, freezes and power cuts.
- **Updates:** current and new version, with advice.
- **Logs:** Home Assistant, apps and system, including before the last restart.
- **Backups:** make, check and delete. To restore, use the Home Assistant page.
- **Apps:** usage of each one, start, stop and **Restart if it crashes**.
- **System:** hardware, sensors, what uses the disk, history database and restarts.

## Update advice
| Advice | When |
|---|---|
| **Update now** | Includes a security fix, or seems to fix an error recorded here |
| **Safe** | Small change, with no important warnings |
| **With care** | Big change, or one that may need adjustments. Read the warnings first |
| **Wait** | Test version, or a monthly version released less than 3 days ago |

The list follows the recommended order: Supervisor, apps, custom integrations, Home Assistant and, last, the system. Updates worth doing now come first, and those better left for later go last, with the reason.

The advice compares the published release notes with the errors on your server. It helps you decide but doesn’t guarantee the result.

## Alerts and limits
In **Settings**, choose where to receive alerts and the CPU, temperature, memory and disk limits. A CPU spike only counts after 30 seconds above the limit. What already existed when you installed the app shows on screen, without an alert.

### Problems in an entity
**Settings → Alerts → Show in an entity** creates `sensor.assis_monitor_problemas`. It is off by default. The state is the number of problems, with the same level as the alerts and without the hidden ones.

| Attribute | Content |
|---|---|
| `versao` | App version |
| `atualizado_em` | Last update, renewed at least every 20 minutes. If older than that, the app is stopped |
| `problemas` | Up to 20 items with `id`, `nivel` (2 attention, 3 important), `titulo`, `detalhe`, `fazer` (what to do) and `desde` (since) |

Any Home Assistant user can read it. Passwords, network addresses and emails are removed, but app and integration names remain. For 10 minutes after the app starts, only problems it already knew are shown.

## How it stays light
- The kernel is read every 10 seconds. App usage, every 2 minutes, one app at a time.
- With the app open, what is on screen is read again about once a minute. With it closed, it goes back to the slower pace.
- History is written to disk every 5 minutes, to spare the SSD or card.
- Scanning the disk and analysing the database only happen when you ask.
- Kept for 7 days by minute (3 days for apps) and up to 1 year by hour.

## Good to know
- The cause of a spike is found by comparing who was using the server with their usual. When it isn’t certain, the app says so.
- Without a temperature sensor, as in virtual machines, the temperature stays blank.
- **CPU** is always the whole processor: 100% means every core busy.
