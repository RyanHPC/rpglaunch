# Compatibility Notes

Last updated: 2026-12-10
RPGLaunch version: 0.1.6

Test system: Arch-based Linux, Wayland with XWayland, Intel Raptor Lake-P plus NVIDIA, glibc 2.44.

Tested means a real game was opened through the launcher, with no manual flags, and image, sound, and keyboard were checked. No real game means only detection and the launch plan were verified.

## Summary

| Engine | Automatic runner | Alternative | Status |
|---|---|---|---|
| RPG Maker 2000 | EasyRPG Player | Wine manual override | Tested |
| RPG Maker 2003 | EasyRPG Player | Wine manual override | No real game |
| RPG Maker XP | mkxp-z 2.4.0 | Wine | No real game |
| RPG Maker VX | mkxp-z 2.4.0 | Wine | No real game |
| RPG Maker VX Ace | mkxp-z 2.4.0 | Wine | Tested, Wine preferred for one game |
| RPG Maker MV | NW.js 0.29.4 dedicated | Wine | Tested |
| RPG Maker MZ | System NW.js | Wine | Tested |

## Overriding the automatic choice

The automatic choice can be replaced temporarily or saved per game:

- GUI: right click the game, then Force runner. The choice is saved.
- CLI: `rpgl run <game> --runner <name>` applies only to that run.
- CLI: `rpgl set-runner <game> <runner>` saves a permanent override.
- CLI: `rpgl clear-runner <game>` removes the saved override.
- `rpgl list` marks saved overrides; `rpgl list --json` includes the `runner_override` field.

## RPG Maker 2000/2003

Default: EasyRPG Player, even when the game has videos.

Known limitation: EasyRPG does not play .avi cutscenes. It skips those scenes and the game continues. The video files are left untouched on disk.

Why not Wine: on XWayland with NVIDIA, RPG_RT.exe tries to change resolution through DirectDraw, the mode switch fails, and the game appears small in the corner of a black screen with an extra white window. F4, the Window argument, Wine virtual desktop, gamescope, and cnc-ddraw did not fix that case.

On other systems Wine may work and play the cutscenes. To try it, force the Wine runner for that game.

## RPG Maker XP/VX/VX Ace

Default: mkxp-z 2.4.0.

The launcher writes mkxp.json next to the mkxp-z binary, never inside the game folder, and sets the correct RGSS version: 1 for XP, 2 for VX, and 3 for VX Ace.

Environment used:

- LD_LIBRARY_PATH points to the mkxp-z folder, because libruby has no RPATH.
- SDL_VIDEO_X11_FORCE_EGL=1 is set by default because GLX context creation failed on the test system.

Known limitation: games that ship their own fonts can render smaller or lower quality text under mkxp-z. One VX Ace game looked better under Wine and is saved with a Wine preference.

## RPG Maker MV

Default: a dedicated NW.js 0.29.4 runtime, separate from the system NW.js.

rpgl doctor --net downloads this runtime when it is missing.

Why not the system NW.js: version 0.120.0 aborts with SIGABRT on MV 1.6.1. Under Wine the game hangs at Now Loading.

Compatibility settings applied by the launcher:

- GLIBC_TUNABLES=glibc.rtld.execstack=2, because libnode.so requests an executable stack.
- A minimal fontconfig file using DejaVu fonts, because the modern system configuration crashes the old runtime.
- --use-gl=egl, because GLX fails.
- A separate --user-data-dir per game, to avoid conflicts with profiles created by newer NW.js versions.

Only one MV game has been measured. Very old MV versions or games with native plugins may need a different runtime.

## RPG Maker MZ

Default: the system NW.js runtime. MZ never uses the dedicated MV runtime.

## Messages that are not errors

- InitializeSandbox() called with multiple threads in process gpu-process: harmless warning from NW.js.
- MESA-EGL warnings under Wine: do not necessarily stop the game.
- Exit code 130: the process was interrupted with Ctrl+C.

## Linux: compatibilidade nativa e áudio (patch sobre 8aba808)

As medições anteriores não validam este patch. Testes sintéticos não demonstram que um jogo abre.
O launcher não tenta Wine novamente após um erro. Para proibir até o fallback por ausência de
runner, use `wine.enabled: false` e confira `./rpgl list` para overrides salvos.

### Configuração e reversão

Mescle as chaves desejadas em `~/.config/rpglaunch/config.json` (não apague os outros campos).
Estes são os valores padrão das opções relevantes; `config.load()` completa configurações antigas.

```json
{
  "soundfont": "",
  "audio": {"auto_soundfont": true, "convert": true, "force": []},
  "easyrpg": {"encoding": ""},
  "mkxp": {
    "win32_compat": true, "legacy_rgss": true, "fmod_fallback": true,
    "zeus": true, "appdata": false, "font_sub": [],
    "fullscreen": false, "fixed_aspect_ratio": true, "win_resizable": true
  }
}
```

- `win32_compat: false` desliga todo o preload Win32/Zeus/FMOD; `legacy_rgss: false` volta
  a ativá-lo somente no Ace. `fmod_fallback` e `zeus` são independentes dentro do preload.
- `audio.convert: false` desliga a preparação de áudio, inclusive seu preload separado.
  Para um som que continua mudo apesar de um formato usual, use, por exemplo,
  `"force": ["Audio/SE/Bow2.wav"]` com o nome relativo **exato** mostrado pelo diagnóstico.
  Esta regra vale para todos os jogos com esse mesmo caminho. A primeira execução pode demorar.
  Cache em `~/.cache/rpglaunch/audio/v1`, invalidado por caminho, tamanho e tempos mtime/ctime.
  Pode remover a pasta audio com os jogos fechados. PCM estéreo 44,1 kHz ocupa ~10 MiB/min;
  conversões não preservam metadados de loop. Desative se notar regressão.
- `soundfont` explícito tem prioridade. Com campo vazio e `auto_soundfont`, procura .sf2 em
  `~/.local/share/soundfonts`, `/usr/share/soundfonts`, `/usr/share/sounds/sf2`. No EasyRPG
  respeita `easyrpg.soundfont` e `SDL_SOUNDFONTS`. Para MIDI no Arch:
  `sudo pacman -S --needed fluidsynth soundfont-fluid`; o build precisa suportar FluidSynth.
  SF2 não repara WAV/MP3. O EasyRPG pode usar outro sintetizador.
- `easyrpg.encoding`: vazio mantém autodetecção. Teste `"932"` só para conteúdo japonês CP932;
  não corrige nomes corrompidos durante a extração. Reextraia em outra pasta se necessário.
- `mkxp.font_sub`: por exemplo `["Arial>Liberation Sans"]`, com a família de substituição disponível
  ao mkxp-z em Fonts/ ou RTP. Não instala fontes Windows. `appdata: true` define APPDATA no
  processo, em `~/.local/share/rpglaunch/appdata/<id>`. Não migra saves nem expande literais
  `%APPDATA%`. Desligar não exclui saves; faça backup antes de alternar.

### Escopo seguro

- No mkxp-z v2.4.0, `binding/binding-mri.cpp` descompacta a posição 2 na posição 3 antes do
  preload para RGSS1/2/3. `Input::F5/F6` são números em XP/VX e símbolos no Ace. O wrapper
  Zeus reconhecido usa fullscreen/scale de Graphics sem forçar resolução. MiniFFI é opcional;
  com ou sem ele, só um subconjunto de teclado, janela e relógio é aproximado. GetKeyState
  não simula toggle/edge; GetSystemMetrics falha se o binding não expõe dimensões do monitor.
  Sem emulação de registro, GDI, ShellExecute ou LoadLibrary. A chamada rejeitada inclui DLL e função.
  O fallback FMOD substitui somente seções identificadas, em memória; chamadas diretas a FMOD,
  efeitos avançados, streaming próprio ou scripts mistos podem continuar incompatíveis.
- `./rpgl audio-check <id|nome|pasta>` usa o runner selecionado, aceita `--runner mkxpz` ou
  `--runner easyrpg`. Não executa o jogo nem converte. Avalia arquivos soltos em Audio/,
  www/audio/ ou Music/ e Sound/ por perfil, cabeçalhos e ffprobe. Não decodifica o arquivo
  inteiro nem prova suporte do binário instalado. Não inspeciona arquivos empacotados, mídia
  criptografada, referências em scripts, arquivos no RTP nem links simbólicos. Nome duplicado
  sem extensão é ambíguo e não é convertido. Casos inconclusivos são preservados por padrão.
- mkxp-z: SDL_sound decodifica SE antes de OpenAL; falhas de dispositivo não são codec.
  A configuração monta WAVs com nomes exclusivos via RTP e redireciona `Audio.*_play` com
  ou sem extensão, normalizando caixa e barras. `gameFolder` continua sendo o original.
  EasyRPG: projeto temporário com links para recursos, substituições .wav e `--save-path`
  apontando para o projeto original. Valide referências com extensão explícita e saves.
  A sessão temporária é limpa no encerramento supervisionado. Não há conversão automática no
  NW.js/Wine (URLs, saves, codecs do prefixo); seguem o casefix e tratamento de filmes preexistentes.
- RTP: confira `./rpgl doctor`, `RPG2K_RTP_PATH`, `RPG2K3_RTP_PATH`, `RPG_RTP_PATH` e
  `~/.local/share/rpglaunch/rtp/{2000,2003,xp,vx,vxace}`. Não é instalado automaticamente.
  Diagnóstico apenas para C:\\, registro, Ruby incompatível, fontes não encontradas e erros de
  encoding reportados no log. Não reescreve scripts em disco, File/Dir globais ou caminhos de saves.

### Validação local (a partir da raiz do repositório)

```sh
python3 -m unittest discover
./rpgl doctor
./rpgl list
./rpgl audio-check 'Dream Devour' --runner easyrpg
./rpgl run 'Dream Devour' --runner easyrpg
./rpgl run 'Invisible Opus' --runner mkxpz
read -r -p 'ID ou pasta do XP com FMOD: ' XP
./rpgl audio-check "$XP" --runner mkxpz
./rpgl run "$XP" --runner mkxpz
read -r -p 'ID ou pasta do VX: ' VX
./rpgl run "$VX" --runner mkxpz
tail -n 150 ~/.local/state/rpglaunch/rpglaunch.log
```

Use pasta absoluta se não estiver na biblioteca. Confirme título, música de mapa e batalha,
SE Bow2, reinício de loops, teclado, F5/F6 no Zeus, salvar e recarregar após fechar.
Se falhar, compare com `audio.convert: false` ou `mkxp.legacy_rgss: false`, uma opção por vez.

Referências: https://github.com/mkxp-z/mkxp-z/tree/v2.4.0/binding ,
https://easyrpg.org/player/manual/ , https://wiki.archlinux.org/title/FluidSynth ,
https://ffmpeg.org/ffprobe.html .
