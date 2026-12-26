import os, time
from app.reconciliation.job import run_once
from app.reconciliation.reaper import run_once as reap

INTERVAL_S = int(os.getenv("RECON_INTERVAL_S", "10"))

print("reconciliation scheduler started", flush=True)
while True:
    try:
        republished = reap()
        checked, repaired, mismatched = run_once()
        print(f"recon: checked={checked} repaired={repaired} mismatched={mismatched}" f"reaper_republished={republished}", flush=True)
    except Exception as e:
        print("recon error:", e, flush=True)
    time.sleep(INTERVAL_S)