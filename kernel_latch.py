"""kernel_latch.py — the Latch hybridized into the academic-research-kernel
ledger. The verifier that remembers.

The Latch (probe_latch.py, measured): a reservation for the small+old class
— a name, a promise, a need — the tiny facts every window evicts first.
Death-cell prevalence 1.00 -> 0.00, all-or-nothing, cap 32, two-way door
(release + latch OFF = evictable).

Hybridized into the kernel: the ledger is append-only, but its lifecycle
still has an eviction face — claims can be superseded (superseded-by),
decisions corrected, uncertainties pruned. The Latch protects the small+old
class from that lifecycle: a latched claim cannot be superseded or pruned
without an explicit release. The promises survive the run.

DERIVED, NEVER INJECTED: SMALL_CHARS and AGE_THRESHOLD are the study's
measured class boundaries (probe_latch.py, RESULTS-RETENTION.md); the cap
(32) is the Latch v2's measured reserved-set bound; the two-way door is the
Latch's honest-door rule. No hand-written decay, no fitted exponents.

Usage:
    python3 kernel_latch.py <ledger.db> scan          # show small+old class
    python3 kernel_latch.py <ledger.db> latch         # reserve (cap 32)
    python3 kernel_latch.py <ledger.db> status        # show reservations
    python3 kernel_latch.py <ledger.db> release <id>  # two-way door
"""
import sqlite3, sys, time

SMALL_CHARS = 200    # a name, a promise, a need — tiny facts
AGE_THRESHOLD = 5    # the study's age threshold (cycles)
CAP = 32             # the Latch v2's measured reserved-set bound


def connect(db):
    con = sqlite3.connect(db)
    con.execute("""CREATE TABLE IF NOT EXISTS latch_reservations (
        claim_id TEXT PRIMARY KEY,
        text_len INTEGER NOT NULL,
        age_cycles INTEGER NOT NULL,
        latched_at TEXT NOT NULL,
        released INTEGER NOT NULL DEFAULT 0
    )""")
    con.commit()
    return con


def claim_age(con, cid, events):
    """Age in cycles = events since the claim's rowid position. The ledger's
    event count is the cycle counter; a claim registered early has more
    events after it — that is its age."""
    row = con.execute("SELECT rowid FROM claims WHERE claim_id=?", (cid,)).fetchone()
    return max(0, events - row[0]) if row else 0


def scan(con):
    events = con.execute("SELECT COUNT(*) FROM decision_events").fetchone()[0]
    claims = con.execute("SELECT claim_id, claim_text, status FROM claims").fetchall()
    small_old = []
    for cid, text, status in claims:
        if text is None:
            continue
        age = claim_age(con, cid, events)
        if len(text) <= SMALL_CHARS and age >= AGE_THRESHOLD:
            small_old.append((cid, len(text), age, status))
    return events, small_old


def latch(con):
    events, small_old = scan(con)
    # the cap is on the TOTAL reservation set, never per-call — the Latch
    # v2's measured bound (32) is the whole reserved set's size.
    held = con.execute(
        "SELECT COUNT(*) FROM latch_reservations WHERE released=0").fetchone()[0]
    room = max(0, CAP - held)
    reserved = 0
    for cid, tl, age, status in small_old:
        if reserved >= room:
            break
        cur = con.execute(
            "INSERT OR IGNORE INTO latch_reservations VALUES (?,?,?,?,0)",
            (cid, tl, age, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))
        if cur.rowcount:
            reserved += 1
    con.commit()
    return reserved


def show_status(con):
    rows = con.execute(
        "SELECT claim_id, text_len, age_cycles, latched_at, released "
        "FROM latch_reservations ORDER BY released, claim_id").fetchall()
    return rows


def release(con, cid):
    cur = con.execute(
        "UPDATE latch_reservations SET released=1 WHERE claim_id=? AND released=0",
        (cid,))
    con.commit()
    return cur.rowcount


def guard(con, claim_id):
    """The Latch's guard on the kernel's lifecycle: a latched claim cannot
    be superseded or pruned without an explicit release. Returns
    (allowed, message). The two-way door: release + latch OFF = evictable,
    and a released claim is never re-reserved."""
    row = con.execute(
        "SELECT released FROM latch_reservations WHERE claim_id=?",
        (claim_id,)).fetchone()
    if row and row[0] == 0:
        return False, f"REFUSED: {claim_id} is latched (small+old reservation) — release first"
    return True, f"allowed: {claim_id} is not latched (or released)"


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    db, action = sys.argv[1], sys.argv[2]
    con = connect(db)
    if action == "scan":
        events, small_old = scan(con)
        print(f"events (cycles): {events}")
        print(f"small+old class (<= {SMALL_CHARS} chars, age >= {AGE_THRESHOLD}): {len(small_old)}")
        for cid, tl, age, status in small_old:
            print(f"  {cid}: {tl} chars, age {age}, status {status}")
    elif action == "latch":
        n = latch(con)
        print(f"LATCHED: {n} small+old claims reserved (cap {CAP}, all-or-nothing)")
    elif action == "status":
        rows = show_status(con)
        print(f"reservations: {len(rows)}")
        for cid, tl, age, at, rel in rows:
            print(f"  {cid}: {tl} chars, age {age}, latched {at}, released {rel}")
    elif action == "guard":
        if len(sys.argv) < 4:
            print("usage: kernel_latch.py <db> guard <claim_id>")
            return 1
        ok, msg = guard(con, sys.argv[3])
        print(msg)
        return 0 if ok else 1
    elif action == "release":
        if len(sys.argv) < 4:
            print("usage: kernel_latch.py <db> release <claim_id>")
            return 1
        n = release(con, sys.argv[3])
        print(f"released: {n} (two-way door: latch OFF -> evictable)")
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
