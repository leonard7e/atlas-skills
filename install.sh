#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_DIR="${HOME}/.agents/skills"
BIN_DIR="${HOME}/.local/bin"
LIB_DIR="${HOME}/.local/share/atlas-cli"
MODE="copy"
ACTION="install"

SKILLS=(
  atlas
  atlas-compass
  atlas-arch
  atlas-knowledge
  atlas-tracker
  atlas-audit
)

usage() {
  cat <<'EOF'
Usage: ./install.sh [OPTIONS]

Install the flat Atlas skill family (~/.agents/skills/<skill>/SKILL.md)
and the `atlas` CLI (~/.local/bin/atlas). Never installs `tests/`.

Options:
  --symlink           Symlink skills and CLI into this repo (for local dev)
  --copy              Copy skills and CLI (default; sandbox-safe)
  --skills-dir <dir>  Target skills directory (default: ~/.agents/skills)
  --bin-dir <dir>     Target bin directory for `atlas` (default: ~/.local/bin)
  --lib-dir <dir>     Target lib directory in copy mode (default: ~/.local/share/atlas-cli)
  --uninstall         Remove installed Atlas skills and CLI
  -h, --help          Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --symlink) MODE="symlink"; shift ;;
    --copy) MODE="copy"; shift ;;
    --skills-dir) SKILLS_DIR="$2"; shift 2 ;;
    --bin-dir) BIN_DIR="$2"; shift 2 ;;
    --lib-dir) LIB_DIR="$2"; shift 2 ;;
    --uninstall) ACTION="uninstall"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Error: unknown option '$1'" >&2; usage >&2; exit 1 ;;
  esac
done

if [[ "$ACTION" == "uninstall" ]]; then
  for skill in "${SKILLS[@]}"; do
    rm -rf "${SKILLS_DIR:?}/${skill}"
  done
  rm -f "${BIN_DIR}/atlas"
  rm -rf "${LIB_DIR}"
  echo "Uninstalled Atlas skills from ${SKILLS_DIR} and CLI from ${BIN_DIR}."
  exit 0
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 (>= 3.12) is required." >&2
  exit 1
fi

mkdir -p "${SKILLS_DIR}" "${BIN_DIR}"

# 1. Install skills flat into <SKILLS_DIR>/<skill-name>/SKILL.md
for skill in "${SKILLS[@]}"; do
  src="${REPO_DIR}/skills/${skill}"
  dst="${SKILLS_DIR}/${skill}"
  if [[ ! -f "${src}/SKILL.md" ]]; then
    echo "Error: missing ${src}/SKILL.md" >&2
    exit 1
  fi
  rm -rf "${dst}"
  if [[ "$MODE" == "symlink" ]]; then
    ln -s "${src}" "${dst}"
  else
    mkdir -p "${dst}"
    cp "${src}/SKILL.md" "${dst}/SKILL.md"
  fi
done

# 2. Install `atlas` CLI (and bundle skills inside LIB_DIR for `atlas install-skills`)
rm -f "${BIN_DIR}/atlas"
if [[ "$MODE" == "symlink" ]]; then
  ln -s "${REPO_DIR}/cli/atlas" "${BIN_DIR}/atlas"
else
  rm -rf "${LIB_DIR}"
  mkdir -p "${LIB_DIR}/atlas_cli"
  cp "${REPO_DIR}/cli/atlas" "${LIB_DIR}/atlas"
  cp "${REPO_DIR}/cli/atlas_cli/"*.py "${LIB_DIR}/atlas_cli/"
  for skill in "${SKILLS[@]}"; do
    mkdir -p "${LIB_DIR}/skills/${skill}"
    cp "${REPO_DIR}/skills/${skill}/SKILL.md" "${LIB_DIR}/skills/${skill}/SKILL.md"
  done
  chmod +x "${LIB_DIR}/atlas"
  cat > "${BIN_DIR}/atlas" <<EOF
#!/usr/bin/env bash
exec python3 "${LIB_DIR}/atlas" "\$@"
EOF
  chmod +x "${BIN_DIR}/atlas"
fi

echo "Installed 6 Atlas skills (${MODE} mode) to ${SKILLS_DIR}:"
printf '  - %s\n' "${SKILLS[@]}"
echo "Installed CLI to ${BIN_DIR}/atlas"

case ":${PATH}:" in
  *":${BIN_DIR}:"*) ;;
  *)
    echo ""
    echo "Note: ${BIN_DIR} is not currently in your PATH."
    echo "Add this to your shell profile: export PATH=\"${BIN_DIR}:\$PATH\""
    ;;
esac
