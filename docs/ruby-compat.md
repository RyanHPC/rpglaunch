# Ruby legado no RPGLaunch

## Pré-teste Win32API

    python3 -B -m rpglaunch.win_preflight /biblioteca /outro/Data/Scripts.rxdata

Usa script_pack.sections e MRI 3.x com RubyVM::AbstractSyntaxTree. Percorre
nomes padrão recursivamente, não resolve Game.ini personalizado. Informe esses
packs diretamente. Não inicia jogos nem abre Game.rgssad/rgss2a/rgss3a.
Simula inspect_pack com Audio e Graphics disponíveis, Zeus e FMOD ativos,
Linker auto. Não usa perfis pessoais. Índice desde zero; linha e coluna em bytes
desde um. TROCADO estima remoção pelo texto após o preload. ACEITO consulta SAFE,
não testa a chamada; RECUSADO é previsão para DLL de sistema fora da lista padrão.
Mouse depende da configuração. DLL externa, argumentos dinâmicos e falha de parse
exigem revisão. Saída 2 quando houver RECUSADO, itens a revisar, PARCIAL ou pacote não lido; zero só indica ACEITO/TROCADO nos Win32API literais avaliados no perfil simulado e não prova que o jogo abre. Não resolve
aliases, send, eventos, fluxo ou redefinições. Não executa texto do pack.

Nota iniciada como proposta na revisao-mkxp (base histórica 3e2d6a572a21c35524952ecd1281208d6b9e2f67) e agora implementada no código.
Não é exaustiva: evidência documental não valida um binário nem um jogo real.

## Diagnóstico offline (patch 01)

Na raiz do projeto com Python 3.11+ e Ruby 3.x com JSON/Ripper:

    python -m rpglaunch.ruby_scan /copia/Data/Scripts.rxdata
    python -m rpglaunch.ruby_scan /copia/Data/Scripts.rvdata
    python -m rpglaunch.ruby_scan /copia/Data/Scripts.rvdata2 --ruby /usr/bin/ruby

Reutiliza script_pack.sections para pacotes soltos. Não executa o Ruby do jogo.
Índice de seção desde zero, nome e linha desde um; 0 indica posição indisponível.
AUSENTE = método público não encontrado para receptor literal ou construção reconhecida
no Ruby de análise, SEM preload. Não garante que a chamada é alcançável, ou que
mkxp-z, o jogo, uma subclasse ou outra biblioteca não o forneçam. Inclui shims.
POSSÍVEL = tipo, constante ou definição a confirmar. AVISO = conferir intenção.
PARCIAL = parse falhou ou o texto pode ter perdido bytes. Saída 2 para inspeção
incompleta; 0 não significa compatibilidade. Confira o total de seções no stderr.

O parser vê interpolação executável, não o texto de comentários e strings. Não
resolve fluxo de dados, aliases, send, eval, código de eventos ou sintaxe rejeitada.
O leitor tenta UTF-8 e depois CP932 com substituição. Uma declaração de encoding
no código pode divergir do texto convertido. Analise com um Ruby próximo ao do jogo.
A tabela abaixo inclui itens manuais, não apenas regras implementadas.

## Runtime e política (patch 02)

O README da branch indica mkxp-z 2.4.0. [M] configura MRI 3.1 por padrão,
não um patchlevel obrigatório. [B] instala bindings RGSS, caller para RGSS1/2,
String#to_utf8 e to_utf8!, define defaults UTF-8 no caminho moderno e descompacta
as seções antes do preload. Não é uma auditoria de todos os builds ou extensões.
O patch registra RUBY_DESCRIPTION no preload; confira [rpgl] runtime: no stderr.
Não use ruby -v do host como prova da versão embarcada. Não muda runners.py.
O patch preserva implementações visíveis, protegidas e privadas existentes ao
carregar; cada fallback registra [rpgl] Ruby shim: no primeiro uso por processo.
Uma definição posterior do jogo pode substituir um shim. Não há garantia da mesma
sequência pseudoaleatória entre runtimes. Não se altera o tratamento FMOD.

## Matriz documental

NV = histórico exato ou equivalência não verificados. Datas de NEWS indicam
marcos documentados, não necessariamente a primeira versão de desenvolvimento.

| Item | Origem / marco | Tratamento proposto | Fonte |
|---|---|---|---|
| Array#nitems | 1.8.7 → removido em 1.9.1 | shim existente, conta não nil | N, A |
| Hash#index | legado; depreciado 1.9.1; 3.0 segundo preload (data independente NV) | shim existente key, nunca Array/String#index | N, P |
| Object#type | 1.8 → removido em 1.9 | shim existente, devolve self.class (como no 1.8); método próprio da classe tem prioridade | N, A |
| Array#choice | 1.8.7 e 1.9.0 → 1.9.1 | shim sample sem argumentos; vazio nil | C, N |
| File.exists?, Dir.exists? | File depreciado 2.1; Dir citado em 1.9.1; removidos 3.2 | shim para exist? | X, E, N |
| Array/Hash#indexes, indices | 1.8 → remoção registrada 1.9.1 | revisar seleção por índice/chave; testar intervalos e defaults antes de usar values_at | A, N |
| Object#id | 1.8.7 obsoleto; remoção NV | object_id só para identidade Ruby; pode ser ID de jogo | I |
| Kernel#to_a | depreciação em N | revisar conversão explícita; sem shim global (Object#type já tem shim próprio acima) | N |
| String#each, to_a | deixou de ser Enumerable em 1.9.1 | each_line ou lines se a intenção era linhas | N |
| Enumerable#enum_with_index, enum_slice, enum_cons | 1.8.7; remoção NV | conferir each_with_index, each_slice, each_cons sem bloco | D |
| Fixnum e Bignum | removidos em 3.2 | revisar Integer; não simular distinção de classes | X |
| taint, untaint, tainted?, trust e afins | ineficazes em 2.7; removidos em 3.2 | não simular política de confiança | T, X |
| Object#=~ genérico (Kernel) | false → nil em N; removido 3.2 | validar tipo; preservar implementações específicas | N, X |
| $KCODE, $SAFE | KCODE ineficaz em N; globais comuns em 3.0 | explicitar encoding, não presumir isolamento | N, R |
| String#[], []=, ?a, length | 1.8 → caracteres em 1.9.1; detalhe de length NV | conferir getbyte, setbyte e bytesize para binário | N |
| Array#to_s, Hash#to_s | equivalência com inspect em 1.9.1 | usar join explícito se desejado | N |
| Hash ordem, select, each/each_pair | ordem de inserção e select retorna Hash em N; detalhes de aridade NV | testar desempate e desestruturação; dois parâmetros não provam erro | N |
| case/when ou if com dois-pontos | depreciação em N | usar then ou nova linha; shim não corrige parse | N |
| Time#succ | obsoleto 1.9.2, removido no commit de S | revisar t + 1; sem shim global | S |
| Marshal e encoding | fuso de Time preservado em N; compatibilidade geral NV | testar cópias e bytes, não converter saves | N |
| Struct | inspect em N; aviso de keywords em 3.1 | verificar inicializador e campo Hash | N, U |
| Regexp#kcode, /o | kcode removido em N; mudança de /o NV | revisar encoding; não reescrever /o | N |
| Proc/lambda, keywords | 3.0 separa keywords, altera autosplat específico e avisa lambda sem bloco literal | revisar assinaturas; **opts só para keywords | R |
| Kernel#open e IO#getc | encoding e leitura de caracteres em N | explicitar modo e conferir leitura binária | N |
| Symbol#<=>, Range#step Float, Integer#fdiv | mudança específica NV; N menciona Numeric#fdiv | sem shim; comparar casos reais | N (apenas Numeric) |
| Fixnum#id2name e to_sym | removidos em N | verificar origem numérica; sem conversão automática | N |
| methods, instance_methods | strings → símbolos em N | conferir testes de inclusão e comparações | N |
| Dir.glob | ordenação padrão em 3.0 | conferir seleção do primeiro arquivo | R |

## Validação e limites

    python -m unittest discover -s tests

Rode a suíte local e confira os skips (Ruby para shims; mutagen+ffmpeg para o teste Vorbis). O scanner é um
comando separado, não altera o lançamento. Sem Scripts.rxdata não há resultados
de Fiora. Não há harness RGSS: carregar seções executaria inicializadores do jogo,
e stubs não reproduziriam estado de batalha, gráficos, áudio e ordem dos eventos.
Alternativa: em ambiente isolado, cópia descartável e sem acesso a saves originais,
confirmar compat ativa e registrar stderr da execução real. Verificar no Fiora:

1. Compare o total com as 152 seções informadas. Priorize Atoa CBS, Sprite_Battler
   e Sprite Class e todas as seções PARCIAL. Confirme os tipos nas linhas suspeitas.
2. Abra menus, entre em duas batalhas, alterne alvos, ataques, habilidades, dano,
   animações e vitória/fuga. Compare posições de sprites, textos e retorno do áudio.
3. Verifique logs de uso sem duplicação. Ausência de log não prova ausência de bug:
   método nativo, preload inativo ou ramo não visitado são possibilidades.
4. Antes de editar qualquer fonte, confirme intenção e compare com o runtime original.
   As sugestões manuais são para a fonte mantida pelo autor; nenhum patch edita o jogo.

## Fontes

- P https://github.com/RyanHPC/rpglaunch/commit/3e2d6a572a21c35524952ecd1281208d6b9e2f67
- M https://github.com/mkxp-z/mkxp-z/blob/v2.4.0/meson_options.txt
- B https://github.com/mkxp-z/mkxp-z/blob/v2.4.0/binding/binding-mri.cpp
- N https://docs.ruby-lang.org/en/3.2/NEWS/NEWS-1_9_1.html
- A https://docs.ruby-lang.org/ja/1.8.7/class/Array.html
- C https://docs.ruby-lang.org/ja/1.8.7/method/Array/i/choice.html
- D https://docs.ruby-lang.org/ja/1.8.7/class/Enumerable.html
- I https://docs.ruby-lang.org/ja/1.8.7/method/Object/i/__id__.html
- T https://docs.ruby-lang.org/en/3.2/NEWS/NEWS-2_7_0.html
- R https://github.com/ruby/ruby/blob/v3_0_0/NEWS.md
- U https://docs.ruby-lang.org/en/4.0/NEWS/NEWS-3_1_0_md.html
- X https://docs.ruby-lang.org/en/3.2/NEWS_md.html
- E https://bugs.ruby-lang.org/issues/17391 e https://bugs.ruby-lang.org/issues/19352
- S https://bugs.ruby-lang.org/issues/17039
- Ripper https://docs.ruby-lang.org/en/3.2/Ripper.html

## Complemento — revisao-mkxp a647448

Referências do launcher abaixo relativas à base pré-patches; fontes C++ em
[mkxp-z a8f9d9e](https://github.com/mkxp-z/mkxp-z/tree/a8f9d9ee331034b7778d0f6c3a5603de8b87388f).
Veja [áudio, loops e validação](audio-compat.md). Inspeção não garante o build instalado.

Com 04, `python -m rpglaunch.ruby_scan --rgss-only /copia/Data/Scripts.rxdata`
inventaria Win32API.new com argumentos (DLL, ? para valor não literal), Audio.update,
Movie.play, Kernel.load_module e letras Input:: extras. Ripper preserva linhas e PARCIAL.
Não confundir presença com incompatibilidade: definições do jogo, código inalcançável e
seções retiradas pelo preload ainda aparecem. Não resolve aliases, constantes indiretas,
DLLs dinâmicas nem assinaturas. Sem a opção, mantém o scanner Ruby anterior.

| Tema | Fonte mkxp-z | Launcher e limite seguro |
|---|---|---|
| DLLs Windows | binding/binding-mri.cpp:187–189 e binding/miniffi-binding.cpp:270–281: MiniFFI opcional registra Win32API; não é implementação de user32 etc. | vxace_compat.rb:285–322 filtra biblioteca e função. Não inferir sucesso quando faltam janelas, DLLs ou serviços. |
| GetKeyState, GetAsyncKeyState, GetKeyboardState | binding/input-binding.cpp:577–595: consultas RGSS e estendidas | vxace_compat.rb:255–260 usa Input.pressex? e bit alto; sem equivalência comprovada de toggles, transições ou layout. 03 retorna 0 se destino congelado, como já faz para buffer curto. |
| GetCursorPos, ScreenToClient, GetClientRect | binding/input-binding.cpp:593–596: mouse local | vxace_compat.rb:265–277,306–308: client opt-in, ScreenToClient não transforma coordenadas reais de tela. Retângulo usa Graphics. 03 rejeita também destino congelado. |
| FindWindow/A, GetSystemMetrics, ShowCursor, SetWindowPos | binding/graphics-binding.cpp:421–451 não estabelece contrato de HWND | vxace_compat.rb:261–264,278–289: RGSS Player dá identificador sintético; índices 0/1 só com dimensão disponível. Não fingir cursor global ou reposicionamento. |
| kernel32, winmm | MiniFFI condicional acima | vxace_compat.rb:253–254,158–166,287–315: GetTickCount/timeGetTime monotônicos de 32 bits. GetPrivateProfileString é pista do Linker, não emulação INI. mciSendString não interpretado. |
| gdi32, shell32, advapi32 | Nenhum equivalente confirmado pelo binding MiniFFI | vxace_compat.rb:285–315: sem whitelist para desenho GDI, ShellExecute ou registro; não abrir comandos nem retornar sucesso fictício. |
| Graphics, Bitmap | binding/graphics-binding.cpp:424,440–441 e binding/bitmap-binding.cpp:131–149,936: frame_reset, snap_to_bitmap, resize_screen e blt com opacidade opcional 255 | vxace_compat.rb:60–78,221–227 só trata Zeus reconhecido nesse grupo. Não relaxar aridade, retângulos ou resoluções. |
| Font | binding/font-binding.cpp:271–292; src/display/font.cpp:683,816–817,929,968–974: default_name, default_size, exist?, seleção de nome e variação por RGSS | runners.py:168–169 oferece fontSub. Validar glifos e largura; não substituir fonte para todos. |
| Input.update, press?, mouse_x, letras | binding/input-binding.cpp:54,540–595,624–648: A B C X Y Z L R, não todo alfabeto. Constantes simbólicas no RGSS3, numéricas nas versões anteriores. | vxace_compat.rb:255–271 usa extensões no adaptador. Não converter botão lógico em tecla física arbitrária. |
| RGSS_VERSION, rgss_stop, scripts | binding/binding-mri.cpp:197–205 registra os dois primeiros em RGSS >=3, linha 987 publica $RGSS_SCRIPTS | vxace_compat.rb:206–246 inspeciona seções decodificadas. Não anunciar Ace em XP/VX nem sobrescrever scripts mistos. |
| Caminhos, Marshal, encoding | binding/filesystem-binding.cpp:163–214,286–295: load_data usa porta interna e Marshal ou raw, save_data usa arquivo wb e dump; hook de leitura UTF-8 condicional. | casefix.py:1–24,39–59 cria links para NW.js, não é correção global Ruby. script_pack.py:85–120 tenta UTF-8/CP932 na análise. Não reescrever File/Dir, barras, caixa, nomes ou saves antigos. Compatibilidade de saves não verificada. |
| Filme, Movie.play, Zeus, RGSS Linker, Ruby Extension, XPA | binding/graphics-binding.cpp:344–364,451 registra Graphics.play_movie; não comprova semântica de Movie.play ou MCI. | movies.py:62–105 pode substituir AVI no projeto; não executar para auditar. vxace_compat.rb:136–189,221–246 só remove padrões restritos. Não generalizar para extensões ou DLLs não identificadas. |
| Ruby 3, keywords, strings congeladas | Ruby 3.1.2 local: f({x:1}) com def f(x:) falhou e f(**{x:1}) funcionou; setbyte em string congelada lançou FrozenError. [Mudança de keywords](https://www.ruby-lang.org/en/news/2019/12/12/separation-of-positional-and-keyword-arguments-in-ruby-3-0/). | vxace_compat.rb:7–16,257–277: 03 registra uma vez por função ao recusar escrita. Não duplicar o buffer (o chamador não veria resultado), descongelar textos ou converter hashes globalmente. |

Nenhum teste em mkxp-z com janela, DLL do jogo, save real ou áudio do Fiora.
