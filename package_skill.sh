#!/usr/bin/env bash
set -e

SKILL_NAME="coulomb_xhs_schoolbag_kol_invite"
VERSION="${1:-v1}"
BASE_DIR="$HOME/.openclaw/skills"
OUTPUT="$BASE_DIR/${SKILL_NAME}_${VERSION}.tar.gz"

cd "$BASE_DIR"

tar \
  --exclude="${SKILL_NAME}/.venv" \
  --exclude="${SKILL_NAME}/data" \
  --exclude="${SKILL_NAME}/screenshots" \
  --exclude="${SKILL_NAME}/__pycache__" \
  --exclude="${SKILL_NAME}/scripts/__pycache__" \
  --exclude="${SKILL_NAME}/*.tar.gz" \
  -czvf "$OUTPUT" \
  "$SKILL_NAME"

sha256sum "$OUTPUT" > "$OUTPUT.sha256"

echo "打包完成：$OUTPUT"
echo "校验文件：$OUTPUT.sha256"
ls -lh "$OUTPUT" "$OUTPUT.sha256"
