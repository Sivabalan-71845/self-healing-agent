"""trace.py - step-by-step reasoning trace (tools called, evidence returned, hypotheses opened/closed, loops)."""
import time


class Trace:
    def __init__(self, on_step=None):
        self.t0 = time.time()
        self.steps = []
        self.on_step = on_step          # optional live callback (CLI live mode / review web app)

    def log(self, kind: str, message: str, **data):
        self.steps.append({"n": len(self.steps) + 1, "t_s": round(time.time() - self.t0, 2),
                           "kind": kind, "message": message, **data})
        if self.on_step:
            try:
                self.on_step(self.steps[-1])
            except Exception:
                pass

    def hypotheses_delta(self, old: dict, new: list, round_no: int):
        """Record hypotheses opened / confirmed / rejected compared to the previous round."""
        for h in new:
            hid, st = h.get("id"), h.get("status", "open")
            prev = old.get(hid)
            if prev is None:
                self.log("hypothesis_opened", f"{hid}: {h.get('statement', '')}", hypothesis=hid, round=round_no, status=st)
            if st in ("confirmed", "rejected") and (prev is None or prev.get("status") != st):
                self.log(f"hypothesis_{st}", f"{hid} {st}: {h.get('notes', '')}", hypothesis=hid, round=round_no,
                         evidence=[e.get("id") for e in h.get("supporting", []) + h.get("refuting", []) if isinstance(e, dict)])
