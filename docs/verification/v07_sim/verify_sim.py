"""Independent read-back of SIMULATION evidence. Cannot make an official observation."""
import csv, hashlib, json, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
root=Path(__file__).resolve().parent
sys.dont_write_bytecode=True
src=root/"source" if (root/"source").is_dir() else root.parents[2]
sys.path.insert(0,str(src/"docs/verification"))
from check_v07_two_hour import check
folder=Path(sys.argv[1]) if len(sys.argv)>1 else root/"run_01"

def require(x, msg):
    if not x:
        raise ValueError(msg)

def read(name):
    with (folder/name).open(encoding="utf-8",newline="") as f:
        return list(csv.DictReader(f))

def sha(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n",b"\n")).hexdigest()

# Exercise the original duration-rule checker using a *virtual* epoch in memory.
# Nothing in this bridge is persisted as a real-time journal.
def crosscheck(rows):
    zero=datetime(2000,1,1,tzinfo=timezone.utc)
    slots=[]
    for i,r in enumerate(rows):
        due=(zero+timedelta(minutes=i)).isoformat()
        sample=dict(minute=i, scheduled_utc=due, result=r["finding"])
        if r["attempted"]=="True":
            sample.update(attempted_utc=due, observed_utc=due, latency_ms=float(r["real_ms"]),
                          matches_fixture=r["matches_fixture"]=="True",
                          **{k:int(r[k]) for k in ["http_status","vehicle_id","receipt_count","total_cents"]})
        slots.append(sample)
    summary=dict(mode="SIMULATION_IN_MEMORY", planned_minutes=120, interval_seconds=60, planned_reads=len(rows),
         start_utc=zero.isoformat(),finished_utc=(zero+timedelta(minutes=121)).isoformat(),
         successful_fixture_reads=sum(r["finding"]=="ok" for r in rows),failed_reads=0,missing_reads=0)
    events=[dict(event="start",mode="SIMULATION_IN_MEMORY")]+[dict(event="sample",**s) for s in slots]+[dict(event="end",**summary)]
    check(dict(summary,scheduled_reads=slots),events)
    print("Original checker | SIMULATED clock | all 121 slots meet the rule.")

meta=json.loads((folder/"summary.json").read_text(encoding="utf-8"))
manifest=json.loads((root/"source_manifest.json").read_text(encoding="utf-8"))
require(meta["source_ref"]==manifest["ref"] and meta["build_before"]==meta["build_after"],"source ref")
require(meta["runner_sha256"]==sha(root/"run_sim.py"),"changed runner")
for path,h in manifest["sha256"].items():
    require(sha(src/path)==h,path)
for line in (folder/"SHA256SUMS.txt").read_text().splitlines():
    h,n=line.split("  ")
    require(hashlib.sha256((folder/n).read_bytes()).hexdigest()==h,n)
require(meta["official_observation"] is False and meta["mode"]=="SIMULATION_ONLY","mode")
print("SIMULATION ONLY | source and run checksums verified.")
names=[r['name'] for r in meta['exercises']]
require(names in (["two_hour"],["two_hour","legacy_week"]),"scenario list")
for scenario in meta["exercises"]:
    key=scenario["name"]
    n=10080 if key=="legacy_week" else 121
    r=read(key+"_probes.csv")
    beat=read(key+"_heartbeat.csv")
    require(len(r)==len(beat)==n, key+" length")
    for i,(row,hb) in enumerate(zip(r,beat)):
        for e in (row,hb):
            require(e["mode"]=="SIMULATION_ONLY" and int(e["slot"])==i and int(e["sim_offset_sec"])==60*i, key+" slot")
        require(hb["dispatch_planned"]==row["attempted"],"heartbeat")
        require(row["attempted"]=="True" and row["finding"]=="ok" and 0<=float(row["real_ms"])<60000,"timing")
        require(datetime.fromisoformat(hb["scheduler_utc"])<=datetime.fromisoformat(row["started_utc"])
                <=datetime.fromisoformat(row["finished_utc"]),"wall stamps")
        require([row[k] for k in ("http_status","vehicle_id","receipt_count","total_cents","matches_fixture")]
                ==["200","1","3","35999","True"],"unexpected response")
    require((scenario["missing"],scenario["qualified"],scenario["real_attempts"])==(0,n,n),key)
    print(key,"|",n,"qualified of",n,"logical slots")
    if n==121:
        crosscheck(r)
    else:
        require(scenario["sim_threshold"]==9980 and scenario["sim_criterion_met"],"weekly threshold")
require(meta["all_scheduled_probes_matched"], "summary mismatch")
print("Continuous logical sequences only. The historical V07 finding is unchanged.")
