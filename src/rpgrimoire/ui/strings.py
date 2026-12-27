"""English keys also serve as fallbacks."""

PT = dict(
    zip(
        """Library|All games|Favorites|Recently played|ENGINES|COLLECTION|Search games…|Scan|Add folder|Settings|Name|Last played|Most played|Engine|Date added|Grid|List|Play|Properties|Rename|Favorite|Remove|Open folder|Change cover|Clear cover|Regenerate cover|Ignored games|Restore|Clean missing entries|Nothing here yet|Drop a game folder here to begin.|games|plays|Never|Close the game or finish scanning first.|Playing|Cancel|Folders|Confirm removal|Only the index changes. Game files and saves stay in place.|No matches|Search|Commands|Log|Quit|Help|Details|Appearance|Runners|Audio|Movies|Shortcuts|Diagnostics|Save|Reset section|Reset all|Import|Export|Open config|Copy log|Detect|Search settings…|Inherited|Override|Conflict|Notes|Theme|Language|Cover width|Cover height|Order|View|Accent|Density|Maximized|Reduce motion|Scan max depth|Library paths|Close|Reset|Modified|Remove from library|Removal policy|Ready|Select game|Extra arguments|Environment|Select|Add|Default|No ignored games|Clear filters""".split(
            "|"
        ),
        """Biblioteca|Todos os jogos|Favoritos|Recentes|ENGINES|COLEÇÃO|Buscar jogos…|Escanear|Adicionar pasta|Configurações|Nome|Último acesso|Mais jogados|Engine|Data de adição|Grade|Lista|Jogar|Propriedades|Renomear|Favoritar|Remover|Abrir pasta|Trocar capa|Limpar capa|Regenerar capa|Jogos ignorados|Restaurar|Limpar entradas ausentes|Sua próxima aventura|Arraste uma pasta de jogos para começar.|jogos|partidas|Nunca|Feche o jogo ou finalize a busca primeiro.|Jogando|Cancelar|Pastas|Confirmar remoção|Só o índice muda. Arquivos e saves ficam no lugar.|Nenhum resultado|Buscar|Comandos|Log|Sair|Ajuda|Detalhes|Aparência|Runners|Áudio|Vídeos|Atalhos|Diagnóstico|Salvar|Restaurar seção|Restaurar tudo|Importar|Exportar|Abrir config|Copiar log|Detectar|Buscar configurações…|Herdado|Sobrescrever|Conflito|Notas|Tema|Idioma|Largura da capa|Altura da capa|Ordenação|Visualização|Destaque|Densidade|Iniciar maximizado|Reduzir movimento|Profundidade máxima|Pastas da biblioteca|Fechar|Restaurar|Modificado|Remover da biblioteca|Ao remover|Pronto|Selecione um jogo|Argumentos extras|Ambiente|Selecionar|Adicionar|Padrão|Nenhum jogo ignorado|Limpar filtros""".split(
            "|"
        ),
    )
)


def translate(cfg, key):
    if key == "amber" and cfg["ui"]["language"] != "pt-BR":
        return "Lavender"
    return PT.get(key, key) if cfg["ui"]["language"] == "pt-BR" else key


PT.update(
    {
        "Cover w": "Largura das capas",
        "All engines": "Todas as engines",
        "Recents": "Recentes",
        "Cover h": "Altura das capas",
        "Remove policy": "Ao remover",
        "Fullscreen": "Tela cheia",
        "Win resizable": "Redimensionar janela",
        "Smooth scaling": "Escala suave",
        "Fixed aspect ratio": "Proporção fixa",
        "Font sub": "Substituir fontes",
        "Force egl": "Forçar EGL",
        "Encoding": "Codificação",
        "Fix asset names": "Corrigir nomes de arquivos",
        "Warn formats": "Avisar sobre formatos",
        "Auto soundfont": "SoundFont automático",
        "Convert": "Converter",
        "Force": "Forçar",
        "Normalize": "Normalizar",
        "Keep originals": "Manter originais",
        "Min bytes": "Mínimo em bytes",
        "Enabled": "Ativo",
        "Prefix": "Prefixo",
        "Locale": "Localidade",
        "Preferred": "Preferências",
        "dark": "Escuro",
        "light": "Claro",
        "system": "Sistema",
        "amber": "Lavanda",
        "mint": "Menta",
        "normal": "Normal",
        "compact": "Compacta",
        "grid": "Grade",
        "list": "Lista",
        "recent": "Recentes",
        "name": "Nome",
        "engine": "Engine",
        "added": "Adição",
        "ignore": "Ignorar nas buscas",
        "once": "Só desta vez",
        "Trust this file? Paths, arguments and environment affect execution.": "Confia neste arquivo? Caminhos, argumentos e ambiente afetam a execução.",
    }
)

HELP = {
    "theme": (
        "Paper, ink or desktop preference",
        "Papel, tinta ou preferência do sistema",
    ),
    "language": ("Applies after saving", "Aplicado após salvar"),
    "view": ("Initial library layout", "Organização inicial da biblioteca"),
    "accent": ("Selection and main action", "Seleção e ação principal"),
    "density": ("Space between controls", "Espaço entre controles"),
    "reduce_motion": ("Disable panel fade", "Desativa a transição do painel"),
    "remove": ("Always asks before removal", "Sempre pede confirmação"),
    "library_paths": (
        "Separate paths with semicolons",
        "Separe caminhos com ponto e vírgula",
    ),
    "scan_max_depth": (
        "0 scans only the chosen folder",
        "0 verifica apenas a pasta escolhida",
    ),
    "order": ("Default sort key", "Ordenação inicial"),
    "encoding": ("Blank for automatic detection", "Em branco para detecção automática"),
    "soundfont": ("MIDI instrument bank (.sf2)", "Banco de instrumentos MIDI (.sf2)"),
    "backend": ("EasyRPG source", "Origem do EasyRPG"),
    "args": ("Quoted arguments, no shell", "Argumentos entre aspas, sem shell"),
    "env": ("JSON object of strings", "Objeto JSON de textos"),
    "runner": ("Automatic keeps native priority", "Automático prioriza o nativo"),
}
HELP.update(
    {
        "cover_w": ("Target width in pixels", "Largura de referência em pixels"),
        "cover_h": ("Height in pixels", "Altura em pixels"),
        "maximized": (
            "Open with all available space",
            "Abrir ocupando a área disponível",
        ),
        "fix_asset_names": (
            "Resolve misdecoded asset names",
            "Resolver nomes com codificação incorreta",
        ),
        "warn_formats": (
            "Report incompatible media",
            "Avisar sobre mídia incompatível",
        ),
        "smooth_scaling": ("Filter enlarged pixel art", "Suavizar pixels ampliados"),
        "fixed_aspect_ratio": (
            "Avoid stretching the image",
            "Evitar deformar a imagem",
        ),
        "win32_compat": ("Enable Win32API shims", "Ativar adaptações de Win32API"),
        "legacy_rgss": (
            "Include XP and VX in compatibility mode",
            "Estender compatibilidade a XP e VX",
        ),
        "zeus": ("Zeus compatibility wrapper", "Compatibilidade com Zeus"),
        "appdata": ("AppData compatibility option", "Opção de compatibilidade AppData"),
        "font_sub": (
            "Font pairs separated by semicolons",
            "Pares de fontes separados por ;",
        ),
        "fmod_fallback": (
            "Use RGSS audio fallback",
            "Usar áudio RGSS como alternativa",
        ),
        "win_resizable": (
            "Allow game window resizing",
            "Permitir redimensionar a janela",
        ),
        "fullscreen": ("Start game in full screen", "Abrir o jogo em tela cheia"),
        "force_egl": ("Request EGL graphics backend", "Solicitar renderização via EGL"),
        "auto_soundfont": ("Look for a local SF2 bank", "Procurar banco SF2 local"),
        "convert": ("Use compatible cached audio", "Usar áudio compatível em cache"),
        "force": (
            "Relative paths separated by semicolons",
            "Caminhos relativos separados por ;",
        ),
        "normalize": (
            "Video normalization preference",
            "Preferência de normalização de vídeos",
        ),
        "keep_originals": (
            "Retention preference for source media",
            "Preferência de retenção dos originais",
        ),
        "min_bytes": (
            "Ignore smaller movie files",
            "Ignorar vídeos menores que este tamanho",
        ),
        "nwjs": (
            "Resolve case mismatches for web games",
            "Resolver diferenças de caixa nos jogos web",
        ),
        "rgss": (
            "RGSS case correction preference",
            "Preferência de correção de caixa para RGSS",
        ),
        "enabled": ("Allow Wine fallback", "Permitir Wine como alternativa"),
        "prefix": ("Dedicated Wine directory", "Pasta dedicada ao Wine"),
        "locale": ("Language for Windows programs", "Idioma para programas Windows"),
        "esync": ("Wine event synchronization", "Sincronização de eventos do Wine"),
    }
)

PT.update({
    'Toolbar key': 'Mostrar barra', 'Menu key': 'Abrir menu (auto: F10 se livre)',
    'Toolbar visible': 'Iniciar com barra aberta', 'Speed indicator': 'Modo do indicador',
    'Toast seconds': 'Duração do aviso (s)', 'In-game shortcuts': 'Atalhos no jogo',
    'toolbar': 'Barra ou aviso se oculta', 'toast': 'Aviso', 'both': 'Ambos', 'off': 'Desligado',
    'mkxp-z: toolbar, speed and RGSS menu': 'mkxp-z: barra, velocidade e menu RGSS',
    'NW.js: toolbar, speed and menu • standard projects': 'NW.js: barra, velocidade e menu • projetos padrão',
    'Cheats': 'Cheats', 'Enable cheats': 'Ativar cheats',
    'Cycle speed': 'Alternar velocidade', 'Hold turbo': 'Segurar para turbo',
    'Turbo factor': 'Fator do turbo', 'Speed hud': 'Indicador de velocidade',
    'Test play': 'Modo de teste', 'Cheat diagnostics': 'Diagnóstico de cheats',
    'No recent speed events.': 'Nenhum evento recente de velocidade.',
    'Recent sessions (all games)': 'Sessões recentes (todos os jogos)',
    'Experimental. Back up your saves first.': 'Experimental. Faça backup dos saves antes de ativar.',
    'EasyRPG: F / G • F9 in TestPlay': 'EasyRPG: F / G • F9 no modo de teste',
    'NW.js: speed • standard projects only': 'NW.js: velocidade • apenas projetos padrão',
    'mkxp-z: speed and turbo': 'mkxp-z: velocidade e turbo',
    'Unsupported runner': 'Runner sem suporte',
})
HELP.update({
    'enable_cheats': ('Experimental. Back up your saves first.', 'Experimental. Faça backup dos saves antes de ativar.'),
    'cycle_speed': ('mkxp-z / NW.js • 1x → 2x → 3x → 4x',)*2,
    'hold_turbo': ('Release to return to the selected rate.', 'Solte para voltar à velocidade selecionada.'),
    'turbo_factor': ('Target while holding turbo.', 'Velocidade desejada enquanto segura a tecla.'),
    'toolbar_key': ('Toggle the in-game toolbar.', 'Alterna a barra no jogo.'),
    'menu_key': ('Auto: first free of F10, F9, F11, Tab.', 'Auto: primeira livre entre F10, F9, F11, Tab.'),
    'speed_indicator': ('Toolbar falls back to a toast when hidden.', 'Barra oculta usa aviso curto. Requer indicador ligado.'),
    'speed_hud': ('Show the multiplier over the game.', 'Mostrar o multiplicador sobre o jogo.'),
    'test_play': ('EasyRPG only. Cheats required. F9 edits game state!', 'Só EasyRPG. Requer cheats. F9 altera o estado do jogo!'),
})
PT['Backup saves'] = 'Copiar saves'
HELP['backup_saves'] = ('Copy standard saves before launch. Custom paths excluded.',
                        'Copiar saves padrão antes de jogar. Não cobre caminhos personalizados.')

PT.update({
    'Floating menu': 'Menu flutuante',
    'EasyRPG controls': 'Controles do EasyRPG',
    'F1 settings  /  F and G speed': 'F1 configurações  /  F e G velocidade',
    'TestPlay: F9 debug, Ctrl walk through.': 'TestPlay: F9 depuração, Ctrl atravessar.',
    'Native controls depend on Player version.': 'Controles nativos dependem da versão do Player.',
    'Ins mode  /  Del focus  /  S step  /  D number  /  F search':
        'Ins modo  /  Del foco  /  S passo  /  D número  /  F busca',
})
HELP.update({
    'floating_menu': ('Start with game focus. Insert mode, Delete focus.',
                      'Iniciar com foco no jogo. Insert modo, Delete foco.'),
    'toolbar_visible': ('Off: no handle. Use the toolbar shortcut.',
                        'Desligada: sem seta. Use o atalho da barra.'),
    'toast_seconds': ('Temporary speed notification: 1–10 s.', 'Aviso de velocidade: 1–10 s.'),
})
PT.update({'Auto scroll': 'Rolagem automática', 'Scroll delay': 'Intervalo da rolagem',
           'Keep menu': 'Manter menu aberto', 'Integer scaling': 'Escala inteira',
           'double': 'duplo toque', 'single': 'toque simples'})
HELP.update({
    'auto_scroll': ('Double tap, single tap or off.', 'Duplo toque, toque simples ou desligado.'),
    'scroll_delay': ('Milliseconds between automatic steps.', 'Milissegundos entre passos automáticos.'),
    'keep_menu': ('Extra: return to list after confirmation.', 'Extra: voltar à lista após confirmar.'),
    'integer_scaling': ('mkxp-z only. Disable smooth scaling.', 'Apenas mkxp-z. Desativa suavização.'),
})

PT.update({'Next game':'Próximo jogo','Previous game':'Jogo anterior',
    'Swap bindings?':'Trocar os atalhos?', 'Press a key…':'Pressione uma tecla…',
    'unsupported key':'Tecla incompatível', 'Launcher':'Launcher',
    'In game · F6–F11 or Tab only':'No jogo · apenas F6–F11 ou Tab',
    'amber':'Lavanda', 'contrast':'Alto contraste', 'Advanced':'Avançado',
    'Capture':'Gravar', 'Commands and navigation':'Comandos e navegação'})
HELP.update({
 'theme':('Choose the surface and text contrast.','Escolha o contraste do fundo e do texto.'),
 'accent':('Highlight actions and selection.','Destaque ações e seleção.'),
 'language':('Interface language after saving.','Idioma da interface após salvar.'),
 'reduce_motion':('Skip panel transitions.','Desative transições de painel.'),
 'density':('Space between controls and covers.','Espaço entre controles e capas.'),
 'view':('Initial library layout.','Visualização inicial da biblioteca.'),
 'cover_w':('Reference width that sets the size of grid cards.','Largura de referência que define o tamanho dos cartões da grade.'),
 'cover_h':('Reference height; with the width it sets the shape of grid cards.','Altura de referência; com a largura define o formato dos cartões.')})

PT.update({'Speed & scrolling': 'Ritmo e rolagem', 'Toolbar': 'Barra de jogo',
           'Preferred': 'Por engine', 'Casefix': 'Grafia de arquivos'})

PT.update({'Game': 'Jogo', 'All': 'Tudo', 'System': 'Sistema',
           'Operation failed': 'Falha na operação', 'Scanning…': 'Buscando jogos…',
           'Try another collection or engine.': 'Tente outra coleção ou engine.'})

PT.update({'Local executable or automatic detection': 'Executável local ou detecção automática',
           'ENGINES': 'Engines'})

PT.update({
    'game': 'jogo', 'play': 'partida', 'Cover': 'Capa', 'Back': 'Voltar',
    'Move through the library': 'Navegar pela biblioteca', 'Next control': 'Próximo controle',
    'Press a control': 'Acionar o controle', 'Game menu': 'Menu do jogo',
})

# Menus, Settings and Properties.
PT.update({
    'About this game.': 'Sobre este jogo.',
    'Add folder…': 'Adicionar pasta…',
    'Advanced': 'Avançado',
    'Allowed range:': 'Intervalo permitido:',
    'Anything you want to remember.': 'O que você quiser lembrar.',
    'Automatic': 'Automático',
    'Automatic follows your general Settings.': 'O automático segue as Configurações gerais.',
    'Back': 'Voltar',
    'Back one level': 'Voltar um nível',
    'Basic': 'Básico',
    'Best available (ignore preference)': 'O melhor disponível (ignorar preferência)',
    'Browse…': 'Procurar…',
    'Change these only to fix a game that misbehaves.': 'Mude só para consertar um jogo com problema.',
    'Cheats & speed': 'Cheats e velocidade',
    'Cheats do not work with Wine.': 'Cheats não funcionam com o Wine.',
    'Cheats do not work with this game.': 'Cheats não funcionam neste jogo.',
    'Check my setup': 'Verificar instalação',
    'Checking…': 'Verificando…',
    'Choose a place outside your game folders.': 'Escolha um local fora das pastas de jogos.',
    'Compatibility': 'Compatibilidade',
    'Copied.': 'Copiado.',
    'Could not save:': 'Não foi possível salvar:',
    'Cover': 'Capa',
    'Discard': 'Descartar',
    'Discard your changes?': 'Descartar as alterações?',
    'Every setting goes back to Automatic. Nothing is written until you save.':
        'Todas as opções voltam ao automático. Nada é gravado até você salvar.',
    'Extra launch options: a quote is not closed.': 'Opções extras ao abrir: há aspas sem fechar.',
    'Fix the highlighted option first.': 'Corrija primeiro a opção destacada.',
    'Folder': 'Pasta',
    'Game menu': 'Menu do jogo',
    'History': 'Histórico',
    'Import this file?': 'Importar este arquivo?',
    'In-game tools': 'Ferramentas no jogo',
    'Keep editing': 'Continuar editando',
    'Keys and behaviour of the cheat toolbar.': 'Teclas e comportamento da barra de cheats.',
    'Keys the Player already has.': 'Teclas que o Player já tem.',
    'Move through the library': 'Andar pela biblioteca',
    'NAME': 'NOME',
    'Next control': 'Próximo controle',
    'Next game': 'Próximo jogo',
    'No notes yet': 'Sem notas ainda',
    'Only the name shown here changes. Leave empty to use the original:':
        'Muda só o nome mostrado aqui. Deixe vazio para usar o original:',
    'Operation failed': 'A operação falhou',
    'Other…': 'Outro…',
    'Pick the ones to bring back.': 'Marque os que devem voltar.',
    'Playing': 'Jogando',
    'Press a control': 'Acionar um controle',
    'Previous game': 'Jogo anterior',
    'Reset all settings?': 'Restaurar todas as opções?',
    'Reset page': 'Restaurar página',
    'Save your changes?': 'Salvar as alterações?',
    'Saved.': 'Salvo.',
    'Search for one': 'Procurar sozinho',
    'Show': 'Mostrar',
    'Show list': 'Mostrar lista',
    'Swap': 'Trocar',
    'Swap bindings?': 'Trocar os atalhos?',
    'Press a key…': 'Aperte uma tecla…',
    'unsupported key': 'Essa tecla não pode ser usada',
    'These shortcuts use the same key:': 'Estes atalhos usam a mesma tecla:',
    'This key is already in use': 'Esta tecla já está em uso',
    'Two in-game keys are the same. Give each action its own key.':
        'Duas teclas do jogo são iguais. Dê uma tecla diferente a cada ação.',
    'Type a value': 'Digite um valor',
    'Type a whole number.': 'Digite um número inteiro.',
    'Type here': 'Digite aqui',
    'Unsaved changes': 'Alterações não salvas',
    'Use a name with letters, digits or _ and a value.': 'Use um nome com letras, números ou _ e um valor.',
    'Use automatic': 'Voltar ao automático',
    'Write it as Old font>New font.': 'Escreva Fonte antiga>Fonte nova.',
    'You changed something and have not saved yet.': 'Você mudou algo e ainda não salvou.',
    'a free key': 'uma tecla livre',
    'empty': 'vazio',
    'none': 'nenhum',
    'none found': 'nenhum encontrado',
    'not found': 'não encontrado',
    'nothing installed': 'nada instalado',
    'value': 'valor',
    'Cycle speed': 'Alternar velocidade',
    'game': 'jogo',
    'play': 'partida',
})
