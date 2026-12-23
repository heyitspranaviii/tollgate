from fastapi import APIRouter, HTTPException
from app.agents.audit import pg
from app.agents.tools import rows
from app.agents.actions import execute

router = APIRouter(prefix="/agent")


@router.get("/proposals")
def proposals(status: str | None = None):
    if status:
        return rows("SELECT * FROM proposals WHERE status = %s ORDER BY id DESC LIMIT 50", (status,))
    return rows("SELECT * FROM proposals ORDER BY id DESC LIMIT 50")


@router.get("/proposals/{proposal_id}/trace")
def trace(proposal_id: int):
    p = rows("SELECT case_id FROM proposals WHERE id = %s", (proposal_id,))
    if not p:
        raise HTTPException(404)
    return rows("""SELECT step, tool, args, result_preview, tokens, created_at FROM agent_runs
                   WHERE case_id = %s ORDER BY id""", (p[0]["case_id"],))


@router.post("/proposals/{proposal_id}/approve")
def approve(proposal_id: int):
    cur = pg.execute(      # atomic: a second click cannot approve it twice
        """UPDATE proposals SET status = 'approved', decided_at = now()
           WHERE id = %s AND status = 'pending' RETURNING case_id, action, action_args""",
        (proposal_id,))
    row = cur.fetchone()
    if row is None:
        raise HTTPException(409, "proposal not found or not pending")
    case_id, action, args = row
    try:
        result, status = execute(action, args), "executed"
    except Exception as e:
        result, status = str(e), "failed"
    pg.execute("UPDATE proposals SET status = %s, result = %s WHERE id = %s",
               (status, result, proposal_id))
    if status == "executed" and case_id.startswith("mismatch:"):
        pg.execute("UPDATE mismatches SET resolved = true WHERE id = %s", (int(case_id.split(":")[1]),))
    return {"status": status, "result": result}


@router.post("/proposals/{proposal_id}/reject")
def reject(proposal_id: int):
    cur = pg.execute(
        """UPDATE proposals SET status = 'rejected', decided_at = now()
           WHERE id = %s AND status = 'pending' RETURNING id""", (proposal_id,))
    if cur.fetchone() is None:
        raise HTTPException(409, "proposal not found or not pending")
    return {"status": "rejected"}