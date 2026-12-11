# Aqua Glass — identidade visual do TelaDrop

Água, luz e vidro. O vidro só existe porque há água atrás dele: sem um fundo com detalhe, vidro vira borrão.

## O material

A Apple descreve o Liquid Glass como um material que **dobra, molda e concentra a luz** em tempo real, no lugar de espalhá-la como os materiais antigos. Então a regra número um aqui é: **pouco desfoque, muita lente**. Painéis translúcidos e sem textura são o erro a evitar.

| Regra | Como aplicamos |
|---|---|
| Vidro é a camada funcional | Barra superior, barra do player, menus, gavetas, notificações, bolha |
| Conteúdo nunca é vidro | Telas de reprodução, lista de vídeos, painéis: preenchimento sólido |
| Nunca vidro sobre vidro | Dentro de uma barra de vidro os botões são planos, com realce no toque |
| `clear` sobre mídia, `regular` sobre texto | Modo escuro: `clear` + escurecimento de 35% sobre a água. Modo claro: `regular` fosco |
| Uma cor de destaque por tela | Só o botão principal recebe o ciano |
| Cantos concêntricos | Raio interno = raio externo − espaçamento |
| Repouso quieto, vida no toque | Elementos sobem para o vidro só enquanto são tocados |
| Materializar, não desaparecer | Entradas e saídas modulam a lente, sem `opacity` |

## Paleta

**Escuro** — azul-marinho profundo `#04101A`, petróleo `#0C2834`, reflexo ciano `#49D4E3`, destaque `#36CFE0`, texto `#EAF6F9`.

**Claro** — azul-gelo `#B8DBE7`, pérola `#ECF7FC`, luz branca, destaque `#0E8FA8`, texto `#0B2430`.

O modo claro é uma composição própria, não o escuro clareado: a luz vem de cima e a água é rasa.

## O fundo: cáusticas

Uma rede de cáusticas de piscina, calculada na GPU (`packages/liquid-glass/aqua-background.js`): a luz dobrada por uma superfície de água em movimento lento, duas camadas de profundidade, uma oscilação lenta de luminosidade e vinheta. Roda a meia resolução e a 30 quadros por segundo, para quando a janela está oculta e tem versão estática.

Ajustes do usuário: ligar/desligar o movimento e regular a intensidade. Sem WebGL, cai para um degradê parado com a mesma paleta.

## Movimento

Molas interrompíveis, morph entre formatos, arraste com inércia, reflexo que acompanha o movimento. Nada de desaparecer por opacidade. Reduzir movimento e reduzir transparência são respeitados pela biblioteca e pelo fundo.

## Aqua Sound

Sons curtos de água, originais, por categoria e silenciáveis: gota ao pressionar, ondulação ao abrir e fechar, splash ao soltar conteúdo, notas fluidas ao conectar. Nunca sobre o áudio do vídeo. Módulo `AquaSoundEngine`, ainda a implementar.

## Componentes

Botões, menus, gavetas, abas, sliders, switches, notificações, dock, modais, painéis, bolhas, controles do player, seletores de dispositivo. A base vem da biblioteca `liquid-glass` (MIT); o tema e as superfícies de conteúdo estão em `packages/liquid-glass/teladrop.css`.
