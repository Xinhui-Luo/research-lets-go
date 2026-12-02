#!/usr/bin/env bash
# One-click symlink installer for Research, Let's Go! (科研-现在就出发) across
# Antigravity, Claude Code, Codex CLI, and DeepSeek Harness (dsh).
# Usage:
#   ./scripts/install.sh --target all --scope global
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
      TARGET="$2"
      shift 2
      ;;
    --scope)
      SCOPE="$2"
      shift 2
      ;;
    --project-dir)
      PROJECT_DIR="$2"
      shift 2
      ;;
    -h|--help)
      echo "Usage: $0 [--target all|antigravity|claude-code|codex|deepseek-harness] [--scope global|project] [--project-dir DIR]"
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      exit 1
      ;;
  esac
done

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

link_claude_subagents() {
  local agents_dest="$1"
  local label="$2"
  mkdir -p "$agents_dest"
  for src in "${SKILL_DIR}/adapters/claude-code/agents"/rlg-*.md; do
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
    link_claude_subagents "${HOME}/.claude/agents" "Claude Code (global ~/.claude/agents)"
  else
    link_skill "${PROJECT_DIR}/.claude/skills" "Claude Code (project .claude/skills)"
    link_claude_subagents "${PROJECT_DIR}/.claude/agents" "Claude Code (project .claude/agents)"
  fi
}

install_codex() {
  if [[ "$SCOPE" == "global" ]]; then
    link_skill "${HOME}/.codex/skills" "Codex CLI (global ~/.codex/skills)"
    link_skill "${HOME}/.agents/skills" "Codex CLI (global ~/.agents/skills)"
  else
    link_skill "${PROJECT_DIR}/.agents/skills" "Codex CLI (project .agents/skills)"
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

case "$TARGET" in
  antigravity)
    install_antigravity
    ;;
  claude-code)
    install_claude_code
    ;;
  codex)
    install_codex
    ;;
  deepseek-harness|dsh|deepseek)
    install_deepseek_harness
    ;;
  all)
    install_antigravity
    install_claude_code
    install_codex
    install_deepseek_harness
    ;;
  *)
    echo "Unsupported target: ${TARGET} (expected: all|antigravity|claude-code|codex|deepseek-harness)" >&2
    exit 1
    ;;
esac

echo ""
echo "Done! All linked platforms read from the single source of truth: ${SKILL_DIR}"
