#!/usr/bin/env bash
# One-click symlink installer for Research, Let's Go! (科研-现在就出发) across
# DeepSeek Harness (dsh), Kimi Code, ZCode (GLM), Antigravity, Claude Code, and Codex CLI.
# Usage:
#   ./scripts/install.sh --target all --scope global
#   ./scripts/install.sh --target kimi --scope global
#   ./scripts/install.sh --target zcode --scope global
#   ./scripts/install.sh --target deepseek-harness --scope global
#   ./scripts/install.sh --target antigravity --scope project --project-dir /path/to/repo

set -euo pipefail

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SKILL_NAME="research-lets-go"

TARGET="all"
SCOPE="global"
PROJECT_DIR="$(pwd)"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target)
      if [[ $# -lt 2 || -z "${2:-}" || "${2:-}" == --* ]]; then
        echo "Error: --target requires a value." >&2
        exit 1
      fi
      TARGET="$2"
      shift 2
      ;;
    --scope)
      if [[ $# -lt 2 || -z "${2:-}" || "${2:-}" == --* ]]; then
        echo "Error: --scope requires a value (global|project)." >&2
        exit 1
      fi
      SCOPE="$2"
      shift 2
      ;;
    --project-dir)
      if [[ $# -lt 2 || -z "${2:-}" || "${2:-}" == --* ]]; then
        echo "Error: --project-dir requires a directory path." >&2
        exit 1
      fi
      PROJECT_DIR="$2"
      shift 2
      ;;
    -h|--help)
      echo "Usage: $0 [--target all|deepseek-harness|kimi|zcode|antigravity|claude-code|claude|codex|gpt] [--scope global|project] [--project-dir DIR]"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

if [[ "$SCOPE" != "global" && "$SCOPE" != "project" ]]; then
  echo "Unsupported scope: ${SCOPE} (expected: global|project)" >&2
  exit 1
fi

link_skill() {
  local dest_parent="$1"
  local label="$2"
  local dest="${dest_parent}/${SKILL_NAME}"

  mkdir -p "$dest_parent"
  if [[ -L "$dest" || -e "$dest" ]]; then
    if [[ -L "$dest" && "$(readlink "$dest")" == "$SKILL_DIR" ]]; then
      echo "[OK] ${label}: already linked -> ${dest}"
      return
    fi
    echo "[SKIP] ${label}: ${dest} already exists (remove it first if you want to replace)."
    return
  fi

  ln -s "$SKILL_DIR" "$dest"
  echo "[LINKED] ${label}: ${dest} -> ${SKILL_DIR}"
}

install_antigravity() {
  if [[ "$SCOPE" == "global" ]]; then
    link_skill "${HOME}/.agents/skills" "Antigravity (global ~/.agents/skills)"
    link_skill "${HOME}/.gemini/config/skills" "Antigravity (global ~/.gemini/config/skills)"
  else
    link_skill "${PROJECT_DIR}/.agents/skills" "Antigravity (project .agents/skills)"
  fi
}

link_subagent_files() {
  local src_dir="$1"
  local agents_dest="$2"
  local label="$3"
  local pattern="${4:-rlg-*.md}"
  mkdir -p "$agents_dest"
  for src in "${src_dir}"/${pattern}; do
    [[ -f "$src" ]] || continue
    local fname
    fname="$(basename "$src")"
    local dest="${agents_dest}/${fname}"
    if [[ -L "$dest" && "$(readlink "$dest")" == "$src" ]]; then
      echo "[OK] ${label} subagent: already linked -> ${dest}"
    elif [[ -L "$dest" || -e "$dest" ]]; then
      echo "[SKIP] ${label} subagent: ${dest} already exists."
    else
      ln -s "$src" "$dest"
      echo "[LINKED] ${label} subagent: ${dest} -> ${src}"
    fi
  done
}

install_claude_code() {
  if [[ "$SCOPE" == "global" ]]; then
    link_skill "${HOME}/.claude/skills" "Claude Code (global ~/.claude/skills)"
    link_subagent_files "${SKILL_DIR}/adapters/claude-code/agents" "${HOME}/.claude/agents" "Claude Code (global ~/.claude/agents)"
  else
    link_skill "${PROJECT_DIR}/.claude/skills" "Claude Code (project .claude/skills)"
    link_subagent_files "${SKILL_DIR}/adapters/claude-code/agents" "${PROJECT_DIR}/.claude/agents" "Claude Code (project .claude/agents)"
  fi
}

install_codex() {
  if [[ "$SCOPE" == "global" ]]; then
    link_skill "${HOME}/.codex/skills" "Codex CLI (global ~/.codex/skills)"
    link_skill "${HOME}/.agents/skills" "Codex CLI (global ~/.agents/skills)"
    link_subagent_files "${SKILL_DIR}/adapters/gpt/agents" "${HOME}/.codex/agents" "Codex CLI (global ~/.codex/agents)" "rlg-*.toml"
  else
    link_skill "${PROJECT_DIR}/.agents/skills" "Codex CLI (project .agents/skills)"
    link_subagent_files "${SKILL_DIR}/adapters/gpt/agents" "${PROJECT_DIR}/.codex/agents" "Codex CLI (project .codex/agents)" "rlg-*.toml"
  fi
}

install_deepseek_harness() {
  if [[ "$SCOPE" == "global" ]]; then
    link_skill "${HOME}/.dsh/skills" "DeepSeek Harness (global ~/.dsh/skills)"
    link_skill "${HOME}/.agents/skills" "DeepSeek Harness (global ~/.agents/skills)"
  else
    link_skill "${PROJECT_DIR}/.dsh/skills" "DeepSeek Harness (project .dsh/skills)"
    link_skill "${PROJECT_DIR}/.agents/skills" "DeepSeek Harness (project .agents/skills)"
  fi
}

install_kimi() {
  if [[ "$SCOPE" == "global" ]]; then
    link_skill "${HOME}/.kimi/skills" "Kimi CLI (global ~/.kimi/skills)"
    link_skill "${HOME}/.kimi-code/skills" "Kimi Code (global ~/.kimi-code/skills)"
    link_skill "${HOME}/.agents/skills" "Kimi Code (global ~/.agents/skills)"
    link_subagent_files "${SKILL_DIR}/adapters/kimi/agents" "${HOME}/.kimi/agents" "Kimi CLI (global ~/.kimi/agents)"
    link_subagent_files "${SKILL_DIR}/adapters/kimi/agents" "${HOME}/.kimi-code/agents" "Kimi Code (global ~/.kimi-code/agents)"
  else
    link_skill "${PROJECT_DIR}/.kimi/skills" "Kimi CLI (project .kimi/skills)"
    link_skill "${PROJECT_DIR}/.kimi-code/skills" "Kimi Code (project .kimi-code/skills)"
    link_skill "${PROJECT_DIR}/.agents/skills" "Kimi Code (project .agents/skills)"
    link_subagent_files "${SKILL_DIR}/adapters/kimi/agents" "${PROJECT_DIR}/.kimi/agents" "Kimi CLI (project .kimi/agents)"
    link_subagent_files "${SKILL_DIR}/adapters/kimi/agents" "${PROJECT_DIR}/.kimi-code/agents" "Kimi Code (project .kimi-code/agents)"
  fi
}

install_zcode() {
  if [[ "$SCOPE" == "global" ]]; then
    link_skill "${HOME}/.zcode/skills" "ZCode (global ~/.zcode/skills)"
    link_skill "${HOME}/.agents/skills" "ZCode (global ~/.agents/skills)"
    link_subagent_files "${SKILL_DIR}/adapters/zcode/agents" "${HOME}/.zcode/agents" "ZCode (global ~/.zcode/agents)"
  else
    link_skill "${PROJECT_DIR}/.zcode/skills" "ZCode (project .zcode/skills)"
    link_skill "${PROJECT_DIR}/.agents/skills" "ZCode (project .agents/skills)"
    link_subagent_files "${SKILL_DIR}/adapters/zcode/agents" "${PROJECT_DIR}/.zcode/agents" "ZCode (project .zcode/agents)"
  fi
}

case "$TARGET" in
  antigravity)
    install_antigravity
    ;;
  claude-code|claude)
    install_claude_code
    ;;
  codex|gpt)
    install_codex
    ;;
  deepseek-harness|dsh|deepseek)
    install_deepseek_harness
    ;;
  kimi|kimi-code|kimi-cli)
    install_kimi
    ;;
  zcode|glm|zai)
    install_zcode
    ;;
  all)
    install_antigravity
    install_claude_code
    install_codex
    install_deepseek_harness
    install_kimi
    install_zcode
    ;;
  *)
    echo "Unsupported target: ${TARGET} (expected: all|deepseek-harness|kimi|zcode|antigravity|claude-code|codex)" >&2
    exit 1
    ;;
esac

echo ""
echo "Done! All linked platforms read from the single source of truth: ${SKILL_DIR}"
