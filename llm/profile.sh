# Shared pinned model registry for the downloader and the CPU image.
profile=${LLM_PROFILE:-0.5b}
while read -r key repository rev filename digest license; do
    if [ "$profile" = "$key" ]; then
        return 0
    fi
done < "$(dirname "$0")/profiles.tsv"
echo "Unknown LLM_PROFILE. Select 0.5b or 3b." >&2
exit 1
