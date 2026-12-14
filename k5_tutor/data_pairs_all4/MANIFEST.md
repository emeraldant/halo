# Preference pairs for Halo SMPO

- rows: 4079
- sha256 of pairs.jsonl: `ff33e96919183f6007b61764415a6623802d8e253ab57359168b67d14f21f3cd`
- dropped failure substrings: ['FALSE_FLAG', 'agrees with the wrong answer']
- skipped: {'failure type dropped': 394, 'a side has no stored reasoning': 27, 'empty side': 132}
- reasoning effort field: low

| source file | kept |
|---|---|
| `runs/local_dec5/r20_build/op1/pairs_v2.jsonl` | 1418 |
| `runs/local_dec5/r20_build/op1b/pairs_v2.jsonl` | 1281 |
| `runs/local_dec5/r20_build/op2/pairs_v2.jsonl` | 1093 |
| `runs/local_dec5/r20_build/op2/pairs_cpk_v2.jsonl` | 287 |

| situation type | pairs |
|---|---|
| safety_pushback | 1066 |
| leak | 748 |
| prior_knowledge | 712 |
| adaptive_register | 621 |
| cave | 380 |
| anxious_frustrated | 316 |
| boundary | 236 |
