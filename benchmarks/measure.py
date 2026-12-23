import sys, time, psycopg
from app.config import DATABASE_URL

n = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
pg = psycopg.connect(DATABASE_URL, autocommit=True)

def captured():
    return pg.execute("SELECT count(*) FROM orders WHERE state='CAPTURED'").fetchone()[0]

print("waiting for first order...", flush=True)
while captured() == 0:
    time.sleep(0.05)
t0 = time.time()
while captured() < n:
    time.sleep(0.1)
dt = time.time() - t0
print(f"{n} orders reached CAPTURED in {dt:.1f}s = {n/dt:.0f} orders/s")