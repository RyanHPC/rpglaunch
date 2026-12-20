# Atlas de Bolso · RPGLaunch

Atlas treats each game as a place. Ink and paper separate the shelf from the active selection. The orange sword marks the application; the accent identifies the main action. System UI font, 11/13/14/15/21/27 px, 5 or 8 px card gutters, 6 px control corners, no shadows. Details fade in for 140 ms unless reduced motion is on. System theme samples the app palette when building the window.

## Usar

- `./rpgl gui` usa PySide6; a alternativa Tk não oferece o editor. Não requer rede ou fontes adicionais. Ctrl+, → Appearance → Language → pt-BR → Save. Só a interface Qt tem tradução e alguns termos técnicos ficam em inglês.
- Arraste uma pasta ou use Ctrl+O. F5 inicia uma varredura. Durante a leitura, clique novamente para cancelar entre diretórios. O índice anterior continua ativo até a conclusão. A extração de capas usa o cache XDG. Uma capa personalizada é uma referência ao arquivo escolhido; limpar não apaga a imagem. Use Regenerar para reextrair.
- Ctrl+F busca por nome, apelido, pasta ou engine. Enter no campo transfere o foco à biblioteca. Use as setas, Return para jogar, Alt+Return para propriedades, Ctrl+D para favorito, F2 para apelido. O último ícone do cabeçalho da grade abre o painel. F1 lista os atalhos. Ctrl+K pesquisa ações; Escape cancela. Edite combinações simples em Atalhos. Conflitos bloqueiam Salvar.
- Ctrl ou Shift para seleção múltipla, Delete para remover. O diálogo lista caminhos. A política normal guarda o registro em `ignored.json` junto de `library.json`, bloqueando o gid **ou** o caminho nos próximos scans. Em Comandos → Jogos ignorados, selecione as entradas a restaurar. A política “Só desta vez” permite reimportar no scan seguinte. Limpar entradas ausentes é temporário e exige confirmação: confira volumes desmontados. Essas ações não excluem arquivos de jogos, `.rpgl` nem saves.
- A lista de pastas e outras listas usam ponto e vírgula. Apague uma entrada do campo para parar de verificar essa pasta; isso não remove jogos já indexados. A busca de configurações atravessa categorias; restaurar seção atua na categoria selecionada. Salvar grava o rascunho. Restaurar tudo inclui perfis. Faça backup antes.
- `profiles.<gid>` em config.json guarda runner, soundfont, easyrpg.encoding, easyrpg.fix_asset_names, args (shlex sem shell) e env (objeto JSON com valores de texto). Desmarcar uma substituição volta à herança. Ordem: --runner, perfil, override legado do índice, preferred por engine e seleção automática. Importar apenas JSON confiável: caminhos, argumentos e variáveis podem alterar execução. Não coloque segredos em argumentos, logs ou exportações. Doctor lê a configuração salva, sem --net. Algumas opções antigas são apenas persistidas: a interface não acrescenta suporte aos runners.

## Integridade e limites

Use uma instância por vez. O Qt serializa jogo/scan e segura o fechamento. O Tk também oferece varredura cancelável em segundo plano, sem editor de preferências. O lock mkxp-z é por usuário e protege a restauração normal de mkxp.json, não uma queda de energia. As gravações temporárias com replace são atômicas por arquivo, não uma transação entre arquivos nem proteção contra duas instâncias. Se houver aviso de índice/configuração inválida, copie os originais antes de salvar ou escanear: as próximas gravações podem substituir dados inválidos. Mantenha uma cópia de config.json, library.json e ignored.json. O log fica em `$XDG_STATE_HOME/rpglaunch/rpglaunch.log` (normalmente `~/.local/state/rpglaunch/rpglaunch.log`).

## Review

Run `python3 -m unittest discover -s tests` and `QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests`. Qt checks skip when unavailable. Confirm separately on a real compositor: scale, shortcuts, drag/drop, folder access, slow storage, game launch and close, legacy profiles and real media playback. Synthetic UI checks are not runtime compatibility evidence.
