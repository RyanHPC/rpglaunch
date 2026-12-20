# Ferramentas em jogo · experimental

Experimental e desligado por padrão. Use cópias descartáveis. Ctrl+K → Cheats abre as configurações pesquisáveis. Em Propriedades, marque Substituir e ajuste o valor do jogo. A opção global vale para todos os jogos sem substituição. Para desfazer, desative a opção e reinicie. Os controles atuam com o jogo em foco, não são atalhos globais do Wayland. Não há serviço, porta de depuração ou alteração no código original do jogo.

| Recurso | XP/VX/Ace | MV/MZ | 2000/2003 |
|---|---|---|---|
| F7: 1→2→3→4→1; F8: segurar (4x por padrão) | preload Ruby | manifesto NW experimental | F/G nativos, outros fatores |
| Barra F6, Insert modo, Delete foco, pausa, tela cheia e mapa de teclas | Sprite | Canvas | não; F1 nativo |
| Indicador | Sprite temporário | HTML temporário | sem indicador do launcher |
| TestPlay | não | não | opção separada, exige cheats |
| F10: ator, nível, ouro, itens, armas, armaduras, cura, encontros | Bitmap | Canvas | debug nativo F9 conforme versão |
| Switches / variáveis | busca F | busca F | F9 nativo |
| Cópia padrão opcional | Save*.rxdata/rvdata/rvdata2 | file*, global, config .rpgsave/.rmmzsave | Save*.lsd |

`cheats` em config.json e `profiles.<id>.cheats`: enable_cheats, backup_saves, speed_hud, test_play (booleanos), cycle_speed e hold_turbo (F6–F11, Tab, distintos), turbo_factor (2x, 3x ou 4x). Em Atalhos, toolbar_key (F6), menu_key (auto: primeira livre entre F10, F9, F11 e Tab). Evite F6 com Zeus e F9 com debug nativo. O próprio jogo pode usar as mesmas teclas. O protocolo local v1 envia teclas, fator e indicador uma vez, sem execução de comandos. Eventos [rpgl-speed] no log XDG; Ctrl+K → Diagnóstico de cheats lê as últimas 40 linhas correspondentes nos 64 KiB finais, de todos os jogos. Nenhum histórico de ações internas do EasyRPG.

## Uso

O visual usa painel azul #101A2C, foco menta #5EEAC2, texto #EFF6FF, secundário #A6B8D0, máscaras de 7×7 em código e linhas de 32 px. Noto Sans, DejaVu Sans, Arial; a rasterização depende do runtime. Nomes fora de Latin-1 recebem escapes U+XXXX para evitar glifos ausentes. O JS escapa pares UTF-16 separadamente. Interface en / pt-BR conforme ui.language.

F6 alterna a barra (sem puxador); toolbar_visible=true preserva abertura automática. F10 abre Cheats após carregar. Setas laterais e Enter na barra; velocidade, varinha, pausa, tela cheia, ajuda, fechar. Esc/X volta, Enter/Z ou clique aplica. Na lista: ↑ ↓ com aceleração após 320 ms, Home/End, PageUp/Down, roda (scroll_v no mkxp-z). Grupo seleciona ator, nível, cura e atributos disponíveis; nível e ouro também na raiz. Itens inclui armas e armaduras. Mundo alterna encontros. Sistema contém switches, variáveis e painel numérico. Velocidade alterna 1–4x. Na primeira linha → salta para Velocidade, ↓ chega ao painel numérico.

Em catálogos pressione F, digite parte do nome ou ID, Enter para filtrar; apague com Backspace e confirme para limpar. Em linha numérica, ← subtrai, → ou Enter soma. S alterna 1, 10, 100 (ouro começa em 1000 e inclui 1k, 10k, 100k, 1M); D digita passo positivo de até sete dígitos, Enter confirma o passo e a próxima ação aplica o delta. Esc cancela a edição. RGSS requer Input.text_input= e gets. Limites dependem do jogo; confira inventário e atributos, pois o aviso pode indicar o delta solicitado antes do limite.

Insert (Ins) alterna bloqueante e flutuante. Bloqueante é padrão para evitar que a mesma tecla mova o herói e confirme uma alteração. No flutuante o foco inicial é do jogo (menu somente leitura); Delete (Del) alterna jogo/menu. F2 foi evitada porque o mkxp-z a reserva para o contador de FPS. Foco no menu suspende o loop da cena mesmo em flutuante. Solte as setas antes de trocar; scripts paralelos, teclas reservadas do runner, plugins e áudio não são necessariamente pausados. No mkxp-z sem Input.update nativo não há pausa garantida. cheats.floating_menu (padrão false) define o modo inicial global ou no perfil. Protocolo v1 estendido opcionalmente por :0:pt-BR ou :1:idioma. Reabra o jogo para aplicar ajustes do launcher.

Em EasyRPG use Propriedades → Controles do EasyRPG como guia. O debug é nativo, não há injeção de painel. Mantenha backup_saves ligado e use cópias: mudanças em memória podem persistir se o próprio jogo salvar. Sem desfazer. Evite batalhas e transições.


speed_hud continua como chave geral. speed_indicator: toolbar (padrão: rótulo na barra ou aviso se oculta, para confirmar F7 sem poluir a tela), toast (só aviso), both (ambos) e off. toast_seconds: inteiro 1–10, padrão 2. Ruby verifica o relógio monotônico no próximo update, logo uma tela congelada pode reter o último quadro. JS cancela o temporizador anterior. Não há indicador fixo no canto.

## Cadência e validação

No [setter consultado](https://github.com/mkxp-z/mkxp-z/blob/a8f9d9ee331034b7778d0f6c3a5603de8b87388f/src/display/graphics.cpp#L1391) há mínimo 1, não máximo 120. A build instalada pode diferir. fixedFramerate positivo e syncToRefreshrate podem ignorar o alvo. Com opt-in usamos 0 e false, sem vsync nem frameSkip automático (este só compensa atraso e ainda espera). Não multiplicamos chamadas ao renderizador: isso multiplica esperas. Em vez disso, a cada N chamadas normais do loop Ruby, uma chama Graphics.update nativo e N−1 avançam apenas frame_count. Mantém frame_rate base, evitando pedir 180/240 fps. Sem setter de contador permanece o método legado, sujeito ao limite. Stubs validam 120/160 passos por 40 apresentações e 180/240 por 60; não são tempos de parede. Animações podem pular quadros, input/repetição pode mudar, scripts que esperam tempo real, Graphics.wait, vídeo e áudio não acompanham. Menos apresentações também reduzem bombeamento de eventos por passo. No NW a razão é de updates da cena estável por render, não da simulação completa. Exceções em passos extras desativam o turbo; não há rollback de mutações nem supressão de erros do jogo base.

## Limites

Nada de atalhos globais ou janela sempre no topo: no Wayland o foco é local. Em RGSS e NW, Numeric panel: 2/3 alternam reposição de HP/MP e atravessar paredes, 4/5 escolhem ator, 6 alterna estado. Reposição para um ator vivo, não previne dano letal. Atravessar vale para o jogador, não o ator; desative em piso livre antes de salvar. Não há painel externo no EasyRPG. Sem captura de tela, controle de áudio, encerramento, reset, quicksave, god mode, teleporte ou edição de grupo. O [debug EasyRPG](https://github.com/EasyRPG/Player/blob/79bf7b00b9a7dc1d349f220b017f868f6f718375/src/scene_debug.cpp) tem ouro, switches e variáveis. [F/G](https://github.com/EasyRPG/Player/blob/79bf7b00b9a7dc1d349f220b017f868f6f718375/src/game_config.h#L162) usam 3 e 10 por padrão no upstream. Nenhum canal externo de controle identificado. Um painel Qt precisaria de integração no player. Editor .lsd exigiria validar a serialização LCF, preservar campos desconhecidos e excluir gravação simultânea, além de backup e confirmação; não implementado.

## Backup e compatibilidade

A cópia opcional lê somente nomes padrão numéricos na raiz, Save, save e www/save, além de global e config de MV/MZ. Recusa links nesses caminhos. Saída em $XDG_DATA_HOME/rpglaunch/cheat-backup-*/saves (padrão ~/.local/share/rpglaunch); restauração manual com o jogo fechado. Falha de cópia interrompe a execução; zero correspondências é registrado e permite iniciar. APPDATA, plugins, perfis web e saves fora dessas pastas NÃO estão garantidos. Não rode duas instâncias. O jogo ainda pode salvar normalmente, inclusive por autosave.

- mkxp-z: [Graphics](https://github.com/mkxp-z/mkxp-z/blob/dev/src/display/graphics.cpp) e [Input](https://roza-gb.gitbook.io/mkxp-z/extensions/rgss). Preload após compat e áudio. A taxa é alvo, não medição: VSync, fixedFramerate, scripts ou CPU podem limitar. O relógio de áudio não é acelerado.
- [NW.js](https://docs.nwjs.io/References/Manifest%20Format/): inject_js_end em uma cópia do manifesto e links para o projeto. Aceita www/index.html ou index.html com save existente; sem injeção final ou node-main anteriores. Caso contrário tenta iniciar normalmente. Cada cache rpgl-speed-* é mantido para não excluir dados de plugins; examine antes de limpar. Caminhos e origens podem mudar. Repetir updateScene não acelera todo o loop, e plugins podem substituir o método. Não há teste de NW 0.29 ou 0.120 instalado.
- [EasyRPG](https://easyrpg.org/player/manual/): --test-play no final do argv nativo ou após o ID Flatpak. [Teclas](https://wiki.easyrpg.org/user/player/buttons): F1 configura; F/G aceleram; F9 debug, Ctrl atravessa paredes e evita encontros, F10 interrompe eventos, F11 salva em TestPlay. Pode quebrar eventos. Confirme --help e --version locais. Nenhuma edição binária LCF. Wine fora de escopo.

Validação: python3 -m unittest discover -s tests; repetir com QT_QPA_PLATFORM=offscreen. Ruby e Node são opcionais para os testes. Stubs não validam runners. Antes de salvar, testar F7, F8, perda de foco, trocas de cena e retorno a 1x numa cópia.
