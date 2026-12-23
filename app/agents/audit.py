import json
import psycopg
from psycopg.types.json import Jsonb
from app.config import DATABASE_URL

pg = psycopg.connect(DATABASE_URL, autocommit=True)


def log_call(case_id, step, tool, args, result, tokens=0):
    preview = json.dumps(result, default=str)[:500]
    pg.execute(
        """INSERT INTO agent_runs (case_id, step, tool, args, result_preview, tokens)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (case_id, step, tool, Jsonb(args), preview, tokens),
    )