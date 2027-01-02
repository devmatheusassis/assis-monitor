"""O que cada erro costuma significar e o que fazer. Textos em português e inglês; a primeira regra que combina vale."""
import hashlib
import re

from idioma import L

# (chave, expressão, título, causa provável, o que fazer); cada texto é (português, inglês)
RULES = [(k, re.compile(rx, re.I), *t) for k, rx, *t in [
    ("oom", r"out of memory|oom-kill|oom_reaper|cannot allocate memory|\bMemoryError\b",
     ("Faltou memória", "Ran out of memory"),
     ("A memória acabou e o sistema encerrou um processo para continuar funcionando.", "Memory ran out and the system killed a process to keep going."),
     ("Veja em Desempenho qual app mais usa memória e pare o que não for necessário. Se for constante, o equipamento precisa de mais memória.", "In Performance, see which app uses the most memory and stop what you don’t need. If it keeps happening, the machine needs more memory.")),
    ("volt", r"under-?voltage|voltage normalised",
     ("Energia insuficiente", "Not enough power"),
     ("A fonte não entrega a tensão que a placa precisa. Isso causa lentidão, travamentos e arquivos corrompidos.", "The power supply doesn’t deliver the voltage the board needs. This causes slowness, freezes and corrupted files."),
     ("Troque a fonte e o cabo por originais, e ligue discos USB em um hub com energia própria.", "Replace the power supply and cable with official ones, and connect USB drives to a powered hub.")),
    ("disco_fisico", r"I/O error|blk_update_request|critical medium error|unrecovered read error|ata\d.*(failed command|exception emask)|nvme.*(timeout|reset controller)|mmc\d.*(error|timeout)|UncorrectableError",
     ("O disco apresentou erro de leitura ou gravação", "The disk had a read or write error"),
     ("O disco, o cartão ou o cabo pode estar falhando.", "The disk, card or cable may be failing."),
     ("Faça um backup agora e guarde fora do servidor. Confira o cabo. Se repetir, troque o disco antes que ele pare.", "Make a backup now and keep it off the server. Check the cable. If it happens again, replace the disk before it dies.")),
    ("sistema_arquivos", r"EXT4-fs (error|warning)|remounting filesystem read-only|read-only file system|structure needs cleaning",
     ("Erro no sistema de arquivos", "File system error"),
     ("Normalmente vem depois de uma queda de energia ou de um disco falhando.", "Usually follows a power cut or a failing disk."),
     ("Faça um backup, reinicie o servidor para ele verificar o disco e considere um nobreak. Se voltar, troque o disco.", "Make a backup, restart the server so it checks the disk, and consider a UPS. If it returns, replace the disk.")),
    ("banco_corrompido", r"database disk image is malformed|database corrupt|file is not a database|unrecoverable sqlite3 database corruption",
     ("O banco de dados do histórico está danificado", "The history database is damaged"),
     ("Costuma acontecer quando o servidor desliga sem encerrar, ou quando o disco falha.", "Usually happens when the server loses power, or when the disk fails."),
     ("O Home Assistant costuma criar um banco novo sozinho, e o histórico antigo se perde. Confira se há erros de disco e quedas de energia em Problemas.", "Home Assistant usually creates a new database by itself, and old history is lost. Check Problems for disk errors and power cuts.")),
    ("sem_espaco", r"no space left on device|disk (is )?full|database or disk is full",
     ("O disco encheu", "The disk is full"),
     ("Sem espaço, o Home Assistant para de gravar histórico e os backups falham.", "Without space, Home Assistant stops saving history and backups fail."),
     ("Apague backups antigos, veja em Sistema o que ocupa espaço e reduza o histórico guardado.", "Delete old backups, see what uses space in System and keep less history.")),
    ("banco_travado", r"database is locked|sqlite.*timeout|lock wait timeout",
     ("O banco de dados não acompanhou", "The database couldn’t keep up"),
     ("Muitas gravações ao mesmo tempo ou um disco lento.", "Too many writes at once, or a slow disk."),
     ("Em Sistema, use Analisar o banco para achar as entidades que mais gravam e tire do histórico as que não importam.", "In System, use Analyse database to find the entities that write the most and leave the unimportant ones out of history.")),
    ("custom", r"custom integration \S+ which has not been tested",
     ("Aviso padrão de integração personalizada", "Standard custom integration notice"),
     ("O Home Assistant mostra isto a cada início para toda integração instalada fora dele, como as do HACS.", "Home Assistant shows this at every start for any integration installed from outside, such as HACS ones."),
     ("Nada a fazer: não é um erro. Pode ocultar.", "Nothing to do: it’s not an error. You can hide it.")),
    ("login", r"login attempt or request with invalid authentication|banned ip|too many login attempts",
     ("Tentativa de entrar no Home Assistant recusada", "Home Assistant sign-in attempt refused"),
     ("Alguém ou algum aparelho usou uma senha errada ou uma sessão vencida. O endereço de origem está na mensagem.", "A person or device used a wrong password or an expired session. The source address is in the message."),
     ("Se o endereço for da sua casa, saia e entre de novo naquele aparelho. Se for de fora e você não reconhecer, troque a senha e ative a verificação em duas etapas no seu perfil.", "If the address is from your home, sign out and in again on that device. If it’s from outside and you don’t recognize it, change your password and turn on two-step verification in your profile.")),
    ("proxy", r"reverse proxy|x-forwarded-for|untrusted proxy|trusted_proxies",
     ("O acesso externo não está liberado na configuração", "External access isn’t allowed in the configuration"),
     ("O pedido veio por um intermediário, como Cloudflare ou Nginx, que o Home Assistant não conhece.", "The request came through a proxy, such as Cloudflare or Nginx, that Home Assistant doesn’t know."),
     ("Em http, no configuration.yaml, ative use_x_forwarded_for e ponha o endereço do intermediário em trusted_proxies. Só libere endereços que você reconhece.", "Under http in configuration.yaml, turn on use_x_forwarded_for and add the proxy’s address to trusted_proxies. Only allow addresses you recognize.")),
    ("desligou_mal", r"not shut ?down cleanly|shutdown cleanly|ended unfinished session|unclean shutdown|recovering journal|orphan cleanup",
     ("O servidor desligou sem encerrar os programas", "The server went off without closing its programs"),
     ("Houve queda de energia, travamento ou alguém tirou da tomada. O banco de dados precisou ser conferido.", "There was a power cut, a freeze or someone pulled the plug. The database had to be checked."),
     ("Se aconteceu uma vez, nada a fazer. Se repetir, use um nobreak e desligue sempre pelo Home Assistant.", "If it happened once, there is nothing to do. If it repeats, use a UPS and always shut down from Home Assistant.")),
    ("inicio", r"wrapping up the start.?up phase|setup timed out for (bootstrap|stage)|waiting (on|for) integrations to complete setup|timed out waiting for .*(shutdown|final writes|to complete)",
     ("A inicialização demorou demais", "Startup took too long"),
     ("Uma ou mais integrações não terminaram de carregar no tempo esperado.", "One or more integrations didn’t finish loading in the expected time."),
     ("Veja quais a mensagem cita e confira se o aparelho ou serviço delas responde. Remova as que você não usa.", "See which ones the message names and check that their device or service responds. Remove the ones you don’t use.")),
    ("dependencia", r"unable to install package|requirements? (for|of) .* not found|No module named|ModuleNotFoundError|ImportError|cannot import name|RequirementsNotFound",
     ("Falta uma peça para a integração funcionar", "A part the integration needs is missing"),
     ("Um componente não foi baixado, ou a integração não é compatível com a versão atual do Home Assistant.", "A component wasn’t downloaded, or the integration isn’t compatible with the current Home Assistant version."),
     ("Confira a internet e reinicie o Home Assistant para tentar de novo. Se continuar, atualize a integração ou remova-a até o autor corrigir.", "Check the internet and restart Home Assistant to try again. If it persists, update the integration or remove it until its author fixes it.")),
    ("id_repetido", r"does not generate unique IDs|unique id .* already|entity id already exists|already configured|ID .* already exists|is not unique",
     ("Dois itens com a mesma identificação", "Two items with the same identifier"),
     ("O mesmo aparelho foi adicionado duas vezes, ou a integração repete a identificação. O segundo é ignorado.", "The same device was added twice, or the integration repeats its identifier. The second one is ignored."),
     ("Procure na integração citada um aparelho repetido e remova um deles. Se não houver, atualize a integração. Se tudo aparece, pode ocultar.", "Look for a duplicate device in the integration named and remove one. If there isn’t one, update the integration. If everything shows up, you can hide it.")),
    ("medida", r"state.?class|device.?class|unit of measurement|not strictly increasing|native unit|non-numeric (value|state)|has set last_reset|mean_type|could not convert string to float|cannot be converted to|the unit of .* (is changing|has changed)",
     ("Um sensor envia um valor fora do padrão", "A sensor sends a value outside the standard"),
     ("O valor, a unidade ou o tipo do sensor não combina com o que o Home Assistant espera, e o gráfico dele pode falhar.", "The sensor’s value, unit or type doesn’t match what Home Assistant expects, and its chart may fail."),
     ("Se o sensor for um modelo seu, corrija a unidade e o tipo. Se for de uma integração, atualize-a. Em Ferramentas do desenvolvedor → Estatísticas há correção para unidades trocadas.", "If it’s your own template sensor, fix its unit and class. If it comes from an integration, update it. Developer tools → Statistics can fix changed units.")),
    ("atributos", r"state attributes for .* exceed maximum size",
     ("Uma entidade tem dados demais para o histórico", "An entity has too much data for history"),
     ("Ela guarda mais de 16 KB de atributos, e essa parte não vai para o histórico.", "It holds more than 16 KB of attributes, and that part isn’t saved to history."),
     ("Não atrapalha o uso. Para sumir com o aviso e aliviar o banco, tire essa entidade do gravador (recorder).", "It doesn’t affect use. To remove the warning and ease the database, exclude that entity from the recorder.")),
    ("repetindo", r"already running|maximum number of runs exceeded",
     ("Uma automação foi chamada enquanto ainda rodava", "An automation was called while still running"),
     ("Ela dispara mais rápido do que termina, e a nova chamada é ignorada.", "It triggers faster than it finishes, and the new call is ignored."),
     ("Se o resultado está certo, pode ocultar. Se perde acionamentos, abra a automação e mude o modo para reiniciar, em fila ou paralelo.", "If the result is right, you can hide it. If it misses triggers, open the automation and change its mode to restart, queued or parallel.")),
    ("cliente_lento", r"client (is )?(unable to keep up|exceeded max pending)|max pending messages|unable to keep up with pending",
     ("Uma tela não acompanhou as atualizações", "A screen couldn’t keep up with updates"),
     ("Um celular, tablet ou navegador ficou com a conexão lenta ou dormiu com o painel aberto.", "A phone, tablet or browser had a slow connection or went to sleep with the dashboard open."),
     ("Costuma ser inofensivo. Se repetir muito, feche painéis esquecidos abertos e reduza as entidades que mudam sem parar.", "Usually harmless. If it repeats a lot, close dashboards left open and reduce entities that change non-stop.")),
    ("navegador", r"components\.frontend|frontend\.js|uncaught error from|custom element .* (doesn't exist|has already been|already)|lovelace",
     ("Erro em uma tela ou cartão do painel", "Error in a dashboard screen or card"),
     ("Um cartão personalizado ou o navegador falhou ao desenhar a página. O servidor não é afetado.", "A custom card or the browser failed to draw the page. The server isn’t affected."),
     ("Limpe os dados do navegador ou do app do celular e atualize os cartões personalizados.", "Clear the browser or mobile app data and update your custom cards.")),
    ("bluetooth", r"bluetooth|bluez|\bble\b|hci\d|bleak|connection slots?",
     ("Falha no Bluetooth", "Bluetooth failure"),
     ("O aparelho está longe ou sem bateria, ou o adaptador do servidor travou ou já tem conexões demais.", "The device is far away or out of battery, or the server’s adapter froze or has too many connections."),
     ("Confira a bateria e aproxime o aparelho. Se vários falharem, reinicie o servidor. Um proxy Bluetooth com ESPHome aumenta o alcance.", "Check the battery and move the device closer. If several fail, restart the server. An ESPHome Bluetooth proxy extends the range.")),
    ("zigbee", r"zigbee|zigpy|\bzha\b|bellows|z2m|no network route|delivery_failed|mac_no_ack|no_ack|failed to (ping|configure) '|interview",
     ("Falha na rede Zigbee", "Zigbee network failure"),
     ("Um aparelho não recebeu a mensagem: está sem energia, longe ou com interferência.", "A device didn’t get the message: it has no power, is far away or suffers interference."),
     ("Confira a energia ou a bateria dele. Aparelhos ligados na tomada repetem o sinal: coloque um no caminho. Use um cabo extensor para afastar a antena do servidor.", "Check its power or battery. Mains powered devices repeat the signal: place one along the way. Use an extension cable to keep the stick away from the server.")),
    ("zwave", r"z-?wave",
     ("Falha na rede Z-Wave", "Z-Wave network failure"),
     ("Um aparelho não respondeu ou foi dado como inativo.", "A device didn’t respond or was marked as dead."),
     ("Confira a energia dele e use Verificar (ping) na página do aparelho. Se vários falharem, reconstrua as rotas da rede.", "Check its power and use Ping on the device page. If several fail, rebuild the network routes.")),
    ("matter", r"\bmatter\b|\bthread (network|border)|otbr",
     ("Falha em um aparelho Matter ou Thread", "Matter or Thread device failure"),
     ("O aparelho saiu da rede ou o roteador de borda não respondeu.", "The device left the network or the border router didn’t respond."),
     ("Confira a energia do aparelho e do roteador de borda. O servidor precisa estar na mesma rede deles, com IPv6 ativo.", "Check the power of the device and the border router. The server must be on the same network, with IPv6 on.")),
    ("esphome", r"esphome|aioesphomeapi",
     ("Um aparelho ESPHome não respondeu", "An ESPHome device didn’t respond"),
     ("Ele saiu do Wi-Fi, reiniciou ou a chave de criptografia mudou.", "It dropped off the Wi-Fi, restarted or its encryption key changed."),
     ("Confira a energia e o Wi-Fi dele. Se a mensagem citar chave ou criptografia, reconfigure a integração com a chave atual.", "Check its power and Wi-Fi. If the message mentions a key or encryption, set up the integration again with the current key.")),
    ("cast", r"components\.cast|pychromecast|chromecast|heartbeat timeout",
     ("Uma TV ou caixa de som com Google Cast não respondeu", "A Google Cast TV or speaker didn’t respond"),
     ("Ela foi desligada da tomada, trocou de endereço ou perdeu o Wi-Fi.", "It was unplugged, changed its address or lost Wi-Fi."),
     ("É normal quando o aparelho está desligado, e pode ocultar. Se estiver ligado, reserve um IP fixo para ele no roteador.", "It’s normal when the device is off, and you can hide it. If it’s on, reserve a fixed IP for it on the router.")),
    ("tunel", r"cloudflared|cloudflare edge|\bquic\b|\btunnel\b|trycloudflare|incoming request ended abruptly",
     ("O túnel de acesso externo falhou por instantes", "The external access tunnel failed for a moment"),
     ("A internet oscilou, ou quem acessava fechou a tela no meio do carregamento.", "The internet wavered, or whoever was connected closed the screen while it loaded."),
     ("Se o acesso de fora funciona, ignore. Se cair com frequência, mude o protocolo do túnel de quic para http2 e atualize o app.", "If access from outside works, ignore it. If it drops often, change the tunnel protocol from quic to http2 and update the app.")),
    ("celular", r"mobile_app|push (notification|token)|device (is )?not registered|failed to send notification",
     ("Uma notificação não chegou ao celular", "A notification didn’t reach the phone"),
     ("O app do celular foi reinstalado, trocou de aparelho ou o serviço de notificações falhou.", "The phone app was reinstalled, moved to another phone or the notification service failed."),
     ("Abra o app do Home Assistant naquele celular para registrá-lo de novo. Remova celulares antigos em Dispositivos e serviços → App para celular.", "Open the Home Assistant app on that phone to register it again. Remove old phones in Devices & services → Mobile App.")),
    ("vigia_app", r"watchdog|exited with (code|status)|exit code [1-9]|segmentation fault|segfault|core dumped|crashed|has stopped unexpectedly|fatal error|panic:",
     ("Um programa parou sozinho", "A program stopped by itself"),
     ("Ele travou por defeito, falta de memória ou configuração inválida.", "It crashed because of a bug, lack of memory or invalid settings."),
     ("Abra o registro dele e veja as linhas logo antes desta. Confira se há atualização e se a memória estava cheia nesse horário.", "Open its log and read the lines just before this one. Check for an update and whether memory was full at that time.")),
    ("porta", r"address (already )?in use|port .* (is )?already (in use|allocated)|EADDRINUSE",
     ("Dois programas disputam a mesma porta", "Two programs want the same port"),
     ("O segundo não consegue iniciar enquanto o primeiro usa a porta.", "The second one can’t start while the first uses the port."),
     ("Mude a porta de um deles na aba Configuração do app.", "Change the port of one of them in the app’s Configuration tab.")),
    ("bloqueio", r"blocking call to|detected blocking call|detected that (custom )?integration .* (calls|does)",
     ("Uma integração trava o Home Assistant por instantes", "An integration briefly blocks Home Assistant"),
     ("A integração faz uma tarefa demorada no lugar errado, e tudo o mais espera.", "The integration runs a slow task in the wrong place, and everything else waits."),
     ("Atualize a integração. O conserto depende de quem a desenvolve: se já estiver na última versão, relate lá.", "Update the integration. The fix is up to its developer: if you already have the latest version, report it there.")),
    ("demora", r"update of .* is taking (over|longer)|is taking over \d+ seconds|Setup of .* is taking",
     ("Uma integração está lenta", "An integration is slow"),
     ("O aparelho ou o serviço demora a responder, ou o servidor está sobrecarregado.", "The device or service is slow to answer, or the server is overloaded."),
     ("Se acontecer junto com picos de processamento, resolva primeiro o pico. Caso contrário, confira o Wi-Fi e o aparelho.", "If it happens during CPU spikes, fix the spike first. Otherwise check the Wi-Fi and the device.")),
    ("senha", r"invalid auth|authentication (failed|error|failure)|unauthorized|\b401\b|invalid credentials|login (failed|attempt)|token (has )?(expired|invalid)|invalid_grant|ConfigEntryAuthFailed|not authori[sz]ed",
     ("Acesso recusado", "Access refused"),
     ("A senha ou a autorização mudou, venceu ou foi digitada errada.", "The password or authorization changed, expired or was mistyped."),
     ("Abra a integração em Configurações → Dispositivos e serviços e entre de novo. Se for uma tentativa de login no Home Assistant que você não reconhece, troque sua senha.", "Open the integration in Settings → Devices & services and sign in again. If it is a Home Assistant login attempt you don’t recognize, change your password.")),
    ("limite", r"rate.?limit|too many requests|\b429\b|quota (exceeded|reached)",
     ("O serviço limitou os pedidos", "The service is limiting requests"),
     ("A integração consulta o serviço mais vezes do que ele permite.", "The integration asks the service more often than it allows."),
     ("Aumente o intervalo de atualização da integração ou desative entidades que não usa. Costuma normalizar em algumas horas.", "Increase the integration’s update interval or disable entities you don’t use. It usually clears up in a few hours.")),
    ("certificado", r"certificate (verify failed|has expired)|SSL(Error|: )|TLS handshake|self.signed certificate",
     ("Falha na conexão segura", "Secure connection failed"),
     ("Certificado vencido ou data e hora erradas no servidor.", "Expired certificate, or wrong date and time on the server."),
     ("Confira a data e a hora do servidor. Se o certificado for seu, renove-o.", "Check the server’s date and time. If the certificate is yours, renew it.")),
    ("dns", r"name or service not known|temporary failure in name resolution|cannot resolve|could not resolve|getaddrinfo|DNS (server returned|lookup|timeout)|Timeout while contacting DNS",
     ("O servidor não encontrou um endereço na internet", "The server couldn’t find an internet address"),
     ("A internet caiu ou o DNS do roteador falhou.", "The internet went down or the router’s DNS failed."),
     ("Se for raro, ignore. Se repetir, configure um DNS como 1.1.1.1 em Configurações → Sistema → Rede.", "If it’s rare, ignore it. If it repeats, set a DNS such as 1.1.1.1 in Settings → System → Network.")),
    ("usb", r"usb .*(disconnect|device descriptor read|unable to enumerate|over-current|reset)|serial.*(disconnected|could not open port)|could not open port|failed to connect to the adapter|NCP.*(reset|failed)|ASH_ERROR",
     ("Um aparelho USB desconectou", "A USB device disconnected"),
     ("Mau contato, falta de energia na porta ou interferência, comum em antenas Zigbee e Z-Wave.", "Bad contact, not enough power on the port or interference, common with Zigbee and Z-Wave sticks."),
     ("Use um cabo extensor USB 2.0 para afastar a antena do servidor e troque de porta. Evite portas USB 3.0 azuis.", "Use a USB 2.0 extension cable to keep the stick away from the server and change ports. Avoid blue USB 3.0 ports.")),
    ("camera", r"rtsp|no route to host.*554|ffmpeg|error opening (stream|input)|invalid data found when processing input|stream.*(ended|timed? ?out|worker)|non-monotonous DTS|onvif",
     ("Falha no vídeo de uma câmera", "A camera’s video failed"),
     ("A câmera caiu da rede, reiniciou ou recebeu conexões demais.", "The camera dropped off the network, restarted or got too many connections."),
     ("Confira o sinal da câmera e se outros apps abrem o mesmo vídeo. Usar o fluxo secundário, de menor qualidade, alivia a câmera e o servidor.", "Check the camera’s signal and whether other apps open the same video. Using the lower quality substream eases the load on the camera and the server.")),
    ("mqtt", r"mqtt.*(disconnect|not connected|connection (refused|lost)|unable to connect)|client .* (exceeded timeout|closed its connection|not authorised|disconnected)|socket error on client",
     ("Um aparelho perdeu a conexão MQTT", "A device lost its MQTT connection"),
     ("O aparelho saiu da rede ou o broker reiniciou.", "The device left the network or the broker restarted."),
     ("Se for sempre o mesmo aparelho, confira o Wi-Fi e a energia dele. Se forem todos, veja o app do broker.", "If it’s always the same device, check its Wi-Fi and power. If it’s all of them, check the broker app.")),
    ("modelo", r"template(Error| variable| error|:).*|UndefinedError|error rendering|jinja2|is undefined",
     ("Erro em um modelo (template)", "Template error"),
     ("O modelo usa um valor que não existe naquele momento, como um sensor indisponível.", "The template uses a value that doesn’t exist at that moment, such as an unavailable sensor."),
     ("Coloque um valor padrão no modelo, como | float(0), e confira o nome da entidade.", "Add a default value to the template, such as | float(0), and check the entity name.")),
    ("automacao", r"homeassistant\.components\.(automation|script)|error while executing (automation|action)|action .* not found|referenced entities .* (are )?missing|service .* not found",
     ("Uma automação ou um script falhou", "An automation or script failed"),
     ("Ela chama uma ação ou uma entidade que mudou de nome, foi removida ou estava indisponível.", "It calls an action or entity that was renamed, removed or unavailable."),
     ("Abra a automação citada na mensagem, veja o rastreamento e corrija a entidade ou a ação.", "Open the automation named in the message, check its trace and fix the entity or action.")),
    ("config", r"invalid config|not a valid (value|option)|extra keys not allowed|required key not provided|platform not found|integration .* not found|yaml.*(error|scanner)",
     ("Erro na configuração", "Configuration error"),
     ("Uma opção foi escrita errada, deixou de existir ou a integração foi removida.", "An option is misspelled, no longer exists, or the integration was removed."),
     ("Corrija o trecho citado na mensagem. Depois, use Verificar a configuração em Sistema antes de reiniciar.", "Fix the part named in the message. Then use Check configuration in System before restarting.")),
    ("obsoleto", r"deprecated|will (be removed|stop working|no longer)|(is|are) no longer supported|removed in (version |home assistant |ha )?\d|breaks? in (ha|home assistant)|should be updated",
     ("Algo vai deixar de funcionar em uma versão futura", "Something will stop working in a future version"),
     ("Uma integração ou configuração usa um recurso que será removido.", "An integration or setting uses a feature that will be removed."),
     ("Não é urgente. Atualize a integração citada ou ajuste a configuração antes da versão indicada.", "Not urgent. Update the integration named or adjust the setting before the version mentioned.")),
    ("resposta", r"(cannot|can't|failed to|unable to|could not) connect|connection (refused|reset|closed|aborted|error|lost|timed out)|timed? ?out|TimeoutError|no route to host|host is unreachable|network is unreachable|ClientConnector|server disconnected|bad gateway|service unavailable|\b50[234]\b|UpdateFailed|not (responding|reachable|available)|EHOSTUNREACH|ECONNREFUSED|ETIMEDOUT",
     ("Um aparelho ou serviço não respondeu", "A device or service didn’t respond"),
     ("Ele está desligado, fora da rede, trocou de endereço IP ou o serviço na internet está fora do ar.", "It’s off, out of the network, changed its IP address, or the internet service is down."),
     ("Confira se está ligado e na rede. Se o endereço mudou, reserve um IP fixo para ele no roteador e reconfigure a integração.", "Check that it’s on and connected. If its address changed, reserve a fixed IP for it on the router and set up the integration again.")),
    ("preparar", r"error (while )?setting up|setup (of .* )?failed|setup failed|unable to (prepare|set ?up)|not ready yet|ConfigEntryNotReady|failed to (load|initiali[sz]e|start|set ?up)|error (occurred )?loading",
     ("Uma integração ou app não conseguiu iniciar", "An integration or app couldn’t start"),
     ("O aparelho estava desligado, a configuração mudou ou a versão é incompatível.", "The device was off, the settings changed or the version is incompatible."),
     ("Confira se o aparelho está ligado e recarregue a integração em Dispositivos e serviços. Se veio depois de uma atualização, procure uma versão nova da integração.", "Check that the device is on and reload the integration in Devices & services. If it started after an update, look for a new version of the integration.")),
    ("resposta_invalida", r"JSONDecodeError|expecting value|unexpected mimetype|ContentTypeError|invalid (json|response|xml|data)|(unexpected|malformed|empty) (response|reply|data|status)|failed to (parse|decode)|(parse|decoding) error|not well-formed|Extra data",
     ("Um aparelho ou serviço respondeu algo inesperado", "A device or service gave an unexpected answer"),
     ("Pode ser uma falha passageira dele ou uma mudança que a integração ainda não conhece.", "It may be a passing failure or a change the integration doesn’t know yet."),
     ("Se for raro, ignore. Se for constante, reinicie o aparelho e atualize a integração.", "If it’s rare, ignore it. If it’s constant, restart the device and update the integration.")),
    ("sumiu", r"no such file|FileNotFoundError|ENOENT|\b404\b|does not exist|could not find|unable to find|(entity|device|file|path|image|repository|resource|unknown) .*not found|unknown (entity|device|area)",
     ("Algo citado na configuração não existe mais", "Something named in the settings no longer exists"),
     ("Um arquivo, uma entidade ou um endereço foi apagado, renomeado ou movido.", "A file, entity or address was deleted, renamed or moved."),
     ("Veja o nome na mensagem e corrija onde ele é usado: automação, painel ou configuração do app.", "Find the name in the message and fix it where it’s used: automation, dashboard or app settings.")),
    ("servico", r"\b(400|403|405|408|409|410|500|52\d)\b.*(error|bad|forbidden|request|server)|(bad request|forbidden|internal server error)|HTTP (status|error|code)|status(_| )?code",
     ("O serviço recusou o pedido ou falhou", "The service refused the request or failed"),
     ("O serviço na internet está com problema, ou sua conta não tem acesso ao que foi pedido.", "The internet service has a problem, or your account can’t access what was requested."),
     ("Espere algumas horas. Se continuar, abra o app do fabricante para ver se a conta funciona e entre de novo na integração.", "Wait a few hours. If it persists, open the manufacturer’s app to check that the account works and sign in to the integration again.")),
    ("indisponivel", r"unavailable|offline|disconnected|lost connection|reconnect|retry(ing)?\b|went away|no (response|answer|data)|not connected|closed (the )?connection|socket",
     ("Um aparelho ou serviço ficou fora do ar", "A device or service went offline"),
     ("A conexão caiu e o programa está tentando de novo.", "The connection dropped and the program is trying again."),
     ("Se voltou sozinho, nada a fazer. Se repetir, confira a energia e o Wi-Fi do aparelho citado.", "If it came back by itself, there is nothing to do. If it repeats, check the power and Wi-Fi of the device named.")),
    ("permissao", r"permission denied|operation not permitted|access denied",
     ("Sem permissão", "No permission"),
     ("O programa tentou abrir um arquivo ou aparelho que não pode usar.", "The program tried to open a file or device it isn’t allowed to use."),
     ("Confira a configuração do app e as permissões que ele pede.", "Check the app’s settings and the permissions it asks for.")),
    ("defeito", r"unexpected (error|exception)|exception in|traceback|error doing job|task exception was never retrieved|KeyError|TypeError|AttributeError|ValueError|IndexError",
     ("Defeito em uma integração ou app", "Bug in an integration or app"),
     ("O programa recebeu algo que não esperava. Em geral é um defeito dele, não da sua configuração.", "The program got something it didn’t expect. It’s usually its own bug, not your configuration."),
     ("Veja em Atualizações se há versão nova. Se já estiver atualizado, procure o erro na página do projeto.", "Check Updates for a new version. If it’s up to date, look for the error on the project’s page.")),
]]
KEYS = {r[0]: r for r in RULES}
SERIOUS = {"oom", "volt", "disco_fisico", "sistema_arquivos", "banco_corrompido", "sem_espaco"}
# do kernel e dos serviços do sistema só interessa o que indica problema de verdade
HOST_KEYS = SERIOUS | {"usb"}

SECRET = [(re.compile(rx, re.I), sub) for rx, sub in (
    (r"(://[^/\s:@]+:)[^@\s/]+@", r"\1***@"), (r"(bearer\s+)[\w.~+/=-]+", r"\1***"), (r"eyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]*", "***"),
    (r"((?:pass(?:word|wd)?|senha|pwd|token|secret|api_?key|access_?key|authorization|client_secret|psk|auth(?:sig)?)[\"']?\s*[=:]\s*[\"']?)[^\s\"',;&}]+", r"\1***"))]
ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
LEVEL = re.compile(r"(?:^|[\s\[(|\"=])(critical|crit|fatal|panic|emerg|error|err|warning|warn)(?=[\s\])|:\",]|$)", re.I)
QUIET = re.compile(r"\b(0|no|sem|without) (errors?|warnings?)\b|errors?[=:]\s*0\b", re.I)


def clean(s, limit=600):
    s = ANSI.sub("", str(s or "")).replace("\0", "").strip()
    for rx, sub in SECRET:
        s = rx.sub(sub, s)
    return s if len(s) <= limit else s[:limit] + "…"


PUBLIC = re.compile(r"""\w+://[^\s"'<>]+|[\w.+-]+@[\w-]+(?:\.[\w-]+)+|\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b|\b(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}\b|(?<![\w:])(?:[0-9a-f]{1,4}:){3,}[0-9a-f:]*|(?<![\w:])(?:[0-9a-f]{1,4}:)*:(?:[0-9a-f]{1,4}:)*[0-9a-f]{1,4}(?![\w:])|\b(?:[a-z0-9-]+\.)+(?:com|net|org|io|dev|app|cloud|br|pt|local|lan|home|internal)\b(?::\d+)?|(?<![\w.])(?=[a-z+/=-]*\d)[a-z0-9+/=-]{32,}""", re.I)


def public(s, limit=300):
    """Para textos que qualquer usuário do Home Assistant pode ler: sem senhas, endereços nem e-mails."""
    s = PUBLIC.sub("***", clean(s, 4000))
    return s if len(s) <= limit else s[:limit - 1].rstrip() + "…"


def level_of(line):
    """3 erro, 2 aviso, 0 nada."""
    m = LEVEL.search(line[:200])
    if not m or QUIET.search(line):
        return 0
    return 2 if m[1].lower().startswith("warn") else 3


def signature(source, module, text):
    """Linhas iguais com horário, número ou endereço diferente contam como o mesmo erro."""
    t = re.sub(r"\b[0-9a-f]{8}-[0-9a-f-]{20,}|\b(?:[0-9a-f]{2}:){3,}[0-9a-f]{2}\b|0x[0-9a-f]+|\b(?=[a-f]*\d)[0-9a-f]{8,}\b", "#", text.lower())
    t = re.sub(r"\d+", "#", t)
    t = re.sub(r"[#\s.:,/T+-]{2,}", " ", t)
    return hashlib.sha1(f"{source}|{module}|{t[:180]}".encode()).hexdigest()[:16]


def match(module, text, detail=""):
    for r in RULES:
        if r[1].search(text) or (module and r[1].search(module)):
            return r[0]
    # o rastreamento cita muita coisa; só a última linha diz o que houve
    last = detail.strip().rsplit("\n", 1)[-1]
    return next((r[0] for r in RULES if last and r[1].search(last)), None)


def explain(key):
    r = KEYS.get(key)
    return {"title": L(*r[2]), "why": L(*r[3]), "do": L(*r[4])} if r else None


# o que costuma pesar em cada app conhecido e como aliviar; a chave é um trecho do slug
APPS = {
    "core": ("Integrações que consultam aparelhos o tempo todo, automações em repetição e gravação do histórico são o que mais pesa.", "Integrations that keep polling devices, looping automations and history writes weigh the most.",
             "Em Sistema, use Analisar o banco para achar as entidades mais agitadas. Depois, veja em Problemas as integrações com erro repetido.", "In System, use Analyse database to find the busiest entities. Then check Problems for integrations with repeated errors."),
    "frigate": ("A detecção em vídeo usa processador o tempo todo.", "Video detection uses the CPU all the time.", "Use a aceleração de vídeo do equipamento, reduza a resolução e os quadros por segundo da detecção.", "Use the machine’s video acceleration and lower the detection resolution and frame rate."),
    "vigia": ("A detecção nas câmeras usa mais processador quando há movimento em várias ao mesmo tempo.", "Camera detection uses more CPU when several see movement at once.", "Reduza as zonas de movimento e use o fluxo secundário das câmeras.", "Shrink the motion zones and use the cameras’ substream."),
    "code_server": ("O Studio Code Server mantém extensões ativas mesmo sem ninguém usando.", "Studio Code Server keeps extensions running even when nobody is using it.", "Pare o app quando não estiver editando e desligue o início automático.", "Stop the app when you’re not editing and turn off start on boot."),
    "vscode": ("O Studio Code Server mantém extensões ativas mesmo sem ninguém usando.", "Studio Code Server keeps extensions running even when nobody is using it.", "Pare o app quando não estiver editando e desligue o início automático.", "Stop the app when you’re not editing and turn off start on boot."),
    "esphome": ("Compilar um aparelho usa todo o processador por alguns minutos.", "Compiling a device uses the whole CPU for a few minutes.", "É normal durante a compilação. Faça fora dos horários importantes.", "It’s normal while compiling. Do it outside important hours."),
    "whisper": ("Transformar voz em texto usa muito processador por alguns segundos.", "Turning speech into text uses a lot of CPU for a few seconds.", "Escolha um modelo menor nas opções do app.", "Pick a smaller model in the app’s options."),
    "piper": ("Gerar voz usa bastante processador por alguns segundos.", "Generating speech uses a lot of CPU for a few seconds.", "É normal. Um modelo de voz de qualidade menor pesa menos.", "It’s normal. A lower quality voice model is lighter."),
    "mariadb": ("O banco recebe todo o histórico do Home Assistant.", "The database receives all of Home Assistant’s history.", "Diminua os dias de histórico e tire dele as entidades que mudam o tempo todo.", "Keep fewer days of history and leave out entities that change all the time."),
    "influxdb": ("O InfluxDB reorganiza os dados de tempos em tempos e usa muita memória.", "InfluxDB reorganizes data from time to time and uses a lot of memory.", "Envie só as entidades que você usa em gráficos e limite o tempo guardado.", "Send only the entities you use in charts and limit how long data is kept."),
    "zigbee2mqtt": ("Muitas mensagens de sensores, ou aparelhos tentando reconectar.", "Many sensor messages, or devices trying to reconnect.", "Reduza a frequência de envio dos sensores de energia, que são os que mais falam.", "Lower the reporting frequency of power sensors, which talk the most."),
    "node_red": ("Um fluxo pode estar em repetição.", "A flow may be looping.", "Procure fluxos com intervalos muito curtos ou que disparam a si mesmos.", "Look for flows with very short intervals or that trigger themselves."),
    "nodered": ("Um fluxo pode estar em repetição.", "A flow may be looping.", "Procure fluxos com intervalos muito curtos ou que disparam a si mesmos.", "Look for flows with very short intervals or that trigger themselves."),
    "plex": ("Converter vídeo durante a reprodução usa muito processador.", "Converting video during playback uses a lot of CPU.", "Reproduza na qualidade original ou ative a aceleração de vídeo.", "Play in original quality or enable video acceleration."),
    "jellyfin": ("Converter vídeo durante a reprodução usa muito processador.", "Converting video during playback uses a lot of CPU.", "Reproduza na qualidade original ou ative a aceleração de vídeo.", "Play in original quality or enable video acceleration."),
    "go2rtc": ("Converter vídeo de câmeras usa muito processador.", "Converting camera video uses a lot of CPU.", "Prefira câmeras em H.264 e evite conversões com ffmpeg.", "Prefer H.264 cameras and avoid ffmpeg conversions."),
    "motioneye": ("Analisar vídeo usa processador o tempo todo.", "Analyzing video uses the CPU all the time.", "Reduza a resolução e os quadros por segundo.", "Lower the resolution and frame rate."),
    "supervisor": ("O Supervisor trabalha mais durante backups, atualizações e verificações.", "The Supervisor works harder during backups, updates and checks.", "Se passar de uma hora, reinicie o servidor e veja o registro do Supervisor.", "If it lasts over an hour, restart the server and check the Supervisor log."),
}


def about(slug):
    for k, v in APPS.items():
        if slug == k or (k not in ("core", "supervisor") and k in slug):
            return {"why": L(v[0], v[1]), "do": L(v[2], v[3])}
    return None
