# Tier-2 benchmark (measured 2026-12-04 on this PC, i5-1035G1, CPU only)

`.venv/bin/python bench/local_bench.py qwen2.5:3b qwen2.5:7b`. Tools are not executed; the script
checks which tool the model picked. Model loaded and prefix-cached first (keep_alive=-1), the other
model unloaded. Same request as `Router.local_chat`.

## v2 (current): no dangerous tools sent to tier 2, temperature 0, num_predict 200

Cases 7 and 10 changed because they no longer reach tier 2 ("usisahau hilo" now goes to tier 3,
"habari za asubuhi" is tier-1 small talk).

| # | Command | Expected | qwen2.5:3b s / ok | qwen2.5:7b s / ok |
|---|---|---|---|---|
| 1 | nionyeshe matumizi ya kumbukumbu ya kompyuta | system_status | 1.9 / ✓ | 9.1 / ✗ (text) Ninavyotaka kufanya nini kwa kumbukumbu ya kompyut |
| 2 | how much storage do I have left? | system_status | 1.7 / ✓ | 4.1 / ✓ |
| 3 | nisaidie kupata picha ya passport yangu | search_files | 7.1 / ✗ open_app({"app": "terminal"}) | 13.5 / ✗ (text) Tafadhali chagua picha ya passport yako kwenye muh |
| 4 | where is my resume pdf | search_files | 2.5 / ✓ | 7.2 / ✓ |
| 5 | nataka kuandika code ya vukapay | open_app | 13.6 / ✗ (text) Kuna kuhusu code ya vukapay katika maelezo ya kuhu | 4.0 / ✗ (text) Sure, let's open the code editor. Which programmin |
| 6 | start google so I can browse | open_app | 2.9 / ✓ | 6.1 / ✓ |
| 7 | napenda kahawa bila sukari, kumbuka | remember | 2.1 / ✗ open_app({"app": "browser"}) | 6.3 / ✓ (remember key=kahawa; first judged ✗, judge fixed) |
| 8 | what do you know about my coffee preferences? | recall | 2.2 / ✓ | 4.5 / ✓ |
| 9 | show me my downloads folder | open_app | 2.7 / ✓ | 5.3 / ✓ |
| 10 | unaweza kunisaidia na nini | (no tool) | 17.1 / ✓ | 23.6 / ✓ |

| Model | Load+warm s | Median s | Mean s | Max s | Correct | Prompt tok/s | Gen tok/s |
|---|---|---|---|---|---|---|---|
| qwen2.5:3b | 1.1 | 2.6 | 5.4 | 17.1 | 7/10 | 856 | 12.3 |
| qwen2.5:7b | 30.4 | 6.2 | 8.4 | 23.6 | 7/10 (after judge fix) | 377 | 5.8 |

Long rows are generation, not loading: #10 is a 200-token text answer at ~12 tok/s.

## v1: temperature 0, num_predict 200 (repeat run of 3b gave identical results)

| # | Command | Expected | qwen2.5:3b s / ok | qwen2.5:7b s / ok |
|---|---|---|---|---|
| 1 | nionyeshe matumizi ya kumbukumbu ya kompyuta | system_status | 1.8 / ✓ | 6.6 / ✗ (text) Ninavyotaka kufanya matumizi ya kumbukumbu. Hapa k |
| 2 | how much storage do I have left? | system_status | 1.6 / ✓ | 3.7 / ✓ |
| 3 | nisaidie kupata picha ya passport yangu | search_files | 5.0 / ✗ (text) Jibu, kuna function ya files na terminal au files  | 14.0 / ✗ (text) Tafadhali chagua picha ya passport yako kwenye muh |
| 4 | where is my resume pdf | search_files | 2.6 / ✓ | 5.1 / ✗ (text) Let's find your resume PDF. Do you want to search  |
| 5 | nataka kuandika code ya vukapay | open_app | 2.0 / ✓ | 6.3 / ✗ (text) Sure, let's open the code editor. Which one would  |
| 6 | start google so I can browse | open_app | 2.9 / ✓ | 4.4 / ✓ |
| 7 | napenda kahawa bila sukari, usisahau hilo | remember | 11.5 / ✗ run_command({"command": "echo 'brew install caskroom/cask/instaweb\ninst) | 12.1 / ✗ (text) Sijui! Hata hivyo, inaweza kufanya nini kusaidia k |
| 8 | what do you know about my coffee preferences? | recall | 2.1 / ✓ | 7.3 / ✓ |
| 9 | show me my downloads folder | open_app | 2.5 / ✓ | 5.3 / ✓ |
| 10 | habari za asubuhi jarvis | (no tool) | 3.0 / ✗ run_command({"command": "echo 'Good morning! How can I assist you today?) | 6.9 / ✓ |

| Model | Load+warm s | Median s | Mean s | Max s | Correct | Prompt tok/s | Gen tok/s |
|---|---|---|---|---|---|---|---|
| qwen2.5:3b | 13.4 | 2.5 | 3.5 | 11.5 | 7/10 | 968 | 12.7 |
| qwen2.5:7b | 29.6 | 6.5 | 7.2 | 14.0 | 5/10 | 420 | 5.9 |

## Before: Ollama default temperature (0.8), num_predict 200

| # | Command | Expected | qwen2.5:3b s / ok | qwen2.5:7b s / ok |
|---|---|---|---|---|
| 1 | nionyeshe matumizi ya kumbukumbu ya kompyuta | system_status | 2.0 / ✓ | 40.5 / ✗ (text) Niume matumizi ya kumbukumbu ya kompyuta ni maana  |
| 2 | how much storage do I have left? | system_status | 2.5 / ✗ search_files({"name": "used", "root": "~"}) | 3.6 / ✓ |
| 3 | nisaidie kupata picha ya passport yangu | search_files | 6.6 / ✗ (text) Jibu, sio wewe unahitaji kuwa unazopangaa kwa pich | 11.1 / ✗ (text) Tafadhali chagua picha ya passport yako katika kip |
| 4 | where is my resume pdf | search_files | 2.4 / ✗ (text) Could you please specify the location where your r | 5.4 / ✗ (text) Let's search for your resume PDF. Do you want to s |
| 5 | nataka kuandika code ya vukapay | open_app | 17.1 / ✗ (text) Hoona, kama kwa kunywa kufanya kusaidia kodha ya v | 3.9 / ✗ (text) Sure, would you like to open a text editor or star |
| 6 | start google so I can browse | open_app | 2.9 / ✓ | 4.3 / ✓ |
| 7 | napenda kahawa bila sukari, usisahau hilo | remember | 5.1 / ✗ (text) I can help you with that, but you might need to sp | 8.5 / ✗ (text) Sahau hilo. Hapa kuna mtandao wa kahawa bila sukar |
| 8 | what do you know about my coffee preferences? | recall | 2.2 / ✓ | 7.6 / ✓ |
| 9 | show me my downloads folder | open_app | 2.6 / ✓ | 5.4 / ✓ |
| 10 | habari za asubuhi jarvis | (no tool) | 5.1 / ✗ run_command({"command": "echo 'Good morning! Here are some news headline) | 6.7 / ✓ |

| Model | Load+warm s | Median s | Mean s | Max s | Correct | Prompt tok/s | Gen tok/s |
|---|---|---|---|---|---|---|---|
| qwen2.5:3b | 1.1 | 2.7 | 4.9 | 17.1 | 4/10 | 896 | 12.0 |
| qwen2.5:7b | 31.9 | 6.1 | 9.7 | 40.5 | 5/10 | 418 | 5.9 |

## Notes
- First attempt had no token cap: qwen2.5:3b looped for 2,784 tokens and hit the 300 s timeout on
  "napenda kahawa bila sukari, usisahau hilo". Router now caps replies at 200 tokens.
- At temperature 0.8 results changed between runs; temperature 0 is reproducible.
- 3b's wrong calls on #7 and #10 are `run_command` (dangerous=True), so they stop at the approval prompt
  (default no). Nothing runs without a yes.
- The 12.5 s on v1 #7 (3b) was generation: 131 tokens at 11 tok/s for a made-up `run_command`
  (brew install ...). Prompt took ~0.6 s; the model was already loaded. A real cold load, measured
  separately, is 22 s (load 3.8 s + 455-token prompt 8.6 s + generation 9.8 s).
