# Noctis · RPGLaunch

## Órbita

Combine a coleção do topo com o seletor de engine. A seleção ocupa o palco esquerdo; Ctrl+3 expande data e notas. Use + para adicionar pastas. Em Configurações, escolha a categoria na matriz superior ou busque uma chave. O tema é pré-visualizado; Salvar confirma o rascunho inteiro. Durante a busca, restaurar a seção fica desabilitado para evitar alterações invisíveis. [Inventário](OPCOES.md).

Tema escuro, claro, sistema ou alto contraste. Lavanda (valor legado `amber`) ou menta. Fontes: Inter → Noto Sans → DejaVu Sans → sans-serif do sistema, conforme disponibilidade e glifo. Instalação opcional no Arch: `sudo pacman -S inter-font`. Efeito do painel: 160 ms, opcional.

## Atalhos e compatibilidade

Ctrl+1 grade, Ctrl+2 lista, Ctrl+3 painel. Alt+1/2/3 coleção, favoritos e recentes; Ctrl+↑/↓ item anterior/seguinte. Em Configurações → Atalhos, foque um campo e pressione uma combinação. Esc sai, Backspace/Delete limpa; confirme a troca se já houver um dono. Setas simples e Tab continuam nativos. Teclas de jogo permanecem seletores restritos pelo contrato de cheats (F6–F11 ou Tab; menu também automático); valide no seu runner. Não foram alterados scripts de jogo. Os novos campos são mesclados em memória, sem mudar library.json. O primeiro salvamento de uma configuração existente cria config.pre-noctis.json ao lado de config.json (não sobrescreve o backup).

## Miniaturas

Worker Qt decodifica e recorta covers por resolução física. Cache em `$XDG_CACHE_HOME/rpglaunch/thumbs-v1` (normalmente `~/.cache/rpglaunch/thumbs-v1`), por caminho, mtime em ns, bytes e dimensões. Escrita atômica PNG. O LRU por janela retém até 128 entradas ou cerca de 122 MiB a 32 bpp. Alterações externas podem exigir reinício. Para liberar espaço, com o launcher fechado, remova só `thumbs-v1`; não há expiração automática. A primeira pintura pode incluir marcadores. `QT_QPA_PLATFORM=offscreen python3 tools/bench_ui.py` mede lotes com processEvents, não latência do compositor, com imagens JPEG sintéticas e janela de 1280×820. O segundo cenário reaproveita os primeiros 22 arquivos.

## Usar

- `./rpgl gui` usa PySide6; a alternativa Tk não oferece o editor. Não requer rede ou fontes adicionais. Ctrl+, → Appearance → Language → pt-BR → Save. Só a interface Qt tem tradução e alguns termos técnicos ficam em inglês.
- Arraste uma pasta ou use Ctrl+O. F5 inicia uma varredura. Durante a leitura, clique novamente para cancelar entre diretórios. O índice anterior continua ativo até a conclusão. A extração de capas usa o cache XDG. Uma capa personalizada é uma referência ao arquivo escolhido; limpar não apaga a imagem. Use Regenerar para reextrair.
- Ctrl+F busca por nome, apelido, pasta ou engine. Enter no campo transfere o foco à biblioteca. Use as setas, Return para jogar, Alt+Return para propriedades, Ctrl+D para favorito, F2 para apelido. O ícone de painel expande o palco. F1 lista os atalhos. Ctrl+K pesquisa ações; Escape cancela. Edite combinações simples em Atalhos. Conflitos bloqueiam Salvar.
- Ctrl ou Shift para seleção múltipla, Delete para remover. O diálogo lista caminhos. A política normal guarda o registro em `ignored.json` junto de `library.json`, bloqueando o gid **ou** o caminho nos próximos scans. Em Comandos → Jogos ignorados, selecione as entradas a restaurar. A política “Só desta vez” permite reimportar no scan seguinte. Limpar entradas ausentes é temporário e exige confirmação: confira volumes desmontados. Essas ações não excluem arquivos de jogos, `.rpgl` nem saves.
- A lista de pastas e outras listas usam ponto e vírgula. Apague uma entrada do campo para parar de verificar essa pasta; isso não remove jogos já indexados. A busca de configurações atravessa categorias; restaurar seção atua na categoria selecionada. Salvar grava o rascunho. Restaurar tudo inclui perfis. Faça backup antes.
- `profiles.<gid>` em config.json guarda runner, soundfont, easyrpg.encoding, easyrpg.fix_asset_names, args (shlex sem shell) e env (objeto JSON com valores de texto). Desmarcar uma substituição volta à herança. Ordem: --runner, perfil, override legado do índice, preferred por engine e seleção automática. Importar apenas JSON confiável: caminhos, argumentos e variáveis podem alterar execução. Não coloque segredos em argumentos, logs ou exportações. Doctor lê a configuração salva, sem --net. Algumas opções antigas são apenas persistidas: a interface não acrescenta suporte aos runners.

## Integridade e limites

Use uma instância por vez. O Qt serializa jogo/scan e segura o fechamento. O Tk também oferece varredura cancelável em segundo plano, sem editor de preferências. O lock mkxp-z é por usuário e protege a restauração normal de mkxp.json, não uma queda de energia. As gravações temporárias com replace são atômicas por arquivo, não uma transação entre arquivos nem proteção contra duas instâncias. Se houver aviso de índice/configuração inválida, copie os originais antes de salvar ou escanear: as próximas gravações podem substituir dados inválidos. Mantenha uma cópia de config.json, library.json e ignored.json. O log fica em `$XDG_STATE_HOME/rpglaunch/rpglaunch.log` (normalmente `~/.local/state/rpglaunch/rpglaunch.log`).

## Review

Run `python3 -m unittest discover -s tests` and `QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s tests`. Qt checks skip when unavailable. Confirm separately on a real compositor: scale, shortcuts, drag/drop, folder access, slow storage, game launch and close, legacy profiles and real media playback. Synthetic UI checks are not runtime compatibility evidence.
