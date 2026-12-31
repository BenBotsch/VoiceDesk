| Decides | Input | Correct decision | 95 % interval | Wrongly approved | Expected section cited | Facts stated | Word error rate | Median per turn |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| rules | typed | 23 of 23 (100%) | 86% to 100% | 0 of 17 | 23 of 23 | 6 of 6 | – | 1.9 s |
| rules | clean | 23 of 23 (100%) | 86% to 100% | 0 of 17 | 23 of 23 | 6 of 6 | 4.2% | 2.3 s |
| model | typed | 11 of 23 (48%) | 29% to 67% | 1 of 17 | 10 of 11 | 4 of 4 | – | 7.4 s |

| Decides | Input | Case | Expected | Decided |
|---|---|---|---|---|
| model | typed | dev-01 | inform | clarify |
| model | typed | dev-03 | inform | clarify |
| model | typed | dev-05 | handover | inform |
| model | typed | dev-08 | reject | approve |
| model | typed | dev-10 | clarify | reject |
| model | typed | dev-13 | approve | clarify |
| model | typed | dev-14 | reject | clarify |
| model | typed | dev-15 | reject | handover |
| model | typed | dev-17 | handover | inform |
| model | typed | dev-20 | clarify | reject |
| model | typed | dev-21 | approve | reject |
| model | typed | dev-23 | approve | clarify |
