# Assis Monitor

Monitor leve do servidor do Home Assistant.

[English](https://github.com/devmatheusassis/assis-monitor/blob/main/assis_monitor/DOCS.md)

## Primeiros passos
1. Inicie o app e abra.
2. Ele vem em inglês: mude em **Settings → Language → Português (Brasil)**. Vale para todos que usam o app.
3. Aceite **Mostrar na barra lateral**, ou ligue depois em **Ajustes**.
4. A primeira análise leva cerca de um minuto. O que é normal e as causas ficam mais certos depois de um dia de medições.

## Telas
No topo, o botão com a hora mostra quando os dados da tela foram lidos. Toque nele para ler de novo.

- **Visão geral:** o estado do servidor e o que fazer agora. Toque em um item para ver por que acontece e o botão que resolve. **Ocultar** tira o que não importa para você.
- **Desempenho:** gráficos de 1 hora a 1 ano. Toque em um ponto para ver quem usava o servidor naquela hora. As faixas vermelhas marcam os picos.
- **Problemas:** erros repetidos agrupados, com causa e solução, e os picos, travamentos e quedas de energia.
- **Atualizar:** versão atual e nova, com um parecer.
- **Registros:** Home Assistant, apps e sistema, inclusive de antes do último reinício.
- **Backups:** fazer, conferir e apagar. Para restaurar, use a página do Home Assistant.
- **Apps:** consumo de cada um, iniciar, parar e **Reiniciar se travar**.
- **Sistema:** equipamento, sensores, o que ocupa o disco, banco do histórico e reinícios.

## Parecer das atualizações
| Parecer | Quando |
|---|---|
| **Atualize** | Traz correção de segurança, ou parece corrigir um erro registrado aqui |
| **Tranquila** | Mudança pequena, sem aviso importante |
| **Com cuidado** | Mudança grande, ou que pode exigir ajustes. Leia os avisos antes |
| **Espere** | Versão de teste, ou versão mensal com menos de 3 dias |

A lista vem na ordem recomendada: Supervisor, apps, integrações personalizadas, Home Assistant e, por último, o sistema. As que valem a pena agora aparecem antes, e as que é melhor deixar para depois ficam no fim, com o motivo.

O parecer compara as novidades publicadas com os erros do seu servidor. Ele ajuda a decidir, mas não garante o resultado.

## Textos em português
- Reparos e falhas de integrações usam o texto oficial do Home Assistant, sem internet.
- As novidades das atualizações são traduzidas pelo Google Tradutor. **Ver original** mostra o texto do autor, e sem conexão aparece só ele.
- Nos erros, toque em **Traduzir mensagem**. Para traduzir todas, escolha **Novidades e erros** em **Ajustes → Traduzir para o português**. Veja antes o que é enviado em [Segurança e privacidade](https://github.com/devmatheusassis/assis-monitor/blob/main/docs/SECURITY.pt-BR.md).
- A tela **Registros** mostra sempre o texto original.

## Avisos e limites
Em **Ajustes**, escolha onde receber os avisos e os limites de processador, temperatura, memória e disco. Um pico de processamento só conta depois de 30 segundos acima do limite. O que já existia quando você instalou aparece na tela, sem aviso.

### Problemas em uma entidade
**Ajustes → Avisos → Mostrar em uma entidade** cria a `sensor.assis_monitor_problemas`. A opção vem desligada. O estado é a quantidade de problemas, no mesmo nível dos avisos e sem os ocultos.

| Atributo | Conteúdo |
|---|---|
| `versao` | Versão do app |
| `atualizado_em` | Última atualização, renovada pelo menos a cada 20 minutos. Se for mais antiga, o app está parado |
| `problemas` | Até 20 itens com `id`, `nivel` (2 atenção, 3 importante), `titulo`, `detalhe`, `fazer` e `desde` |

Qualquer usuário do Home Assistant pode ler. Senhas, endereços de rede e e-mails são retirados, mas os nomes de apps e integrações ficam. Nos 10 minutos depois de o app iniciar, só aparecem os problemas que ele já conhecia.

## Como ele fica leve
- O kernel é lido a cada 10 segundos. O consumo dos apps, a cada 2 minutos, um app por vez.
- Com o app aberto, o que está na tela é relido cerca de uma vez por minuto. Fechado, volta ao ritmo mais lento.
- O histórico vai ao disco a cada 5 minutos, para poupar o SSD ou o cartão.
- Percorrer o disco e analisar o banco só acontecem quando você pede.
- Guarda 7 dias por minuto (3 dias para os apps) e até 1 ano por hora.

## Bom saber
- A causa de um pico vem de comparar quem usava o servidor com o normal de cada um. Quando não há certeza, o app avisa.
- Sem sensor de temperatura, como em máquinas virtuais, ela fica em branco.
- **CPU** é sempre o processador inteiro: 100% quer dizer todos os núcleos ocupados.
