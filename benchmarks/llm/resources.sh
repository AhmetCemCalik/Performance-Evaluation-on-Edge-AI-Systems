#!/bin/sh
# Read-only Linux cgroup v2 and llama-server process sampling.
set -eu
for tool in awk sleep date; do
    command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 1; }
done
[ -r /proc/uptime ] || { echo "No monotonic /proc/uptime" >&2; exit 1; }
cg=/sys/fs/cgroup
# For a host-relative mount, use only this process's own v2 cgroup.
rel=$(awk -F: '$1=="0"{print $3}' /proc/self/cgroup 2>/dev/null || true)
case "$rel" in
    ""|*..*) cg=/nonexistent ;;
    /) ;;
    *) cg=$cg$rel ;;
esac
pid=""
for f in /proc/[0-9]*/comm; do
    if read -r name < "$f" && [ "$name" = llama-server ]; then
        if [ -n "$pid" ]; then pid=""; break; fi
        pid=${f%/comm}
    fi
done
start=""
if [ -n "$pid" ]; then
    start=$(awk '$2=="(llama-server)" {print $22}' "$pid/stat" 2>/dev/null || true)
fi
[ -n "$start" ] || echo "Unique stable llama-server PID unavailable, process counters omitted" >&2
scope=0
if [ -n "$start" ]; then
    target=$(awk -F: '$1=="0"{print $3}' "$pid/cgroup" 2>/dev/null || true)
    if [ "$rel" = "$target" ] && awk -v id="${pid##*/}" '$1==id{found=1} END{exit !found}' "$cg/cgroup.procs" 2>/dev/null; then
        scope=1
    else
        echo "Cannot verify llama-server membership in sampler cgroup" >&2
        cg=/nonexistent
    fi
fi
hz=$(getconf CLK_TCK 2>/dev/null || true)
[ -n "$hz" ] || echo "CLK_TCK unavailable, process CPU omitted" >&2
[ -r "$cg/cpu.stat" ] || echo "No readable cgroup v2 CPU counters" >&2
[ -r "$cg/memory.current" ] || echo "No readable cgroup v2 memory counter" >&2
stamp() {
    now=$(date +%s%N 2>/dev/null || true)
    case "$now" in *[!0-9]*) now="";; esac
    [ "${#now}" = 19 ] || now=""
}
stamp
[ -n "$now" ] || echo "Subsecond UTC unavailable, alignment disabled" >&2
sample() {
    stamp
    awk -v dir="$cg/" -v proc="$pid" -v hz="$hz" -v start="$start" -v id="${pid##*/}" \
        -v scope="$scope" -v stamp="$now" -v state="$1" '
    function field(path,key,  s,a) {
        while ((getline s < path)>0) {
            split(s,a)
            if (!key || a[1]==key) {close(path); return key?a[2]:a[1]}
        }
        close(path); return ""
    }
    BEGIN {
        OFS=","
        if (start && field(proc "/comm","")=="llama-server" && (getline line < (proc "/stat"))>0) {
            split(line, fields)
            if (fields[22]!=start || fields[2]!="(llama-server)") exit 3
            if (scope && field(proc "/cgroup","")!=field("/proc/self/cgroup","")) exit 3
            rss=field(proc "/status","VmRSS:")
            anon=field(proc "/status","RssAnon:")
            file=field(proc "/status","RssFile:")
            shared=field(proc "/status","RssShmem:")
            if (hz>0) cpu=sprintf("%.0f",(fields[14]+fields[15])*1000000/hz)
        } else if (start) exit 3
        print field("/proc/uptime",""),field(dir "cpu.stat","usage_usec"),
              field(dir "cpu.stat","nr_throttled"),field(dir "cpu.stat","throttled_usec"),
              field(dir "memory.current",""),field(dir "memory.max",""),
              field(dir "memory.peak",""),field(dir "memory.events","oom"),
              field(dir "memory.events","oom_kill"),field(dir "memory.swap.current",""),
              (rss==""?"":sprintf("%.0f",rss*1024)),cpu,stamp,id,start,hz,scope,
              anon,file,shared,field(dir "memory.stat","anon"),field(dir "memory.stat","file"),state
    }'
}
header=uptime_s,usage_usec,nr_throttled,throttled_usec,container_bytes,limit_bytes,lifetime_peak_bytes,oom,oom_kill,swap_bytes,rss_bytes,process_usec
header="$header,unix_ns,pid,start_ticks,clock_ticks_hz,scope_verified,rss_anon_kib,rss_file_kib,rss_shmem_kib,cgroup_anon_bytes,cgroup_file_bytes,stage"
if [ "${1:-}" = preflight ]; then
    echo "$header"
    sample 0
    echo "sampler cgroup=$rel llama cgroup=${target:-unavailable} counters=$cg membership=$scope"
    if [ -n "$start" ] && [ -r "$pid/smaps" ]; then
        awk '/^[0-9a-f]+-/{gguf=($0 ~ /\.gguf( \(deleted\))?$/)}
             gguf && /^Rss:/{rss+=$2; n++} gguf && /^Pss:/{pss+=$2}
             END{if(n) print "GGUF mappings KiB RSS",rss,"PSS",pss}' "$pid/smaps" || true
    fi
    for key in cpu.max memory.high; do
        if [ -r "$cg/$key" ]; then read -r value < "$cg/$key"; echo "$key $value"; fi
    done
    awk '/^MemAvailable:/{print "host-visible MemAvailable (not container limit)",$2,$3}' /proc/meminfo
    sleep 0.5
    exit
fi
if [ "${1:-}" = capture ]; then
    # A private directory per session prevents stale or unrelated stop markers.
    file=$2
    case "$file" in *[!A-Za-z0-9_.-]*|""|-*) exit 2;; esac
    [ ! -e "$file.stop" ] || exit 2
    count=${3:-600}
    case "$count" in ''|*[!0-9]*) exit 2;; esac
    [ "$count" -ge 30 ] && [ "$count" -le 3600 ] || {
        echo "Capture requires 30 to 3600 samples" >&2
        exit 2
    }
    umask 077
    set -C
    exec 3>"$file"
    echo "$header" >&3
    stage=1
    while [ "$count" -gt 0 ]; do
        if [ "$stage" = 1 ] && [ -f "$file.stop" ]; then stage=2; tail=13; fi
        if [ "$stage" = 2 ]; then
            tail=$((tail-1))
            if [ "$tail" -eq 0 ]; then stage=3; fi
        fi
        sample "$stage" >&3
        if [ "$stage" = 3 ]; then echo "Sampler finished $file" >&2; exit 0; fi
        count=$((count-1))
        sleep 0.5
    done
    echo "Sampler cap reached, incomplete window" >&2
    exit 2
fi
count=${1:-360}
case "$count" in ''|*[!0-9]*) exit 2;; esac
[ "$count" -ge 2 ] && [ "$count" -le 1800 ] || exit 2
echo "$header"
while [ "$count" -gt 0 ]; do
    sample 0
    count=$((count-1))
    sleep 0.5
done
