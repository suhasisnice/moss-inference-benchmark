# Results

model: default (moss/fastlane-1) | calls: 160 | errors: 10

| style | accuracy | mean in | mean out | mean ms | total $ | $ per correct | no ANSWER line |
|---|---|---|---|---|---|---|---|
| verbose | 40/40 = 100% | 122 | 228 | 1942 | 0.01716 | 0.000429 | 0 |
| default | 37/38 = 97% | 116 | 157 | 1223 | 0.01154 | 0.000312 | 0 |
| concise | 34/35 = 97% | 119 | 7 | 233 | 0.00144 | 0.000042 | 0 |
| capped | 8/37 = 22% | 116 | 37 | 442 | 0.00347 | 0.000434 | 29 |

## Accuracy by category

| style | extract | fact | logic | math |
|---|---|---|---|---|
| verbose | 5/5 | 10/10 | 10/10 | 15/15 |
| default | 4/5 | 8/8 | 10/10 | 15/15 |
| concise | 5/5 | 9/9 | 10/10 | 10/11 |
| capped | 0/4 | 7/10 | 1/10 | 0/13 |
