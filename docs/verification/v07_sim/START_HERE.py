"""Run the accelerated study, then verify the new results. Python 3.10+."""
from pathlib import Path
from datetime import datetime, timezone
import subprocess,sys
root=Path(__file__).resolve().parent

def main():
    if sys.version_info<(3,10):
        raise RuntimeError("Use Python 3.10 or later.")
    name=datetime.now(timezone.utc).strftime("SIM_%Y%m%d_%H%M%S_%fZ")
    print("V07-SIM | Simulation only | real HTTP, simulated schedule",flush=True)
    run=subprocess.run([sys.executable,"-B","run_sim.py","--out",name],cwd=root)
    if run.returncode:
        print("Review the run log. Results differ from the example or the run was interrupted.")
        return run.returncode
    result=subprocess.run([sys.executable,"-B","verify_sim.py",name],cwd=root)
    print("Results:",root/name)
    return result.returncode

if __name__=="__main__":
    try:
        status=main()
    finally:
        if sys.stdin and sys.stdin.isatty():
            input("Press Enter to close.")
    raise SystemExit(status)
