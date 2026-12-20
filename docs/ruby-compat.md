# Ruby legado no RPGLaunch

Proposta para revisao-mkxp, base 3e2d6a572a21c35524952ecd1281208d6b9e2f67.
Não executada nem exaustiva. Evidência documental não valida um binário ou jogo.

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
| Array#choice | 1.8.7 e 1.9.0 → 1.9.1 | shim sample sem argumentos; vazio nil | C, N |
| File.exists?, Dir.exists? | File depreciado 2.1; Dir citado em 1.9.1; removidos 3.2 | shim para exist? | X, E, N |
| Array/Hash#indexes, indices | 1.8 → remoção registrada 1.9.1 | revisar seleção por índice/chave; testar intervalos e defaults antes de usar values_at | A, N |
| Object#id | 1.8.7 obsoleto; remoção NV | object_id só para identidade Ruby; pode ser ID de jogo | I |
| Object#type, Kernel#to_a | depreciação em N; remoção NV | conferir class ou encapsular explicitamente; não mexer em Object | N |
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

Verifique skips e compare com a base. Não houve execução aqui. O scanner é um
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
