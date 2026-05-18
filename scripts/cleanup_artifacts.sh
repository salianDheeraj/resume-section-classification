#!/usr/bin/env bash
set -euo pipefail

STORAGE_ROOT="${RESUME_STORAGE_ROOT:-$HOME/resume-artifact-store}"
RETENTION_DAYS="${RESUME_ARTIFACT_RETENTION_DAYS:-7}"

mkdir -p "$STORAGE_ROOT/raw" "$STORAGE_ROOT/normalized" "$STORAGE_ROOT/traces" "$STORAGE_ROOT/overlays"

find "$STORAGE_ROOT" -type f -mtime +"$RETENTION_DAYS" -delete
find "$STORAGE_ROOT" -mindepth 2 -type d -empty -delete
