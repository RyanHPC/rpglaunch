# Cheats e velocidade · fase 1

Experimental e desligado por padrão. Use cópias descartáveis. Ctrl+K → Cheats abre as configurações pesquisáveis. Em Propriedades, marque Substituir e ajuste o valor do jogo. A opção global vale para todos os jogos sem substituição. Para desfazer, desative a opção e reinicie. Os controles atuam com o jogo em foco, não são atalhos globais do Wayland. Não há serviço, porta de depuração ou alteração no código original do jogo.

| Recurso | XP/VX/Ace | MV/MZ | 2000/2003 |
|---|---|---|---|
| F7: 1→2→3→4→1; F8: segurar (4x por padrão) | preload Ruby | manifesto NW experimental | F/G nativos, outros fatores |
| Indicador | Sprite | HTML | sem indicador do launcher |
| TestPlay | não | não | opção separada, exige cheats |
| Menu de atributos, ouro e itens | futuro | futuro | apenas debug nativo conforme versão |
| Cópia padrão opcional | Save*.rxdata/rvdata/rvdata2 | file*, global, config .rpgsave/.rmmzsave | Save*.lsd |

`cheats` em config.json e `profiles.<id>.cheats`: enable_cheats, backup_saves, speed_hud, test_play (booleanos), cycle_speed e hold_turbo (F7–F11, Tab, distintos), turbo_factor (2x, 3x ou 4x). O próprio jogo pode usar as mesmas teclas. O protocolo local v1 envia teclas, fator e indicador uma vez, sem execução de comandos. Eventos [rpgl-speed] no log XDG; Ctrl+K → Diagnóstico de cheats lê as últimas 40 linhas correspondentes nos 64 KiB finais, de todos os jogos. Nenhum histórico de ações internas do EasyRPG.

A cópia opcional lê somente nomes padrão numéricos na raiz, Save, save e www/save, além de global e config de MV/MZ. Recusa links nesses caminhos. Saída em $XDG_DATA_HOME/rpglaunch/cheat-backup-*/saves (padrão ~/.local/share/rpglaunch); restauração manual com o jogo fechado. Falha de cópia interrompe a execução; zero correspondências é registrado e permite iniciar. APPDATA, plugins, perfis web e saves fora dessas pastas NÃO estão garantidos. Não rode duas instâncias. O jogo ainda pode salvar normalmente, inclusive por autosave.

- mkxp-z: [Graphics](https://github.com/mkxp-z/mkxp-z/blob/dev/src/display/graphics.cpp) e [Input](https://roza-gb.gitbook.io/mkxp-z/extensions/rgss). Preload após compat e áudio. A taxa é alvo, não medição: VSync, fixedFramerate, scripts ou CPU podem limitar. O relógio de áudio não é acelerado.
- [NW.js](https://docs.nwjs.io/References/Manifest%20Format/): inject_js_end em uma cópia do manifesto e links para o projeto. Aceita www/index.html ou index.html com save existente; sem injeção final ou node-main anteriores. Caso contrário tenta iniciar normalmente. Cada cache rpgl-speed-* é mantido para não excluir dados de plugins; examine antes de limpar. Caminhos e origens podem mudar. Repetir updateScene não acelera todo o loop, e plugins podem substituir o método. Não há teste de NW 0.29 ou 0.120 instalado.
- [EasyRPG](https://easyrpg.org/player/manual/): --test-play no final do argv nativo ou após o ID Flatpak. [Teclas](https://wiki.easyrpg.org/user/player/buttons): F1 configura; F/G aceleram; F9 debug, Ctrl atravessa paredes e evita encontros, F10 interrompe eventos, F11 salva em TestPlay. Pode quebrar eventos. Confirme --help e --version locais. Nenhuma edição binária LCF. Wine fora de escopo.

Validação: python3 -m unittest discover -s tests; repetir com QT_QPA_PLATFORM=offscreen. Ruby e Node são opcionais para os testes. Stubs não validam runners. Antes de salvar, testar F7, F8, perda de foco, trocas de cena e retorno a 1x numa cópia.
