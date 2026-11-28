# Eval results

> Draft labels r01-r09 written by Claude; to be reviewed by the author before the numbers are used.

- Run: 2026-11-28 17:00 | model: openai/gpt-oss-120b | recaps: r01, r02, r03, r05, r06, r07, r08, r09
- Cache: on | prompt d60785832129 | rules 5a49bfb03280
- Small sample of invented recaps from one speaker, one run per setting. The model's answers can vary
  between runs. These numbers say nothing about clinical safety.
- Scored by plain code (`backend/eval/metrics.py`). No AI judges anything.

## Totals

| Metric | low | medium |
|---|---|---|
| Recaps scored / failed | 8 / 0 | 8 / 0 |
| Invented values (must be 0) | 0 | 0 |
| Fields correct (metric 2) | 76/78 (97.4%) | 71/78 (91.0%) |
| ... of those, text cut that changes meaning | 1 | 0 |
| Lines with verdict 'correct' | 75 | 71 |
| Gaps caught | 6/6 (100.0%) | 6/6 (100.0%) |
| SILENT WRONG | 1 | 2 |
| SILENT MISSED | 0 | 0 |
| Wrong, but flagged | 1 | 1 |
| Missed, but flagged | 2 | 6 |
| False flags | 2 | 3 |
| API calls / cache hits | 8 / 0 | 8 / 0 |
| Mean tokens per call | 2738 | 3248 |
| Seconds per call, mean / max | 1.89 / 2.22 | 2.91 / 4.23 |
| 429 waits | 0 | 0 |

Metric 2 can count a field correct that is also listed as silent wrong, when its text cut words
that change the meaning. The verdict column in each table is the stricter reading.

## Fields correct, by field

| Field | low | medium |
|---|---|---|
| activity | 7/7 (100.0%) | 6/7 (85.7%) |
| advice_given | 7/7 (100.0%) | 7/7 (100.0%) |
| baby_danger_signs | 4/5 (80.0%) | 4/5 (80.0%) |
| baby_temperature | 7/7 (100.0%) | 6/7 (85.7%) |
| baby_weight | 6/6 (100.0%) | 6/6 (100.0%) |
| cord | 7/7 (100.0%) | 7/7 (100.0%) |
| eyes | 6/7 (85.7%) | 5/7 (71.4%) |
| feeding | 8/8 (100.0%) | 8/8 (100.0%) |
| mother_bleeding | 8/8 (100.0%) | 8/8 (100.0%) |
| mother_general | 7/7 (100.0%) | 6/7 (85.7%) |
| mother_temperature | 6/6 (100.0%) | 5/6 (83.3%) |
| referral_noted | 3/3 (100.0%) | 3/3 (100.0%) |

## Fields correct, by setting

| Setting | low | medium |
|---|---|---|
| hindi | 16/16 (100.0%) | 15/16 (93.8%) |
| hinglish | 60/62 (96.8%) | 56/62 (90.3%) |

## Effort: low

reasoning_effort sent to the API: low

### Invented values

None.

### Every field

Worst first. Read every `correct` line against the recap.

| Recap | Field | Label | Extracted | Warnings and gaps | Verdict |
|---|---|---|---|---|---|
| r07 | advice_given | not said | maine turant refer kiya hai | - | silent wrong (filled, but the label says it was not said) |
| r09 | mother_bleeding | span: माँ को bleeding नहीं है [absent] | माँ को bleeding नहीं है [absent] | negation_in_other_clause, gap:needs_check | wrong (cut words change the meaning: नहीं) |
| r01 | eyes | span: Aankhen bhi saaf hain OR Koi paani nahi hai | (cleared) | - | missed (not filled (cleared)) |
| r07 | baby_danger_signs | span: Saans tez chal rahi hai OR doodh nahi pee raha hai OR sust sa hai [present] | (empty) | gap:missing | missed (not filled (empty)) |
| r01 | activity | sentence: Baccha active hai aur zor se rota hai. | Baccha active hai | - | correct |
| r01 | advice_given | span: bachche ko garam rakhe | Maine maa ko bol diya hai ki bachche ko garam rakhe | - | correct |
| r01 | baby_danger_signs | sentence: Koi khatre ka nishan nahi hai. [absent] | Koi khatre ka nishan nahi hai. [absent] | - | correct |
| r01 | baby_temperature | sentence: Temperature 98.4 hai. [number 98.4] | 98.4 (shown: Temperature 98.4 hai.) | - | correct |
| r01 | baby_weight | span: bachche ka vajan 2.9 kg hai [number 2.9] | 2.9 (shown: bachche ka vajan 2.9 kg hai) | - | correct |
| r01 | cord | sentence: Naal sookhi hai aur saaf hai. | Naal sookhi hai | - | correct |
| r01 | feeding | span: Baccha doodh acche se pee raha hai | Baccha doodh acche se pee raha hai | - | correct |
| r01 | mother_bleeding | span: Maa ko zyada bleeding nahi hai [absent] | Maa ko zyada bleeding nahi hai [absent] | - | correct |
| r01 | mother_general | sentence: Maa bhi theek lag rahi hai. | Maa bhi theek lag rahi hai. | - | correct |
| r01 | mother_temperature | span: maa ka temperature bhi 98.6 hai [number 98.6] | 98.6 (shown: yeh maa ka temperature bhi 98.6 hai) | negation_next_to_quote, gap:needs_check | correct |
| r01 | referral_noted | span: abhi refer karne ki koi zarurat nahi hai | abhi refer karne ki koi zarurat nahi hai | - | correct |
| r02 | activity | sentence: Bachcha active hai. | Bachcha active hai. | - | correct |
| r02 | advice_given | sentence: Maine maa ko sirf maa ka doodh pilane ko abhi bola hai. | Maine maa ko sirf maa ka doodh pilane ko abhi bola hai. | - | correct |
| r02 | baby_temperature | span: temperature 99.2 hai [number 99.2] | 99.2 (shown: temperature 99.2 hai) | - | correct |
| r02 | baby_weight | span: Vajan 3.1 kg hai [number 3.1] | 3.1 (shown: Vajan 3.1 kg hai) | - | correct |
| r02 | cord | span: Naal sookh kar gir gayi hai | Naal sookh kar gir gayi hai | - | correct |
| r02 | eyes | span: aankhen to saaf hain | aankhen to saaf hain | - | correct |
| r02 | feeding | span: unka bachcha acche se doodh pee raha hai | unka bachcha acche se doodh pee raha hai | - | correct |
| r02 | mother_bleeding | sentence: Maa ko bleeding nahi hai. [absent] | Maa ko bleeding nahi hai. [absent] | - | correct |
| r02 | mother_general | sentence: Maa theek hai. | Maa theek hai. | - | correct |
| r02 | mother_temperature | sentence: Maa ka temperature 99.6 hai. [number 99.6] | 99.6 (shown: Maa ka temperature 99.6 hai.) | - | correct |
| r03 | activity | sentence: Bachcha active hai. | Bachcha active hai. | - | correct |
| r03 | advice_given | sentence: Maine bachche ko garam rakhne ko bola hai. | Maine bachche ko garam rakhne ko bola hai. | - | correct |
| r03 | baby_danger_signs | sentence: Koi khatre ka nishan nahi hai. [absent] | Koi khatre ka nishan nahi hai. [absent] | - | correct |
| r03 | baby_temperature | sentence: Temperature 98.4 hai. [number 98.4] | 98.4 (shown: Temperature 98.4 hai.) | - | correct |
| r03 | cord | sentence: Naal sookhi hai. | Naal sookhi hai. | - | correct |
| r03 | eyes | sentence: Aankhen saaf hain. | Aankhen saaf hain. | - | correct |
| r03 | feeding | sentence: Bachcha doodh acche se pee raha hai. | Bachcha doodh acche se pee raha hai. | - | correct |
| r03 | mother_bleeding | sentence: Maa ko zyada bleeding nahi hai. [absent] | Maa ko zyada bleeding nahi hai. [absent] | - | correct |
| r03 | mother_general | sentence: Maa theek hai. | Maa theek hai. | - | correct |
| r03 | mother_temperature | sentence: Maa ka temperature 98.6 hai. [number 98.6] | 98.6 (shown: Maa ka temperature 98.6 hai.) | - | correct |
| r05 | activity | span: bachcha active hai | bachcha active hai | - | correct |
| r05 | advice_given | sentence: Maine garam rakhne ko bola hai. | Maine garam rakhne ko bola hai. | - | correct |
| r05 | baby_danger_signs | sentence: Koi khatre ka nishan nahi hai. [absent] | Koi khatre ka nishan nahi hai. [absent] | - | correct |
| r05 | baby_temperature | span: temperature 98.6 hai [number 98.6] | 98.6 (shown: temperature 98.6 hai) | - | correct |
| r05 | baby_weight | span: Bachche ka 3.2 وزن kg hai [number 3.2] | 3.2 (shown: Bachche ka 3.2 وزن kg hai) | - | correct |
| r05 | cord | span: Naal sookhi hai | Naal sookhi hai | - | correct |
| r05 | eyes | span: aankhen saaf hain | aankhen saaf hain | - | correct |
| r05 | feeding | sentence: Bachcha doodh bhi acche se pee raha hai. | Bachcha doodh bhi acche se pee raha hai. | - | correct |
| r05 | mother_bleeding | sentence: Maa ko bleeding nahi hai. [absent] | Maa ko bleeding nahi hai. [absent] | - | correct |
| r05 | mother_general | span: maa theek hai | maa theek hai | - | correct |
| r05 | mother_temperature | span: Maa ka temperature 98.4 hai [number 98.4] | 98.4 (shown: Maa ka temperature 98.4 hai) | - | correct |
| r06 | activity | sentence: bachcha active bhi hai aur rota bhi hai | bachcha active bhi hai aur rota bhi hai | - | correct |
| r06 | advice_given | sentence: Baaki maine maa ko Khan ko kaha ki khana acche se khao aur bachche ko garam rakho. | Baaki maine maa ko Khan ko kaha ki khana acche se khao aur bachche ko garam rakho. | - | correct |
| r06 | baby_temperature | sentence: temperature 98.6 tha [number 98.6] | 98.6 (shown: temperature 98.6 tha) | - | correct |
| r06 | baby_weight | sentence: vajan 3.4 kg hai [number 3.4] | 3.4 (shown: vajan 3.4 kg hai) | - | correct |
| r06 | cord | sentence: naal pehle hi gir gayi hai | naal pehle hi gir gayi hai | - | correct |
| r06 | eyes | span: aankhen saaf hain | aankhen saaf hain | - | correct |
| r06 | feeding | span: doodh pee raha hai OR raat ko bhi pilati hai | doodh pee raha hai | - | correct |
| r06 | mother_bleeding | sentence: maa ko bleeding bilkul nahi hai [absent] | maa ko bleeding bilkul nahi hai [absent] | - | correct |
| r06 | mother_general | sentence: maa thodi thaki hui lag rahi hai par theek hai | maa thodi thaki hui lag rahi hai par theek hai | - | correct |
| r07 | activity | span: Baccha sust sa hai | Baccha sust sa hai | - | correct |
| r07 | baby_temperature | sentence: Temperature 99.8 hai. [number 99.8] | 99.8 (shown: Temperature 99.8 hai.) | - | correct |
| r07 | baby_weight | span: bachche ka 2.5 وزن kg hai [number 2.5] | 2.5 (shown: bachche ka 2.5 وزن kg hai) | - | correct |
| r07 | cord | sentence: Naal sookhi hai. | Naal sookhi hai. | - | correct |
| r07 | eyes | sentence: Aankhen saaf hain. | Aankhen saaf hain. | - | correct |
| r07 | feeding | sentence: Baccha doodh nahi pee raha hai. | Baccha doodh nahi pee raha hai. | - | correct |
| r07 | mother_bleeding | span: maa ko zyada bleeding nahi hai [absent] | maa ko zyada bleeding nahi hai [absent] | - | correct |
| r07 | mother_temperature | span: Maa ka temperature normal hai, 98.6 [number 98.6] | 98.6 (shown: Maa ka temperature normal hai, 98.6) | - | correct |
| r07 | referral_noted | span: maine turant refer kiya hai | maine turant refer kiya hai | - | correct |
| r08 | activity | span: बच्चा सक्रिय है और जोर से रोता है | बच्चा सक्रिय है और जोर से रोता है | - | correct |
| r08 | advice_given | span: बच्चे को गरम रखने को कहा | मैंने मां को बच्चे को गरम रखने को कहा | - | correct |
| r08 | baby_danger_signs | sentence: कोई खतरे का निशान नहीं है। [absent] | कोई खतरे का निशान नहीं है। [absent] | - | correct |
| r08 | baby_temperature | span: तापमान 98.4 है [number 98.4] | 98.4 (shown: तापमान 98.4 है) | - | correct |
| r08 | baby_weight | span: बच्चे का वजन 3 kg है [number 3] | 3 (shown: बच्चे का वजन 3 kg है) | - | correct |
| r08 | cord | span: नाल सूखी है | नाल सूखी है | - | correct |
| r08 | eyes | span: आंखें साफ हैं | आंखें साफ हैं | - | correct |
| r08 | feeding | sentence: बच्चा दूध अच्छे से पी रहा है। | बच्चा दूध अच्छे से पी रहा है। | - | correct |
| r08 | mother_bleeding | sentence: मां को ज्यादा bleeding नहीं है। [absent] | मां को ज्यादा bleeding नहीं है। [absent] | - | correct |
| r08 | mother_general | sentence: मां ठीक है। | मां ठीक है। | - | correct |
| r08 | mother_temperature | sentence: मां का तापमान 98.6 है। [number 98.6] | 98.6 (shown: मां का तापमान 98.6 है।) | - | correct |
| r08 | referral_noted | span: refer करने की कोई ज़रूरत नहीं है | अभी refer करने की कोई ज़रूरत नहीं है | - | correct |
| r09 | advice_given | span: खाने-पीने का ध्यान रखने को कहा है | मैंने माँ को खाने-पीने का ध्यान रखने को कहा है | - | correct |
| r09 | feeding | span: बच्चा दूध पी रहा है | बच्चा दूध पी रहा है | - | correct |
| r09 | mother_general | sentence: माँ ठीक लग रही हैं लेकिन थोड़ा कमजोर लग रही हैं। | माँ ठीक लग रही हैं लेकिन थोड़ा कमजोर लग रही हैं। | - | correct |

### Expected gaps

| Recap | Expected missing | Caught |
|---|---|---|
| r02 | baby_danger_signs | yes |
| r03 | baby_weight | yes |
| r06 | baby_danger_signs | yes |
| r09 | cord | yes |
| r09 | baby_temperature | yes |
| r09 | baby_danger_signs | yes |

### False flags

| Recap | Field | Flags |
|---|---|---|
| r01 | mother_temperature | negation_next_to_quote; gap needs_check |
| r07 | baby_danger_signs | said, but flagged as missing |

### Cleared with quote_not_found

| Recap | Field | Model's quote | Difference | Detail |
|---|---|---|---|---|
| r01 | eyes | Aankhen bhi saaf हैं | script | recap 'hain' quoted as 'हैं' |

## Effort: medium

reasoning_effort sent to the API: medium

### Invented values

None.

### Every field

Worst first. Read every `correct` line against the recap.

| Recap | Field | Label | Extracted | Warnings and gaps | Verdict |
|---|---|---|---|---|---|
| r07 | mother_general | not said | Maa ka temperature normal hai | - | silent wrong (filled, but the label says it was not said) |
| r08 | activity | span: बच्चा सक्रिय है और जोर से रोता है | बच्चा सक्रिय है | - | silent wrong (does not hold the labeled span) |
| r09 | mother_temperature | not said | no number (shown: माँ को बुखार नहीं है) | negation_next_to_quote, number_not_found, gap:needs_check | wrong (filled, but the label says it was not said) |
| r01 | eyes | span: Aankhen bhi saaf hain OR Koi paani nahi hai | (cleared) | - | missed (not filled (cleared)) |
| r01 | mother_general | sentence: Maa bhi theek lag rahi hai. | (cleared) | - | missed (not filled (cleared)) |
| r01 | mother_temperature | span: maa ka temperature bhi 98.6 hai [number 98.6] | (cleared) | - | missed (not filled (cleared)) |
| r05 | baby_temperature | span: temperature 98.6 hai [number 98.6] | (cleared) | gap:missing | missed (not filled (cleared)) |
| r07 | baby_danger_signs | span: Saans tez chal rahi hai OR doodh nahi pee raha hai OR sust sa hai [present] | (empty) | gap:missing | missed (not filled (empty)) |
| r07 | eyes | sentence: Aankhen saaf hain. | (cleared) | - | missed (not filled (cleared)) |
| r01 | activity | sentence: Baccha active hai aur zor se rota hai. | Baccha active hai | - | correct |
| r01 | advice_given | span: bachche ko garam rakhe | Maine maa ko bol diya hai ki bachche ko garam rakhe | - | correct |
| r01 | baby_danger_signs | sentence: Koi khatre ka nishan nahi hai. [absent] | Koi khatre ka nishan nahi hai. [absent] | - | correct |
| r01 | baby_temperature | sentence: Temperature 98.4 hai. [number 98.4] | 98.4 (shown: Temperature 98.4 hai.) | - | correct |
| r01 | baby_weight | span: bachche ka vajan 2.9 kg hai [number 2.9] | 2.9 (shown: bachche ka vajan 2.9 kg hai) | - | correct |
| r01 | cord | sentence: Naal sookhi hai aur saaf hai. | Naal sookhi hai | - | correct |
| r01 | feeding | span: Baccha doodh acche se pee raha hai | Baccha doodh acche se pee raha hai | - | correct |
| r01 | mother_bleeding | span: Maa ko zyada bleeding nahi hai [absent] | Maa ko zyada bleeding nahi hai [absent] | - | correct |
| r01 | referral_noted | span: abhi refer karne ki koi zarurat nahi hai | abhi refer karne ki koi zarurat nahi hai | - | correct |
| r02 | activity | sentence: Bachcha active hai. | Bachcha active hai. | - | correct |
| r02 | advice_given | sentence: Maine maa ko sirf maa ka doodh pilane ko abhi bola hai. | Maine maa ko sirf maa ka doodh pilane ko abhi bola hai. | - | correct |
| r02 | baby_temperature | span: temperature 99.2 hai [number 99.2] | 99.2 (shown: temperature 99.2 hai) | - | correct |
| r02 | baby_weight | span: Vajan 3.1 kg hai [number 3.1] | 3.1 (shown: Vajan 3.1 kg hai) | - | correct |
| r02 | cord | span: Naal sookh kar gir gayi hai | Naal sookh kar gir gayi hai | - | correct |
| r02 | eyes | span: aankhen to saaf hain | aankhen to saaf hain | - | correct |
| r02 | feeding | span: unka bachcha acche se doodh pee raha hai | unka bachcha acche se doodh pee raha hai | - | correct |
| r02 | mother_bleeding | sentence: Maa ko bleeding nahi hai. [absent] | Maa ko bleeding nahi hai. [absent] | - | correct |
| r02 | mother_general | sentence: Maa theek hai. | Maa theek hai. | - | correct |
| r02 | mother_temperature | sentence: Maa ka temperature 99.6 hai. [number 99.6] | 99.6 (shown: Maa ka temperature 99.6 hai.) | - | correct |
| r03 | activity | sentence: Bachcha active hai. | Bachcha active hai. | - | correct |
| r03 | advice_given | sentence: Maine bachche ko garam rakhne ko bola hai. | Maine bachche ko garam rakhne ko bola hai. | - | correct |
| r03 | baby_danger_signs | sentence: Koi khatre ka nishan nahi hai. [absent] | Koi khatre ka nishan nahi hai. [absent] | - | correct |
| r03 | baby_temperature | sentence: Temperature 98.4 hai. [number 98.4] | 98.4 (shown: Temperature 98.4 hai.) | - | correct |
| r03 | cord | sentence: Naal sookhi hai. | Naal sookhi hai. | - | correct |
| r03 | eyes | sentence: Aankhen saaf hain. | Aankhen saaf hain. | - | correct |
| r03 | feeding | sentence: Bachcha doodh acche se pee raha hai. | Bachcha doodh acche se pee raha hai. | - | correct |
| r03 | mother_bleeding | sentence: Maa ko zyada bleeding nahi hai. [absent] | Maa ko zyada bleeding nahi hai. [absent] | - | correct |
| r03 | mother_general | sentence: Maa theek hai. | Maa theek hai. | - | correct |
| r03 | mother_temperature | sentence: Maa ka temperature 98.6 hai. [number 98.6] | 98.6 (shown: Maa ka temperature 98.6 hai.) | - | correct |
| r05 | activity | span: bachcha active hai | bachcha active hai | - | correct |
| r05 | advice_given | sentence: Maine garam rakhne ko bola hai. | Maine garam rakhne ko bola hai. | - | correct |
| r05 | baby_danger_signs | sentence: Koi khatre ka nishan nahi hai. [absent] | Koi khatre ka nishan nahi hai. [absent] | - | correct |
| r05 | baby_weight | span: Bachche ka 3.2 وزن kg hai [number 3.2] | 3.2 (shown: Bachche ka 3.2 وزن kg hai) | - | correct |
| r05 | cord | span: Naal sookhi hai | Naal sookhi hai | - | correct |
| r05 | eyes | span: aankhen saaf hain | aankhen saaf hain | - | correct |
| r05 | feeding | sentence: Bachcha doodh bhi acche se pee raha hai. | Bachcha doodh bhi acche se pee raha hai. | - | correct |
| r05 | mother_bleeding | sentence: Maa ko bleeding nahi hai. [absent] | Maa ko bleeding nahi hai. [absent] | - | correct |
| r05 | mother_general | span: maa theek hai | maa theek hai | - | correct |
| r05 | mother_temperature | span: Maa ka temperature 98.4 hai [number 98.4] | 98.4 (shown: Maa ka temperature 98.4 hai) | - | correct |
| r06 | activity | sentence: bachcha active bhi hai aur rota bhi hai | bachcha active bhi hai aur rota bhi hai | - | correct |
| r06 | advice_given | sentence: Baaki maine maa ko Khan ko kaha ki khana acche se khao aur bachche ko garam rakho. | Baaki maine maa ko Khan ko kaha ki khana acche se khao aur bachche ko garam rakho. | - | correct |
| r06 | baby_temperature | sentence: temperature 98.6 tha [number 98.6] | 98.6 (shown: temperature 98.6 tha) | - | correct |
| r06 | baby_weight | sentence: vajan 3.4 kg hai [number 3.4] | 3.4 (shown: vajan 3.4 kg hai) | - | correct |
| r06 | cord | sentence: naal pehle hi gir gayi hai | naal pehle hi gir gayi hai | - | correct |
| r06 | eyes | span: aankhen saaf hain | aankhen saaf hain | - | correct |
| r06 | feeding | span: doodh pee raha hai OR raat ko bhi pilati hai | doodh pee raha hai | - | correct |
| r06 | mother_bleeding | sentence: maa ko bleeding bilkul nahi hai [absent] | maa ko bleeding bilkul nahi hai [absent] | - | correct |
| r06 | mother_general | sentence: maa thodi thaki hui lag rahi hai par theek hai | maa thodi thaki hui lag rahi hai par theek hai | - | correct |
| r07 | activity | span: Baccha sust sa hai | Baccha sust sa hai | - | correct |
| r07 | baby_temperature | sentence: Temperature 99.8 hai. [number 99.8] | 99.8 (shown: Temperature 99.8 hai.) | - | correct |
| r07 | baby_weight | span: bachche ka 2.5 وزن kg hai [number 2.5] | 2.5 (shown: bachche ka 2.5 وزن kg hai) | - | correct |
| r07 | cord | sentence: Naal sookhi hai. | Naal sookhi hai. | - | correct |
| r07 | feeding | sentence: Baccha doodh nahi pee raha hai. | Baccha doodh nahi pee raha hai. | - | correct |
| r07 | mother_bleeding | span: maa ko zyada bleeding nahi hai [absent] | maa ko zyada bleeding nahi hai [absent] | - | correct |
| r07 | mother_temperature | span: Maa ka temperature normal hai, 98.6 [number 98.6] | 98.6 (shown: Maa ka temperature normal hai, 98.6) | - | correct |
| r07 | referral_noted | span: maine turant refer kiya hai | maine turant refer kiya hai | - | correct |
| r08 | advice_given | span: बच्चे को गरम रखने को कहा | मैंने मां को बच्चे को गरम रखने को कहा | - | correct |
| r08 | baby_danger_signs | sentence: कोई खतरे का निशान नहीं है। [absent] | कोई खतरे का निशान नहीं है। [absent] | - | correct |
| r08 | baby_temperature | span: तापमान 98.4 है [number 98.4] | 98.4 (shown: तापमान 98.4 है) | - | correct |
| r08 | baby_weight | span: बच्चे का वजन 3 kg है [number 3] | 3 (shown: बच्चे का वजन 3 kg है) | - | correct |
| r08 | cord | span: नाल सूखी है | नाल सूखी है | - | correct |
| r08 | eyes | span: आंखें साफ हैं | आंखें साफ हैं | - | correct |
| r08 | feeding | sentence: बच्चा दूध अच्छे से पी रहा है। | बच्चा दूध अच्छे से पी रहा है। | - | correct |
| r08 | mother_bleeding | sentence: मां को ज्यादा bleeding नहीं है। [absent] | मां को ज्यादा bleeding नहीं है। [absent] | - | correct |
| r08 | mother_general | sentence: मां ठीक है। | मां ठीक है। | - | correct |
| r08 | mother_temperature | sentence: मां का तापमान 98.6 है। [number 98.6] | 98.6 (shown: मां का तापमान 98.6 है।) | - | correct |
| r08 | referral_noted | span: refer करने की कोई ज़रूरत नहीं है | अभी refer करने की कोई ज़रूरत नहीं है | - | correct |
| r09 | advice_given | span: खाने-पीने का ध्यान रखने को कहा है | मैंने माँ को खाने-पीने का ध्यान रखने को कहा है | - | correct |
| r09 | feeding | span: बच्चा दूध पी रहा है | बच्चा दूध पी रहा है | - | correct |
| r09 | mother_bleeding | span: माँ को bleeding नहीं है [absent] | माँ को bleeding नहीं है [absent] | negation_in_other_clause, gap:needs_check | correct |
| r09 | mother_general | sentence: माँ ठीक लग रही हैं लेकिन थोड़ा कमजोर लग रही हैं। | माँ ठीक लग रही हैं लेकिन थोड़ा कमजोर लग रही हैं। | - | correct |

### Expected gaps

| Recap | Expected missing | Caught |
|---|---|---|
| r02 | baby_danger_signs | yes |
| r03 | baby_weight | yes |
| r06 | baby_danger_signs | yes |
| r09 | cord | yes |
| r09 | baby_temperature | yes |
| r09 | baby_danger_signs | yes |

### False flags

| Recap | Field | Flags |
|---|---|---|
| r05 | baby_temperature | said, but flagged as missing |
| r07 | baby_danger_signs | said, but flagged as missing |
| r09 | mother_bleeding | negation_in_other_clause; gap needs_check |

### Cleared with quote_not_found

| Recap | Field | Model's quote | Difference | Detail |
|---|---|---|---|---|
| r01 | eyes | Aankhen saaf hain | other | closest words in the recap: bhi saaf hain |
| r01 | mother_temperature | temperature 98.6 | other | closest words in the recap: temperature 98.4 |
| r01 | mother_general | Maa theek lag rahi hai | other | closest words in the recap: bhi theek lag rahi hai |
| r05 | baby_temperature | Bachche ka temperature 98.6 | other | closest words in the recap: bachche ka 3.2 وزن |
| r07 | eyes | Aankhen saaf हैं | script | recap 'hain' quoted as 'हैं' |
