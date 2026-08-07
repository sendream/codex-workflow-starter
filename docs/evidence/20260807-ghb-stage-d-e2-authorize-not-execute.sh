#!/usr/bin/env bash
set -euo pipefail

# Task 12 only: refresh Authority and issue/verify one package. Never invoke Canary.
if [[ ${EUID} -ne 0 ]]; then
  echo "must run as root" >&2
  exit 2
fi

REPO=/home/lsy/code/codex-workflow
PARENT=/var/lib/ghb-stage-d/client-state/997/pre-canary
RUN_ID="$(/usr/bin/date -u +%Y%m%dT%H%M%SZ)-$(/usr/bin/python3.12 -c 'import secrets; print(secrets.token_hex(6))')"
RUN_ROOT="${PARENT}/${RUN_ID}"
REFRESH="${RUN_ROOT}/authority-refresh-package.json"
LIVE="${RUN_ROOT}/authority-live-verification.json"
REVIEW="${RUN_ROOT}/current-prelive-review.json"
PACKAGE="${RUN_ROOT}/authorization-package.json"
VERIFICATION="${RUN_ROOT}/authorization-verification.json"

if [[ -L "${PARENT}" ]]; then
  echo "pre-canary parent must not be a symlink" >&2
  exit 3
fi
/usr/bin/install -d -o 997 -g 988 -m 0700 "${PARENT}"
read -r parent_uid parent_gid parent_mode < <(/usr/bin/stat -c '%u %g %a' "${PARENT}")
if [[ "${parent_uid}:${parent_gid}:${parent_mode}" != "997:988:700" ]]; then
  echo "pre-canary parent identity drifted" >&2
  exit 3
fi
/usr/bin/install -d -o 997 -g 988 -m 0700 "${RUN_ROOT}"
/usr/bin/install -o 997 -g 988 -m 0600 \
  "${REPO}/docs/evidence/20260807-ghb-stage-d-e2-current-prelive-review.json" \
  "${REVIEW}"
/usr/bin/install -o 0 -g 0 -m 0444 \
  "${REPO}/docs/evidence/20260807-ghb-stage-d-e2-refresh-authority.py" \
  "${RUN_ROOT}/refresh-authority.py"
/usr/bin/install -o 0 -g 0 -m 0444 \
  "${REPO}/docs/evidence/20260807-ghb-stage-d-e2-issue-canary-authorization.py" \
  "${RUN_ROOT}/issue-authorization.py"
/usr/bin/install -o 0 -g 0 -m 0444 \
  "${REPO}/docs/evidence/20260807-ghb-stage-d-e2-verify-canary-authorization.py" \
  "${RUN_ROOT}/verify-authorization.py"

run_client() {
  /usr/bin/unshare --net -- \
    /usr/bin/setpriv \
      --reuid=997 \
      --regid=988 \
      --clear-groups \
      --no-new-privs \
      --inh-caps=-all \
      --ambient-caps=-all \
      --bounding-set=-all \
    /usr/bin/env -i \
      PYTHONDONTWRITEBYTECODE=1 \
      LC_ALL=C.UTF-8 \
    /usr/bin/python3.12 "$@"
}

run_client "${RUN_ROOT}/refresh-authority.py" --output "${REFRESH}"
run_client "${RUN_ROOT}/verify-authorization.py" refresh \
  --refresh "${REFRESH}" --output "${LIVE}"
run_client "${RUN_ROOT}/issue-authorization.py" \
  --refresh "${REFRESH}" \
  --live-verification "${LIVE}" \
  --review "${REVIEW}" \
  --output "${PACKAGE}"
run_client "${RUN_ROOT}/verify-authorization.py" authorization \
  --refresh "${REFRESH}" \
  --live-verification "${LIVE}" \
  --review "${REVIEW}" \
  --package "${PACKAGE}" \
  --output "${VERIFICATION}"

(
  cd "${RUN_ROOT}"
  /usr/bin/sha256sum \
    authority-refresh-package.json \
    authority-live-verification.json \
    current-prelive-review.json \
    authorization-package.json \
    authorization-verification.json \
    refresh-authority.py \
    issue-authorization.py \
    verify-authorization.py \
    > SHA256SUMS
)
/usr/bin/chown 997:988 "${RUN_ROOT}/SHA256SUMS"
/usr/bin/chmod 0400 "${RUN_ROOT}/SHA256SUMS"
/usr/bin/chmod 0500 "${RUN_ROOT}"

echo "TASK12_RUN_ROOT=${RUN_ROOT}"
/usr/bin/python3.12 -m json.tool "${VERIFICATION}"
