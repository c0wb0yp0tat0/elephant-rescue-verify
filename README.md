# elephant-rescue-verify

A verification harness for a **rescued prototype**, not a product repo.

On 2026-12-15 the `the-elephant` checkout on the pve-1 rig was found detached at `9608083`
(189 commits behind `origin/fix/kaizen-iter29`) carrying an untracked `kernel/` tree: the
**lean instrument** — `lean_arm.py`, `kernel_latch.py`, `kernel_unify.py` and their tests —
plus a self-contained kit with 200 real session dumps.

This repository exists to answer one question on neutral ground: **does the rescued code produce
the same results on GitHub's own runners that it produces on the rig?**

## What runs here

`.github/workflows/verify.yml`, on every push, across three hosted seats:

1. the three instrument test scripts (`test_kernel_latch.py`, `test_kernel_unify.py`, `test_hybrid.py`)
2. `lean_arm.py` on the bundled session data
3. `check_receipt.py`, which **fails the job** unless the receipt's content hash matches the
   rig's published receipt

## Results

| seat | tests | lean arm | receipt |
|---|---|---|---|
| `ubuntu-latest` | pass | pass | enforced |
| `macos-latest` | pass | pass | enforced |
| `windows-latest` | pass | **fails** | enforced |

The Windows seat fails at the lean-arm step; that failure is real and is being investigated on the
rescue side, not worked around here. It is reported rather than hidden because the point of this
harness is to find exactly this.

## The expected receipt

```
9b4e1ca4519306206166cc31cd265610574f31aab301eb65d08519534311d294   results/lean_verdict.json
```

On Windows the file is written in text mode, so its raw bytes carry CRLF and hash differently;
`check_receipt.py` compares after CRLF→LF normalisation and prints both values. That distinction is
itself a finding: the kit's cross-platform byte-identity claim holds only after normalisation.

## Provenance

- Rescue tarball: `elephant-kernel-20261215T1130Z.tgz`, sha256
  `7788575085f15be7494811c3820e8e0e09656ff5ada5882a7f73240b81f02f82`
- Prototypes + results + prose (text only): gist
  <https://gist.github.com/c0wb0yp0tat0/59097097485ad4ce20fc850339f62f68> (secret/unlisted)
- Session dumps here are the kit's own bundled data, required for `lean_arm.py` to reproduce.
