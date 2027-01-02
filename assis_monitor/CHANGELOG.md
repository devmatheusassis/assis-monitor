## 1.4.2
- A backup still running is no longer reported as failed. Real failures still alert.
- New option in **Settings → Alerts → Show in an entity**: the problems appear in `sensor.assis_monitor_problemas`, for dashboards and automations. Off by default.
- Translation no longer stops when the translator’s answer arrives in parts.
- Em português: um backup em andamento não aparece mais como falha. A opção **Ajustes → Avisos → Mostrar em uma entidade** leva os problemas para painéis e automações, e vem desligada. A tradução não para mais quando a resposta chega em partes.

## 1.4.1
- The app now talks to the Supervisor through its own socket, replacing the network access that will be removed.
- Em português: o app agora fala com o Supervisor pelo socket próprio, no lugar do acesso pela rede, que será removido.

## 1.4.0
- When an update fails, the reason given by Home Assistant is shown, and its own update window for that item opens.
- Every update has an **Open in Home Assistant** button.
- Em português: quando uma atualização falha, o app mostra o motivo e abre a janela de atualização do Home Assistant daquele item. O botão **Abrir no Home Assistant** está em todas.

## 1.3.0
- Every screen has a refresh button at the top, with the hour, minute and second of the data shown.
- Opening the app or a screen now reads the server again, instead of showing the last scheduled reading.
- Em português: botão de atualizar no topo de todas as telas, com hora, minuto e segundo da leitura. Ao abrir o app ou uma tela, os dados são lidos de novo.

## 1.2.1
- An app that was already updated leaves the updates list right away, even when Home Assistant takes a while to notice.
- Em português: um app já atualizado sai da lista na hora, mesmo que o Home Assistant demore a perceber.

## 1.2.0
- Updates now say whether to update now or later, and why, in the recommended order. They also say what to do first, such as a backup.
- Em português: as atualizações dizem se vale a pena agora ou depois, em uma ordem recomendada, e o que fazer antes de começar.

## 1.1.0
- Every problem now has a cause and what to do. The knowledge base grew from 23 to 50 kinds of error, and unknown errors get advice based on their source, how often they happen and pending updates.
- Repairs and integration failures show Home Assistant’s own text, in your language.
- In Portuguese, release notes are translated, always with the original at hand. Error messages are translated when you ask. See **Settings → Privacy**.
- Em português: todo problema tem causa e o que fazer, os reparos usam o texto oficial do Home Assistant e as novidades das atualizações aparecem traduzidas. Para traduzir também todas as mensagens de erro, abra **Ajustes → Traduzir para o português → Novidades e erros**.

## 1.0.0
- First version: overview, performance, problems, updates, logs, backups, apps and system, in English and Portuguese.
- Em português: o app abre em inglês. Para mudar, abra **Settings → Language → Português (Brasil)**.
