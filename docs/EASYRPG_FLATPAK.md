# EasyRPG: backend Linux

Em ~/.config/rpglaunch/config.json, dentro de `easyrpg`, acrescente
`"backend": "flatpak"`. Preserve encoding e os demais campos. Reinicie a GUI.
`auto` (padrão) procura o executável nativo primeiro, depois org.easyrpg.player.
`system` e `flatpak` exigem o backend selecionado. Um override de Wine continua
valendo. `warn_formats: false` desliga o aviso do nativo (3 erros Sound na mesma
execução supervisionada). Nunca há nova tentativa automática.

O Flatpak precisa do jogo com escrita e dos destinos reais dos RTPs em leitura.
Coloque os RTPs na home ou use links em ~/.local/share/rpglaunch/rtp/{2000,2003}.
Para MIDI copie um SF2 de /usr para ~/.local/share/soundfonts e ajuste soundfont.
A preparação de áudio existente continua ativa; o projeto temporário e o cache
PCM são compartilhados em leitura. Confira o log se houver links externos no jogo.
As permissões são por execução, sem flatpak override.

Na raiz: `python3 -m unittest discover -s tests`, `./rpgl doctor`,
`./rpgl run "$HOME/RPG maker G/dreamdevour" --runner easyrpg --dry-run`.
Repita sem --dry-run, teste efeitos, salve em slot novo, feche e recarregue.
O dry-run não cria o projeto de conversão. Testes sintéticos não validam áudio.
