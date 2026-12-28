#!/bin/sh
# Copy the app and the Space files into one folder and upload it to Hugging Face. Usage: scripts/push_space.sh owner/name
set -e
cd "$(dirname "$0")/.."
out=$(mktemp -d)
git ls-files stwin app data scripts read_photo.py benchmark_handwriting.py eval/prescriptions eval/prescriptions_hard eval/foods | tar cf - -T - | tar xf - -C "$out"
cp space/* "$out"/
hf upload "$1" "$out" . --repo-type space --commit-message "Update S Twin"
