"""One v3-compatible trial for Tachyon (tac) or Capillary parity check (cap) in /bench/v3/raw_v014_final."""
import os, subprocess as sp, sys, threading, time, json, socket, http.client, shutil
from pathlib import Path

assert socket.gethostname() == "capillary-bench-20261229"
assert Path.cwd() == Path("/bench")

engine, rep, mode, memcap = sys.argv[1:5]
extra_load = sys.argv[5:]
assert engine in ("tac", "cap")
assert mode in ("quality", "ladder", "sustained", "memcap", "houses", "peak16", "peak8")
assert memcap in ("none", "512m", "1g", "2g", "4g", "8g", "16g")
assert len(Path("/proc/swaps").read_text().splitlines()) == 1
assert shutil.disk_usage(".").free > 6e9

tag = f"{engine}-{rep}-{mode}" if memcap == "none" else f"{engine}-{rep}-{mode}-{memcap}"
out = Path("v3/raw_v014_final") / tag
out.mkdir(parents=True, exist_ok=False)

def cmd(*args):
    return sp.check_output(list(map(str, args)), text=True, timeout=240).strip()

def docker(*args):
    return cmd("docker", *args)

assert not docker("ps", "-q"), "Another container is still running"
data = Path("data", "tachyon" if engine == "tac" else engine).absolute()
assert data.is_dir(), data

def launch():
    a = [
        "create", "--name", "v3-" + tag,
        "--network", "geobench", "--no-healthcheck",
        "--cpuset-cpus", "0-3", "--user", "1000:1000",
        "--cap-drop=ALL", "--security-opt=no-new-privileges",
        "--read-only", "--tmpfs", "/tmp:exec,size=1g,mode=1777",
        "--pids-limit", "1024", "--log-opt", "max-size=64m",
    ]
    if memcap != "none":
        a += ["--memory", memcap, "--memory-swap", memcap]
    if engine == "cap":
        a += [
            "--tmpfs", "/state:mode=1777",
            "-e", "MALLOC_MMAP_THRESHOLD_=131072",
            "-e", "MALLOC_TRIM_THRESHOLD_=131072",
            "-v", f"{data}:/index:ro",
            "-v", "/bench/v3/code/v014_final/capillary-server:/app/capillary-server:ro",
            "-v", "/bench/v3/code/serve.sh:/app/serve.sh:ro",
            "95d233f54e0c", "/index/world.geo", "2",
        ]
    elif engine == "tac":
        # Match load_v3 client timeouts: 10s for closed-loop (quality/peak16/peak8), 2s for open-loop (ladder/sustained/memcap/houses).
        qms = "10000" if mode in ("quality", "peak16", "peak8") else "2000"
        a += [
            "-v", "/bench/code/tachyon:/bin/tachyon:ro",
            "-v", f"{data}:/data:ro",
            "--entrypoint", "/bin/tachyon",
            "9dac0a79194e",
            "serve", "--data", "/data", "--listen", "0.0.0.0:2322",
            "--workers", "4", "--queue-ms", qms,
        ]
    (out / "argv.json").write_text(json.dumps(a, indent=2) + "\n")
    return docker(*a)

def read(p):
    return Path(p).read_text().strip()

def capture():
    with (out / "resources.jsonl").open("w") as f:
        while True:
            t = time.monotonic()
            if not cg or not cg.exists():
                break
            try:
                row = {"time_ns": time.time_ns(), "offset": t - start, "phase": phase, "free": shutil.disk_usage(".").free}
                for k in ("memory.peak", "memory.current", "memory.swap.current", "memory.stat", "memory.events", "cpu.stat", "cpu.pressure", "memory.pressure", "io.pressure", "io.stat", "pids.current"):
                    row[k] = read(cg / k)
                print(json.dumps(row), file=f, flush=True)
            except FileNotFoundError:
                break
            if stop.is_set():
                break
            time.sleep(0.5)

def stamp(label):
    if not cg or not cg.exists():
        return
    try:
        row = {"label": label, "time_ns": time.time_ns(), "offset": time.monotonic() - start}
        for k in ("memory.peak", "memory.current", "memory.swap.current", "memory.stat", "memory.events", "cpu.stat", "io.stat"):
            row[k] = read(cg / k)
        with (out / "markers.jsonl").open("a") as f:
            print(json.dumps(row), file=f, flush=True)
    except FileNotFoundError:
        pass

def inspect(fmt):
    return docker("inspect", "-f", "{{" + fmt + "}}", cid)

cid = launch()
cg = None
phase = "init"
start = 0.0
stop = threading.Event()
failures = []
def monitor():
    try:
        capture()
    except BaseException as e:
        failures.append(e)

thread = None
outcome = {"tag": tag, "engine": engine, "seed": rep, "mode": mode, "memcap": memcap, "started": False, "ready": False, "oom_killed": False, "exit_code": None, "error": None}

try:
    os.sync()
    Path("/proc/sys/vm/drop_caches").write_text("3\n")
    cmd("python3", "code/drop-cache.py", data)
    cache = cmd("python3", "code/cached.py", data)
    (out / "resident").write_text(cache + "\n")
    count, resident, total = map(int, cache.split())
    assert resident == 0 and total > 0, cache
    phase = "startup"
    start = time.monotonic()
    stamp("start")
    docker("start", cid)
    outcome["started"] = True
    pid = inspect(".State.Pid")
    if pid != "0":
        cg = Path("/sys/fs/cgroup") / read(f"/proc/{pid}/cgroup").split("0::")[1].lstrip("/")
        if memcap == "none":
            assert read(cg / "memory.max") == "max"
        else:
            assert read(cg / "memory.max") != "max"
        assert read(cg / "cpuset.cpus.effective") == "0-3"
        thread = threading.Thread(target=monitor)
        thread.start()

    ip = inspect("range .NetworkSettings.Networks}}{{.IPAddress}}{{end")
    port = 2322
    endpoint = "/health" if engine == "tac" else "/status"
    ready_timeout = 180 if memcap != "none" else 300
    while True:
        running = inspect(".State.Running") == "true"
        if not running:
            outcome["oom_killed"] = inspect(".State.OOMKilled") == "true"
            outcome["exit_code"] = int(inspect(".State.ExitCode"))
            outcome["error"] = "container exited during startup"
            break
        if ip:
            try:
                c = http.client.HTTPConnection(ip, port, timeout=2)
                c.request("GET", endpoint)
                res = c.getresponse()
                b = res.read()
                c.close()
                if res.status == 200:
                    if engine == "tac":
                        if "http_up_seconds" not in outcome:
                            outcome["http_up_seconds"] = time.monotonic() - start
                        info = json.loads(b)
                        if info.get("ready") is True:
                            (out / "ready").write_bytes(b)
                            outcome["ready"] = True
                            outcome["ready_seconds"] = time.monotonic() - start
                            outcome["warmed_bytes"] = info.get("warmedBytes")
                            break
                    else:
                        (out / "ready").write_bytes(b)
                        outcome["ready"] = True
                        outcome["ready_seconds"] = time.monotonic() - start
                        break
            except (OSError, http.client.HTTPException, ValueError):
                pass
        if time.monotonic() - start > ready_timeout:
            outcome["error"] = f"startup timeout after {ready_timeout}s"
            break
        time.sleep(0.1)

    if outcome["ready"]:
        phase = "idle"
        time.sleep(1.2)
        stamp("ready")
        if cg and cg.exists():
            try:
                st = dict(l.split() for l in read(cg / "memory.stat").splitlines())
                outcome["idle_anon_bytes"] = int(st.get("anon", "0"))
                outcome["idle_file_bytes"] = int(st.get("file", "0"))
                outcome["idle_current_bytes"] = int(read(cg / "memory.current"))
            except FileNotFoundError:
                pass
        phase = mode
        args = ["taskset", "-c", "4-7", "v3/build/load_v3", engine, f"http://{ip}:{port}", mode, rep, *extra_load]
        with (out / "rows.jsonl").open("wb") as f, (out / "client.log").open("w") as log:
            with sp.Popen(args, stdout=f, stderr=sp.PIPE, text=True, env={**os.environ, "GOMAXPROCS": "4"}) as p:
                for line in p.stderr:
                    print(line, end="", file=log, flush=True)
                    if "first_ns" in line:
                        stamp(line.split()[0])
                rc = p.wait()
                if rc != 0:
                    outcome["error"] = f"load_v3 exited {rc}"
        stamp("finished")
        outcome["running_after"] = inspect(".State.Running") == "true"
        outcome["oom_killed"] = inspect(".State.OOMKilled") == "true"
        outcome["exit_code"] = int(inspect(".State.ExitCode"))
        if cg and cg.exists():
            ev = dict(l.split() for l in read(cg / "memory.events").splitlines())
            outcome["cgroup_oom_kill"] = int(ev.get("oom_kill", "0"))
            outcome["peak_bytes"] = int(read(cg / "memory.peak"))
            if outcome["cgroup_oom_kill"] > 0:
                outcome["oom_killed"] = True
    else:
        stamp("startup_failed")
finally:
    stop.set()
    if thread:
        thread.join()
    with (out / "server.log").open("w") as f:
        sp.run(["docker", "logs", cid], stdout=f, stderr=sp.STDOUT)
    (out / "state.json").write_text(inspect("json .State") + "\n")
    if inspect(".State.Running") == "true":
        docker("stop", "-t", "30", cid)
    docker("rm", cid)

assert not failures, failures
if (out / "rows.jsonl").exists():
    cmd("zstd", "-q", "--rm", out / "rows.jsonl")
(out / "outcome.json").write_text(json.dumps(outcome, indent=2) + "\n")
cmd("sh", "-c", f"cd {out} && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS")
(out / "complete").touch()
print("DONE", tag, json.dumps(outcome), flush=True)
