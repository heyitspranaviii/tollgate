import os, time
from app.reconciliation.job import run_once

INTERVAL_S = int(os.getenv("RECON_INTERVAL_S", "10"))

print("reconciliation scheduler started", flush=True)
while True:
    try:
        checked, repaired, mismatched = run_once()
        print(f"recon: checked={checked} repaired={repaired} mismatched={mismatched}", flush=True)
    except Exception as e:
        print("recon error:", e, flush=True)
    time.sleep(INTERVAL_S)