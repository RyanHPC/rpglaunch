# Ferramentas experimentais • Linux

Desligadas por padrão. Use um jogo descartável e faça backup antes de testar. Ctrl+K → Cheats; Propriedades → Substituir aplica opções por jogo. Ative backup_saves para copiar saves padrão antes da execução; não cobre saves personalizados. Os menus mudam objetos em memória, não gravam saves. Scripts são pré-carregados ou injetados no pacote temporário NW, não nos originais. Diagnóstico: Ctrl+K → Diagnóstico de cheats, linhas [rpgl-speed]. Reinicie para aplicar opções do launcher.

| Função | XP | VX | VX Ace | MV / MZ | EasyRPG |
|---|---|---|---|---|---|
| Barra | sprite | sprite | sprite | SVG | não |
| Nível e ouro | Command | Command | Command | Command | não |
| Itens / armas / armaduras | Selectable + IDs | Selectable | ItemList | ItemList | não |
| Quantidade | ShopNumber parcial | ShopNumber parcial | ShopNumber | ShopNumber | não |
| Confirmação | Message parcial | Message parcial | Message parcial | Message parcial | não |
| Falha de janela | genérico | genérico | genérico | genérico | guia Qt externo |
| Velocidade | 1–4x | 1–4x | 1–4x | 1–4x | F/G do Player |

Classes verificadas com stubs, não com jogos. EasyRPG: Propriedades → Controles do EasyRPG é uma lista de consulta, não controla o processo. F1 configurações; F9 debug em TestPlay conforme versão. Sem injeção, leitura de System.png/fontset ou edição de inventário nesse runner.

## Teclas

F6 alterna a barra, F10 abre o menu, F7 alterna 1–4x e F8 segura turbo. Atalhos configuráveis no launcher. Barra sempre começa escondida (toolbar_visible legado é aceito mas ignorado). Insert alterna modo e Delete troca o foco na barra flutuante. A barra modal também pausa; use F7 para mudar sem pausar. O menu bloqueia a cena. Scripts paralelos, temporizadores externos, áudio e plugins podem continuar. No RGSS a pausa depende de Input.update original. Setas laterais e Enter na barra. Ordem: sair com confirmação, reiniciar, volume, atalhos, velocidade, menu, preferências. Desvio intencional: a barra sobe ao topo durante os menus. Pode haver sobreposição com a primeira linha de listas largas. Reinício RGSS depende da exceção de reset e volume depende de Audio.master_volume. No NW o volume ajusta os quatro canais. As telas de ajuda e preferências são suposições, ajustes na sessão não persistem.

Enter/Z confirma, Esc/X volta. ↑/↓, roda, Home/End, PageUp/PageDown (10 linhas). Segure para acelerar; duplo toque em até 260 ms pode conflitar com dois toques rápidos. Use auto_scroll=off ou single. scroll_delay: 35–500 ms. Nova tecla de navegação interrompe; não há interpolação suave garantida. Quantidade inicia em 1, ←/→ −/+1, ↑/↓ +/−10, limitada ao espaço disponível. A opção Custom usa dígitos, Backspace e Enter. Level Down baixa um nível. Extra keep_menu volta à lista após mensagem (padrão desligado). 6 no menu principal RGSS alterna passagem se suportado. Textos de ouro e inventário “obtained” são hipóteses. A janela de mensagem é instanciada isoladamente, sem executar a fila de eventos; NW usa Game_Message privada. Sem teste de glifos: RGSS usa Player para nomes fora de Latin-1. Os comandos continuam em inglês. Engrenagem → Switches (Enter alterna) ou Variables (← e → ajustam um inteiro). As listas dessas duas opções são paginadas em dez linhas. Busca, grupo/atributos, cura, painel numérico e tela cheia do painel antigo não foram migrados.

## Escala e fallback

mkxp.json já traz smoothScaling=false por padrão. integer_scaling opcional solicita integerScaling=true sem suavização apenas com cheats ativos. O sprite é rasterizado na grade do jogo: escala inteira reduz borrão mas pode deixar margens e ícones serrilhados. Uma camada Qt separada poderia usar pixels físicos, mas foco e posição não são garantidos no Wayland. No NW a barra usa SVG. Sem capturas nos runners. O fallback tenta a moldura e o cursor em nove fatias via cache RGSS ou Window.png padrão já carregado em MV/MZ. Se indisponíveis, usa janela escura simples. Fontes personalizadas, ícones e dimensões não são garantidos. Falhas fora do desenho podem fechar o menu, não há recuperação universal. Verifique sempre no jogo antes de publicar.
