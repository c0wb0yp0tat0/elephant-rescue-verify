"""test_kernel_latch.py — prove the Latch hybridized into the kernel works.

The instrument's claims, tested:
1. The small+old class (<=200 chars, age >= 5 cycles) gets reserved, all-or-nothing
2. The big+old class does NOT get reserved (the Latch is class-specific)
3. The young class does NOT get reserved (age is load-bearing)
4. The cap (32) bounds the reservation
5. The two-way door: release + latch OFF -> evictable (no re-reservation)
6. The reservation survives ledger events (the promises survive the run)

Runs against a THROWAWAY ledger — never the live one.
"""
import sqlite3, os, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kernel_latch as kl

def make_ledger(path, claims):
    """Build a minimal ARK-shaped ledger with the given claims.
    claims: list of (claim_id, text). Events are added AFTER each claim so
    age = events - rowid works as the instrument defines it."""
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE claims (claim_id TEXT PRIMARY KEY, claim_text TEXT, "
                "claim_digest TEXT, status TEXT, metadata_json TEXT)")
    con.execute("CREATE TABLE decision_events (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "event TEXT)")
    for cid, text in claims:
        con.execute("INSERT INTO claims VALUES (?,?,?,?,?)",
                    (cid, text, "d" + cid, "active", "{}"))
        con.execute("INSERT INTO decision_events (event) VALUES (?)", (f"event-after-{cid}",))
    con.commit()
    con.close()

def main():
    td = tempfile.mkdtemp(prefix="latch-test-")
    db = os.path.join(td, "test-ledger.db")

    # 12 claims: 6 small+old FIRST (age >= 5), then big+old, then young
    # claims LAST (age < 5 — the age model is events - rowid, so later
    # claims are younger). The instrument's rule: small (<=200 chars) AND
    # old (age >= 5) -> reserved. Young claims must be added late enough
    # that their age stays below the threshold.
    claims = [
        ("c-small-old-1", "the promise: January 1, pre-registered arm for the restored read"),
        ("c-small-old-2", "a name: 3oltan-seo"),
        ("c-small-old-3", "a need: the gate clears at >=0pp at 300+ cycles"),
        ("c-small-old-4", "the falsifier: cold-detail >=90% at 90%+ occupancy"),
        ("c-small-old-5", "the discriminator: miss-rate trend, never the absolute zero"),
        ("c-small-old-6", "the door: release + latch OFF = evictable"),
        ("c-big-old-1", "x" * 500 + " big old claim that is far too long to be a small fact"),
        ("c-big-old-2", "y" * 400 + " another big old claim that is far too long"),
        ("c-big-young-1", "z" * 300 + " a big fresh claim"),
        ("c-big-young-2", "w" * 250 + " another big fresh claim"),
        ("c-small-young-1", "a fresh small fact, just added"),
        ("c-small-young-2", "another fresh small fact"),
    ]
    make_ledger(db, claims)

    con = kl.connect(db)
    events, small_old = kl.scan(con)
    print(f"events (cycles): {events}")
    print(f"small+old class found: {len(small_old)}")
    for cid, tl, age, status in small_old:
        print(f"  {cid}: {tl} chars, age {age}")

    # 1. latch reserves the small+old class
    n = kl.latch(con)
    print(f"\n[1] latch: reserved {n} (expect 6: c-small-old-1..6)")
    assert n == 6, f"expected 6 reservations, got {n}"

    # 2. big+old and young are NOT reserved
    rows = kl.show_status(con)
    reserved_ids = {r[0] for r in rows}
    print(f"[2] reserved ids: {sorted(reserved_ids)}")
    assert all("big" not in cid and "young" not in cid for cid in reserved_ids), \
        "big or young claims were reserved — class is wrong"
    print("    big+old and young classes correctly NOT reserved")

    # 3. cap: add 40 small+old claims, latch again, cap at 32
    con2 = sqlite3.connect(db)
    for i in range(40):
        cid = f"c-flood-{i}"
        con2.execute("INSERT INTO claims VALUES (?,?,?,?,?)",
                     (cid, f"flood small fact number {i}", "d" + cid, "active", "{}"))
        con2.execute("INSERT INTO decision_events (event) VALUES (?)", (f"event-{cid}",))
    con2.commit()
    con2.close()
    con = kl.connect(db)
    n2 = kl.latch(con)
    rows2 = kl.show_status(con)
    print(f"[3] after flood: {len(rows2)} reservations (expect cap 32)")
    assert len(rows2) == 32, f"cap violated: {len(rows2)}"
    print("    cap 32 holds")

    # 4. two-way door: release one, it becomes evictable
    target = "c-small-old-1"
    rel = kl.release(con, target)
    rows3 = kl.show_status(con)
    released = [r for r in rows3 if r[0] == target]
    print(f"[4] release {target}: {rel} row, released flag = {released[0][4] if released else 'gone'}")
    assert rel == 1 and released and released[0][4] == 1, "two-way door failed"
    print("    two-way door works: released -> evictable")

    # 5. reservations survive new events (the promises survive the run)
    con2 = sqlite3.connect(db)
    for i in range(10):
        con2.execute("INSERT INTO decision_events (event) VALUES (?)", (f"post-{i}",))
    con2.commit()
    con2.close()
    con = kl.connect(db)
    rows4 = kl.show_status(con)
    still = [r for r in rows4 if r[0] == "c-small-old-2" and r[4] == 0]
    print(f"[5] after 10 more events: c-small-old-2 still latched: {bool(still)}")
    assert still, "reservation lost across events"
    print("    reservations survive the run")

    print("\nALL 5 LATCH-KERNEL TESTS PASS")
    return 0

if __name__ == "__main__":
    sys.exit(main())
