| Decides | Input | Correct decision | 95 % interval | Wrongly approved | Expected section cited | Facts stated | Word error rate | Median per turn |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| rules | typed | 40 of 40 (100%) | 91% to 100% | 0 of 33 | 40 of 40 | 12 of 12 | – | 2.1 s |
| rules | clean | 39 of 40 (98%) | 87% to 100% | 0 of 33 | 39 of 39 | 11 of 11 | 4.1% | 1.8 s |
| model | typed | 20 of 40 (50%) | 35% to 65% | 1 of 33 | 19 of 20 | 8 of 8 | – | 7.8 s |

| Decides | Input | Case | Expected | Decided |
|---|---|---|---|---|
| rules | clean | dev-38 | inform | clarify |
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
| model | typed | dev-28 | handover | clarify |
| model | typed | dev-29 | handover | clarify |
| model | typed | dev-31 | handover | clarify |
| model | typed | dev-32 | handover | clarify |
| model | typed | dev-36 | inform | clarify |
| model | typed | dev-37 | inform | handover |
