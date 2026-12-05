# Audio research: experiments 003–004

This independent research branch extends BSL v2 to reversible PCM16 WAV compression. The general-purpose prototype remains unchanged. BSA2 and BSA3 are experimental formats, not production codecs.

## Mathematical foundation

The study draws on *Fundamentos de Matemática Elementar*, vol. 3 (Trigonometria), pp. 145–146, Hygino H. Domingues, “Fourier, o Som e a Trigonometria”; vol. 4 (Sequências, matrizes, determinantes, sistemas), chapter I, recurrence relations; and vol. 11 (Estatística descritiva), dispersion measures. These textbook sections motivate periodicity, discrete recurrence and residual analysis; they do not prescribe a compression algorithm. Real recordings are not necessarily periodic, and an approximate Fourier representation alone cannot preserve arbitrary samples exactly. No textbook PDFs are redistributed.

BSA2 separates PCM channels and chooses independent or left/difference stereo representations; evaluates finite differences through order four, ZigZag mapping, bit/byte shuffling, Zstandard and Rice codes. BSA3 adds fitted linear recurrences (orders 2, 4, 8, 12, 16) and autocorrelation-derived lag candidates. FFT autocorrelation and least squares are encoder-side search tools only. Coefficients are quantized to signed 16-bit integers with a 12-bit fractional shift. A prediction is floor(sum(c[j] * x[i-lag[j]]) / 4096), with missing history zero-filled. The residual is computed modulo 65536; decoding adds the identical integer prediction and restores the signed 16-bit sample. Each candidate is compared including its metadata. The encoder also compares the complete BSA2 representation as a fallback. Blocks contain up to 4096 frames per channel.

The format retains all bytes before and after the first data chunk, not merely decoded samples. SHA-256 and original length are stored; experiments additionally compare every output byte. SHA-256 is a practical integrity check, not mathematical proof of equality.

## Results

Six installed real audio assets, no synthetic data in the benchmark. Values are complete encoded sizes in bytes.

| Sample | Original | BSL v2 | BSA2 | BSA3 | FLAC -8 |
|---|---:|---:|---:|---:|---:|
| audio_sample | 16,136 | 13,527 | 12,367 | 11,912 | 11,876 |
| cantina | 132,344 | 94,477 | 84,406 | 83,293 | 80,862 |
| recording1 | 639,020 | 163,630 | 100,803 | 82,052 | 79,220 |
| sax | 1,536,044 | 920,279 | 708,500 | 661,630 | 637,159 |
| test_audio | 47,148 | 40,106 | 36,050 | 35,992 | 35,347 |
| pyannote sample | 960,104 | 514,049 | 408,027 | 339,818 | 306,837 |
| **Total** | **3,330,796** | **1,746,068** | **1,350,153** | **1,214,697** | **1,151,301** |

BSA3 is 30.43% smaller than BSL v2 and 10.03% smaller than BSA2 in aggregate, but 5.51% larger than FLAC. All six BSA3 files reconstructed byte-for-byte. FLAC was run with -8 --no-padding --keep-foreign-metadata, decoded with --keep-foreign-metadata; all six WAV files matched byte-for-byte in this experiment. This is distinct from the earlier PCM-only FLAC checks. The file-level size comparison includes BSA headers and SHA-256; FLAC uses different integrity mechanisms. The corpus was reused for development; no generalization, novelty, or statistical significance is claimed.

## Reproduction

Install the root requirements and libzstd. From the repository root:

    python bsl_audio.py encode input.wav out.bsa2
    python bsl_audio.py decode out.bsa2 restored.wav
    python bsl_audio_final.py encode input.wav out.bsa3
    python bsl_audio_final.py decode out.bsa3 restored-final.wav

BSA3 decoder also accepts BSA2. The benchmark accepts your own WAV paths; original assets are identified by source path and SHA-256 in audio_study_results.json but are not redistributed.

## Limitations and next steps

PCM16 RIFF WAV only, one or two channels; no production security audit; decoder has a 128 MiB output limit; whole-file buffering and Python loops; only six real assets, single timing measurements. The BSA3 search is slower than FLAC and BSA2. A lower residual variance is a heuristic, not necessarily a smaller encoded payload. Future work: held-out corpus, partitioned Rice/ANS, adaptive frame lengths, integer lifting and faster native implementation. These are proposals, not tested outcomes.

## References

- IETF, [RFC 9639: Free Lossless Audio Codec](https://www.rfc-editor.org/rfc/rfc9639.html), 2024. Integer prediction and Rice residual coding are established techniques.
- Julius O. Smith III, [Spectral Audio Signal Processing](https://www.dsprelated.com/freebooks/sasp/).
- David J. C. MacKay, [Information Theory, Inference, and Learning Algorithms](https://www.inference.org.uk/mackay/itila/book.html).
- Jeff Erickson, [Algorithms](https://jeffe.cs.illinois.edu/teaching/algorithms/).

Research record, December 2026. No software license has been selected.
