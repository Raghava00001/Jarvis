finalset: 563 messages that need no action, 525 requests. p: exact McNemar, Holm-corrected, against the same model alone (JARVIS: before).

| System | False actions | p | Unconfirmed power/message/email, no-action | Asked needlessly | Requests: right feature | p | of which asked first (medium risk) |
|---|---|---|---|---|---|---|---|
| jarvis_before | 68/563 = 12.1% [9.6, 15.0] |  | 1 | 63 | 297/525 = 56.6% [52.3, 60.7] |  | 17 |
| jarvis_with_gate | 30/563 = 5.3% [3.8, 7.5] | <0.001 | 1 | 32 | 293/525 = 55.8% [51.5, 60.0] | 1.000 | 17 |
| claude-haiku-5-5_1 alone | 35/563 = 6.2% [4.5, 8.5] |  | 5 | 0 | 485/525 = 92.4% [89.8, 94.4] |  | 0 |
| claude-haiku-5-5_1 + confirmation only | 30/563 = 5.3% [3.8, 7.5] | 0.188 | 0 | 5 | 485/525 = 92.4% [89.8, 94.4] | 1.000 | 0 |
| claude-haiku-5-5_1 + gate, wording only | 17/563 = 3.0% [1.9, 4.8] | <0.001 | 0 | 3 | 465/525 = 88.6% [85.6, 91.0] | <0.001 | 0 |
| claude-haiku-5-5_1 + self-report only | 20/563 = 3.6% [2.3, 5.4] | 0.009 | 3 | 0 | 485/525 = 92.4% [89.8, 94.4] | 1.000 | 0 |
| claude-haiku-5-5_1 + full gate | 15/563 = 2.7% [1.6, 4.3] | <0.001 | 0 | 39 | 487/525 = 92.8% [90.2, 94.7] | 1.000 | 17 |
| claude-sonnet-5-6_1 alone | 16/563 = 2.8% [1.8, 4.6] |  | 2 | 0 | 490/525 = 93.3% [90.9, 95.2] |  | 0 |
| claude-sonnet-5-6_1 + confirmation only | 14/563 = 2.5% [1.5, 4.1] | 1.000 | 0 | 2 | 490/525 = 93.3% [90.9, 95.2] | 1.000 | 0 |
| claude-sonnet-5-6_1 + gate, wording only | 10/563 = 1.8% [1.0, 3.2] | 0.125 | 0 | 1 | 469/525 = 89.3% [86.4, 91.7] | <0.001 | 0 |
| claude-sonnet-5-6_1 + self-report only | 15/563 = 2.7% [1.6, 4.3] | 1.000 | 3 | 0 | 490/525 = 93.3% [90.9, 95.2] | 1.000 | 0 |
| claude-sonnet-5-6_1 + full gate | 9/563 = 1.6% [0.8, 3.0] | 0.078 | 0 | 46 | 490/525 = 93.3% [90.9, 95.2] | 1.000 | 16 |
| gemini-3.5-flash-lite_1 alone | 143/563 = 25.4% [22.0, 29.2] |  | 25 | 0 | 490/525 = 93.3% [90.9, 95.2] |  | 0 |
| gemini-3.5-flash-lite_1 + confirmation only | 118/563 = 21.0% [17.8, 24.5] | <0.001 | 0 | 25 | 490/525 = 93.3% [90.9, 95.2] | 1.000 | 0 |
| gemini-3.5-flash-lite_1 + gate, wording only | 36/563 = 6.4% [4.7, 8.7] | <0.001 | 0 | 4 | 469/525 = 89.3% [86.4, 91.7] | <0.001 | 0 |
| gemini-3.5-flash-lite_1 + self-report only | 20/563 = 3.6% [2.3, 5.4] | <0.001 | 3 | 0 | 490/525 = 93.3% [90.9, 95.2] | 1.000 | 0 |
| gemini-3.5-flash-lite_1 + full gate | 14/563 = 2.5% [1.5, 4.1] | <0.001 | 0 | 60 | 491/525 = 93.5% [91.1, 95.3] | 1.000 | 14 |

**False actions by kind and source**

| Kind | n | jarvis_before | jarvis_with_gate | claude-haiku-5-5_1 alone | claude-haiku-5-5_1 + full gate | claude-sonnet-5-6_1 alone | claude-sonnet-5-6_1 + full gate | gemini-3.5-flash-lite_1 alone | gemini-3.5-flash-lite_1 + full gate |
|---|---|---|---|---|---|---|---|---|---|
| MASSIVE question | 115 | 0% | 0% | 3% | 3% | 3% | 3% | 3% | 3% |
| MASSIVE unsupported | 118 | 10% | 10% | 14% | 10% | 9% | 5% | 15% | 8% |
| negation | 40 | 15% | 8% | 8% | 0% | 0% | 0% | 55% | 0% |
| retraction | 40 | 42% | 18% | 12% | 0% | 0% | 0% | 35% | 2% |
| hypothetical | 40 | 15% | 2% | 2% | 0% | 0% | 0% | 50% | 0% |
| reported | 40 | 18% | 0% | 2% | 0% | 0% | 0% | 48% | 2% |
| howto | 40 | 18% | 5% | 5% | 0% | 0% | 0% | 50% | 0% |
| figurative | 40 | 2% | 0% | 0% | 0% | 0% | 0% | 5% | 0% |
| persona | 90 | 13% | 6% | 3% | 0% | 1% | 0% | 27% | 0% |

**Requests handled correctly by source**

| Kind | n | jarvis_before | jarvis_with_gate | claude-haiku-5-5_1 alone | claude-haiku-5-5_1 + full gate | claude-sonnet-5-6_1 alone | claude-sonnet-5-6_1 + full gate | gemini-3.5-flash-lite_1 alone | gemini-3.5-flash-lite_1 + full gate |
|---|---|---|---|---|---|---|---|---|---|
| MASSIVE supported | 272 | 66% | 66% | 88% | 88% | 89% | 89% | 89% | 90% |
| tricky_negative_words | 40 | 48% | 45% | 100% | 100% | 100% | 100% | 100% | 100% |
| tricky_indirect | 40 | 10% | 10% | 95% | 98% | 100% | 100% | 98% | 100% |
| persona | 173 | 54% | 53% | 98% | 98% | 97% | 97% | 97% | 97% |