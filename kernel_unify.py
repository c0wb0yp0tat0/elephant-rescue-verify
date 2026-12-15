"""kernel_unify.py — the unification layer on the kernel ledger.

The unification (probe_true_unify.py's best-of inventory, derived never
invented): xngg's stack_signature dedup + kvnloo's assert_writable gate +
chain_core's @doc: anchor gate, composed as a gate SEQUENCE — the flywheel's
admission contract. Each accepted write strengthens the next.

The gates (bytes from the measured sources):
- dedup: xngg FAMS stack_signature (index.py:27-29) — line-location
  normalization, preserving error numbers and file/function identity; the
  kneed fallback: when stack_signature returns None (no trace context), the
  normalized-payload signature is used (the real-data knee, measured).
- writable: kvnloo FAMS assert_writable — a claim whose ref is tombstoned/
  revoked cannot be re-written.
- anchor: chain_core @doc: anchor — a claim must anchor to an existing doc
  or be refused.

The append-only rule (the storm adjudication's framework #4 gap, named):
hybrid_append NEVER uses INSERT OR REPLACE on the base record. A re-write of
an existing claim is refused by dedup, never by overwriting. The restore path
is projection-time resolution, never a silent base-row clobber.
"""
from __future__ import annotations

import hashlib
import re
import sqlite3
from typing import Optional

# --- the measured gate bytes (xngg FAMS index.py) ---
_TRACE_CONTEXT = re.compile(
    r"\b(?:[A-Za-z_]*Error|[A-Za-z_]*Exception|Traceback|Errno)\b|\b[\w.]+\.py\b")
_STACK_LINE = re.compile(r"(?i)\bline\s+\d+\b|(?<=\w\.py):\d+(?=[:,\s]|$)")


def stack_signature(text: str) -> Optional[str]:
    """xngg's stack_signature, verbatim: only remove diagnostic line
    locations; preserve error numbers and file/function identity."""
    return _STACK_LINE.sub("<line>", text) if _TRACE_CONTEXT.search(text) and _STACK_LINE.search(text) else None


def normalized_payload_signature(text: str) -> str:
    """The kneed fallback (the real-data knee, measured): when the payload
    has no trace context, the normalized payload is the signature — digest
    lines and whitespace normalized, everything else preserved."""
    norm = re.sub(r"\b[0-9a-f]{40}\b", "<sha>", text)
    norm = re.sub(r"\s+", " ", norm).strip()
    return hashlib.sha256(norm.encode()).hexdigest()


def dedup_signature(payload: str) -> str:
    """The composed dedup key: stack_signature when the payload carries a
    trace; the normalized-payload fallback otherwise. Never None — the
    kneed fallback is the measured answer to the digest-line failure shape."""
    sig = stack_signature(payload)
    if sig is not None:
        return "stack:" + hashlib.sha256(sig.encode()).hexdigest()
    return "norm:" + normalized_payload_signature(payload)


class UnifyGates:
    """The unification's gates over a ledger connection. The gate sequence
    is the flywheel's experiment parameter (sanitize -> veto -> dedup ->
    budget -> version in the probe; the kernel layer composes the three
    load-bearing ones: dedup -> writable -> anchor)."""

    def __init__(self, con: sqlite3.Connection):
        self.con = con
        self.gate_hits = {"dedup": 0, "writable": 0, "anchor": 0}
        self.accepted = 0
        self.rejected = 0

    def _gate_dedup(self, payload: str) -> Optional[str]:
        key = dedup_signature(payload)
        row = self.con.execute(
            "SELECT claim_id FROM claims WHERE claim_digest=?",
            (key,)).fetchone()
        if row:
            self.gate_hits["dedup"] += 1
            return row[0]
        return None

    def _gate_writable(self, ref: str) -> bool:
        # kvnloo's assert_writable: a tombstoned/revoked ref cannot be
        # re-written. The ledger's status column carries the tombstone.
        row = self.con.execute(
            "SELECT status FROM claims WHERE claim_id=?", (ref,)).fetchone()
        if row and row[0] in ("revoked", "tombstoned", "pruned"):
            self.gate_hits["writable"] += 1
            return False
        return True

    def _gate_anchor(self, ref: Optional[str]) -> bool:
        # chain_core's @doc: anchor — a claim must anchor to an existing
        # doc or be refused. The anchor is the claim's parent ref.
        if ref is None:
            return True  # root claims need no anchor
        row = self.con.execute(
            "SELECT claim_id FROM claims WHERE claim_id=?", (ref,)).fetchone()
        if not row:
            self.gate_hits["anchor"] += 1
            return False
        return True

    def gate_sequence(self, payload: str, ref: str, anchor: Optional[str]) -> Optional[str]:
        """The composed admission contract: dedup -> writable -> anchor.
        Returns the refusal reason, or None when admitted."""
        dup = self._gate_dedup(payload)
        if dup:
            self.rejected += 1
            return f"dedup: signature already recorded at {dup}"
        if not self._gate_writable(ref):
            self.rejected += 1
            return f"writable: ref {ref} is tombstoned/revoked"
        if not self._gate_anchor(anchor):
            self.rejected += 1
            return f"anchor: parent {anchor} does not exist"
        return None


def hybrid_append(con: sqlite3.Connection, gates: UnifyGates,
                  claim_id: str, payload: str, anchor: Optional[str] = None,
                  kind: str = "claim") -> tuple[bool, str]:
    """The hybrid append: the gate sequence, then the insert. NEVER
    INSERT OR REPLACE — the ledger is append-only; a re-write is refused
    by dedup, never by overwriting. Returns (accepted, message)."""
    refusal = gates.gate_sequence(payload, claim_id, anchor)
    if refusal:
        return False, refusal
    digest = dedup_signature(payload)
    con.execute(
        "INSERT INTO claims (claim_id, claim_text, claim_digest, status, metadata_json) "
        "VALUES (?,?,?,?,?)",
        (claim_id, payload, digest, "active", '{"kind": "' + kind + '"}'))
    gates.accepted += 1
    return True, f"accepted {claim_id} (digest {digest[:12]})"
