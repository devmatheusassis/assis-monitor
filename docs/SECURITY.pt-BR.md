[English](../SECURITY.md)

# Segurança e privacidade

## O que o app acessa
- **Supervisor, com o papel `manager`:** lê o estado, o consumo e os registros do servidor e dos apps. Também inicia, para, atualiza e reinicia, só quando você pede e confirma. É uma permissão ampla: instale só se confiar no app.
- **API do Home Assistant:** erros, integrações, reparos, backups e atualizações, envio de avisos e as ações que você confirma.
- **Pasta de configuração, só leitura:** apenas o tamanho do banco do histórico e, quando você pede, quais entidades mais gravam.
- **Rede do servidor:** usada só para medir o tráfego das placas de rede. O app escuta no endereço interno do Home Assistant e não abre porta na rede da sua casa.
- **Internet:** baixa as novidades públicas das versões no GitHub, que vê o seu endereço IP e quais projetos foram consultados. Nenhum dado do seu servidor é enviado. Para desligar: **Ajustes → Ler novidades no GitHub**.

## Proteções
- Só atende pedidos vindos do Home Assistant, que exige login de administrador.
- Senhas, tokens e chaves que aparecem nos registros são mascarados antes de guardar ou mostrar.
- Reiniciar o Home Assistant confere a configuração antes e para se houver erro.
- O único backup completo não pode ser apagado por aqui.
- **Ajustes → Atividade** mostra quem fez o quê.
- O histórico fica nos dados do app, no seu servidor.

O relatório para pedir ajuda tira endereços IP, e-mails e senhas conhecidas. Leia antes de publicar: nomes de apps e aparelhos podem continuar nele.

## Encontrou uma falha?
Não abra um relato público. Use **Security → Report a vulnerability** no GitHub.
