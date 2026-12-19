"""
evidence.py - the Evidence Store.

Every single tool result is saved here with an ID: EV-001, EV-002, ...
The diagnosis may ONLY cite these IDs. The validator (validator.py) later checks,
in code, that each cited ID exists and that quoted text really appears in it.
"""
import hashlib


class EvidenceStore:
    def __init__(self, char_limit: int = 3500):
        self.items = {}          # id -> record
        self.char_limit = char_limit
        self._by_hash = {}       # avoid storing identical results twice

    def add(self, tool: str, args: dict, text: str, source: str, masked: list, injections: list) -> str:
        truncated = len(text) > self.char_limit
        body = text[: self.char_limit] + ("\n...[truncated]" if truncated else "")
        h = hashlib.sha256((tool + str(sorted(args.items())) + body).encode()).hexdigest()
        if h in self._by_hash:
            return self._by_hash[h]
        ev_id = f"EV-{len(self.items) + 1:03d}"
        self.items[ev_id] = {
            "id": ev_id, "tool": tool, "args": args, "source": source,
            "content": body, "truncated": truncated, "sha256": h[:16],
            "masked_items": sorted(set(masked)), "injection_flags": injections,
        }
        self._by_hash[h] = ev_id
        return ev_id

    def exists(self, ev_id: str) -> bool:
        return ev_id in self.items

    def get(self, ev_id: str) -> dict:
        return self.items.get(ev_id)

    def as_prompt(self, ids=None, limit: int = 60000) -> str:
        """Evidence rendered for the LLM, clearly fenced as DATA."""
        out, used = [], 0
        for ev_id, ev in self.items.items():
            if ids and ev_id not in ids:
                continue
            block = (f"<<<EVIDENCE {ev_id} | tool={ev['tool']} | args={ev['args']} | source={ev['source']}>>>\n"
                     f"{ev['content']}\n<<<END {ev_id}>>>\n")
            if used + len(block) > limit:
                out.append(f"[{ev_id} omitted: prompt size limit]\n")
                continue
            out.append(block)
            used += len(block)
        return "".join(out) or "(no evidence yet)"

    def all(self) -> list:
        return list(self.items.values())
