import os, sys, time
from psycopg.types.json import Jsonb
from app.agents.router import find_cases, fingerprint
from app.agents.cache import get_cached, put_cached
from app.agents.investigator import investigate
from app.agents.guardrails import validate_action, GuardrailError
from app.agents.audit import pg

INTERVAL_S = int(os.getenv("AGENT_INTERVAL_S", "15"))
MAX_LLM_PER_CYCLE = int(os.getenv("AGENT_MAX_LLM_PER_CYCLE", "5"))   # cost cap per cycle


def already_handled(case_id):
    return pg.execute("SELECT 1 FROM proposals WHERE case_id = %s", (case_id,)).fetchone() is not None


def build_args(case, diag):
    args = {"order_id": case["order_id"]}
    if diag["action"] == "replay_event":
        args.update({k: case.get(k) for k in ("provider", "event_id", "kind")})
    if diag["action"] == "synthetic_event":
        args["kind"] = diag.get("kind")
    return args


def handle_case(case, budget):
    fp = fingerprint(case)
    diag = get_cached(fp)
    source = "cache"
    if diag:
        diag = {**diag, "explanation": "Same pattern as an earlier investigated case. " + diag["explanation"]}
    else:
        if budget[0] <= 0:
            return False                      # out of LLM calls this cycle, try again next cycle
        budget[0] -= 1
        diag = investigate(case)
        source = "llm"
        if diag["cause"] != "unknown":
            put_cached(fp, diag)

    args = build_args(case, diag)
    try:
        validate_action(diag["action"], args)  # allowlist applies to cached and fresh diagnoses
    except GuardrailError as e:
        diag = {**diag, "action": "none", "explanation": f"{diag['explanation']} (action blocked: {e})"}
        args = {"order_id": case["order_id"]}
    args["source"] = source
    args["tokens"] = diag.get("tokens", 0)

    pg.execute(
        """INSERT INTO proposals (case_id, order_id, cause, explanation, action, action_args)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (case["case_id"], case["order_id"], diag["cause"], diag["explanation"],
         diag["action"], Jsonb(args)),
    )
    print(f"[{source}] {case['case_id']}: {diag['cause']} -> {diag['action']}", flush=True)
    return True


def run_cycle():
    budget = [MAX_LLM_PER_CYCLE]
    for case in find_cases():
        if not already_handled(case["case_id"]):
            handle_case(case, budget)


print("agent worker started", flush=True)
while True:
    try:
        run_cycle()
    except Exception as e:
        print("agent error:", e, flush=True)
    if "--once" in sys.argv:
        break
    time.sleep(INTERVAL_S)