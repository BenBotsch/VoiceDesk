| Decides | Input | Correct decision | 95 % interval | Wrongly approved | Expected section cited | Facts stated | Word error rate | Median per turn |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| rules | typed | 27 of 27 (100%) | 88% to 100% | 0 of 20 | 27 of 27 | 6 of 6 | – | 1.8 s |
| rules | clean | 27 of 27 (100%) | 88% to 100% | 0 of 20 | 27 of 27 | 6 of 6 | 4.5% | 1.9 s |
| model | typed | 13 of 27 (48%) | 31% to 66% | 1 of 20 | 12 of 13 | 4 of 4 | – | 8.1 s |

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
| model | typed | dev-26 | handover | clarify |
| model | typed | dev-27 | approve | handover |
