# Áudio e extensões RGSS — revisão de compatibilidade

## Adendo FMOD avulso (base 4b53fe3)

O caminho adicional usa limites de módulos de nível superior da AST MRI,
não o título da seção. Reconhece FModEx com LoadLibrary literal, fmodex.dll
e System_Create; considera FMod e Audio.bgm_play associados no mesmo pack.
Substitui os trechos em memória por espaços mantendo linhas; preserva classes
irmãs independentes. Não habilita DLL nem implementa a API FMOD. Não garante
loops, posição, threads ou extensões de Game_System. Dependências residuais,
guardas globais, construção dinâmica, sintaxe antiga ou AST ausente podem impedir
a troca. A identificação interna é heurística, não prova semântica. Linker segue
a política atômica anterior. Consulte o log por índice antes de atribuir a causa.

Referências de variantes: https://pastebin.com/ichhXdG0 e
https://gameface101.forumotion.com/t487-fmod-rmxp . Não são o pack do jogo.

Base [revisao-mkxp a647448](https://github.com/RyanHPC/rpglaunch/tree/a647448781347c8376771ba64ef5bfe339427f3f). As referências a linhas do preload na matriz inicial citam essa base histórica, não o HEAD atual. Caminhos C++ e JSON são relativos à árvore [mkxp-z a8f9d9e](https://github.com/mkxp-z/mkxp-z/tree/a8f9d9ee331034b7778d0f6c3a5603de8b87388f). Inspeção de fonte, não teste do binário do usuário. Nenhum arquivo do Fiora foi disponibilizado.

## Decisão e limites

Preservar o áudio nativo. A tabela removida é uma regra do wrapper, não uma prova de que a faixa perdeu todo loop. Os streams de BGM e BGS já são repetidos. Pode faltar só a volta ao trecho correto. Não interceptar cada play, não agendar stop/play em Ruby e não oferecer uma opção de reprodução fictícia. Um aviso na remoção e uma auditoria offline não interferem em fades, pausas, posição ou saves. Não há restauração automática de pontos nesta entrega.

- [Channel.setLoopPoints no binding Ex 4.x](https://github.com/jerome-jouvie/NativeFmodEx/blob/master/src-java-fmodex/org/jouvieje/fmodex/Channel.java) recebe início, tipo inicial, fim e tipo final. [FMOD_TIMEUNIT](https://github.com/jerome-jouvie/NativeFmodEx/blob/master/src-java-fmodex/org/jouvieje/fmodex/defines/FMOD_TIMEUNIT.java): MS=1, PCM=2 e PCMBYTES=4. A [declaração C reproduzida no binding Go Ex](https://github.com/runningwild/fmod/blob/master/ex/channel.go) usa unsigned int para os pontos. Nenhuma dessas assinaturas define o tratamento de -1 pelo wrapper. A [referência Studio 1.03](https://bobthenameless.github.io/fmod-studio-docs/generated/FMOD_Channel_SetLoopPoints.html) descreve fim inclusivo; não é evidência da convenção do script ou DLL Ex do jogo.
- Dados informados, não medidos: titlescreen_LN [7997,-1] e FFRE_Extended [24504,152502]. Confirmar no #1 a atribuição, busca por nome, chamadas, flags, ajuste de fim, cálculo de duração e ramificação de -1. Se o código delegar à DLL sem informar a unidade, o script sozinho pode não bastar. Não deduzir tempo pela ordem de grandeza nem transferir um fim para um campo de comprimento.
- [Vorbis](https://github.com/mkxp-z/mkxp-z/blob/a8f9d9ee331034b7778d0f6c3a5603de8b87388f/src/audio/vorbissource.cpp#L112-L145) linhas 95–145, 159–175, 240–258: até dois canais, em stream com repetição. strcmp exato, valores via strtol decimal, início e comprimento não nulos. Fim exclusivo = início + comprimento em frames PCM; ao chegar a ele descarta excesso e usa ov_pcm_seek. LOOPEND sozinho, LOOPSTART=0 e nomes em minúsculas não ativam esse par. Não é regra universal de Vorbis. SDL Sound volta ao início (src/audio/sdlsoundsource.cpp:128–163); MIDI reconhece CC 111 (src/audio/midisource.cpp:62,652–674,781–782). Não encontrei outro setter Ruby de loop nos bindings de áudio examinados.

## Procedimento somente leitura

Na raiz do launcher com os patches 01, 02 e 04; Python 3.11 e Ruby com Ripper, mais Mutagen para a auditoria (Debian: python3-mutagen). Use caminhos para uma cópia, fora da pasta de instalação do launcher. Salve relatórios fora do jogo.

    python -m rpglaunch.ruby_scan --rgss-only /copia/Data/Scripts.rxdata
    python -m rpglaunch.loop_audit /copia/Audio --scripts /copia/Data/Scripts.rxdata > /tmp/loops.jsonl
    python -m rpglaunch.loop_audit /copia/Audio --expected /tmp/esperados.json

`--scripts` usa script_pack.py:85–120 (Marshal restrito e zlib) e mostra linhas candidatas, não o corpo completo; comentários também aparecem. No preload, após aprovação do fallback e antes de esvaziar, 01 procura atribuições textuais de LOOP_TABLE ou Audio::LOOP_TABLE a hash com chaves simples entre aspas e pares decimais de até 12 dígitos com sinal negativo opcional. Exemplo de forma suportada: `LOOP_TABLE = { 'nome' => [10, -1] }`. Preserva grafia e números crus. Não executa o texto nem modifica a tabela original em disco. Deduplica entradas idênticas por processo. É heurístico: heredocs ou strings multilinha podem simular código; índices atribuídos separadamente, escapes, interpolação, expressões e construções dinâmicas precisam de inspeção. O log informa descarte, não execução ou perda audível. O opt-out e a recusa por script misto permanecem.

`--expected` é configuração **só de comparação**, não do player. Exemplo fictício de JSON: `{"BGM/synthetic.ogg":[22050,44100]}`. Chave = caminho relativo exato a Audio, com extensão; valores = início e comprimento em frames positivos já verificados. Nunca copiar a dupla FMOD sem confirmar a unidade e a semântica. JSONL traz grafia original, taxa, canais, duração estimada em frames e, para par plausível com expectativa, matches. Critérios mais estritos que strtol: rejeita duplicatas exatas, números não canônicos e pontos fora da duração estimada. Não valida decodificação integral, streams encadeados, RTP, recursos empacotados, seleção entre homônimos ou o arquivo efetivamente tocado. Varre .ogg e .oga soltos sem seguir links internos. Verifique cada status, inclusive erros; código de saída zero não significa compatibilidade.

### Como ouvir

1. Preserve originais e saves. Use cópia descartável, mesma versão, volume e pitch. Registre no log se o fallback foi realmente selecionado e se o arquivo foi remapeado para WAV. A opção preexistente de filmes pode escrever arquivos: desative movies.normalize se aplicável. Não habilite casefix para este teste.
2. Compare com o original Windows no mesmo estado, se disponível. No título deixe tocar sem entrada por duas voltas. Marque a introdução e o primeiro compasso recorrente de titlescreen_LN. Compare onde volta e se a introdução reaparece, há clique, silêncio ou corte. Não trate 7997 como milissegundos nem -1 como EOF sem evidência.
3. No trecho que realmente toca FFRE_Extended, evite transições de cena, ME ou fades. Marque no original o último e o primeiro tempo de duas voltas. Confira se há cauda extra, reinício desde zero ou batida cortada. Com tags confirmadas e velocidade normal, compare início/taxa e (início+comprimento)/taxa em segundos, duração de cada repetição = comprimento/taxa. Isso descreve o Ogg, não os números do wrapper. Teste retomada após batalha à parte. Sem referência, a escuta detecta falhas mas não prova equivalência.

## Matriz de áudio

| Tema | mkxp-z: fonte e alcance | Launcher na base e decisão |
|---|---|---|
| Ogg, Opus, MP3, WMA, FLAC, WAV | src/audio/alstream.cpp:202–235 envia OggS a Vorbis, não presume Opus. MThd tenta MIDI; demais vão a SDL Sound. Não confirmei a lista de decoders compilados nem o suporte do FMOD de cada jogo. | audio.py:11–13,36–82,181–198 considera MP3/MP3, WAV PCM u8/s16 e Ogg Vorbis usuais para mkxp; WMA, FLAC e discrepâncias podem pedir cache WAV quando reconhecidos. Não forçar conversão: WAV não reproduz automaticamente os comentários Vorbis. |
| MID/MIDI, SF2 | src/audio/alstream.cpp:217–228, mkxp.json:504–517: FluidSynth condicional, SoundFont, chorus e reverb. | audio.py:167–171 pula conversão; runners.py:173–175 configura midiSoundFont se disponível. Conferir banco e disponibilidade na máquina. |
| XM, IT, S3M, MOD | Rota genérica acima, sem garantia por extensão. | trackers.py:8–38 e audio.py:150–179: renderização opcional, ffmpeg/openmpt123/xmp; WAV perde loop interno. Preferir native se o build já funciona. |
| Caminho, caixa e extensão | src/filesystem/filesystem.cpp:561–592,614–652: procura nome inteiro ou prefixo seguido de ponto; normaliza caixa com cache ativo. | audio.py:143–149,204–211 evita colisões e mapeia com e sem extensão; audio_map.rb:3–17 ajusta barras e caixa nos aliases e encaminha argumentos. Não adivinhar entre homônimos. |
| BGM/BGS, posição, mesmo arquivo | src/audio/audio.cpp:41–42,72–80: streams separados; uso simultâneo do mesmo arquivo não testado. binding/audio-binding.cpp:27–49,90–120,145–147,202–217: quarto argumento pos, bgm_pos e bgs_pos. Segundos: src/audio/alstream.cpp:176–181,303,371. | vxace_compat.rb:80–93,121–189,228–246 preserva ponte de posição. Pos não é ponto de repetição. Sem novo wrapper. |
| Volume, pitch, ME, fade, SE | src/audio/audiostream.cpp:76–105 limita volume 0–100 e pitch 50–150 nesse caminho. binding/audio-binding.cpp:145–163,202–217 expõe play/stop/fade BGM, BGS e ME, play/stop SE; sem Audio.update nesse registro. src/audio/soundemitter.cpp:93–100,134–160 usa pool e prioridade. | audio_map.rb:8–14 não reajusta parâmetros. Não simular Audio.update, mixer FMOD, efeitos extras ou canais ilimitados. 04 alerta sobre update, inclusive em seções possivelmente removidas. |

## FMOD Ex 1.5 (Hiretsukan) com `File.open` de leitura

A trava de seção mista (`mixed?`) aceita `File.open(arg, "r")` e `"rb"` com modo literal somente leitura,
usado por esse script para ler `Audio/BGM/Looptimes.txt`. Modos de escrita, `File.open` sem modo literal,
`File.write` e `File.delete` continuam recusados. Quando uma biblioteca FMOD é recusada, o log traz
`FMOD não substituído: seção mista (...)` com o trecho que causou a recusa.
Caso real: Final Fantasy Friendship v0.2 (RMXP), script #0 "FModEx Library", consumidores `FMod.bgm_position`
em Game_System e Scene_Map (cobertos por `FMod positions`).
