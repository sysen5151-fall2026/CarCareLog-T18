"""T18 V07-SIM. Accelerated logical slots, isolated from the formal V07 collector."""
from contextlib import closing
from datetime import datetime, timezone
import argparse, csv, hashlib, json, platform, socket, sqlite3, sys, tempfile, time
from http.client import HTTPException
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "source" if (ROOT / "source").is_dir() else ROOT.parents[2]
sys.dont_write_bytecode = True
sys.path.insert(0, str(SRC / "CarCareLog" / "tools"))
from short_availability_check import dashboard, pilot
study = pilot.study
TAG = "SIMULATION_ONLY"
CLOCK = time.perf_counter


def utc():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def digest(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n",b"\n")).hexdigest()


def write_csv(path, rows):
    with path.open("x", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def spare_port():
    with closing(socket.socket()) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def valid(r):
    return (r.get("http_status"), r.get("vehicle_id"), r.get("receipt_count"),
            r.get("total_cents"), r.get("matches_fixture")) == (200, 1, 3, 35999, True)


def probe(port):
    before = utc()
    tick = CLOCK()
    try:
        r = dashboard(port)  # unmodified project helper checks vehicle IDs AND record costs
    except (OSError, HTTPException, KeyError, TypeError, ValueError) as e:
        r = {"error": type(e).__name__}
    return dict(r, started_utc=before, finished_utc=utc(), real_ms=round((CLOCK()-tick)*1000, 5))


def decision(r):
    if not r:
        return "missing"
    if r.get("error"):
        return "request_error"
    if not 0 <= r["real_ms"] < 60000:
        return "late"
    return "ok" if valid(r) else "incorrect"


def exercise(out, label, n, port):
    # Logical dispatch at the opening of each virtual slot. Retain true UTC timestamps.
    # Weekly calculations use the original observe + report with a stricter read callback.
    start = CLOCK()
    print("SIMULATION", label, n, "slots", flush=True)
    data = []
    with closing(sqlite3.connect(":memory:")) as db, (out/(label+"_heartbeat.csv")).open(
            "x", newline="", encoding="utf-8") as fh:
        beat = csv.writer(fh)
        beat.writerow(["mode","slot","sim_offset_sec","scheduler_utc","dispatch_planned"])
        cfg = study.configure(db, port, 1)
        for i in range(n):
            beat.writerow([TAG, i, 60*i, utc(), True])
            fh.flush()
            sim = [cfg[0]+i*60]
            def reader(p, vehicle, timeout):
                sample = probe(p)
                data.append(sample)
                sim[0] += sample["real_ms"]/1000
                return decision(sample)
            if n == study.MINUTES:
                study.observe(db, cfg, now=sim[0], clock=lambda: sim[0], read=reader)
            else:
                reader(port, 1, 5)
        if len(data) != n:
            raise RuntimeError("Slot count mismatch")
        statuses = [decision(x) for x in data]
        ok = statuses.count("ok")
        if n == study.MINUTES:
            result = study.report(db, cfg[0]+n*60)
            if result["observed_ok"] != ok or result["v07"] != ("pass" if ok>=9980 else "fail"):
                raise RuntimeError("Collector and per-slot results disagree")
    rows = []
    for i, sample in enumerate(data):
        r = sample or {}
        rows.append(dict(mode=TAG, slot=i, sim_offset_sec=i*60, attempted=bool(sample),
                    **{k:r.get(k,"") for k in ("started_utc","finished_utc","real_ms","http_status",
                    "vehicle_id","receipt_count","total_cents","matches_fixture","error")}, finding=statuses[i]))
    write_csv(out/(label+"_probes.csv"), rows)
    score = dict(name=label, logical_slots=n, real_attempts=sum(bool(x) for x in data),
                 qualified=ok, missing=statuses.count("missing"),
                 failed_or_late=n-ok-statuses.count("missing"),
                 sim_threshold=study.MIN_PASS if n==study.MINUTES else 121,
                 sim_criterion_met=ok>=(study.MIN_PASS if n==study.MINUTES else 121),
                 elapsed_seconds=round(CLOCK()-start,3))
    print(score, flush=True)
    return score


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--short",action="store_true",help="Only run the 121-slot sequence")
    parser.add_argument("--out",type=Path,help="New folder for simulation results")
    args=parser.parse_args()
    m=json.loads((ROOT/"source_manifest.json").read_text(encoding="utf-8"))
    for f,h in m["sha256"].items():
        if hashlib.sha256((SRC/f).read_bytes().replace(b"\r\n",b"\n")).hexdigest()!=h:
            raise SystemExit("Source differs from packaged revision: "+f)
    out=args.out or ROOT/("SIM_"+datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%fZ"))
    out.mkdir(parents=True,exist_ok=False)
    began=CLOCK()
    meta=dict(mode=TAG, real_start_utc=utc(), source_ref=m["ref"], official_observation=False,
              scope="Real loopback HTTP and disposable SQLite. Synthetic minute offsets. No uptime claim.",
              python=platform.python_version(),system=platform.system(),runner_sha256=digest(Path(__file__)),
              build_before=pilot.fingerprint())
    scores=[]
    with tempfile.TemporaryDirectory(prefix="T18_SIM_") as folder:
        root=Path(folder)
        pilot.seed(root)
        port=spare_port()
        with pilot.running_site(root,port):
            scores.append(exercise(out,"two_hour",121,port))
            if not args.short:
                scores.append(exercise(out,"legacy_week",study.MINUTES,port))
    write_csv(out/"simulation_results.csv",scores)
    meta.update(exercises=scores, build_after=pilot.fingerprint(),real_end_utc=utc(),
                real_elapsed_seconds=round(CLOCK()-began,3))
    ok=(meta["build_before"]==meta["build_after"] and
        all(x["logical_slots"]==x["qualified"]==x["real_attempts"] for x in scores))
    meta["all_scheduled_probes_matched"]=ok
    (out/"summary.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf-8")
    files=sorted(out.glob("*"))
    (out/"SHA256SUMS.txt").write_text("".join(hashlib.sha256(f.read_bytes()).hexdigest()+"  "+f.name+"\n" for f in files),encoding="utf-8")
    print("SIMULATION ONLY. All scheduled probes matched:",ok,". Wall seconds:",meta["real_elapsed_seconds"])
    print(out.resolve())
    return 0 if ok else 1


if __name__=="__main__":
    raise SystemExit(main())
