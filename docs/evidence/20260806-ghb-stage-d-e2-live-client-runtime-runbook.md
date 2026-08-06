# Stage-D e2 Live Client Runtime 运维手册

状态：`PREPARED / ZERO-MODEL ONLY / CANARY-NOT-AUTHORIZED`

本手册把 Stage-D live client 从用户目录迁移到 `ghb-adapter`（`UID 997:GID 988`）可达的运维路径。执行本手册不会签发授权、不会调用 OpenAI、不会运行 Canary、Screen 或 Formal。

## 1. 前置条件

以下命令必须在新 runtime 代码已经提交后执行。工作树中的 `tools/ghb_phase1b/` 必须与 `HEAD` 一致：

```bash
export REPO=/home/lsy/code/codex-workflow
export GENERATION=ghb-stage-d-g10-gpt-5p6-sol-high-e2
export CLIENT_UID=997
export CLIENT_GID=988
export RUNTIME_COMMIT="$(git -C "$REPO" rev-parse HEAD)"
export SHORT_COMMIT="${RUNTIME_COMMIT%%????????????????????????????????}"

git -C "$REPO" diff --exit-code "$RUNTIME_COMMIT" -- tools/ghb_phase1b
git -C "$REPO" diff --cached --exit-code "$RUNTIME_COMMIT" -- tools/ghb_phase1b
test "$(id -u ghb-adapter)" = "$CLIENT_UID"
test "$(id -g ghb-adapter)" = "$CLIENT_GID"
```

任一命令失败即停止。不要通过修改全局 Git `safe.directory`、放宽 `/home/lsy` 权限或把 `ghb-adapter` 加入用户组来绕过失败。

## 2. 部署 root-owned、只读源码 checkout

`authorize_live_run()` 需要读取 Git commit 和工作树状态，因此部署物必须包含独立 `.git`，不能只复制源文件。

```bash
export SOURCE_PARENT=/opt/ghb-stage-d/live-source
export SOURCE_ROOT="$SOURCE_PARENT/$RUNTIME_COMMIT"
export SOURCE_TMP="$SOURCE_ROOT.tmp"

sudo install -d -o root -g root -m 0755 "$SOURCE_PARENT"
sudo test ! -e "$SOURCE_ROOT"
sudo rm -rf -- "$SOURCE_TMP"
sudo git clone --no-local --no-hardlinks --no-checkout "$REPO" "$SOURCE_TMP"
sudo git -C "$SOURCE_TMP" checkout --detach "$RUNTIME_COMMIT"
sudo git -C "$SOURCE_TMP" remote remove origin
sudo chown -R root:root "$SOURCE_TMP"
sudo chmod -R a-w,go+rX,u+rX "$SOURCE_TMP"
sudo mv -- "$SOURCE_TMP" "$SOURCE_ROOT"

sudo /usr/bin/setpriv --reuid="$CLIENT_UID" --regid="$CLIENT_GID" --clear-groups \
  /usr/bin/git -c "safe.directory=$SOURCE_ROOT" -C "$SOURCE_ROOT" \
  status --porcelain=v1 --untracked-files=all
sudo /usr/bin/setpriv --reuid="$CLIENT_UID" --regid="$CLIENT_GID" --clear-groups \
  /usr/bin/git -c "safe.directory=$SOURCE_ROOT" -C "$SOURCE_ROOT" \
  diff --exit-code "$RUNTIME_COMMIT" -- tools/ghb_phase1b
```

两个 Git 命令必须零退出；第一个命令 stdout 必须为空。源码目录不得就地更新；任何新 commit 都部署到新的 `$SOURCE_ROOT`。

## 3. 部署只读 Node/Codex Runtime

当前绑定的 Runtime 来源是 Node `v22.22.2` 和 Codex CLI `0.146.0`。复制整棵绑定 Runtime，不在 live 路径执行 `npm update`。

```bash
export NODE_SOURCE=/home/lsy/.nvm/versions/node/v22.22.2
export NODE_PARENT=/opt/ghb-stage-d/codex-runtime
export NODE_ROOT="$NODE_PARENT/node-v22.22.2-codex-0.146.0"
export NODE_TMP="$NODE_ROOT.tmp"
export CODEX_EXECUTABLE="$NODE_ROOT/lib/node_modules/@openai/codex/bin/codex.js"

sudo install -d -o root -g root -m 0755 "$NODE_PARENT"
sudo test ! -e "$NODE_ROOT"
sudo rm -rf -- "$NODE_TMP"
sudo install -d -o root -g root -m 0755 "$NODE_TMP"
sudo cp -a --reflink=auto "$NODE_SOURCE/." "$NODE_TMP/"
sudo chown -R root:root "$NODE_TMP"
sudo chmod -R a-w,go+rX,u+rX "$NODE_TMP"
sudo mv -- "$NODE_TMP" "$NODE_ROOT"

sudo /usr/bin/setpriv --reuid="$CLIENT_UID" --regid="$CLIENT_GID" --clear-groups \
  /usr/bin/env -i \
  PATH="$NODE_ROOT/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
  "$NODE_ROOT/bin/node" --version
sudo /usr/bin/setpriv --reuid="$CLIENT_UID" --regid="$CLIENT_GID" --clear-groups \
  /usr/bin/env -i \
  PATH="$NODE_ROOT/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" \
  "$CODEX_EXECUTABLE" --version
```

预期分别输出 `v22.22.2` 和 `codex-cli 0.146.0`。这两个 `--version` 命令不执行模型调用。

## 4. 部署 bounded Codex Home

源 Home 只能由运维以 root 读取；命令不打印 `auth.json` 或 `config.toml`。目的目录只允许这两个文件，且由 live client 独占。

```bash
export SOURCE_CODEX_HOME=/tmp/ghb-stage-d-g10-codex-home-r1
export HOME_PARENT=/var/lib/ghb-stage-d/adapter-home
export CODEX_HOME="$HOME_PARENT/$GENERATION-$SHORT_COMMIT"

sudo install -d -o root -g root -m 0755 "$HOME_PARENT"
sudo test ! -e "$CODEX_HOME"
sudo PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$SOURCE_ROOT" \
  /usr/bin/python3.12 - "$SOURCE_CODEX_HOME" "$CODEX_HOME" <<'PY'
import sys
from pathlib import Path
from tools.ghb_phase1b.codex_bridge import prepare_codex_home_snapshot

prepare_codex_home_snapshot(Path(sys.argv[1]), Path(sys.argv[2]))
PY
sudo chown -R "$CLIENT_UID:$CLIENT_GID" "$CODEX_HOME"
sudo chmod 0700 "$CODEX_HOME"
sudo find "$CODEX_HOME" -type f -exec chmod 0600 {} +

sudo /usr/bin/setpriv --reuid="$CLIENT_UID" --regid="$CLIENT_GID" --clear-groups \
  /usr/bin/env -i PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$SOURCE_ROOT" \
  /usr/bin/python3.12 - "$CODEX_HOME" <<'PY'
import json, sys
from pathlib import Path
from tools.ghb_phase1b.codex_bridge import validate_provider_home_shape

print(json.dumps(validate_provider_home_shape(Path(sys.argv[1])), sort_keys=True))
PY
```

输出只允许包含文件名、数量、总字节数和摘要；不得输出凭据内容。

## 5. 部署客户端持久状态和运行根

```bash
export CLIENT_STATE_PARENT=/var/lib/ghb-stage-d/client-state/$CLIENT_UID
export TERMINATION_ROOT="$CLIENT_STATE_PARENT/termination"
export REPLAY_ROOT=/var/lib/ghb-stage-d/replay/$CLIENT_UID
export CANARY_PARENT=/var/lib/ghb-stage-d/canary-runs/$CLIENT_UID

sudo install -d -o root -g root -m 0755 /var/lib/ghb-stage-d/client-state
sudo install -d -o "$CLIENT_UID" -g "$CLIENT_GID" -m 0700 "$CLIENT_STATE_PARENT"
sudo install -d -o "$CLIENT_UID" -g "$CLIENT_GID" -m 0700 "$TERMINATION_ROOT"
sudo install -d -o root -g root -m 0755 /var/lib/ghb-stage-d/replay
sudo install -d -o "$CLIENT_UID" -g "$CLIENT_GID" -m 0700 "$REPLAY_ROOT"
sudo install -d -o root -g root -m 0755 /var/lib/ghb-stage-d/canary-runs
sudo install -d -o "$CLIENT_UID" -g "$CLIENT_GID" -m 0700 "$CANARY_PARENT"

sudo /usr/bin/setpriv --reuid="$CLIENT_UID" --regid="$CLIENT_GID" --clear-groups \
  /usr/bin/env -i PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$SOURCE_ROOT" \
  /usr/bin/python3.12 - <<'PY'
import json, os
from tools.ghb_phase1b.generation_termination import authority_root, get_completion_authority

root = authority_root()
authority = get_completion_authority()
authority.probe()
print(json.dumps({
    "authority_root": str(root),
    "client_uid": os.getuid(),
    "client_gid": os.getgid(),
    "completion_authority_probe": "pass",
    "provider_calls": 0,
}, sort_keys=True))
PY
```

预期 `authority_root=/var/lib/ghb-stage-d/client-state/997/termination`，且 `provider_calls=0`。

## 6. 生成新的 exact argv 和零模型部署记录

新的授权材料必须使用以下路径重新计算摘要；不得复用旧 `/home/lsy/...` 或 `/tmp/...` argv：

```text
/usr/bin/python3.12
$SOURCE_ROOT/tools/ghb_phase1b/codex_bridge.py
--codex-executable $CODEX_EXECUTABLE
--codex-home $CODEX_HOME
--codex-binary-digest <由新路径内容重算>
--codex-home-digest <由 bounded Home 重算>
--timeout-seconds 120
--model gpt-5.6-sol
--reasoning-effort high
```

新的 `replay_registry_path` 必须位于 `$REPLAY_ROOT`，新的 Canary root 必须是 `$CANARY_PARENT` 下尚不存在的单次目录。

在签发任何新 permit 前，还必须完成：

1. 提交并推送新 runtime；
2. 重新生成 source/config/runtime/Home/argv 摘要；
3. 对精确远端 HEAD 和上述部署记录做新的 source-bound 独立审核；
4. 刷新 Completion Authority Attestation；
5. 用户再次批准一次 Canary、最多一次尝试和一次模型调用。

## 7. 失败与清理规则

- 任一 UID/GID、mode、path、Git commit、Runtime/Home/source digest 漂移：停止，不原地补写已签发材料。
- 任一零模型检查失败：不得签发 permit。
- 新 permit 过期：保留“expired-unconsumed”事实，重新走同源 refresh/verify/issue。
- Canary 启动后失败：终止该 Generation，不自动重试。
- 不通过 `chmod 0755 /home/lsy`、全局 `safe.directory=*`、共享用户凭据目录或把服务账号加入 `lsy` 组来修复访问问题。
