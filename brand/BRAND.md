# TelaDrop — identidade da marca

## Ideia
**A gota que cai na tela.** A bolha do celular é uma gota que sai da borda; você arrasta e ela "pinga" o vídeo na tela do PC. O símbolo é exatamente isso: uma tela com uma gota atravessando a borda de cima.

- Nome: **TelaDrop** (T e D maiúsculos, junto). Nunca "Tela Drop", "Teladrop" ou "TELADROP" em texto corrido.
- Frase principal: **Arraste. Solte. Assista no PC.**
- Frase de apoio: **Do celular para a tela.**

## Arquivos
| Arquivo | Uso |
|---|---|
| `teladrop-symbol.svg` | Símbolo sozinho, herda a cor do texto (`currentColor`). Interface, favicon, bandeja. |
| `teladrop-icon.svg` / `teladrop-icon-512.png` / `teladrop-icon-1024.png` | Ícone do app (fundo coral). 512 px é o exigido pela Play Store. |
| `teladrop.ico` | Ícone do Windows (16 a 256 px) para instalador, atalho e executável. |
| `teladrop-logo.svg` | Símbolo + nome, para site e documentos. |
| `play-feature-graphic-1024x500.png` | Banner da página da Play Store. |

O ícone da bandeja do Windows é desenhado pelo próprio app (`brand_icon()` em `teladrop.py`) e o do Android está em `android/app/src/main/res/drawable/ic_launcher.xml`. Se o símbolo mudar, mude nos três lugares.

## Cores
| Nome | Hex | Uso |
|---|---|---|
| Coral TelaDrop | `#FF5C4D` | Cor da marca e cor padrão do tema. Botões, destaques, bolha. |
| Coral claro | `#FFA69D` | Textos de destaque sobre fundo escuro (derivado automático do tema). |
| Gradiente do ícone | `#FF7A45` → `#F23D5C` | Só no ícone e em peças de divulgação. |
| Tinta | `#0E1116` | Fundo principal. Também é a cor do texto sobre botões coral. |
| Superfície | `#161A21` | Cartões e painéis. |
| Texto | `#F4F1EE` | Texto principal. |
| Texto suave | `#A3A8B3` | Legendas e dicas. |

O usuário pode trocar a cor do tema nas preferências; tudo na interface deriva dela. O coral é só o padrão.
Texto sobre botão coral é sempre **Tinta**, não branco (branco sobre coral não tem contraste suficiente).

## Tipografia
Fonte do sistema: Segoe UI Variable / Segoe UI no Windows, Roboto no Android. No nome, "Tela" em peso normal e "Drop" em negrito.

## Tom de voz
- Curto e direto, com "você". Verbos de ação: arraste, solte, conecte, assista.
- Português com acentos sempre. Nada de termos técnicos na tela ("Failed to fetch", "DLNA", "token") quando houver uma palavra comum.
- Mensagem de erro diz o que aconteceu e o que fazer: "Não encontrei o PC. Ele está ligado e no mesmo Wi-Fi?"
- Não citamos apps de terceiros pelo nome. Dizemos "apps com botão Transmitir".
