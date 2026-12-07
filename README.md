# BSL v2 — Adaptive Bit Relationship Research

**Exploratory research note and reproducibility prototype · December 2026**

## Abstract

While investigating recursive lossless compression (compressing a representation of compressed data), we asked whether interpreting the same binary stream through different mathematical relationships could improve compression. This small experiment studies adaptive selection of reversible block transformations before Zstandard. PCM audio yielded the strongest improvements over general-purpose baselines, but the specialized FLAC reference performed better on both original audio samples. The study does not claim a novel codec, a universal compression breakthrough, or independent rules for individual bits.

## Research question

Can reversible bit-plane, word-level and inter-element transformations expose structure that a general-purpose compressor misses, without sacrificing exact byte reconstruction? The longer-term hypothesis of finer-grained bit dependencies is outside the implemented experiment.

## Method

The prototype uses 65,536-byte blocks and 24 candidate transforms: identity, bit-plane transposition, byte shuffle, XOR differences, modular integer differences, XOR plus bit planes, delta plus shuffle, and a 4,096-byte page shuffle. Word widths are 1, 2, 4 or 8 bytes where applicable. Each candidate is encoded with Zstandard level 3; the smallest payload is selected, with raw fallback. The format includes a 44-byte header (magic, original length, SHA-256), plus five bytes per block (mode and payload length). These bytes are included in BSL sizes. All transforms are reversed exactly. Baselines: whole-file Zstandard levels 3 and 9, XZ/LZMA2 preset 6, and an equivalent identity-only block container. Timings are single observations, not statistically robust performance benchmarks.

## Historical benchmark — eight real files

All sizes are bytes. Bold claims of universal superiority are not supported.

| Sample | Original | Zstd 3 | Zstd 9 | XZ-6 | Block Zstd 3 | BSL v2 |
|---|---:|---:|---:|---:|---:|---:|
| SQLite PROJ | 9,359,360 | 1,609,422 | 1,421,873 | 1,040,576 | 1,777,821 | 1,653,249 |
| CSV Diamonds | 2,772,143 | 681,852 | 564,771 | 445,188 | 691,905 | 691,905 |
| WAV Sax | 1,536,044 | 1,410,738 | 1,414,515 | 1,292,972 | 1,421,257 | 920,279 |
| WAV Recording | 639,020 | 401,569 | 388,364 | 196,272 | 424,863 | 163,630 |
| PNG Astronaut | 791,555 | 442,019 | 432,407 | 410,112 | 437,675 | 424,805 |
| ELF Bash | 1,298,416 | 649,683 | 614,392 | 523,196 | 670,105 | 657,450 |
| Python pandas | 447,104 | 106,087 | 93,543 | 83,908 | 117,350 | 117,350 |
| PDF UFRJ | 438,407 | 352,676 | 348,338 | 346,408 | 355,164 | 355,164 |
| **Total** | **17,282,049** | **5,654,046** | **5,278,203** | **4,338,632** | **5,896,140** | **4,983,832** |

BSL produced 11.85% fewer bytes than whole-file Zstd 3 and 15.47% fewer than the matched block baseline in aggregate, but 14.87% more than XZ-6. All 40 general-purpose codec/sample combinations were verified by byte comparison. The SQLite reconstruction additionally passed `PRAGMA quick_check` and a query of `projected_crs` (10,201 rows).

### PCM audio observations

| Sample | BSL v2 | FLAC -8 | BSL reduction vs Zstd 3 |
|---|---:|---:|---:|
| Saxophone | 920,279 | 645,287 | 34.77% |
| Stereo recording | 163,630 | 87,348 | 59.25% |

FLAC verification concerned decoded PCM samples, not exact reconstruction of every original WAV container byte. This is therefore a useful but not strictly identical objective. All 24 saxophone blocks selected 16-bit delta plus shuffle; six of ten recording blocks selected the same transform. This supports further investigation of sample-aware representations, not a claim that BSL outperforms specialized audio codecs.

### Additional exploratory audio checks

Two additional WAV assets from Gradio were tested separately using the same unchanged compression logic. They are not an independent, representative audio corpus and no FLAC comparison was run in this follow-up.

| Sample | Original | Zstd 3 | XZ-6 | BSL v2 | Reduction vs Zstd 3 |
|---|---:|---:|---:|---:|---:|
| audio_sample.wav | 16,136 | 13,982 | 13,324 | 13,527 | 3.25% |
| cantina.wav | 132,344 | 109,616 | 101,168 | 94,477 | 13.81% |

## Interpretation and limitations

- Existing work on predictive coding, bitshuffle, grammar compression and Zstandard motivates this study. No priority or novelty claim is made.
- The experiment selects one transform per block, not one custom rule per bit.
- The eight-file corpus is small and opportunistically selected; audio results do not generalize to compressed music, arbitrary games or random data.
- BSL includes its own length and SHA-256 header; plain baseline formats have different integrity metadata. The identity-only block comparison is matched more closely.
- Search is slower than direct Zstandard, and the implementation reads entire files into memory. Decoder output is capped at 128 MiB by default; the prototype is for trusted local inputs only, not a security-audited codec.
- The original experiment did not record full hardware and dependency versions. Historical raw results are retained with local paths sanitized and the FLAC validation scope clarified. Source samples are not redistributed; SHA-256 hashes identify the exact inputs when available.

## Reproduce

Requires Python 3, NumPy and a system `libzstd` shared library (for example, `libzstd1` on Debian/Ubuntu). Linux is the reference platform. On Windows, a compatible Zstandard DLL must be discoverable; WSL is recommended for reproduction.

```bash
python -m pip install -r requirements.txt
python -m unittest -v
python bsl_v2.py encode input.wav output.bsl
python bsl_v2.py decode output.bsl restored.wav
python bsl_v2.py benchmark input.wav sample.db --output benchmark.json
```

The benchmark checks every decoded file byte for byte. It does not reproduce FLAC comparisons automatically. `results.json` preserves historical benchmark measurements; `audio_extra.json` records the additional audio checks. The included tests cover transform inversion, round trips, corruption and unknown mode rejection. The research packaging adds a CLI and explicit rejection of invalid mode identifiers without changing the compression selection algorithm.

## Future work

Evaluate larger held-out corpora, compare equal integrity guarantees, repeat timing measurements, test sample-aligned channel prediction and quantify decoder resource requirements. Improvements should be accepted only if complete encoded size and exact reconstruction are measured.

## Related work

- [Bitshuffle](https://github.com/kiyo-masui/bitshuffle)
- [Zstandard](https://github.com/facebook/zstd)
- [FLAC format (Xiph.org)](https://xiph.org/flac/format.html)
- [XZ Utils](https://tukaani.org/xz/)

## Status

Research prototype, not a production release or peer-reviewed paper. No software license has been selected yet.

Follow-up runtime: Python 3.13.5, NumPy 2.3.5, libzstd 1.5.7, Linux x86_64.

## Audio research update — experiments 003–004

The original BSL v2 implementation and benchmark remain available unchanged. Two specialized PCM16 WAV research variants are now included:

- [BSA2 — adaptive sample/channel prediction](bsl_audio.py)
- [BSA3 — fixed-point recurrence and periodic prediction](bsl_audio_final.py)
- [Research note, mathematical references, and limitations](AUDIO_RESEARCH.md)
- [Six-file benchmark measurements](audio_study_results.json)
- [Reproduction script](benchmark_audio.py)

On the six real audio files, BSA3 achieved 1,214,697 bytes versus 1,350,153 for BSA2, 1,746,068 for BSL v2, and 1,151,301 for FLAC -8. Every WAV was reconstructed byte-for-byte. The specialized FLAC baseline remained smaller on every sample. These are exploratory results on a small reused corpus, not a claim of codec superiority.

## BSL3 research update

A separate [BSL3 streaming prototype](bsl3.py) now evaluates 1 MiB macroblocks, higher-order modular differences and optional nested BSL2 blocks. See [the experimental report](BSL3_RESEARCH.md), [benchmark runner](bench_bsl3.py), and [unit tests](test_bsl3.py). Original BSL2 and audio formats are unchanged. The new format remains experimental; it is not a universal compression breakthrough.
