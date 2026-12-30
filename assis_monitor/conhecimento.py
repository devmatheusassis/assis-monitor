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
    ("mqtt", r"mqtt.*(disconnect|not connected|connection (refused|lost)|unable to connect)|client .* (exceeded timeout|closed its connection|not authorised)",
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
    ("obsoleto", r"deprecated|will (be removed|stop working)|breaks? in (ha|home assistant)|should be updated",
     ("Algo vai deixar de funcionar em uma versão futura", "Something will stop working in a future version"),
     ("Uma integração ou configuração usa um recurso que será removido.", "An integration or setting uses a feature that will be removed."),
     ("Não é urgente. Atualize a integração citada ou ajuste a configuração antes da versão indicada.", "Not urgent. Update the integration named or adjust the setting before the version mentioned.")),
    ("resposta", r"(cannot|can't|failed to|unable to|could not) connect|connection (refused|reset|closed|aborted|error|lost|timed out)|timed? ?out|TimeoutError|no route to host|host is unreachable|network is unreachable|ClientConnector|server disconnected|bad gateway|service unavailable|\b50[234]\b|UpdateFailed|not (responding|reachable|available)|EHOSTUNREACH|ECONNREFUSED|ETIMEDOUT",
     ("Um aparelho ou serviço não respondeu", "A device or service didn’t respond"),
     ("Ele está desligado, fora da rede, trocou de endereço IP ou o serviço na internet está fora do ar.", "It’s off, out of the network, changed its IP address, or the internet service is down."),
     ("Confira se está ligado e na rede. Se o endereço mudou, reserve um IP fixo para ele no roteador e reconfigure a integração.", "Check that it’s on and connected. If its address changed, reserve a fixed IP for it on the router and set up the integration again.")),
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
    if not r:
        return {"title": None, "why": L("Este erro não está entre os que eu conheço.", "This error isn’t among the ones I know."),
                "do": L("Leia a mensagem: ela costuma citar o aparelho ou o arquivo. Se for raro e tudo funcionar, pode ocultar.", "Read the message: it usually names the device or file. If it’s rare and everything works, you can hide it.")}
    return {"title": L(*r[2]), "why": L(*r[3]), "do": L(*r[4])}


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
