#!/usr/bin/env bash
# Breaks the server on purpose and checks what happens. Needs index/lux.geo. Usage: server-faults.sh
set -uo pipefail
cd "$(dirname "$0")/.."; data="$(realpath -m "${CAPILLARY_DATA:-../capillary-data}")"; bad=0
check() { if [[ "$2" == "$3" ]]; then echo "ok    $1"; else echo "FAIL  $1: expected '$3', got '$2'"; bad=1; fi; }
start() { docker rm -f capillary-faults >/dev/null 2>&1; docker run -d --name capillary-faults --user "$(id -u):$(id -g)" --memory=4g -v "$PWD:/repo:ro" -v "$data:/data:ro" capillary-blood:0.0.28 /repo/container/serve.sh /data/index/lux.geo 2 "$@" >/dev/null; address; }
address() { url="http://$(docker inspect -f '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' capillary-faults):2322"; for _ in $(seq 50); do [[ $(code /status) == 200 ]] && break; sleep 0.1; done; }
code() { curl -s -o /dev/null -m 40 -w '%{http_code}' "$url$1"; }
settle() { for _ in $(seq 12); do code "$1" >/dev/null; sleep 0.4; done; code "$1"; }
ends() { docker logs capillary-faults 2>&1 | grep -c "ended with"; }
state=/tmp/capillary-state

start --fault crash:boom
check "a crashing request is refused in the end" "$(settle '/api?q=boom')" 503
check "others go on" "$(code '/api?q=Luxembourg')" 200
check "it is listed once" "$(docker exec capillary-faults grep -c boom $state/refused)" 1
n=$(ends); docker exec capillary-faults rm $state/refused; sleep 1.2
check "deleting the list ends nobody" "$(ends)" "$n"
check "after that the request is tried again" "$(code '/api?q=boom')" 000
check "and refused again" "$(settle '/api?q=boom')" 503
header=$(docker exec capillary-faults head -1 $state/refused); n=$(ends); docker exec capillary-faults sh -c ": > $state/refused"; sleep 1.2
check "emptying the list ends nobody" "$(ends)" "$n"
docker exec capillary-faults pkill -TERM -f capillary-server; sleep 1; address
check "a start with an empty list works" "$(code /status)" 200
docker exec capillary-faults sh -c "echo '$header' > /tmp/r; for i in \$(seq 512); do echo /api?q=old\$i; done >> /tmp/r; cat /tmp/r > $state/refused"; sleep 1.2
check "a full list still refuses its own" "$(code '/api?q=old7')" 503
check "a full list learns a new one" "$(settle '/api?q=boom')" 503
# Within the 0.2 s before serve.sh starts them again.
docker exec capillary-faults sh -c "pkill -KILL -f capillary-server; head -c 12288 /dev/urandom > $state/a.record; head -c 12288 /dev/urandom > $state/b.record"; sleep 1; address
check "damaged records do not stop a start" "$(code /status)" 200
check "stopping takes less than 2 s" "$(s=$(date +%s%N); docker stop -t 30 capillary-faults >/dev/null; [[ $(( ($(date +%s%N) - s) / 1000000 )) -lt 2000 ]] && echo yes)" yes

start --fault hang:boom
(curl -s -m 60 "$url/api?q=boom" >/dev/null &); sleep 1
check "stopping while a request hangs takes less than 9 s" "$(s=$(date +%s%N); docker stop -t 30 capillary-faults >/dev/null; [[ $(( ($(date +%s%N) - s) / 1000000 )) -lt 9000 ]] && echo yes)" yes
start --fault hang:boom
(curl -s -m 60 "$url/api?q=boom" >/dev/null &); sleep 13
trials() { docker exec capillary-faults sh -c 'n=0; for p in /proc/[0-9]*; do [ "$(tr "\0" "\n" 2>/dev/null < $p/cmdline | sed -n 2p)" = --try ] && n=$((n+1)); done; echo $n'; }
check "a hanging request is tried alone" "$(trials)" 1
check "a trial ends by itself after ten seconds" "$(docker exec capillary-faults timeout 14 /data/bin/capillary-server --try /data/index/lux.geo '/api?q=boom' hang:boom; echo $?)" 101

docker rm -f capillary-faults >/dev/null 2>&1
scratch() { ./run.sh bash -c "$1" 2>/dev/null; }
check "no arguments is an error" "$(scratch '/data/bin/capillary-build; echo $?' | tail -1)" 2
check "a cut index is refused" "$(scratch 'cp /data/index/lux.geo /tmp/x.geo; n=$(stat -c %s /tmp/x.geo); truncate -s $((n-9000)) /tmp/x.geo; truncate -s $n /tmp/x.geo; mkdir /tmp/s; timeout 2 /data/bin/capillary-server /tmp/x.geo 2322 1 /tmp/s a; echo $?' | tail -1)" 1
exit $bad
