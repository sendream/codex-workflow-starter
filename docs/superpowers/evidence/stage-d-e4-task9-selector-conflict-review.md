# Stage-D e4 Task 9 Public-Selector Conflict Review

- Fixed clean input：HEAD `83bedc4625d12db67f2b5321ecb6d11ca316350f`；tree `7ab3b9147b7751f5c64f933774a26758c05c95f2`。
- Historical Task8.8 baseline：`bc6689c44095b16e76aa6f7f06a693df21728698` / `dcd81defbb610558aacb0fdeafd4befff87f88d4`；closure `sha256:7b44e963d63e9d132cd659476ece5e80ae5d57b274947957a3d039e6523b916f`。
- Fresh diagnostic patch：`.superpowers/sdd/2026-08-09-stage-d-e4-screen-shadow-implementation/task-9-runtime-v2-pre-switch-conflict.patch`；SHA-256 `d23a8d3cab5097c5f947a61a6420968386199f6b6c5e25a2af6a50d28ac2906f`。
- Fresh report：`.superpowers/sdd/2026-08-09-stage-d-e4-screen-shadow-implementation/task-9-runtime-v2-report.md`；SHA-256 `0560081e2247b02dc03017b822870471ec1944b440f67f458df5c5dac9b3d2f2`。
- Independent verdict：Spec/Plan FAIL，Critical/High/Medium=`1/2/0`。
- Critical：historical e3 acceptance、authorization、route-readiness/readiness-manifest v2 仍依赖 mutable/current `LIVE`；authorization/manifest/boundary/coordinator 缺完整显式 historical e3 public compatibility symbols。
- High：原计划没有 implementable exact symbol mapping；public e3 callables 与 e4 candidates 的 signatures/schemas 不兼容。
- High：非 Task9 production/test callers 仍调用 mutable public names；直接 alias switch 会破坏 full discovery，而让 current public validator 同时接受 e3/e4 又违反 generation-closed 设计。
- Stop state：production changes=`0`，Task9 artifacts=`0`，tracked worktree restored clean；network、Host/Home、Authority、Provider/API/model、Canary、Screen、push 与其他 external actions=`0`。
- Authorization boundary：本结论只授权 exact-seven tracked-doc Task8.7R compatibility plan repair。Task8.7R runtime/tests 在 fresh exact-commit Spec/Plan 与 Critical/High/Medium=`0/0/0` review 前 unauthorized；Task8.8 rebuild、new Task9 scope base、Task9 runtime、Task10+ 与全部 external/model actions blocked/0；`LIVE=e3`。
