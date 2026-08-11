# Stage-D e4 Clean Source Evidence Review Handoff

## Frozen identities

- Task9 freeze commit/tree: `25d0b3d7dfcffd992a535f017f5e8f565d64ad79` / `e6e50111dc79bffd3b73b6188174bcc68e5faf28`
- Task9 reviewed scope-base commit/tree: `7534f461f8c5a5d69c7bd88b5d33c63c0bcb44f6` / `99a492977565890e1dd11c70bb2da09822b75ee1`
- Task8.8 reviewed baseline commit/tree: `a403161c9a8275b8202a2bbca39edc70711b1736` / `dee41ecd3896bd82226e2d969b1f9fe2fddc1eb3`
- Git object format: `sha1`
- Generation: `ghb-stage-d-g10-gpt-5p6-sol-high-e4`

## Canonical bindings

- Baseline closure: `sha256:870ab86a17d816d4a211a9141d34913670e89558114d6212f3d5299f348cc63b`
- Selector change: `sha256:8f9677b939aeb09eac29145227484ea8675e8ae742a60a276c25928ea6d26b31`
- Post-switch closure: `sha256:caa109cf9b4d029ec54007ec262cfdd0c1612220722f81aab9e7490921331f46`
- Binding file SHA-256: `sha256:4afa3ee800fa965b9b694efea703246a4bd039a9c136a601e4d436e25118d852`
- Source manifest self digest: `sha256:a2dc96b8a1e52611554ad074c3b0ec2178082de00b8a5acf95d87609e8979ac2`
- Source manifest file SHA-256: `sha256:9c6186c1b1e4ac18bf5cc45b9ca4ef1dadc222accd806de68aa4f85bf80c25de`
- Stage-D source digest: `sha256:c352adf40052f77855c63dd355f11fa98b7e7e11269d91611de296def2431005`
- Test Receipt canonical digest: `sha256:37df6db10a00e2d0a9fae1267bc1dc7f9be0630f99110dad62f8432096205c60`
- Test Receipt file SHA-256: `sha256:3889288931b1a368a7c0c3a55379a3fbe4646311a2b55c4d013e8728f8d99838`

## Clean-checkout procedure

The producer used a fresh local clone under an owner-controlled parent. The expanded temporary path is deliberately excluded from authority evidence.

```bash
git clone --local --no-hardlinks --no-checkout --no-tags "$SOURCE_REPOSITORY" "$CHECKOUT"
git -C "$CHECKOUT" checkout --detach 25d0b3d7dfcffd992a535f017f5e8f565d64ad79
git -C "$CHECKOUT" remote remove origin
git -C "$CHECKOUT" for-each-ref --format='delete %(refname)' refs/heads |
  git -C "$CHECKOUT" update-ref --stdin
```

Observed before evidence generation: detached HEAD at the exact freeze commit, tree `e6e50111dc79bffd3b73b6188174bcc68e5faf28`, zero remotes, zero local branches, and zero status bytes.

The independent verifier was then run with the exact freeze, scope-base, and Task8.8 defaults:

```bash
PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 /usr/bin/python3.12 \
  docs/evidence/stage_d_e4_clean_source_verifier.py generate \
  --repo "$CHECKOUT" \
  --binding-out "$STAGING/freeze-evidence-binding.json" \
  --receipt-out "$STAGING/test-receipt.json" \
  --manifest-out "$STAGING/source-evidence.json"
```

The verifier imports no `tools.ghb_phase1b` module. It reads raw commit/tree/blob objects using `git cat-file --batch`, parses SHA-1 tree payloads itself, replays the linear exact-four Task9 docs-only chain, reconstructs all 11 owner records, proves 7 immutable blobs equal, and reconstructs the exact 4-selector record.

The frozen Test Receipt ran `845` tests: `842` executed and `3` skipped, exit `0`. The three deterministic skip reasons are the installed Codex+bubblewrap probe and the two optional historical environment-bound raw-object checks. Their required Task8.8/Task9 identities are reconstructed directly by this verifier instead of being trusted through ambient environment variables.

## Independent reviewer checklist

The reviewer must use a second fresh, detached, no-remote, no-branch local clone and independently prove:

1. The evidence commit has exactly one parent and it is the exact Task9 freeze commit above.
2. The freeze commit has exactly one parent equal to the reviewed Task9 scope base and its tree matches.
3. The Task8.8-to-scope-base ancestry is linear; every non-empty step changes only the active plan and root three; the cumulative path set is exactly those four files.
4. The Task8.8 tracked artifact is exact-six and reconstructs the baseline commit/tree/11-owner closure.
5. The Task9 tracked artifact is canonical exact-eight and contains no Task9 own identity.
6. Raw Git objects reconstruct the exact 11 owners, 7 immutable equality, 4 selector changes, and all three recorded digests.
7. The Task10 binding is canonical exact-ten v2, binds its parent freeze commit/tree and reviewed baseline, and contains neither the evidence commit nor its tree recursively.
8. The Test Receipt has the closed v2 schema and replays with the same `845/842/3` counts, skip reasons, stable streams, runner, environment, source, and test-tree digests.
9. Binding, manifest, receipt, or tracked source-freeze mutation fails the verifier; a missing review keeps the push gate closed.
10. Runtime, runtime tests, starter-pack, benchmark, Task9 freeze artifacts, and Task8.8 baseline artifacts have zero diff from the Task9 freeze commit.
11. No network, push, Host/Home, Authority, Provider/API/model, Canary, Screen, Formal, deployment, or production action occurred.

Only a finding-free `PASS` with Critical/Important=`0/0` may create the separate canonical local review record. Even then the maximum claim is `eligible-to-request-separate-push-authorization`; it is not push authorization or live/deployment authority.

## Explicitly absent

- no remote or push action;
- no Host/Home or credential read;
- no Authority socket, release, permit, or ledger transition;
- no Provider/API/model call;
- no Canary or Screen execution;
- no deployment, Formal, M1/M2, DEP, probation, production, or real business-project validation.
