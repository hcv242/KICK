# KICK

Sampler de kicks com 9 kicks e 8 transientes embebidos no próprio plugin (não há ficheiros externos para perder).
Feito com o [DPF](https://github.com/DISTRHO/DPF), por isso é leve: um único `.cpp` de invólucro + um header de DSP.
Formatos gerados: **VST3**, VST2, CLAP e LV2.

## Fluxo do sinal

```
Kick ─┬─(T1)─(D1)─► [Amp Env] ─(T2)─(D2)─► [Filtro] ─(T3)─(D3)─► Velocity ─► Output
      │
Transiente entra em T1 / T2 / T3   ("Transient Insert")
Drive tanh actua em D1 / D2 / D3   ("Drive Position")
```

No mesmo ponto, o transiente é somado **antes** do drive, por isso também é saturado.
O envelope de pitch só afecta o kick. O transiente tem o seu próprio `Transient Tune`.

## Oversampling e drive
Todo o processamento (leitura dos samples, envelopes, filtros e drive) corre a **4x** a taxa do projecto
e é decimado com um FIR de 127 coeficientes (Kaiser). Latência: ~15 samples (0,3 ms a 44,1 kHz).

`Drive Type`: Tanh, Diode, Tube, Tape, Fuzz, Screamer, Transformer, Hard Clip, Fold, Rectify.

## Bell (EQ)
Um filtro de pico (RBJ) no fim da cadeia, depois do filtro e do drive: `Bell Freq` (20 Hz–20 kHz),
`Bell Gain` (−24…+12 dB, 0 = desligado) e `Bell Q` (0,3–10). Serve para tirar a "lama" que a distorção cria
(ex.: 250–400 Hz, −6 a −12 dB, Q ≈ 1–2).

## Afinação

Todos os kicks estão em **G**. Medi-os: rondam os 48–49 Hz, ou seja **G1 = nota MIDI 31**
(com C4 = 60; no Ableton aparece como G0, no FL Studio como G2).
Com `Pitch Key Track` ligado, a nota 31 toca o sample original e as outras notas transpõem.
Com ele desligado, o KICK toca sempre em G e **só responde à nota escolhida na caixa ao lado do KEY** (por defeito MIDI 60 = C3 no Live, a nota que um pad do Drum Rack envia).

## Parâmetros

| Grupo | Parâmetro | Intervalo | Notas |
|---|---|---|---|
| Kick | Kick | KICK_00 … KICK_08 | escolhido no momento da nota |
| | Kick Level | −60 … +6 dB | |
| | Tune | ±24 st | |
| | Pitch Key Track | on/off | |
| | Velocity Sens | 0 … 100 % | |
| Transiente | Transient | TRANSIENT_01 … 08 | |
| | Transient Level | −60 … +6 dB | −60 = desligado (por defeito) |
| | Transient Tune | ±24 st | |
| | Transient Insert | Pre Amp Env / Pre Filter / Post Filter | |
| Amp Env | Amp Attack | 0 … 2000 **ms** | knob com curva: mais resolução nos tempos curtos |
| | Amp Decay | 1 … 10000 **ms** | |
| | Amp Attack Curve / Decay Curve | −100 … +100 % | ver "Curvas" |
| Filtro | Filter Mode | Off, Low Pass, Band Pass, High Pass, Notch, Ladder LP, Comb +, Comb −, Formant | |
| | Filter Slope | 12 dB / 24 dB | |
| | Cutoff | 20 … 20000 Hz (logarítmico) | |
| | Resonance | 0 … 100 % | |
| | Drive | 0 … 36 dB | tanh; 0 dB = desligado |
| | Drive Position | Pre Amp Env / Pre Filter / Post Filter | |
| | Filter Key Track | 0 … 100 % | 100 % = o cutoff segue a nota (referência G1) |
| | Filter Env Amount | ±96 st | quanto o envelope move o cutoff |
| Filter Env | Filter Attack / Decay | 0 … 2000 / 1 … 10000 **ms** | |
| | Filter Attack Curve / Decay Curve | ±100 % | |
| Pitch Env | Pitch Attack / Decay | 0 … 2000 / 1 … 5000 **ms** | |
| | Pitch Attack Curve / Decay Curve | ±100 % | |
| | Pitch Env Depth | ±48 **semitons** | |
| Saída | Output | −24 … +12 dB | |

### Curvas
Os envelopes são one-shot: sobem de 0 a 1 no attack e descem de 1 a 0 no decay.
* **0 %**: linear.
* **positivo**: arranque rápido e fim lento (exponencial). No decay, cai depressa e deixa uma cauda.
* **negativo**: arranque lento e fim rápido. No decay, "segura" o corpo e corta no fim (punch).

### Filtros "exóticos"
* **Ladder LP**: estilo transistor ladder, ZDF, com tanh dentro do loop de ressonância. 24 dB = 4 pólos, 12 dB = 2 pólos.
* **Comb + / Comb −**: comb com feedback. O cutoff define a frequência do pente e a ressonância o feedback.
  Em 24 dB o loop fica mais escuro. Experimenta cutoff = 98 ou 196 Hz (múltiplos de G).
* **Formant**: três formantes (vogais A-E-I-O-U). O cutoff (e o envelope) movem a vogal; a ressonância aperta os formantes.

## Presets: 32 slots e Program Change
O KICK tem **32 slots de preset guardados dentro dele** (no device e no plugin). Todos começam com o som por defeito;
guarda o som actual em qualquer slot. Um **Program Change MIDI 0–31 chama o slot 1–32**, por isso um sequenciador
(ou o Pgm de um clip) pode mudar de som. Program Changes acima de 31 são ignorados.

* **Device Max for Live**: módulo **PRESET**, entre o DRIVE e o OUT.
  * o menu de cima lista os 32 presets (`01 Init` … `32 Init`); escolher um carrega-o;
  * **NAME**: o nome com que o próximo SAVE grava (mostra o nome do preset carregado);
  * **SAVE TO**: escolher um preset nesse menu guarda lá o som actual, com o nome do campo NAME;
  * uma linha de estado confirma cada LOADED / SAVED durante um momento.

  Um Program Change carrega o preset e mostra-o no menu. O som muda logo, no thread de MIDI do Max, antes da nota:
  as notas esperam 3 ms dentro do device, e o device declara esses 3 ms ao Live como latência, por isso a
  compensação de atraso mantém o kick no tempo. Os knobs, menus e o nome acompanham uns ms depois. Os presets ficam
  guardados com o Live Set (e nos presets `.adv` do device); o abrir/fechar do ENV não faz parte deles.
  Os Program Changes não chegam ao plugin dentro do device (é o device que muda os seus controlos).
* **Plugin VST3**: os slots são os programas do plugin (`Slot 01` … `Slot 32`, parâmetro `Current Program`).
  Para guardar: escolhe o slot em `Save Slot` (1–32) e liga `Save Preset` (volta sozinho a off). Os slots gravados
  ficam no estado do plugin, ou seja, com o projecto. O Program Change MIDI chega ao plugin pelo mapeamento MIDI do
  VST3 (acrescentado ao DPF por `tools/patch_dpf.py`); depende de o host o usar.
  Nota: ligar os programas mudou os IDs VST3 dos parâmetros (+1), por isso automação gravada no plugin VST3 sozinho
  em sets antigos perde a ligação (o device não é afectado: endereça os parâmetros pelo nome).

Os presets normais do host continuam a funcionar: no VST3 o formato é `.vstpreset`.

## Nomes dos parâmetros
O `vst~` do Max ignora, sem dar erro, nomes de parâmetros com mais de 12 caracteres. Por isso os nomes no plugin
são curtos (`Trans Level`, `Filter Env`, `Pit A Curve`…) e o device traduz a partir dos nomes do Live.
`python3 tools/check_param_names.py` confirma que todos os nomes enviados pelo device existem no plugin.

## Compilar

Pré-requisitos: `make`, um compilador C++17, `git` e `python3`.

```
make          # descarrega o DPF, aplica o patch e compila tudo para bin/
make test     # gera WAVs de teste em build/renders (sem precisar de DAW)
```

* **Linux**: `sudo apt install build-essential git python3`, depois `make`.
  Copia `bin/KICK.vst3` para `~/.vst3/`.
* **macOS**: instala as Xcode Command Line Tools (`xcode-select --install`), depois `make`.
  Copia `bin/KICK.vst3` para `~/Library/Audio/Plug-Ins/VST3/`.
* **Windows**: instala o [MSYS2](https://www.msys2.org/), abre o terminal **MINGW64** e corre
  `pacman -S make git mingw-w64-x86_64-gcc mingw-w64-x86_64-python`, depois `make`.
  Copia `bin/KICK.vst3` para `C:\Program Files\Common Files\VST3\`.

**Sem instalar nada:** se puseres esta pasta num repositório do GitHub, o workflow em `.github/workflows/build.yml`
compila automaticamente para Windows, macOS (Intel + Apple Silicon) e Linux.
Os ficheiros aparecem no separador *Actions*, em *Artifacts*.
No macOS, um plugin descarregado assim pode precisar de `xattr -dr com.apple.quarantine ~/Library/Audio/Plug-Ins/VST3/KICK.vst3`.

## Trocar ou adicionar samples
Põe os WAVs em `samples/` com os nomes `KICK_*.wav` e `TRANSIENT_*.wav` e corre `make`.
O header `plugins/KICK/EmbeddedSamples.hpp` é gerado de novo. Os samples são reamostrados para a taxa do projecto em tempo real, por isso podes usar qualquer sample rate.

## Ficheiros
* `plugins/KICK/KickDSP.hpp`: todo o áudio (envelopes, filtros, drive, voices). Não depende do DPF.
* `plugins/KICK/KickPlugin.cpp`: invólucro DPF (parâmetros, MIDI, programas e estado).
* `plugins/KICK/KickPresets.hpp`: os 32 slots de preset (guardar, chamar, gravar no estado do plugin).
* `tools/patch_dpf.py`: pequeno patch ao DPF que dá curva logarítmica/exponencial aos knobs (o DPF não o faz em VST3).
* `tools/wav2header.py`: converte os WAVs num header C++.
* `tools/render_test.cpp`: renderização offline para testes.

O VST3 passou os 47 testes do validador oficial da Steinberg (Linux).
