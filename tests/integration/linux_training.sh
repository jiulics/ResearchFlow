#!/usr/bin/env bash
# Only the disposable GitHub-hosted Linux job should run a real user service.
set -euo pipefail
if [[ ${GITHUB_ACTIONS:-} != true || ${RUNNER_OS:-} != Linux ||
      ${RF_RUNNER_ENVIRONMENT:-} != github-hosted ]]; then
  echo 'Requires a GitHub-hosted Linux runner.' >&2
  exit 2
fi

python="$PWD/apps/api/.venv/bin/python"
test -x "$python"
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export DBUS_SESSION_BUS_ADDRESS="unix:path=$XDG_RUNTIME_DIR/bus"
if ! systemctl --user show --property=Version >/dev/null 2>&1; then
  # A non-interactive runner may not have opened a user login session.
  sudo -n systemctl start "user@$(id -u).service"
fi
systemctl --user show --property=Version

scratch="$(mktemp -d "${RUNNER_TEMP:?}/rf-training.XXXXXXXX")"
export HOME="$scratch"
unset SSH_AUTH_SOCK SSH_AGENT_PID SSH_ASKPASS DISPLAY
eval "$(ssh-agent -a "$scratch/agent.sock" -s)" >/dev/null
trap 'ssh-agent -k >/dev/null' EXIT
export RF_TEST_SSH_HOME="$scratch"
# A different interpreter path than the SSH login. No packages or GPU are needed.
/usr/bin/python3 -I -B -m venv --without-pip --copies "$scratch/fit-env"
"$python" -m pytest -q -s --basetemp "$scratch/pytest" apps/api/tests/linux_training_runner.py
