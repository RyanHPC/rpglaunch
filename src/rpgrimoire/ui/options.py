"""Every option the Settings and Properties screens show: where it sits, what
it is called and one plain sentence about it, in English and Portuguese.

Pure data, no Qt. Options are identified as "<config group>.<key>"; top level
keys have an empty group (".scan_max_depth"). Values are stored exactly where
they always were: only the presentation lives here.
"""
from .. import cheats, detect, runners, shortcuts

# id: (kind, label, label_pt, help, help_pt)
OPTIONS = {}


def _add(group, kind, key, en, pt, help_en, help_pt):
    OPTIONS[group + '.' + key] = (kind, en, pt, help_en, help_pt)


# ---- appearance ------------------------------------------------------------
_add('ui', 'choice', 'language', 'Language', 'Idioma',
     'Language of this launcher. Changes after you save.', 'Idioma do launcher. Muda depois de salvar.')
_add('ui', 'choice', 'theme', 'Theme', 'Tema',
     'Background of the library.', 'Fundo da biblioteca.')
_add('ui', 'choice', 'accent', 'Highlight colour', 'Cor de destaque',
     'Colour of the selection and main buttons.', 'Cor da seleção e dos botões principais.')
_add('ui', 'choice', 'view', 'Library layout', 'Formato da biblioteca',
     'Covers or a list of titles when the launcher opens.', 'Capas ou lista de títulos ao abrir o launcher.')
_add('ui', 'choice', 'order', 'Sort games by', 'Ordenar jogos por',
     'Order used when the launcher opens.', 'Ordem usada ao abrir o launcher.')
_add('ui', 'choice', 'density', 'Spacing', 'Espaçamento',
     'Compact fits more games on screen.', 'Compacto mostra mais jogos na tela.')
_add('ui', 'number', 'cover_w', 'Cover width', 'Largura da capa',
     'Preferred width of each cover, in pixels.', 'Largura preferida de cada capa, em pixels.')
_add('ui', 'number', 'cover_h', 'Cover height', 'Altura da capa',
     'Preferred height of each cover, in pixels.', 'Altura preferida de cada capa, em pixels.')
_add('ui', 'choice', 'maximized', 'Open maximized', 'Abrir maximizado',
     'The launcher starts filling the screen.', 'O launcher abre ocupando a tela.')
_add('ui', 'choice', 'reduce_motion', 'Reduce motion', 'Reduzir movimento',
     'Turns off animations.', 'Desliga as animações.')

# ---- library ---------------------------------------------------------------
_add('', 'folders', 'library_paths', 'Game folders', 'Pastas de jogos',
     'Scan looks for games inside these folders.', 'O Escanear procura jogos dentro destas pastas.')
_add('', 'number', 'scan_max_depth', 'How deep to search', 'Profundidade da busca',
     'Levels of subfolders. 0 checks only the folder itself.', 'Níveis de subpastas. 0 olha só a própria pasta.')
_add('ui', 'choice', 'remove', 'When you remove a game', 'Ao remover um jogo',
     'Game files and saves are never deleted.', 'Arquivos e saves do jogo nunca são apagados.')

# ---- game screen (mkxp-z) --------------------------------------------------
_add('mkxp', 'choice', 'fullscreen', 'Start in full screen', 'Abrir em tela cheia',
     'XP, VX and VX Ace games open in full screen.', 'Jogos XP, VX e VX Ace abrem em tela cheia.')
_add('mkxp', 'choice', 'win_resizable', 'Resizable window', 'Janela redimensionável',
     'Lets you resize the XP, VX or VX Ace game window.', 'Permite redimensionar a janela de jogos XP, VX e VX Ace.')
_add('mkxp', 'choice', 'fixed_aspect_ratio', 'Keep picture proportions', 'Manter proporção da imagem',
     'Adds borders instead of stretching (XP to VX Ace).', 'Põe bordas em vez de esticar (XP a VX Ace).')
_add('mkxp', 'choice', 'smooth_scaling', 'Smooth enlarged picture', 'Suavizar imagem ampliada',
     'Softens pixel art when enlarged (XP to VX Ace).', 'Suaviza a pixel art ampliada (XP a VX Ace).')
_add('cheats', 'choice', 'integer_scaling', 'Sharp whole-number zoom', 'Zoom inteiro nítido',
     'Only with cheats on, XP to VX Ace. May leave borders.', 'Só com cheats ligados, XP a VX Ace. Pode deixar bordas.')

# ---- sound -----------------------------------------------------------------
_add('', 'file', 'soundfont', 'MIDI instrument file (SoundFont)', 'Arquivo de instrumentos MIDI (SoundFont)',
     'The .sf2 file that gives MIDI music its sound.', 'Arquivo .sf2 que dá som às músicas MIDI.')
_add('audio', 'choice', 'auto_soundfont', 'Find a SoundFont for me', 'Procurar SoundFont sozinho',
     'Searches your computer when no working file is chosen.', 'Procura no computador se não houver arquivo válido.')
_add('audio', 'choice', 'convert', 'Fix unsupported audio', 'Corrigir áudio incompatível',
     'Plays a converted copy. Game files are not changed.', 'Toca uma cópia convertida. O jogo não é alterado.')

# ---- cheats ----------------------------------------------------------------
_add('cheats', 'choice', 'enable_cheats', 'Turn on cheats and speed', 'Ativar cheats e velocidade',
     'Experimental. Back up your saves first.', 'Experimental. Faça backup dos saves antes.')
_add('cheats', 'choice', 'backup_saves', 'Copy saves before playing', 'Copiar saves antes de jogar',
     'Needs cheats on. Custom save places are not copied.', 'Requer cheats. Saves em locais próprios não são copiados.')
_add('cheats', 'choice', 'turbo_factor', 'Turbo speed', 'Velocidade do turbo',
     'Speed while you hold the turbo key.', 'Velocidade enquanto você segura a tecla de turbo.')
_add('cheats', 'choice', 'speed_hud', 'Show game speed', 'Mostrar velocidade do jogo',
     'Displays the speed multiplier over the game.', 'Mostra o multiplicador de velocidade sobre o jogo.')
_add('cheats', 'choice', 'speed_indicator', 'Speed notice style', 'Tipo de aviso de velocidade',
     'Where a speed change is shown.', 'Onde a mudança de velocidade aparece.')
_add('cheats', 'choice', 'test_play', 'Test mode (2000 / 2003)', 'Modo de teste (2000 / 2003)',
     'Needs cheats. F9 in game can change your game state.', 'Requer cheats. F9 no jogo pode alterar o estado.')

# ---- in-game tools ---------------------------------------------------------
_add('cheats', 'choice', 'cycle_speed', 'Key: change speed', 'Tecla: mudar velocidade',
     'In game, goes 1x, 2x, 3x, 4x.', 'No jogo, alterna 1x, 2x, 3x, 4x.')
_add('cheats', 'choice', 'hold_turbo', 'Key: hold for turbo', 'Tecla: segurar para turbo',
     'Release it to return to the normal speed.', 'Solte para voltar à velocidade normal.')
_add('cheats', 'choice', 'toolbar_key', 'Key: show toolbar', 'Tecla: mostrar barra',
     'Shows or hides the in-game toolbar.', 'Mostra ou esconde a barra dentro do jogo.')
_add('cheats', 'choice', 'menu_key', 'Key: open cheat menu', 'Tecla: abrir menu de cheats',
     'Automatic picks a key that is still free.', 'O automático escolhe uma tecla livre.')
_add('cheats', 'choice', 'toolbar_visible', 'Toolbar open at start', 'Barra aberta ao iniciar',
     'The toolbar is already showing when the game starts.', 'A barra já aparece quando o jogo começa.')
_add('cheats', 'choice', 'floating_menu', 'Floating menu', 'Menu flutuante',
     'Game keeps the keys. Insert changes mode, Delete focus.', 'O jogo mantém o teclado. Insert muda o modo, Delete o foco.')
_add('cheats', 'number', 'toast_seconds', 'Notice duration (seconds)', 'Duração do aviso (segundos)',
     'How long in-game notices stay.', 'Quanto tempo os avisos ficam na tela.')
_add('cheats', 'choice', 'auto_scroll', 'Fast list scrolling', 'Rolagem rápida de listas',
     'How you start automatic scrolling in cheat lists.', 'Como iniciar a rolagem automática nas listas.')
_add('cheats', 'number', 'scroll_delay', 'Scroll speed (ms per step)', 'Ritmo da rolagem (ms por passo)',
     'Lower numbers scroll faster.', 'Números menores rolam mais rápido.')
_add('cheats', 'choice', 'keep_menu', 'Stay in list after a choice', 'Voltar à lista após escolher',
     'Returns to the cheat list after the message.', 'Volta à lista de cheats depois da mensagem.')

# ---- which program runs games ---------------------------------------------
for _engine in detect.ALL_ENGINES:
    _name = detect.ENGINE_LABEL[_engine]
    _add('preferred', 'choice', _engine, _name, _name,
         'Program used for games made with %s.' % _name,
         'Programa usado nos jogos feitos com %s.' % _name)

# ---- program locations -----------------------------------------------------
for _key, _name in (('easyrpg', 'EasyRPG Player'), ('mkxpz', 'mkxp-z'), ('nwjs', 'NW.js'),
                    ('nwjs_mv', 'NW.js 0.29 (MV)'), ('wine', 'Wine'),
                    ('ffmpeg', 'FFmpeg'), ('ffprobe', 'FFprobe')):
    _add('runner_paths', 'program', _key, _name + ' location', 'Local do ' + _name,
         'Program file to use. Automatic searches for it.', 'Arquivo do programa. O automático procura por ele.')

# ---- compatibility ---------------------------------------------------------
_add('easyrpg', 'choice', 'backend', 'EasyRPG version to use', 'Versão do EasyRPG',
     'The one installed on the system or the Flatpak.', 'A instalada no sistema ou a do Flatpak.')
_add('easyrpg', 'choice', 'encoding', 'Game text language (encoding)', 'Idioma do texto do jogo (codificação)',
     'Change it if 2000 / 2003 games show garbled letters.', 'Mude se jogos 2000 / 2003 mostrarem letras trocadas.')
_add('easyrpg', 'choice', 'fix_asset_names', 'Repair garbled file names', 'Reparar nomes de arquivos trocados',
     'Helps the game find pictures and sounds (2000 / 2003).', 'Ajuda o jogo a achar imagens e sons (2000 / 2003).')
_add('easyrpg', 'choice', 'warn_formats', 'Warn about unsupported media', 'Avisar sobre mídia incompatível',
     'Records a warning when EasyRPG cannot play a file.', 'Registra um aviso quando o EasyRPG não toca um arquivo.')
_add('casefix', 'choice', 'nwjs', 'Fix upper/lowercase names (MV, MZ)', 'Corrigir maiúsculas/minúsculas (MV, MZ)',
     'Adds lowercase links in the game folder so files are found.', 'Cria links em minúsculas na pasta do jogo para achar arquivos.')
_add('casefix', 'choice', 'rgss', 'Upper/lowercase fix (XP to VX Ace)', 'Correção de maiúsculas (XP a VX Ace)',
     'Saved for compatibility. Has no effect today.', 'Mantida por compatibilidade. Hoje não faz nada.')
_add('mkxp', 'choice', 'win32_compat', 'Windows feature stand-ins', 'Imitar funções do Windows',
     'Lets VX Ace scripts that need Windows keep working.', 'Permite que scripts VX Ace que pedem Windows funcionem.')
_add('mkxp', 'choice', 'legacy_rgss', 'Stand-ins for XP and VX too', 'Imitar Windows também em XP e VX',
     'Extends the option above to older games.', 'Estende a opção acima aos jogos mais antigos.')
_add('mkxp', 'choice', 'zeus', 'Zeus script support', 'Suporte a scripts Zeus',
     'For games that use the Zeus add-ons.', 'Para jogos que usam os complementos Zeus.')
_add('mkxp', 'choice', 'appdata', 'Private Windows save folder', 'Pasta AppData própria',
     'Gives games that save in AppData their own folder.', 'Dá uma pasta própria a jogos que salvam no AppData.')
_add('mkxp', 'choice', 'force_egl', 'Alternative graphics mode (EGL)', 'Modo gráfico alternativo (EGL)',
     'Helps on some NVIDIA and XWayland setups.', 'Ajuda em algumas máquinas NVIDIA com XWayland.')
_add('mkxp', 'choice', 'fmod_fallback', 'Backup audio system', 'Áudio reserva',
     'Uses the game audio when its FMOD library fails.', 'Usa o áudio padrão quando o FMOD do jogo falha.')
_add('mkxp', 'list', 'font_sub', 'Replace fonts', 'Substituir fontes',
     'Write it as Old font>New font, for example Arial>Open Sans.', 'Escreva Fonte antiga>Fonte nova, ex.: Arial>Open Sans.')

# ---- audio and video files -------------------------------------------------
_add('audio', 'list', 'force', 'Always convert these files', 'Sempre converter estes arquivos',
     'Paths inside the game, such as Audio/BGM/theme.ogg.', 'Caminhos dentro do jogo, ex.: Audio/BGM/tema.ogg.')
_add('movies', 'number', 'min_bytes', 'Smallest real video (bytes)', 'Menor vídeo real (bytes)',
     'Smaller video files are ignored as placeholders.', 'Vídeos menores são ignorados como arquivos vazios.')
_add('movies', 'choice', 'normalize', 'Check videos in the movies command', 'Checar vídeos no comando movies',
     'Only affects the terminal command, not playing.', 'Só afeta o comando de terminal, não o jogo.')
_add('movies', 'choice', 'keep_originals', 'Keep original videos', 'Manter vídeos originais',
     'Saved for compatibility. Originals are always kept.', 'Mantida por compatibilidade. Originais sempre ficam.')

# ---- wine ------------------------------------------------------------------
_add('wine', 'choice', 'enabled', 'Allow Wine', 'Permitir Wine',
     'Wine runs Windows games when nothing native can.', 'O Wine roda jogos de Windows quando não há opção nativa.')
_add('wine', 'folder', 'prefix', 'Wine folder (prefix)', 'Pasta do Wine (prefixo)',
     'Where Wine keeps its private Windows files.', 'Onde o Wine guarda o Windows dele.')
_add('wine', 'choice', 'locale', 'Windows program language', 'Idioma dos programas Windows',
     'Japanese games often need Japanese here.', 'Jogos japoneses costumam precisar de japonês.')
_add('wine', 'choice', 'esync', 'Faster Wine (esync)', 'Wine mais rápido (esync)',
     'Turn off if a game freezes under Wine.', 'Desligue se um jogo travar no Wine.')

# ---- launcher shortcuts ----------------------------------------------------
SHORTCUT_PT = {
    'Play': 'Jogar', 'Commands': 'Comandos', 'Search': 'Buscar', 'Scan': 'Escanear',
    'Add folder': 'Adicionar pasta', 'Settings': 'Configurações', 'Remove': 'Remover',
    'Rename': 'Renomear', 'Favorite': 'Favoritar', 'Properties': 'Propriedades', 'Log': 'Registro (log)',
    'Quit': 'Sair', 'Help': 'Ajuda', 'Grid': 'Grade', 'List': 'Lista', 'Details': 'Detalhes',
    'All games': 'Todos os jogos', 'Favorites': 'Favoritos', 'Recently played': 'Recentes',
    'Next game': 'Próximo jogo', 'Previous game': 'Jogo anterior', 'Open folder': 'Abrir pasta',
    'Change cover': 'Trocar capa', 'Clear cover': 'Limpar capa', 'Regenerate cover': 'Gerar capa',
    'Cheats': 'Cheats', 'Cheat diagnostics': 'Diagnóstico de cheats',
    'In-game shortcuts': 'Atalhos no jogo', 'Clean missing entries': 'Limpar jogos ausentes',
    'Ignored games': 'Jogos ignorados',
}
for _name in shortcuts.DEFAULTS:
    _add('shortcuts', 'key', _name, _name, SHORTCUT_PT.get(_name, _name),
         'Press Enter, then the keys. Delete clears it.', 'Aperte Enter e depois as teclas. Delete apaga.')

# ---- per game only ---------------------------------------------------------
_add('profile', 'choice', 'runner', 'Program that runs this game', 'Programa que roda este jogo',
     'Change it only if the game does not work.', 'Mude só se o jogo não funcionar.')
_add('profile', 'text', 'args', 'Extra launch options', 'Opções extras ao abrir',
     'Words passed to the program. Quote text with spaces.', 'Palavras passadas ao programa. Use aspas se houver espaços.')
_add('profile', 'env', 'env', 'System variables (environment)', 'Variáveis do sistema (ambiente)',
     'Named values given to this game, like LANG = ja_JP.UTF-8.', 'Valores dados a este jogo, como LANG = ja_JP.UTF-8.')

# ---- choice lists ----------------------------------------------------------
BOOL = [(True, 'On', 'Ligado'), (False, 'Off', 'Desligado')]
_KEYS = [(k, k, k) for k in cheats.KEYS]
ENCODINGS = [(value, en, pt) for value, en, pt in (
    ('932', 'Japanese (932)', 'Japonês (932)'),
    ('949', 'Korean (949)', 'Coreano (949)'),
    ('936', 'Chinese, simplified (936)', 'Chinês simplificado (936)'),
    ('950', 'Chinese, traditional (950)', 'Chinês tradicional (950)'),
    ('1252', 'Western European (1252)', 'Europa ocidental (1252)'),
    ('1250', 'Central European (1250)', 'Europa central (1250)'),
    ('1251', 'Cyrillic (1251)', 'Cirílico (1251)'),
    ('1253', 'Greek (1253)', 'Grego (1253)'),
    ('1254', 'Turkish (1254)', 'Turco (1254)'),
    ('1255', 'Hebrew (1255)', 'Hebraico (1255)'),
    ('1256', 'Arabic (1256)', 'Árabe (1256)'),
    ('1257', 'Baltic (1257)', 'Báltico (1257)'),
    ('874', 'Thai (874)', 'Tailandês (874)'),
    ('1258', 'Vietnamese (1258)', 'Vietnamita (1258)'))]
LOCALES = [('ja_JP.UTF-8', 'Japanese', 'Japonês'), ('en_US.UTF-8', 'English', 'Inglês'),
           ('pt_BR.UTF-8', 'Portuguese (Brazil)', 'Português (Brasil)'), ('ko_KR.UTF-8', 'Korean', 'Coreano'),
           ('zh_CN.UTF-8', 'Chinese, simplified', 'Chinês simplificado'),
           ('zh_TW.UTF-8', 'Chinese, traditional', 'Chinês tradicional')]
# Lists that also accept a typed value.
OPEN_CHOICES = ('easyrpg.encoding', 'wine.locale')

CHOICES = {
    'ui.language': [('en', 'English', 'English'), ('pt-BR', 'Português (Brasil)', 'Português (Brasil)')],
    'ui.theme': [('dark', 'Dark', 'Escuro'), ('light', 'Light', 'Claro'),
                 ('system', 'Follow the system', 'Seguir o sistema'),
                 ('contrast', 'High contrast', 'Alto contraste')],
    'ui.accent': [('amber', 'Lavender', 'Lavanda'), ('mint', 'Mint', 'Menta')],
    'ui.view': [('grid', 'Covers (grid)', 'Capas (grade)'), ('list', 'List', 'Lista')],
    'ui.order': [('name', 'Name', 'Nome'), ('recent', 'Last played', 'Último jogado'),
                 ('plays', 'Most played', 'Mais jogados'), ('engine', 'Engine', 'Engine'),
                 ('added', 'Date added', 'Data de adição')],
    'ui.density': [('normal', 'Comfortable', 'Confortável'), ('compact', 'Compact', 'Compacto')],
    'ui.remove': [('ignore', 'Keep it hidden on later scans', 'Ocultar nas próximas buscas'),
                  ('once', 'Let the next scan add it again', 'Deixar a próxima busca trazer de volta')],
    'cheats.turbo_factor': [('2x', '2x', '2x'), ('3x', '3x', '3x'), ('4x', '4x', '4x')],
    'cheats.speed_indicator': [('toolbar', 'Toolbar icon', 'Ícone na barra'), ('toast', 'Short notice', 'Aviso curto'),
                               ('both', 'Both', 'Ambos'), ('off', 'Nothing', 'Nada')],
    'cheats.auto_scroll': [('double', 'Double tap', 'Toque duplo'), ('single', 'Hold the arrow', 'Segurar a seta'),
                           ('off', 'Off', 'Desligado')],
    'cheats.cycle_speed': _KEYS, 'cheats.hold_turbo': _KEYS, 'cheats.toolbar_key': _KEYS,
    'cheats.menu_key': [('auto', 'First free key', 'Primeira tecla livre')] + _KEYS,
    'easyrpg.backend': [('auto', 'Best available', 'A melhor disponível'), ('system', 'System', 'Do sistema'),
                        ('flatpak', 'Flatpak', 'Flatpak')],
    'easyrpg.encoding': [('', 'Detect from the game', 'Detectar pelo jogo')] + ENCODINGS,
    'wine.locale': [('', 'Same as the system', 'O mesmo do sistema')] + LOCALES,
}
for _engine in detect.ALL_ENGINES:
    _names = ((runners.EASYRPG,) if _engine in detect.LCF_ENGINES else
              (runners.MKXPZ,) if _engine in detect.RGSS_ENGINES else (runners.NWJS, runners.NWJS_MV))
    CHOICES['preferred.' + _engine] = [('', 'Best available', 'O melhor disponível')] + [
        (k, runners.RUNNER_LABEL[k], runners.RUNNER_LABEL[k]) for k in (*_names, runners.WINE)]


def compatible_runners(engine):
    if engine in detect.ALL_ENGINES:
        return [value for value, _, _ in CHOICES['preferred.' + engine] if value]
    return list(runners.RUNNER_LABEL)


def choices(option):
    """(value, english, portuguese) for a list option, or None."""
    if option in CHOICES:
        return CHOICES[option]
    group, _, key = option.partition('.')
    from .. import config
    default = (config.DEFAULTS[group] if group else config.DEFAULTS).get(key) if group != 'profile' else None
    return BOOL if isinstance(default, bool) else None


def _ids(group, keys):
    return [group + '.' + key for key in keys.split()]


# (page id, level, title, title_pt, intro, intro_pt, option ids)
SETTINGS_PAGES = [
    ('appearance', 'basic', 'Appearance', 'Aparência', 'How the launcher looks.', 'A aparência do launcher.',
     _ids('ui', 'language theme accent view order density cover_w cover_h maximized reduce_motion')),
    ('library', 'basic', 'Library', 'Biblioteca', 'Where your games are.', 'Onde estão seus jogos.',
     ['.library_paths', '.scan_max_depth', 'ui.remove']),
    ('screen', 'basic', 'Game screen', 'Tela do jogo', 'Window of XP, VX and VX Ace games.',
     'Janela dos jogos XP, VX e VX Ace.',
     _ids('mkxp', 'fullscreen win_resizable fixed_aspect_ratio smooth_scaling') + ['cheats.integer_scaling']),
    ('sound', 'basic', 'Sound', 'Som', 'Music and sound effects.', 'Música e efeitos sonoros.',
     ['.soundfont', 'audio.auto_soundfont', 'audio.convert']),
    ('cheats', 'basic', 'Cheats & speed', 'Cheats e velocidade', 'Off by default. Restart the game to apply.',
     'Desligado por padrão. Reinicie o jogo para aplicar.',
     _ids('cheats', 'enable_cheats backup_saves turbo_factor speed_hud speed_indicator test_play')),
    ('shortcuts', 'basic', 'Keyboard shortcuts', 'Atalhos do teclado', 'Keys used inside this launcher.',
     'Teclas usadas neste launcher.', ['shortcuts.' + name for name in shortcuts.DEFAULTS]),
    ('runners', 'advanced', 'Game programs', 'Programas dos jogos',
     'Which program runs each kind of game.', 'Qual programa roda cada tipo de jogo.',
     ['preferred.' + engine for engine in detect.ALL_ENGINES]),
    ('programs', 'advanced', 'Program locations', 'Local dos programas',
     'Only needed when a program is not found.', 'Só é preciso quando um programa não é encontrado.',
     _ids('runner_paths', 'easyrpg mkxpz nwjs nwjs_mv wine ffmpeg ffprobe')),
    ('ingame', 'advanced', 'In-game tools', 'Ferramentas no jogo',
     'Keys and behaviour of the cheat toolbar.', 'Teclas e comportamento da barra de cheats.',
     _ids('cheats', 'cycle_speed hold_turbo toolbar_key menu_key toolbar_visible floating_menu '
                    'toast_seconds auto_scroll scroll_delay keep_menu')),
    ('compat', 'advanced', 'Compatibility', 'Compatibilidade',
     'Change these only to fix a game that misbehaves.', 'Mude só para consertar um jogo com problema.',
     _ids('easyrpg', 'backend encoding fix_asset_names warn_formats') + _ids('casefix', 'nwjs rgss')
     + _ids('mkxp', 'win32_compat legacy_rgss zeus appdata force_egl fmod_fallback font_sub')),
    ('media', 'advanced', 'Media files', 'Arquivos de mídia',
     'How game media is checked and converted.', 'Como a mídia dos jogos é checada e convertida.',
     ['audio.force'] + _ids('movies', 'min_bytes normalize keep_originals')),
    ('wine', 'advanced', 'Wine', 'Wine', 'Running Windows games.', 'Para rodar jogos de Windows.',
     _ids('wine', 'enabled prefix locale esync')),
    ('tools', 'advanced', 'Maintenance', 'Manutenção',
     'Checks, log and backup of these settings.', 'Verificações, registro e backup destas configurações.',
     _ids('tool', 'doctor log copylog config import export')),
]

# Buttons of the Maintenance page: label, help.
TOOLS = {
    'tool.doctor': ('Check my setup', 'Verificar instalação', 'Lists the programs found and what is missing.',
                    'Lista os programas encontrados e o que falta.', 'Run check', 'Verificar'),
    'tool.log': ('Open the log', 'Abrir o registro', 'The record of launches and errors.',
                 'O registro de partidas e erros.', 'Open', 'Abrir'),
    'tool.copylog': ('Copy the log', 'Copiar o registro', 'Puts the log on the clipboard to share it.',
                     'Copia o registro para você compartilhar.', 'Copy', 'Copiar'),
    'tool.config': ('Open settings folder', 'Abrir pasta de configurações',
                    'config.json lives here, with a few expert options.',
                    'O config.json fica aqui, com algumas opções de especialista.', 'Open', 'Abrir'),
    'tool.import': ('Import settings', 'Importar configurações', 'Loads a file. Nothing changes until you save.',
                    'Carrega um arquivo. Nada muda até você salvar.', 'Choose file…', 'Escolher arquivo…'),
    'tool.export': ('Export settings', 'Exportar configurações', 'Writes these settings to a file.',
                    'Grava estas configurações em um arquivo.', 'Save as…', 'Salvar como…'),
}
