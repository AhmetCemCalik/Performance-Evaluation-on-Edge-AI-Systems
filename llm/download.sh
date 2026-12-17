#!/bin/sh
set -eu
mkdir -p llm/models
. "$(dirname "$0")/profile.sh"
file=llm/models/$filename
sha=$digest
echo "$repository at $rev ($license)"
check() {
    if command -v sha256sum >/dev/null; then
        echo "$sha  $1" | sha256sum -c -
    else
        echo "$sha  $1" | shasum -a 256 -c -
    fi
}
if [ -e "$file" ]; then
    check "$file"
else
    curl -q -fsSL --proto '=https' --retry 2 -o "$file.tmp" \
        "https://huggingface.co/$repository/resolve/$rev/$filename"
    check "$file.tmp"
    mv "$file.tmp" "$file"
fi
