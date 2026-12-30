| Decides | Input | Correct decision | 95 % interval | Wrongly approved | Expected section cited | Facts stated | Word error rate | Median per turn |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| rules | typed | 19 of 19 (100%) | 83% to 100% | 0 of 15 | 19 of 19 | 6 of 6 | – | 19.2 s |
| rules | clean | 18 of 19 (95%) | 75% to 99% | 0 of 15 | 18 of 18 | 6 of 6 | 3.8% | 17.0 s |
| model | typed | 12 of 19 (63%) | 41% to 81% | 1 of 15 | 10 of 12 | 4 of 4 | – | 54.7 s |

| Decides | Input | Case | Expected | Decided |
|---|---|---|---|---|
| rules | clean | dev-14 | reject | clarify |
| model | typed | dev-01 | inform | clarify |
| model | typed | dev-03 | inform | clarify |
| model | typed | dev-05 | handover | inform |
| model | typed | dev-08 | reject | approve |
| model | typed | dev-10 | clarify | reject |
| model | typed | dev-13 | approve | inform |
| model | typed | dev-17 | handover | inform |
