"""test_hybrid.py — the hybrid composition: kernel + Latch + unification.

1. a small+old claim passes the gates AND gets latched
2. a duplicate small+old claim is refused by dedup (the Latch cannot be
   bypassed by re-writing)
3. a latched claim's supersede is refused by the Latch even when the
   unification gates would allow it
4. the flywheel: recognition rate grows across cycles (Hesiod shape) on
   the hybrid store
5. a re-write of an existing claim is refused by dedup, and the base row's
   digest is unchanged (no INSERT OR REPLACE anywhere in the path)
"""
import os, sqlite3, sys, tempfile, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kernel_unify as ku
import kernel_latch as kl


def fresh_hybrid():
    td = tempfile.mkdtemp(prefix="hybrid-test-")
    db = os.path.join(td, "h.db")
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE claims (claim_id TEXT PRIMARY KEY, claim_text TEXT, "
                "claim_digest TEXT, status TEXT, metadata_json TEXT)")
    con.execute("CREATE TABLE decision_events (id INTEGER PRIMARY KEY AUTOINCREMENT, event TEXT)")
    con.execute("""CREATE TABLE IF NOT EXISTS latch_reservations (
        claim_id TEXT PRIMARY KEY, text_len INTEGER NOT NULL, age_cycles INTEGER NOT NULL,
        latched_at TEXT NOT NULL, released INTEGER NOT NULL DEFAULT 0)""")
    con.commit()
    return con, db


def main():
    # --- test 1: small+old claim passes the gates AND gets latched ---
    con, db = fresh_hybrid()
    g = ku.UnifyGates(con)
    # age the claim: add events BEFORE it so it is old by the latch's rule
    for i in range(8):
        con.execute("INSERT INTO decision_events (event) VALUES (?)", (f"pre-{i}",))
    con.commit()
    small_old = "the promise: January 1, pre-registered arm for the restored read"
    ok, msg = ku.hybrid_append(con, g, "promise", small_old)
    assert ok, f"t1 append failed: {msg}"
    # the latch: scan + latch
    events = con.execute("SELECT COUNT(*) FROM decision_events").fetchone()[0]
    row = con.execute("SELECT rowid FROM claims WHERE claim_id='promise'").fetchone()
    age = max(0, events - row[0])
    assert len(small_old) <= kl.SMALL_CHARS and age >= kl.AGE_THRESHOLD, \
        f"t1 class wrong: {len(small_old)} chars, age {age}"
    n = kl.latch(con)
    rows = kl.show_status(con)
    assert any(r[0] == "promise" for r in rows), "t1: promise not latched"
    print(f"[1] small+old claim passes gates AND gets latched (age {age}): PASS")

    # --- test 2: duplicate small+old refused by dedup (no Latch bypass) ---
    con, db = fresh_hybrid()
    g = ku.UnifyGates(con)
    for i in range(8):
        con.execute("INSERT INTO decision_events (event) VALUES (?)", (f"pre-{i}",))
    con.commit()
    ok, _ = ku.hybrid_append(con, g, "p1", small_old)
    ok2, msg2 = ku.hybrid_append(con, g, "p2", small_old)
    assert ok and not ok2 and "dedup" in msg2, f"t2 dedup bypass: {msg2}"
    print("[2] duplicate small+old refused by dedup (Latch cannot be bypassed): PASS")

    # --- test 3: latched claim's supersede refused by the Latch ---
    con, db = fresh_hybrid()
    g = ku.UnifyGates(con)
    for i in range(8):
        con.execute("INSERT INTO decision_events (event) VALUES (?)", (f"pre-{i}",))
    con.commit()
    ku.hybrid_append(con, g, "p1", small_old)
    kl.latch(con)
    allowed, msg = kl.guard(con, "p1")
    assert not allowed and "latched" in msg, f"t3 guard failed: {msg}"
    # even though the unification gates would allow a new write of a different payload
    ok, _ = ku.hybrid_append(con, g, "p1b", "Traceback (most recent call last):\n  File \"/x.py\", line 1, in f\nErrno 1")
    assert ok, "t3: different payload should pass the gates"
    print("[3] latched claim's supersede refused by the Latch: PASS")

    # --- test 4: the flywheel — recognition grows with cycles (Hesiod shape) ---
    con, db = fresh_hybrid()
    g = ku.UnifyGates(con)
    # the backlog-watch failure shape: recurring signature, distinct digests
    base = "card fired=None/40 digest={d} watch=backlog"
    digests = [f"ab12cd34ef{i:02d}" for i in range(12)]
    recognition = []
    for cycle in range(12):
        # each cycle: 8 writes, 4 repeats of earlier digests + 4 new
        payloads = []
        for i in range(4):
            payloads.append(base.format(d=digests[(cycle + i) % 12]))
        for i in range(4):
            payloads.append(base.format(d=digests[(cycle * 2 + i) % 12]))
        rej = 0
        for j, p in enumerate(payloads):
            ok, _ = ku.hybrid_append(con, g, f"c{cycle}-{j}", p)
            if not ok:
                rej += 1
        recognition.append(rej / len(payloads))
    first_half = sum(recognition[:6]) / 6
    second_half = sum(recognition[6:]) / 6
    assert second_half > first_half, f"t4 flywheel failed: {first_half:.3f} -> {second_half:.3f}"
    print(f"[4] flywheel: recognition grows {first_half:.3f} -> {second_half:.3f} (Hesiod shape): PASS")

    # --- test 5: re-write refused by dedup, base digest unchanged ---
    con, db = fresh_hybrid()
    g = ku.UnifyGates(con)
    p = "Traceback (most recent call last):\n  File \"/z.py\", line 5, in q\nValueError: v"
    ok, _ = ku.hybrid_append(con, g, "z1", p)
    d1 = con.execute("SELECT claim_digest FROM claims WHERE claim_id='z1'").fetchone()[0]
    ok2, msg2 = ku.hybrid_append(con, g, "z1", p)  # same id, same payload
    assert not ok2 and "dedup" in msg2, f"t5 re-write not refused: {msg2}"
    d2 = con.execute("SELECT claim_digest FROM claims WHERE claim_id='z1'").fetchone()[0]
    assert d1 == d2, "t5: base digest changed — INSERT OR REPLACE in the path!"
    n = con.execute("SELECT COUNT(*) FROM claims WHERE claim_id='z1'").fetchone()[0]
    assert n == 1, "t5: base row count changed"
    print("[5] re-write refused by dedup, base digest unchanged (append-only): PASS")

    print("\nALL 5 HYBRID TESTS PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
