# BSL3 — multiscale streaming experiment

BSL3 is a separate experimental format. BSL2, BSA2 and BSA3 are unchanged.
The implementation uses 1 MiB macroblocks, 30 reversible transforms (24 BSL2 modes and six second/third modular differences with byte shuffle), an 8 KiB central aligned sample for shortlisting, four full-block candidates including identity, and an optional nested BSL2-compatible representation. It chooses the smaller actual payload, or raw bytes. The macro-only setting skips nested search. Zstandard level 3 is the default. The shortlist is heuristic, not guaranteed optimal. Short blocks at most 8 KiB evaluate all modes.

For a word width w, differences are taken in the ring Z/(2^(8w))Z. One difference keeps x[0] and encodes x[i]-x[i-1]; prefix addition in the same ring is its exact inverse. Repeating this transform and the inverse twice or three times preserves all words including wraparound. Byte shuffle is a permutation and incomplete trailing words remain unchanged. Higher differences expose low-degree polynomial structure; they do not compress arbitrary data by themselves.

Format: BSL3 magic + uint64 little-endian original size, followed by records of uint8 mode and uint32 little-endian payload size. Original macroblock sizes are implicit. Modes 0–29 are transforms followed by Zstandard; 254 is a complete BSL2 container; 255 is raw. Final 32 bytes are SHA-256 of original data. All framing is counted. The file CLI uses a temporary file and publishes by hard link only after successful integrity verification; output must not exist. This assumes a regular input file with stable size and a filesystem supporting hard links. Streaming decode has a configurable 1 TiB default output limit; the convenience bytes API still buffers output. Not security audited: use trusted local data, set an appropriate output limit and do not treat SHA-256 as authentication.

## Benchmarks

Python 3.13.5, NumPy 2.3.5, Linux x86_64. Three sequential repetitions per method/sample, byte comparisons on every repetition. Encoding times are sums of per-file medians, with in-memory inputs; file I/O is excluded. Baselines use different integrity metadata. First group contains six familiar asset categories; PROJ database differs in version from the historical BSL2 report. Second group was run after freezing the implementation, without tuning; cantina is a familiar audio sample. It is not an independently curated or standardized corpus.

| Sample | Original B | Zstd3 B | Zstd9 B | XZ6 B | BSL2 B | BSL3 macro B | BSL3 B |
|---|---:|---:|---:|---:|---:|---:|---:|
| proj.db | 9261056 | 1622195 | 1425450 | 1040964 | 1662938 | 1614573 | 1544705 |
| diamonds.csv | 2772143 | 681852 | 564771 | 445188 | 691905 | 679022 | 679022 |
| astronaut.png | 791555 | 442019 | 432407 | 410112 | 424805 | 431214 | 424854 |
| bash | 1298416 | 649683 | 614392 | 523196 | 657450 | 656050 | 648680 |
| sax.wav | 1536044 | 1410738 | 1414515 | 1292972 | 920279 | 830863 | 830863 |
| recording1.wav | 639020 | 401569 | 388364 | 196272 | 163630 | 156590 | 156590 |
| lfw_subset.npy | 1000080 | 386048 | 354531 | 255376 | 430598 | 386097 | 386097 |
| hubble_deep_field.jpg | 527940 | 517750 | 517538 | 517376 | 517738 | 517799 | 517787 |
| txhousing.csv | 523993 | 150089 | 135999 | 106788 | 144929 | 150138 | 144978 |
| fortran-sf8-15x10x22.dat | 26408 | 3555 | 5627 | 5004 | 1873 | 1873 | 1873 |
| cantina.wav | 132344 | 109616 | 109494 | 101168 | 94477 | 94830 | 94646 |
| Total real |  | 6375114 | 5963088 | 4894416 | 5710622 | 5519049 | 5430095 |

First six: BSL2 2.280019 s; BSL3 1.032441 s; macro-only 0.333003 s. Last five: BSL2 0.310346 s; BSL3 0.175409 s; macro-only 0.069008 s. Aggregate BSL3 saves 4.91% versus BSL2, but is 10.95% larger than XZ6 and slower than whole-file Zstd. On the second group alone Zstd9 and XZ6 win in aggregate. Some files regress slightly due to framing or shortlisting. The result does not support universal superiority.

Two synthetic controls (1 MiB each): quadratic sequence x[i]=i*i+3*i+1, little-endian uint64, BSL2 4724 B, BSL3 100 B, Zstd3 389566 B. NumPy default_rng(20261207).bytes(1048576) noise: BSL2 1048700 B, BSL3 1048625 B, Zstd3 1048609 B. The quadratic case deliberately matches a transform family; not evidence of real-data generalization. No impossible universal compression claim.

Eight unit tests passed, covering transform inversion, boundaries, wraparound, polynomial input, nested compatibility, corruption/limits, inconsistent input sizes and short reads. Compileall passed. 195 round trips for five methods on 13 inputs, plus 33 XZ6 round trips on 11 real inputs. One separate CLI streaming round trip of 130 MiB of zeros succeeded using macro-only: 7194 bytes encoded, 3.60 s encode and 0.82 s decode, process peak RSS 117580 and 99212 KiB respectively, matching SHA-256 and byte comparison. These are one-host observations; sparse/repetitive data is not a general performance benchmark.

## Reproduction

Install the existing BSL2 dependencies (NumPy and libzstd). Run:
    python -m unittest test_bsl3 -v
    python bsl3.py encode input.bin output.bsl3
    python bsl3.py decode output.bsl3 restored.bin
    python bsl3.py encode input.bin fast.bsl3 --macro-only
    python bench_bsl3.py input.bin other.bin --output results-local.json

Sources: installed pyproj PROJ database, plotnine diamonds and txhousing datasets, scikit-image astronaut/lfw_subset/hubble_deep_field assets, /bin/bash, Gradio sax/recording1/cantina assets, SciPy Fortran test data. No sample bytes redistributed. Exact SHA-256 identities below.

| Name | SHA-256 |
|---|---|
| proj.db | a25d85a2ebfc4584eba65186b7c41743b084ce5d391941cbb41c805947b77109 |
| diamonds.csv | 9574730b03aba241d899c4a97511c5061b19358fab89510774fb6c24168345c4 |
| astronaut.png | 88431cd9653ccd539741b555fb0a46b61558b301d4110412b5bc28b5e3ea6cb5 |
| bash | 223fe8564b60636bc738b6178d3ba9a50ef7d791266b0efae6363bb716e4c47f |
| sax.wav | 12ee32c66257e1c98ed0f2f7b708a1eab638ec09f4c69dda3ec1d78047a7be4d |
| recording1.wav | 1d087876795ff2bc8b6e1a872eb9a9b2cca44db1866e9c9fa00df5a2556919ff |
| lfw_subset.npy | 9560ec2f5edfac01973f63a8a99d00053fecd11e21877e18038fbe500f8e872c |
| hubble_deep_field.jpg | 3a19c5dd8a927a9334bb1229a6d63711b1c0c767fb27e2286e7c84a3e2c2f5f4 |
| txhousing.csv | 45d1e81f95bd6ee77f0f3b1e7c873cc8d3856b1325e880c328c88febc6a82286 |
| fortran-sf8-15x10x22.dat | e6886f8e3394708b068a64aa0e1a5450ac1f972855b1fc0a2f912541efd25342 |
| cantina.wav | 2e5f73001b324e413bdcf658fca5485057c333f4198e51e7e86bb2e772cd0973 |

Next: standardized corpora, larger independent samples, compare equal integrity metadata, better context selection, streaming memory and decoder fuzzing, native implementation. No novelty or production-readiness claim.
