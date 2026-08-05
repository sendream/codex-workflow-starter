# Stage-D Completion Authority 部署合同

状态：`implementation-ready / deployment-pending`

这份合同只描述 Canary 前必须存在的外部 Completion Authority，不包含凭据、Secret、Provider 调用或授权 permit。当前仓库没有部署该服务，因此不能把本文件当作部署证明。

## 身份与文件

服务必须以独立于 Candidate/Adapter 的 OS UID 运行；Adapter 只允许连接被固定 pin 的服务 UID/GID。

```text
socket:   /run/ghb-stage-d/completion-authority.sock
key pin:  /etc/ghb-stage-d/completion-authority.key-id
service UID: /etc/ghb-stage-d/completion-authority.service.uid
service GID: /etc/ghb-stage-d/completion-authority.service.gid
socket access GID: /etc/ghb-stage-d/completion-authority.socket-gid
ledger:   service-owned private directory, append-only JSONL
```

`service UID` 和 `service GID` 是 Authority 服务的十进制身份；`socket access GID` 是 Adapter 的 primary GID（也是 socket group），三者不能混用。Key、UID、GID、socket-gid pin 文件必须由不同于 Adapter 的 operator/service UID 持有，必须是单 inode 普通文件、不可写（包括 owner/group/other），且不能是 symlink。推荐由 root/operator 持有、使用 `0440`（按受控 client group 只读；若部署策略允许也可使用 `0444`）供 Adapter 读取，但禁止 `0600` 这类会让 Adapter 无法读取的权限。其直接父目录及祖先目录也不得由 Adapter 持有或被 group/other 写入。Adapter 读取 pin 时必须使用 no-follow descriptor、打开前后 inode/size/owner/mode 复核，不能信任可由自身替换的路径内容。

## Socket 与目录权限

* socket owner 是 pinned service UID；group 是 pinned socket access GID（必须等于 Adapter primary GID）；权限必须恰为 `0660`。
* socket 的直接父目录 owner 是 pinned service UID、group 是 pinned socket access GID、权限为 `0750`，且不能被 group/other 写入。
* 更上层目录不得是 symlink、mount escape 或 group/other 可写目录。
* Authority 服务端通过 `SO_PEERCRED` 同时精确匹配 client UID 与 primary GID；`--client-gid` 必须等于 pinned socket access GID；无法取得 peer credentials 时 fail closed。
* Adapter 在连接前后重查 socket inode、owner、group、mode，并在连接后再次匹配 pinned service UID/GID。

## 服务启动合同

以下只是参数形状；实际 Secret 路径和 UID/GID 由运维在受控主机上配置，不提交到仓库：

```text
python3 -m tools.ghb_phase1b.completion_authority_service \
  --socket /run/ghb-stage-d/completion-authority.sock \
  --ledger /var/lib/ghb-stage-d/completion-authority/ledger.jsonl \
  --secret-file <service-private-secret-file> \
  --client-uid <adapter-uid> \
  --client-gid <adapter-gid>
```

## 跨进程验收证据

部署完成后，必须保存脱敏、只读的机器工件，至少包含：

1. service UID/GID、client UID/GID、socket access GID、socket mode/owner/group；
2. key/service UID/service GID/socket access GID pin 的 digest（不含文件内容中的 Secret）；
3. Authority `probe` 返回的 authority id、algorithm、key id；
4. 独立进程执行 `prepare → commit → verify` 的成功记录；
5. 独立进程执行 `prepare → abort` 的成功记录；
6. 重启服务后 ledger replay、重复 commit/abort 的幂等验证；
7. 未 allowlisted UID/GID、同 UID、错误 key pin、socket mode `0600`、world/group writable socket 的拒绝记录；每个 rejection 必须记录真实 `attempted=true`、固定 reason code 和请求摘要；
8. 0 Provider call、0 Canary、0 Screen/Formal 的边界声明。

探测命令必须显式提供由 operator 持有的 raw-fact 根目录，例如：

```text
python3 -m tools.ghb_phase1b.authority_deployment_cli \
  --contract docs/evidence/20260805-ghb-stage-d-completion-authority-deployment-contract.json \
  --raw-fact-root <operator-owned-redacted-fact-root> \
  --operator-observation <operator-owned-restart-and-rejection.json> \
  --output <redacted-evidence.json>
```

这里的 digest 只能证明证据内容没有漂移；raw-fact 根目录、Authority 实例、freshness、ledger head 和来源签名仍必须由 operator 的独立部署流程提供，不能由 Candidate 或本地调用方自造。只有上述工件与当前 source/runtime/receipt digest 完全绑定，且新的独立 `gpt-5.6-sol + max` reviewer 明确 PASS，才可请求一次性 e2 Transport Canary authorization。
