<p align="center"><img src="assis_monitor/logo.png" alt="Assis Monitor" width="260"></p>

<p align="center">Monitor leve do servidor do Home Assistant. Mostra o que está acontecendo, por que e o que fazer.<br>Em português e inglês, para o celular e para o computador.</p>

<p align="center"><img src="docs/imagens/pc-inicio.jpg" width="74%" alt="Visão geral no computador"> <img src="docs/imagens/cel-inicio.jpg" width="22%" alt="Visão geral no celular"></p>

[English](README.md) · **Português**

## O que ele faz
- **Resume:** o estado do servidor em uma frase e a lista do que fazer, do mais grave ao mais leve.
- **Mede:** processador, temperatura, memória, disco, rede e tempo de resposta do Home Assistant, com até um ano de histórico.
- **Explica os picos:** qual app usava o servidor, quanto acima do normal dele e quais automações tinham acabado de disparar.
- **Encontra falhas de proteção:** quedas de energia, travamentos, calor demais, disco enchendo, falta de backup ou backup só no próprio servidor, e apps que não voltam se travarem.
- **Traduz os erros:** agrupa os repetidos do Home Assistant, dos apps e do sistema, com a causa e a solução.
- **Analisa as atualizações:** lê as novidades, aponta correções de segurança e mudanças que exigem ajuste, e diz se a versão nova parece resolver um erro que acontece no seu servidor.
- **Gerencia:** registros, backups, apps, atualizações, banco do histórico e reinícios, sempre pedindo confirmação.
- **Avisa** uma vez para cada problema novo, no Home Assistant ou no celular.

Ele lê o sistema a cada 10 segundos, direto do kernel. Nos nossos testes, usou cerca de 0,1% de um núcleo do processador e 40 MB de memória com a tela fechada.

## Instalar
Clique no botão, confirme a adição do repositório no seu Home Assistant e toque em **Instalar**:

[![Abrir o Assis Monitor no meu Home Assistant](https://my.home-assistant.io/badges/supervisor_app.svg)](https://my.home-assistant.io/redirect/supervisor_app/?app=731e0ce2_assis_monitor&repository_url=https%3A%2F%2Fgithub.com%2Fdevmatheusassis%2Fassis-monitor)

Depois inicie o app e abra. Ele vem em **inglês**: para mudar, vá em **Settings → Language → Português (Brasil)**. Na primeira vez, ele oferece aparecer na **barra lateral** do Home Assistant.

<details>
<summary>O botão não abriu? Instale manualmente</summary>

1. Abra **Ajustes → Apps → Loja de apps** (em versões antigas, **Add-ons**).
2. No menu **⋮ → Repositórios**, adicione `https://github.com/devmatheusassis/assis-monitor`.
3. Procure por **Assis Monitor** e instale.

Ou use este botão, que só adiciona o repositório:

[![Adicionar o repositório ao meu Home Assistant](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fdevmatheusassis%2Fassis-monitor)
</details>

Precisa do Home Assistant OS, em computador amd64 ou aarch64.

## Telas

| | |
|---|---|
| ![Desempenho](docs/imagens/pc-desempenho.jpg) | ![Picos](docs/imagens/pc-picos.jpg) |
| Processador, temperatura, memória, disco e rede | O que causou cada pico |
| ![Erros](docs/imagens/pc-problemas.jpg) | ![Atualizações](docs/imagens/pc-atualizacoes.jpg) |
| Erros com causa e solução | Quais atualizações valem a pena |

<p align="center"><img src="docs/imagens/cel-desempenho.jpg" width="30%" alt="Desempenho no celular"> <img src="docs/imagens/cel-problemas.jpg" width="30%" alt="Problemas no celular"> <img src="docs/imagens/cel-atualizacoes.jpg" width="30%" alt="Atualizações no celular"></p>

As imagens são de uma casa fictícia, criada para os testes.

## Mais
- [Como usar](assis_monitor/DOCS.pt-BR.md)
- [Segurança e privacidade](docs/SECURITY.pt-BR.md)
- [Como contribuir](docs/CONTRIBUTING.pt-BR.md)
- [Relatar um problema](https://github.com/devmatheusassis/assis-monitor/issues)

## Autor
Desenvolvido por **Matheus Henrique de Assis** · [LinkedIn](https://www.linkedin.com/in/matheusdeassis)

## Licença
[MIT](LICENSE). Os componentes de terceiros seguem as [próprias licenças](assis_monitor/web/vendor/LICENCAS.txt). Projeto independente, sem ligação com o Home Assistant.
