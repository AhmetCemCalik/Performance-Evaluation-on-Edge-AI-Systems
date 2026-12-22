#!/bin/sh
set -eu
mkdir -p llm/models
. "$(dirname "$0")/profile.sh"
echo "$repository at $rev ($license)"
check() {
    if command -v sha256sum >/dev/null; then
        echo "$sha  $1" | sha256sum -c -
    else
        echo "$sha  $1" | shasum -a 256 -c -
    fi
}
download() {
    file=llm/models/$1
    sha=$2
    if [ -e "$file" ]; then
        check "$file"
    else
        curl -q -fsSL --proto '=https' --retry 2 --continue-at - -o "$file.tmp" \
            "https://huggingface.co/$repository/resolve/$rev/$1"
        check "$file.tmp"
        mv "$file.tmp" "$file"
    fi
}
download "$filename" "$digest"
if [ -n "$second" ]; then
    download "$second" "$second_digest"
fi
