# Audio and loop points

## Inspect before changing settings

`./rpgrimoire audio-check /path/to/game` checks loose audio without launching or converting. Use `--runner mkxpz` to inspect the RGSS path. `./rpgrimoire diagnose /path/to/game` also reports script and resource clues. `ffprobe` can identify a codec but does not establish end-to-end playback in the selected runtime.

| Symptom | What to check |
| --- | --- |
| WAV is silent | A WAV container can hold ADPCM rather than PCM. Check codec and channel count. |
| MIDI is silent | Check the runtime's MIDI support and a readable SF2 in `soundfont`. Check sandbox access for Flatpak. |
| Trackers loop incorrectly | For mkxp-z, rendered WAV repeats from the beginning. Compare `audio.trackers` set to `native` with `auto`. External renderers include FFmpeg, openmpt123 and xmp. |
| OpenAL reports device errors | Check the output device and PipeWire before changing file formats. |
| One sound is missing | Check RTP, extracted name encoding, path case and duplicate basenames before forcing conversion. |

## Session preparation

`audio.convert` enables preparation of eligible files. `audio.force` lists specific relative paths. Prefer a [per-game override](OPTIONS.md). Compatible replacements are cached under `~/.cache/rpgrimoire/audio` by default. Preparation can expose them through a temporary session view or mkxp-z mapping. `audio.force` entries ignore case and path separators; an entry that matches no file is reported. Scratch folders from a killed launch are swept at the next launch. If `soundfont` points to a missing or non-`.sf2` file, `audio-check` and `doctor` say so and the automatic lookup is used when `audio.auto_soundfont` is on. Ambiguous aliases are preserved rather than guessed. Protected media and MIDI are not converted. Wine codec support depends on the prefix.

## FMOD and Vorbis

The [RGSS preload](ruby-compat.md) can replace recognized FMOD wrappers with native Audio. It does not implement the FMOD API. Discarded `LOOP_TABLE` entries are diagnostic clues, not confirmed Vorbis tags. Check whether the source uses milliseconds, PCM frames or an end point instead of a length. Do not copy sentinel values into tags.

For a read-only audit use `python3 -m rpgrimoire.loop_audit /path/to/Audio` with optional Python mutagen. Add `--expected expected.json` to compare a JSON mapping of relative paths to positive `[start, length]` frame counts. `--scripts` accepts a loose script pack for textual clues.

The [auditor](../src/rpgrimoire/loop_audit.py) checks exactly one uppercase `LOOPSTART` and `LOOPLENGTH`, decimal values, positive counts, mono/stereo and estimated duration. A plausible pair is not proof of seamless playback. Compare the intro, repeat boundary and transitions separately when evaluating a title.
