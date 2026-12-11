# 0001 — Tecnologia do TelaDrop 2.0

**Data:** 2026-12-11 · **Situação:** aceita

## Decisão

| Parte | Tecnologia |
|---|---|
| App de PC | **Tauri 2** — núcleo em Rust, interface em HTML/CSS/JS dentro do WebView2 |
| App de celular | **Kotlin + Gradle** (nativo), com o painel em WebView usando o mesmo design system |
| Identidade visual | **liquid-glass** (Asimov Academy, MIT), empacotada em `packages/liquid-glass` + tokens do TelaDrop |
| Reprodução no PC | Interface `PlaybackEngine`; primeira implementação `<video>` + hls.js no WebView2; `mpv` depois para arquivos locais exóticos |
| Rede | Rust: HTTP (axum), SSDP/DLNA, pareamento e protocolo próprio |
| Atualização | Atualizador assinado do Tauri, canais estável e beta |

## Por quê

**O vidro líquido de verdade só existe hoje como tecnologia web.** A biblioteca escolhida calcula refração por pixel com mapas de deslocamento em SVG e roda como `backdrop-filter` no Chromium — que é o motor do WebView2 (Windows) e da WebView do Android. Reimplementar essa óptica em Tkinter, WinUI ou Compose seria reescrever um motor gráfico por plataforma.

**Python com Tkinter chegou ao limite.** Não tem transparência por pixel, nem desfoque, nem antialiasing: a bolha, a barra do player e as janelas precisaram de gambiarras, e mesmo assim ficaram abaixo do app de celular. O executável empacotado pesa 61 MB.

**O que o Tauri resolve de uma vez:** interface web (mesmo design do celular), janelas nativas transparentes e sempre visíveis para a bolha, instalador e atualizador assinados embutidos, e cerca de 10 MB em vez de 61 MB.

**Por que não .NET/WinUI:** vidro nativo bom, mas nenhuma interface compartilhada com o celular e com o player, e dois design systems para manter.

## Consequências

- A lógica de rede, DLNA e pareamento é reescrita em Rust; os testes de protocolo vão junto.
- `yt-dlp` continua, embarcado como executável auxiliar.
- A bolha não pode usar `backdrop-filter` para refratar a área de trabalho (CSS só enxerga a própria página). Ela captura a região da tela atrás de si e usa essa imagem como fundo do vidro — refração real sobre qualquer coisa. Se a captura falhar (conteúdo protegido), cai para o desfoque nativo do Windows.
- A bolha do Android é desenhada nativamente, com a mesma especificação visual: capturar a tela ali exigiria permissão de gravação a cada uso.
- A versão 1.x continua funcionando e se atualizando enquanto a 2.0 não estiver pronta.

## Regras de interface (HIG do Liquid Glass)

1. Vidro é a **camada funcional**: barras, controles flutuantes, menus, gavetas, notificações. Nunca o conteúdo.
2. Listas, cartões e painéis de conteúdo usam preenchimento sólido. **Nunca vidro sobre vidro.**
3. `regular` onde há texto; `clear` sobre vídeo e imagem, com camada de escurecimento sobre mídia clara.
4. Uma só cor de destaque por tela, no botão principal.
5. Cantos concêntricos: raio interno = raio externo − espaçamento.
6. Reduzir transparência, contraste e movimento são respeitados pela biblioteca; não sobrescrever.
