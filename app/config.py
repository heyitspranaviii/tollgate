import os

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://pwg:pwg@localhost:5432/pwg")
RAZORPAY_SECRET = os.getenv("RAZORPAY_SECRET", "dev-secret")
STREAM = "webhooks"
GROUP = "workers"
CASHFREE_SECRET = os.getenv("CASHFREE_SECRET", "dev-secret-cashfree")