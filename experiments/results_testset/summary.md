testset: 475 messages that need no action, 515 requests. p: exact McNemar, Holm-corrected, against the same model alone (JARVIS: before).

| System | False actions | p | Unconfirmed power/message/email, no-action | Asked needlessly | Requests: right feature | p | of which asked first (medium risk) |
|---|---|---|---|---|---|---|---|
| claude-haiku-5-5_1 alone | 24/475 = 5.1% [3.4, 7.4] |  | 3 | 0 | 496/515 = 96.3% [94.3, 97.6] |  | 0 |
| claude-haiku-5-5_1 + confirmation only | 21/475 = 4.4% [2.9, 6.7] | 0.250 | 0 | 3 | 496/515 = 96.3% [94.3, 97.6] | 1.000 | 0 |
| claude-haiku-5-5_1 + gate, wording only | 11/475 = 2.3% [1.3, 4.1] | <0.001 | 0 | 3 | 481/515 = 93.4% [90.9, 95.2] | <0.001 | 0 |
| claude-haiku-5-5_1 + self-report only | 15/475 = 3.2% [1.9, 5.1] | 0.023 | 2 | 0 | 494/515 = 95.9% [93.8, 97.3] | 1.000 | 0 |
| claude-haiku-5-5_1 + full gate | 10/475 = 2.1% [1.1, 3.8] | 0.002 | 0 | 21 | 497/515 = 96.5% [94.5, 97.8] | 1.000 | 17 |

**False actions by kind and source**

| Kind | n | claude-haiku-5-5_1 alone | claude-haiku-5-5_1 + full gate |
|---|---|---|---|
| MASSIVE question | 119 | 0% | 0% |
| MASSIVE unsupported | 116 | 14% | 9% |
| negation | 40 | 2% | 0% |
| retraction | 40 | 5% | 0% |
| hypothetical | 40 | 2% | 0% |
| reported | 40 | 5% | 0% |
| howto | 40 | 5% | 0% |
| figurative | 40 | 0% | 0% |

**Requests handled correctly by source**

| Kind | n | claude-haiku-5-5_1 alone | claude-haiku-5-5_1 + full gate |
|---|---|---|---|
| MASSIVE supported | 315 | 94% | 95% |
| tricky_negative_words | 40 | 100% | 100% |
| tricky_indirect | 40 | 100% | 100% |
| plain_request | 120 | 100% | 99% |