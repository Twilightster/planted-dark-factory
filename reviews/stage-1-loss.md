# Stage 1 review step 4: measuring both versions at 40eb0ac (work in progress)

`tools/loss.py` was run from a fresh clone at 40eb0ac. The service was started from source on my own port with a fresh data folder. The Builder used seeds 1-6, so I used 71, 83 and 97 at the default size and 109 at the largest. Raw output is in `stage-1-raw/loss-40eb0ac/`.

| Seed, size | Unset (`ahead`): loss | broken | slowest | `baseline`: loss | broken | slowest |
|---|---|---|---|---|---|---|
| 71, default | 33,932,442 | 0 | 0.042 s | 73,930,095 | 0 | 0.047 s |
| 83, default | 35,647,245 | 0 | 0.045 s | 82,287,990 | 0 | 0.061 s |
| 97, default | 33,625,799 | 0 | 0.035 s | 68,081,989 | 0 | 0.031 s |
| default, total | 103,205,486 (-54.0 %) | 0 | 0.045 s | 224,300,074 | 0 | 0.061 s |

The largest size is still to run.
