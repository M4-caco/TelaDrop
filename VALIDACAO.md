# MultiClean 0.6.0-beta.32 (PC)

Base recuperada: beta 31. APK mantido byte a byte na beta 31, que já inclui tentativa de abrir MultiClean sem PiP após envio confirmado. Não foi recompilado nesta execução.

## Alterações
- Lista do desktop agora recebe o último link detectado pela bolha, mesmo antes de abrir o player. Cache local de 90 segundos permite trocar a janela ativa para o MultiClean; não confirma que o vídeo esteja reproduzindo. O link só é retornado para requisições locais autenticadas, com parâmetro desktop.
- Monitores lado a lado têm bases alinhadas, escala uniforme e proporções baseadas nas diagonais do perfil. Disposição empilhada ou livre preservada.
- Controles web não ficam visíveis indefinidamente por foco no iframe. Ocultação após 2,5 s de inatividade, exceto edição ou interação sobre a barra. Botão de fechar centralizado.
- Clique nas áreas acessíveis da superfície esquerda/direita: salto de 10 s; centro: pausa/play. Não há interceptação de eventos dentro de iframe externo.

## Validação
- 131 testes Python passaram. Sintaxe JavaScript verificada com Node.
- 9 cenários Chromium tentados; todos bloqueados por ERR_BLOCKED_BY_ADMINISTRATOR no acesso ao servidor local. Não foram validados visualmente.
- Windows, VLC, WebView2, Android físico, gestos em iframe real e PiP não validados neste ambiente.
- Bolha Windows: aparência ainda pendente. YouTube: seletor manual de qualidade segue indisponível pela API oficial incorporada. Sobreposição dos controles nativos externos ainda pendente.
- QR e aplicativo Android nativo não alterados. Logs anteriores em tests/beta31; resultados desta execução em tests/beta32.
