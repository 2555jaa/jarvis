# STT benchmark (measured 2026-12-04 on this PC, CPU int8, 4 threads)

**Audio is synthetic** (Piper sw_CD-lanfrica + en_US-lessac speaking the 20 commands in
`bench/stt_commands.py`). It is a test of the pipeline, not of Jafar's real voice and accent.
Re-run on real speech: `bench/record_commands.py` then `bench/stt_bench.py`.

"Tool right" = transcript triggers the same tier-1 tool as the correct text would.

## All modes (before the 48-token cap)

| Model | Mode | Lang | Median ms | Max ms | WER | Tool right | Lang detected |
|---|---|---|---|---|---|---|---|
| base | auto | sw | 1724 | 2913 | 120% | 0/10 | 0/10 |
| base | auto | en | 1188 | 1391 | 12% | 10/10 | 10/10 |
| base | forced | sw | 1186 | 5509 | 98% | 0/10 | 10/10 |
| base | forced | en | 684 | 816 | 12% | 10/10 | 10/10 |
| base | forced+prompt | sw | 686 | 7888 | 40% | 7/10 | 10/10 |
| base | forced+prompt | en | 661 | 710 | 12% | 10/10 | 10/10 |
| base | sw|en+prompt | sw | 1308 | 10069 | 64% | 7/10 | 2/10 |
| base | sw|en+prompt | en | 1277 | 1339 | 12% | 10/10 | 10/10 |
| small | auto | sw | 3468 | 6407 | 106% | 0/10 | 3/10 |
| small | auto | en | 3325 | 3451 | 9% | 10/10 | 10/10 |
| small | forced | sw | 1795 | 1922 | 82% | 0/10 | 10/10 |
| small | forced | en | 1788 | 1850 | 9% | 10/10 | 10/10 |
| small | forced+prompt | sw | 1870 | 1942 | 39% | 6/10 | 10/10 |
| small | forced+prompt | en | 1835 | 1961 | 9% | 10/10 | 10/10 |
| small | sw|en+prompt | sw | 3617 | 4175 | 39% | 6/10 | 7/10 |
| small | sw|en+prompt | en | 3514 | 3597 | 9% | 10/10 | 10/10 |

Notes: Whisper's own auto-detect almost never chose Swahili (base 0/10, picked Arabic etc.).
"sw|en" (pick the likelier of the two) doubles latency and still misjudged base Swahili (2/10).
Without a token cap some clips looped to 8–10 s.

## Chosen default: base, language forced "sw", command prompt, max_new_tokens=48

| Model | Audio | Median ms | Max ms | WER | Tool right |
|---|---|---|---|---|---|
| base | sw | 674 | 735 | 33% | 8/10 |
| base | en | 658 | 713 | 8% | 10/10 |
| small | sw | 1901 | 2500 | 41% | 6/10 |
| small | en | 1861 | 2518 | 29% | 7/10 |

Forcing "sw" does not hurt English with base, so one setting covers mixed speech, at ~0.7 s.
Risk: the prompt can leak words into the transcript (seen once: "ongeza sauti" appended).
