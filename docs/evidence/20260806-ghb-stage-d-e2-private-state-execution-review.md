# Task 10 独立 Host Evidence Reconstruction Review

## 1. 审计身份与结论摘要

- 审计角色：隔离、只读的 Task 10 execution-evidence reviewer。
- 审计完成时间：`2026-08-07T08:21:32Z`。
- 仓库：`/home/lsy/code/codex-workflow`。
- Controller HEAD：`57af3ab3283c4ee33fe1505012e9f02731a77a29`。
- Task 8 冻结实现提交：`b08dde75b4c913051cbfa54cb6210c1aedab9745`。
- 被审查部署 Runtime 提交：`bd619065577d2d4d5c6d6fb2b0d54161f9146d50`。
- Deployment Record digest：`sha256:db9ba06a55591388676a454fc9b69ff79b4dd241076e3dadcab12044406fbbf8`。
- Task 9 run id：`20260807T075918Z-172512d71ee247c298ac5d0b8aa3561c`。
- 证据目录：`/var/lib/ghb-stage-d/deployment-reviews/sha256:db9ba06a55591388676a454fc9b69ff79b4dd241076e3dadcab12044406fbbf8/20260807T075918Z-172512d71ee247c298ac5d0b8aa3561c`。
- 独立重算器：`/tmp/ghb-task10-review-RuBmjOvE/reconstruct.py`；它没有导入或执行证据包中的 runner/verifier，仅以 Python 标准库读取证据 bytes 并重建 schema、摘要和 typed leaves。

独立性声明：本结论没有把 `task_plan.md`、`findings.md`、`progress.md`、source-review 的 `verdict=PASS`、stdout 的 `status=pass`、runner transcript 的 `envelope=success` 或 operator prose 当成证据叶。它们只在所有原始文件、闭合 schema、交叉绑定和 11 个 typed leaves 重算完成后作为派生一致性项检查。没有调用 Provider、模型、Canary、Screen、Formal、live Authority mutation 或网络端点。

结论：证据包的闭合库存、权限、所有可用摘要、冻结源码、提交绑定、FD 前后身份、exact argv、child 身份/环境/网络、私有状态 typed leaves、stdout/stderr/exit 关系均可独立重建，未发现矛盾或 load-bearing 缺口。存在 1 项不阻塞 PASS 的审查过程访问范围 Minor，详见 M-01。

## 2. 访问与变更边界

### 实际读取

1. 仓库内：
   - `docs/superpowers/plans/2026-08-06-stage-d-private-deployment-evidence-closure.md` 的全局约束、Task 8–10、verification matrix；
   - `docs/superpowers/specs/2026-08-06-stage-d-private-deployment-evidence-closure-design.md` 全文；
   - `docs/evidence/20260806-ghb-stage-d-e2-private-state-source-review.json`；
   - Git objects 中三个精确提交、冻结 runner/verifier/test bytes、`tools/ghb_phase1b/**` Runtime bytes及 Test Receipt 路径；
   - Git metadata（HEAD、status、commit graph、tree/diff）。
2. 精确证据目录内全部 12 个文件：`SHA256SUMS`、`deployment-record.json`、`execution-record.json`、`exit-code.txt`、`input-binding.json`、`runner.py`、`runner.sha256`、`source-review.json`、`stderr.txt`、`stdout.json`、`verifier.py`、`verifier.sha256`。
3. `/tmp/ghb-task10-independent-evidence-review-brief.md`、`/tmp/ghb-task10-review-RuBmjOvE/reconstruct.py` 及本报告。
4. 过程披露：平台要求的两个 workflow instruction 文件，以及相邻 evidence parent/digest directory 的 `stat(2)` metadata；详见 M-01。

### 明确未读取或调用

- 未读取 Provider Home、`auth.json`、任何 credential file、Authority private storage、`/home/lsy/codex-cli-sensitive-export.json`、部署 Source 的 host 路径或其他 run 的内容。
- 没有打开 `input-binding.json` 中记载的原始 Deployment Record 路径；只审查包内 immutable copy。
- 没有调用网络、Provider、模型、Canary、Screen、Formal 或 live Authority；没有执行冻结 verifier，因为它会访问私有域和 Authority socket。
- 没有修改仓库、Git state、证据目录、权限、服务、进程或部署状态。唯一写入为允许的 `/tmp/ghb-task10-review-RuBmjOvE/reconstruct.py` 和本报告。最终 `git status --porcelain=v1 --untracked-files=all` 为空。

## 3. Repository/source binding

| 项 | 独立结果 |
|---|---|
| 当前 HEAD | 精确为 `57af3ab3283c4ee33fe1505012e9f02731a77a29`；worktree clean |
| object 存在性 | `57af3ab…`、`b08dde75…`、`bd619065…` 均为 commit object |
| ancestry | `git merge-base bd619065… b08dde75…` 返回 `bd619065…`；`b08dde75…` 是 Controller HEAD ancestor |
| Runtime/Test Receipt drift | `git diff --quiet bd619065… b08dde75… -- tools/ghb_phase1b docs/evidence/20260805-ghb-stage-d-test-receipt.json` 返回 0；到 Controller HEAD 同样返回 0 |
| Task 8 到 HEAD review-source drift | runner、verifier、test、Runtime、Test Receipt 的限定 diff 返回 0 |
| evidence runner bytes | `sha256:ffa80457a9d7f28e894afdd905ca289df59aa5bcdb53c1ae26d8444c986262c9`，与 `b08dde75…` 和 HEAD blob 相同 |
| evidence verifier bytes | `sha256:1b4a897f02cb2460e26a85e153795f1614c307c1dacc4f7ce242d0e0a424609c`，与 `b08dde75…` 和 HEAD blob 相同 |
| frozen test blob | `sha256:2f9987ace27ba4b3929bb510c4e22d95622ac7828de6b9432135f0976ded7214`；不属于执行包库存 |
| source-review bytes | evidence、Controller HEAD tracked file均为 `sha256:f64e561ddd185cc54e2b1b1b5e019318d2553c8492d6a47c31627d197f5de457` |
| Stage-D Source Digest | 从 `bd619065…` Git tree 独立选择 36 个 `tools/ghb_phase1b` 非 tests/非 pycache 的 `.py`/`.json` entries，按路径、NUL、file SHA-256 bytes、NUL 重算为 `sha256:23831d1dfb89162d10538e7f759483f362e61b8e7a5bb17a3204b72342ee472a` |

`bd619065…` 到冻结实现、再到 Controller HEAD 的 Runtime/Test Receipt closure 无相关 source drift。reviewer 直接检查了 evidence 中冻结 runner/verifier 的执行、FD、私有路径扫描、网络和输出逻辑；没有以已有 source-review PASS 代替该检查。

## 4. 证据库存、权限与摘要

证据目录为 root:root、mode `0555`。精确库存为 12 个普通文件；每个文件均 root:root、mode `0444`、link count 1，无 symlink、目录、额外文件或缺失文件。`SHA256SUMS` 有精确 11 行，ASCII、末尾 LF、按文件名排序、覆盖除自身外的全部文件且没有未知/重复/self entry。

| 文件 | bytes | SHA-256（裸 hex） |
|---|---:|---|
| `SHA256SUMS` | 898 | `541caabf585f4d49c6de658392cafb4cc5d2f85d19234007372e8ce70e5fafec` |
| `deployment-record.json` | 5813 | `db9ba06a55591388676a454fc9b69ff79b4dd241076e3dadcab12044406fbbf8` |
| `execution-record.json` | 3399 | `ade0bffef8cc1b4450be9d8c876a21fc93bda5b48dc65f24f2ac58ce0c6e53df` |
| `exit-code.txt` | 2 | `9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa` |
| `input-binding.json` | 1312 | `027ee9646b08152a300eb23467a9fbda021fe5c0a134faa0727397943d002fdc` |
| `runner.py` | 69045 | `ffa80457a9d7f28e894afdd905ca289df59aa5bcdb53c1ae26d8444c986262c9` |
| `runner.sha256` | 72 | `7e3410b1c704ddd0bd8ebf116def066043b632f4d00f70022966dc99aa9158b2` |
| `source-review.json` | 780 | `f64e561ddd185cc54e2b1b1b5e019318d2553c8492d6a47c31627d197f5de457` |
| `stderr.txt` | 0 | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `stdout.json` | 6360 | `42af940bfb79af579347f842b6efd550616783d2ea0dbd139e3a4428d1d81143` |
| `verifier.py` | 113802 | `1b4a897f02cb2460e26a85e153795f1614c307c1dacc4f7ce242d0e0a424609c` |
| `verifier.sha256` | 72 | `a10a6ffff2e3224fbae8f8fe0e7b4fbfc21894f8c6ea80bf414ec85d7f61e008` |

单独供应的 `SHA256SUMS` file digest 是 `sha256:541caabf585f4d49c6de658392cafb4cc5d2f85d19234007372e8ce70e5fafec`，与独立重算完全相同。

## 5. JSON canonicalization 与 closed schemas

所有 JSON 都以 duplicate-key rejection、non-finite rejection、浮点拒绝和精确字段集合验证。结果：

| 文件 | canonical bytes 结果 | schema 结果 |
|---|---|---|
| `source-review.json` | 精确 canonical，无 LF | closed；review verdict 仅作 runner precondition，不作证据叶 |
| `input-binding.json` | 精确 canonical，无 LF | closed；17 fields，所有固定值和路径字符串匹配 |
| `execution-record.json` | 精确 canonical，无 LF | closed；18 fields、5 个 source roles、固定 transcript schema |
| `stdout.json` | 精确 `canonical-json + LF`，仅一行 | closed；24 top-level fields、11 个有序 typed checks、每项 result fields 精确 |
| `deployment-record.json` | 原始 bytes 非 canonical | closed；这是 frozen public record 的原始、file-digest-bound copy；runner/verifier 明确以 `canonical=False` 接受它，所有嵌套字段和值仍独立闭合验证 |

另外独立重算：

- `exact_argv_digest = sha256:5a7787e60e04f4faf0a66c675688a1dd7cb891e0f02c9da867496e2f13bcb67e`；
- `binding_set_digest = sha256:df5c5551c27fdadc0f3a238aabe17329a7675f78502ed1f6250f3a982e4c464f`；
- Provider Home aggregate digest = `sha256:308743407637367f2ab004187ccd59f1b2c5ea759370448d7807d11e919a2e23`；
- Authority closed projection digest = `sha256:37898055a2868abfba0d2a50fb5b6d98d986041891ee54bef9c79a3843036df0`。

## 6. Runner、FD 与 transcript 重建

### exact child argv

```text
/usr/bin/unshare
--net
--
/usr/bin/setpriv
--reuid=997
--regid=988
--clear-groups
--no-new-privs
--inh-caps=-all
--ambient-caps=-all
--bounding-set=-all
/usr/bin/env
-i
PYTHONDONTWRITEBYTECODE=1
PYTHONPATH=/opt/ghb-stage-d/live-source/bd619065577d2d4d5c6d6fb2b0d54161f9146d50
LC_ALL=C.UTF-8
/usr/bin/python3.12
/proc/self/fd/6
--binding-fd
10
--deployment-record-fd
4
```

`close_fds=true`；pass roles 精确为 `verifier`、`input-binding`、`deployment-record`。源码将相应真实 FD 直接传给 `build_child_argv()` 和 `pass_fds`；verifier 又拒绝除 stdio 和这三个 FD 外的任何继承 descriptor。

### held source pre/post identity

下表每一项的 before 与 after 完全相同；摘要同时与包内 bytes 或输入 binding bytes 重算一致。

| role | device | inode | mode | uid:gid | links | size | digest |
|---|---:|---:|---:|---:|---:|---:|---|
| deployment-record | 2096 | 2443394 | 0444 | 0:0 | 1 | 5813 | `sha256:db9ba06a…fbbf8` |
| input-binding | 2096 | 2475073 | 0600 | 0:0 | 1 | 1312 | `sha256:027ee964…02fdc` |
| runner | 2096 | 2475060 | 0444 | 0:0 | 1 | 69045 | `sha256:ffa80457…62c9` |
| source-review | 2096 | 2475063 | 0444 | 0:0 | 1 | 780 | `sha256:f64e561d…e457` |
| verifier | 2096 | 2475062 | 0444 | 0:0 | 1 | 113802 | `sha256:1b4a897f…609c` |

`input-binding` 在 child 执行前后为 runner-owned `0600`，freeze 后当前包文件为 `0444`；该 mode 转换由已审查 runner 在 transcript/source postflight 结束后统一执行，因此不是漂移。

### stdout/stderr/exit

- child completion：`exited`；return code `0`；deadline `120`；process-group termination `not-required`；executor error `null`；integrity errors `[]`。
- `stdout.json`：6360 bytes，digest `sha256:42af940b…d81143`，精确一行 canonical JSON。
- `stderr.txt`：0 bytes，digest `sha256:e3b0c442…b855`。
- `exit-code.txt`：精确 bytes `0\n`，digest `sha256:9a271f2a…86aa`。
- execution transcript 的 size/digest 与三个原始工件逐字节一致。`started_at_utc=2026-08-07T07:59:18Z` 与 run-id 时间前缀一致；`finished_at_utc` 不早于 start。

## 7. Typed-leaf 独立重建

下表不使用顶层 `status`、runner summary 或现成 gate conclusion。每个 source digest 都由对应 result/原始 bytes 重算。

| # | check | 独立重建的 typed leaf | 重算 source digest | 结果 |
|---:|---|---|---|---|
| 1 | input-deployment-binding | Runtime `bd619065…`；Source、Binding Set、Exact Argv 四项精确绑定；Deployment Record 原始 bytes digest匹配 | `sha256:db9ba06a55591388676a454fc9b69ff79b4dd241076e3dadcab12044406fbbf8` | 满足 |
| 2 | process-contract | UIDs=`[997,997,997,997]`；GIDs=`[988,988,988,988]`；groups=`[]`；五组 capability=0；NNP=1；cwd=`/`；umask=`0077`；closed env 精确三项 | `sha256:751e69b29e1cdd0018555f033b375dff7f985e5d2b7eef6f213a3d1db54f076f` | 满足 |
| 3 | network-namespace | parent inode `4026531840`，child inode `4026532231`，两者不同；interfaces=`[lo]`；IPv4/IPv6 external routes 均空 | `sha256:89aada86b137538af7da7d6a7b8c8ef3925219964c48c29ff9146ad769dd45f4` | 满足 |
| 4 | verifier-binding | inherited FD 的 device/inode/mode/owner/link/size/mtime/ctime 与 runner pre/post fact 相同；read-only；bytes digest匹配冻结 source | `sha256:1b4a897f02cb2460e26a85e153795f1614c307c1dacc4f7ce242d0e0a424609c` | 满足 |
| 5 | deployed-source | host leaf记录 exact path、Git HEAD `bd619065…`、clean、remote count 0；reviewer另从 commit tree 的 36 entries重算 Source Digest | `sha256:23831d1dfb89162d10538e7f759483f362e61b8e7a5bb17a3204b72342ee472a` | 满足 |
| 6 | provider-home | exact path；UID:GID `997:988`；home `0700`；仅 `auth.json`；file `0600`、link 1、4344 bytes；credential content未输出/未解释；aggregate算法独立重算 | `sha256:308743407637367f2ab004187ccd59f1b2c5ea759370448d7807d11e919a2e23` | 满足 |
| 7 | termination-root | exact path；UID:GID `997:988`；mode `0700`；device `2096`、inode `2443389`；canonical fact重算 | `sha256:7ff27258dcd340435257eb38bf98924bcdb6436b69271d2b17346e16afdc373f` | 满足 |
| 8 | authority-probe | 仅 closed projection：固定 authority/algorithm、digest-shaped key/ledger、ready、append-only、client identity；projection canonical digest重算 | `sha256:37898055a2868abfba0d2a50fb5b6d98d986041891ee54bef9c79a3843036df0` | 满足 |
| 9 | replay-target | 从 Deployment Record 派生 exact parent/name；target=`absent`；canonical fact重算 | `sha256:3a44f99fc945ca9bdcaac7cb25f6fa7e7526fbb9437dca729f121112b384b312` | 满足 |
| 10 | canary-target | 从 Deployment Record 派生 exact parent/name；target=`absent`；canonical fact重算 | `sha256:0eef623e305e3e3979ecba409ec5cc256b8bddb5703f0357821dad9575d68bda` | 满足 |
| 11 | claim-boundary | 只含 verifier-local Provider/Canary not-invoked、exact replay/Canary absent、Deployment Record Canary blocked | `sha256:fbc011ee09ee045690af616a3ead0c8a5fc52203b834f1d2c9b9a03554185175` | 满足 |

随后才检查顶层派生字段与上述 leaves 完全一致；顶层 `status=pass` 没有参与任何 leaf 的成立。

## 8. Source、网络、私有状态与 non-invocation 评估

冻结 runner 只创建新 evidence run、打开和保持 reviewed bytes、构造 exact `unshare -> setpriv -> env -i -> python FD` argv、捕获受限 transcript、postflight 相同 FD、生成 SHA256SUMS并冻结权限。它不进入 Provider Home、不调用 Authority、不重写 verifier status。

冻结 verifier：

- 在任何 deployed runtime import/Authority probe 前安装 socket audit hook，只允许 `AF_UNIX`；
- 运行在新的 net namespace，child leaf仅有 `lo` 且无 external route；
- deployed import allowlist禁止 `adapter`、`authorization`、`authority_deployment`、`coordinator`、`live_boundary`、`transport_canary`；
- 唯一 `Popen` 路径是固定、closed-env 的 `/usr/bin/git` source inspection；
- 对 Provider Home 使用 descriptor-relative、`O_NOFOLLOW`、single-link、双扫描和 deployed shape compatibility check；`validate_provider_home_shape()`只对 bytes做摘要，不解析 credential semantics；
- 对 Termination/Replay/Canary 使用 held directory chain、owner/mode检查、binding recheck和 exact-target `lstatat`；
- 唯一运行时 socket call是 fixed external Completion Authority 的 `probe` 操作，经 `AF_UNIX`、peer identity与closed projection约束；没有 Permit、prepare、commit、attest或Canary路径。

因此证据支持的 non-invocation 只限于：本 verifier 没有执行 Provider/Canary invocation；该 exact replay target 和 Canary target 在观察时不存在；Deployment Record 将 Canary标为 blocked。它不支持任何 host-global Provider-call history、Provider health 或其他进程历史结论。

包内没有 `auth.json` 文件、credential content、Authority private key/ledger bytes或原始 Authority response。credential file content SHA-256 是 source-bound observation leaf，原始 bytes按设计不在包内，reviewer没有也不应重算它；可用的 Provider aggregate digest已经从 name/content-digest/size三元组重算。Authority底层私有状态同理不在包内；可用的closed projection digest已经重算。这两项不要求私有 bytes即可完成本审查，也不构成 evidence gap。

## 9. Mechanical command ledger

下表记录本审查实际执行的 shell command/command group、退出码和关键机械结果。所有未特别注明的 content-inspection 命令均为只读。`R` 表示仓库根，`E` 表示精确 evidence directory，`S` 表示新建 scratch directory。

| ID | 命令或命令组 | exit | 结果 |
|---|---|---:|---|
| C01 | `sed -n 1,240p .../using-superpowers/SKILL.md` | 0 | 平台 workflow 初始化；见 M-01 |
| C02 | `wc -l -c /tmp/ghb-task10-independent-evidence-review-brief.md && sed -n 1,260p ...` | 0 | brief 72 lines / 5383 bytes，完整读取 |
| C03 | `mktemp -d /tmp/ghb-task10-review-XXXXXXXX` | 0 | `S=/tmp/ghb-task10-review-RuBmjOvE` |
| C04 | `git rev-parse --show-toplevel; git rev-parse HEAD; git cat-file -t <3 commits>` | 0 | exact root/HEAD；三者均 commit |
| C05 | `git status --porcelain=v1 --untracked-files=all` | 0 | 空 |
| C06 | 两组 `git diff --name-status`（b08↔bd、bd↔HEAD） | 0 | review docs/root state有历史变化；用于定位，不作证据 |
| C07 | `git log --oneline --decorate --graph --all -n 15` | 0 | controller/review commit链定位 |
| C08 | 两次 `git merge-base --is-ancestor` | 0（内部结果 1/0） | b08不是bd祖先；bd是HEAD祖先 |
| C09 | `stat E; find -P E -mindepth 1 ... | sort` | 0 | 12 files；E 0555，files 0444，root:root |
| C10 | `wc -l -c` 对 plan/design/source-review | 0 | 648/33273、371/16326、0/780 |
| C11 | `git show -s --format=...` 对三个 commits | 0 | exact SHA/parent/tree/time/subject |
| C12 | `rg -n` 搜索 plan/design headings与合同词 | 0 | 定位 Task 10和设计合同 |
| C13 | `sed -n 1,420p <design>` | 0 | design全文 |
| C14 | `sed -n '1,24p;521,612p;631,648p' <plan>` | 0 | 全局边界、Task 8–10、matrix |
| C15 | `sha256sum E/*` | 0 | 12个文件摘要，见 §4 |
| C16 | `sed -n 1,200p E/SHA256SUMS` | 0 | 11行闭合清单 |
| C17 | `sha256sum <repo source-review>; sed -n 1,20p ...` | 0 | `f64e561d…e457` |
| C18–C21 | `jq .` 分别读取 binding/execution/stdout/deployment | 127 各一次 | 本机无 jq；无证据变化 |
| C22–C25 | `python3 -m json.tool` 分别读取上述四文件 | 0 各一次 | 全部可解析 |
| C26 | 三次 `git show b08:<runner|verifier|test> | sha256sum` | 0 | `ffa80457…`、`1b4a897f…`、`2f9987ac…` |
| C27 | `git diff --quiet/name-status bd b08 -- tools/ghb_phase1b <receipt>` | 0 | 无 Runtime/receipt drift |
| C28 | `git diff --quiet/name-status b08 HEAD -- runner verifier test Runtime receipt` | 0 | 无 relevant drift |
| C29 | 三次 `git show HEAD:<review|runner|verifier> | sha256sum` | 0 | 与 evidence/reviewed digests相同 |
| C30–C39 | `rg -n` 与分段 `sed -n` 检查 evidence runner/verifier constants、schemas、transcript、held sources、freeze、private scans、process/network、authority、main | 0（每次） | 静态执行路径和闭合合同已检查；较大首轮输出被工具截断的区段均以更小范围命令重新读取 |
| C40 | `stat -c ... E E/*` | 0 | exact current inode/type/mode/owner/link/size |
| C41 | `stat -c ... <deployment-reviews parent> <digest dir>` | 0 | 仅相邻目录 metadata；见 M-01 |
| C42 | 独立 `reconstruct.py` 初版 | 0 | inventory 12、SHA entries 11、typed leaves 11，全部成立 |
| C43 | `git ls-tree -r bd -- tools/ghb_phase1b` | 0 | Runtime tree闭合列举 |
| C44 | `git grep -n -E ... bd -- codex_bridge/frozen_inputs/generation_termination` | 0 | 定位所有敏感调用路径 |
| C45 | Python AST静态读取 evidence runner/verifier | 0 | runner唯一敏感 call为Popen child；verifier敏感 calls限定 source Git/shape/Authority probe |
| C46 | 三组 `git show bd:<runtime module> | sed -n ...` | 0 | 读取 exact deployed helper bytes与函数实现 |
| C47 | `git merge-base --is-ancestor b08 HEAD; git merge-base bd b08` | 0 | b08祖先关系成立；merge-base=bd |
| C48 | `git show --stat/name-status HEAD` | 0 | HEAD精确为Task 9 record commit |
| C49 | `rg -l <run-id|SHA digest> --glob !root-state-files . | sort` | 0 | 无额外tracked artifact；brief和external包构成exact handoff |
| C50 | 两次 `git diff --quiet bd <b08|HEAD> -- Runtime receipt` | 0 | 两次均0 |
| C51 | `rg -n` sensitive calls；`sed -n 620,810p verifier`; `git grep` runtime top-level calls | 0 | Provider/Canary不在实际call path；Authority仅probe |
| C52 | `git show bd:frozen_inputs.py | sed -n 184,242p` | 0 | 独立Source Digest算法取得 |
| C53 | Python + `git ls-tree/cat-file` 重算 Stage-D Source Digest | 0 | 36 entries；`sha256:23831d1d…472a` |
| C54 | 加强后的独立 `reconstruct.py` | 0 | 全闭合schema/固定值/typed leaves成立 |
| C55 | `date -u` | 0 | `2026-08-07T08:21:32Z` |
| C56 | 独立 `reconstruct.py >/dev/null` | 0 | 重复稳定 |
| C57 | `git status ...; sha256sum E/{SHA256SUMS,execution-record,stdout,stderr,exit-code}` | 0 | worktree空；摘要稳定 |
| C58 | Python canonical equality check（5个JSON） | 0 | review/binding/execution exact；stdout exact+LF；deployment raw noncanonical |
| C59 | `sed -n 1,260p .../verification-before-completion/SKILL.md` | 0 | 平台 completion verification；见 M-01 |
| C60 | 最终完整独立 `PYTHONDONTWRITEBYTECODE=1 python3 S/reconstruct.py` | 0 | result PASS；12 inventory、11 SHA entries、11 typed leaves；所有摘要见§4/§7 |

`apply_patch` 仅创建/更新 `S/reconstruct.py` 和本报告，不是 shell evidence command；未写入仓库或 evidence。

### 不可访问/不可从包内重算项

- 无 required evidence file inaccessible；12/12 均可读。
- `auth.json` content digest无法由包内 bytes直接重算，因为 content按设计禁止包含；只作为 source-bound descriptor scan leaf，Provider aggregate digest可重算。
- Authority key/ledger背后的 private storage及原始response无法由包内 bytes重算，因为按设计禁止包含；closed projection digest可重算。
- 以上两项不是 Task 10所需私有bytes，也没有触发 live access；若要求把它们作为 reviewer直接可读原始证据，将与明确的credential/Authority边界冲突。

## 10. Findings

### Critical

无。计数：0。

### Important

无。计数：0。

### Minor

#### M-01 — 审查过程发生非证据、只读的相邻/平台路径访问

具体证据：在读取 brief 前，平台技能发现流程读取了 `/home/lsy/.codex/plugins/cache/superpowers-marketplace/superpowers/6.2.0/skills/using-superpowers/SKILL.md`；定稿前读取了同目录的 `verification-before-completion/SKILL.md`。另有一个 `stat` 命令读取了 exact run directory相邻的 `/var/lib/ghb-stage-d/deployment-reviews` 与 deployment-digest directory metadata。没有枚举其他 run、没有读取任何这些目录中的文件，也没有触及 Provider Home、credential或Authority private path。这些读取没有作为证据叶或精确值来源。

影响：这是相对于 brief “repository / exact evidence directory / scratch only”字面范围的过程性 over-read，应披露；它没有扩大到禁止的私有数据、没有影响证据可重建性，也不阻塞 PASS。

计数：1。

### Observation

1. credential content和Authority private bytes刻意缺席，正是设计的脱敏边界；本审查重算所有 available digests，不把缺席字节伪装为“未读取credential”。
2. raw Deployment Record不是canonical JSON，但其 raw file digest固定且schema完全闭合；生成的 review/binding/execution/stdout均满足各自canonical合同。
3. root/operator属于设计显式信任边界。本报告不声称证据可抵抗恶意root，也不把该信任扩展为Provider或主机全局历史证明。

## 11. 明确 claim boundary

本 PASS 只支持以下三项，且仅限这个 deployment record 与这个 verifier run：

```text
exact bd619065 deployment private-state evidence is reconstructible
F74 is closed for this deployment record and this verifier run
new Canary preparation review may begin
```

它明确不支持、也不授权：

- M0 或 Instrument Attestation；
- Canary execution 或 Canary authorization；
- Screen 或 Formal；
- production readiness、production adoption 或任何生产结论；
- Provider health；
- host-global Provider-call history，或从 Deployment Record 的历史 `provider_calls=0` 外推的全局结论。

Canary仍为 blocked；后续若开始 preparation review，仍需新的、独立的条件检查与明确用户授权。本审查本身不构成该授权。

REVIEWER_VERDICT: PASS
