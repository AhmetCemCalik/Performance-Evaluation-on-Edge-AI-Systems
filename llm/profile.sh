# Shared pinned model registry for the downloader and the CPU image.
profile=${LLM_PROFILE:-0.5b}
while read -r key repository rev filename digest license second second_digest; do
    if [ "$profile" = "$key" ]; then
        return 0
    fi
done < "$(dirname "$0")/profiles.tsv"
echo "Unknown LLM_PROFILE. Select 0.5b, 3b or 7b." >&2
exit 1
