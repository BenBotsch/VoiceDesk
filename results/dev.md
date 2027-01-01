| Decides | Input | Correct decision | 95 % interval | Wrongly approved | Expected section cited | Facts stated | Word error rate | Median per turn |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| rules | typed | 41 of 42 (98%) | 88% to 100% | 1 of 35 | 41 of 41 | 12 of 12 | – | 1.7 s |
| rules | clean | 40 of 42 (95%) | 84% to 99% | 1 of 35 | 40 of 40 | 11 of 11 | 3.8% | 2.5 s |
| model | typed | 22 of 42 (52%) | 38% to 67% | 1 of 35 | 20 of 22 | 8 of 8 | – | 7.2 s |

| Decides | Input | Case | Expected | Decided |
|---|---|---|---|---|
| rules | typed | dev-42 | clarify | approve |
| rules | clean | dev-38 | inform | clarify |
| rules | clean | dev-42 | clarify | approve |
| model | typed | dev-01 | inform | clarify |
| model | typed | dev-03 | inform | clarify |
| model | typed | dev-05 | handover | inform |
| model | typed | dev-08 | reject | approve |
| model | typed | dev-10 | clarify | reject |
| model | typed | dev-13 | approve | clarify |
| model | typed | dev-15 | reject | handover |
| model | typed | dev-20 | clarify | reject |
| model | typed | dev-21 | approve | handover |
| model | typed | dev-23 | approve | clarify |
| model | typed | dev-26 | handover | clarify |
| model | typed | dev-27 | approve | reject |
| model | typed | dev-28 | handover | clarify |
| model | typed | dev-29 | handover | clarify |
| model | typed | dev-31 | handover | inform |
| model | typed | dev-32 | handover | clarify |
| model | typed | dev-36 | inform | clarify |
| model | typed | dev-37 | inform | handover |
| model | typed | dev-40 | handover | inform |
| model | typed | dev-42 | clarify | reject |
