[Português](docs/SECURITY.pt-BR.md)

# Security and privacy

## What the app accesses
- **Supervisor, with the `manager` role:** reads the state, usage and logs of the server and the apps. It also starts, stops, updates and restarts, only when you ask and confirm. This is a broad permission: install it only if you trust the app.
- **Home Assistant API:** errors, integrations, repairs, backups and updates, sending alerts and the actions you confirm. If you turn on **Settings → Show in an entity**, the problems found go to an entity that any Home Assistant user can read, without passwords, network addresses or emails.
- **Configuration folder, read-only:** only the size of the history database and, when you ask, which entities write the most.
- **Server network:** used only to measure traffic on the network cards. The app listens on the internal Home Assistant address and opens no port on your home network.
- **Internet:** downloads public release notes from GitHub, which sees your IP address and which projects were looked up. No data about your server is sent. Turn it off in **Settings → Read release notes from GitHub**.
- **Translator, only with the app in Portuguese:** sends public release notes to Google Translate, which sees your IP address and which versions were looked up. It uses Google’s public address, without an account, and may stop working. Error messages are only sent if you tap **Translate message** or choose **Release notes and errors** in Settings. Before sending, passwords, addresses, file paths, entity names and anything in quotes are replaced with numbers; other words in the message are sent. Each sentence is sent once and kept on your server. Turn it off in **Settings → Translate to Portuguese**.

## Protections
- Only answers requests coming from Home Assistant, which requires an administrator login.
- Passwords, tokens and keys that show up in logs are masked before they are stored or shown.
- Restarting Home Assistant checks the configuration first and stops if there is an error.
- The only complete backup can’t be deleted here.
- **Settings → Activity** shows who did what.
- History stays in the app’s data, on your server.

The report for asking for help removes IP addresses, e-mails and known passwords. Read it before posting: app and device names may remain.

## Found a vulnerability?
Don’t open a public issue. Use **Security → Report a vulnerability** on GitHub.
