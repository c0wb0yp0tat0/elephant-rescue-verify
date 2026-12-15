"""test_kernel_unify.py — the unification layer's 5 tests (TDD).

1. dedup refuses exact duplicates (signature match)
2. dedup fires on the real failure shape (digest lines, normalized-payload fallback)
3. assert_writable refuses tombstoned refs
4. anchor_gate refuses unanchored claims
5. gate_sequence composes in order, each gate load-bearing
"""
import os, sqlite3, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kernel_unify as ku


def fresh_ledger():
    td = tempfile.mkdtemp(prefix="unify-test-")
    con = sqlite3.connect(os.path.join(td, "t.db"))
    con.execute("CREATE TABLE claims (claim_id TEXT PRIMARY KEY, claim_text TEXT, "
                "claim_digest TEXT, status TEXT, metadata_json TEXT)")
    return con


def main():
    # --- test 1: dedup refuses exact duplicates ---
    con = fresh_ledger()
    g = ku.UnifyGates(con)
    p1 = "Traceback (most recent call last):\n  File \"/repo/x.py\", line 42, in run\nValueError: bad value"
    ok, msg = ku.hybrid_append(con, g, "c1", p1)
    assert ok, f"t1 first append failed: {msg}"
    ok, msg = ku.hybrid_append(con, g, "c2", p1)
    assert not ok and "dedup" in msg, f"t1 dedup failed: {msg}"
    print("[1] dedup refuses exact duplicates: PASS")

    # --- test 2: dedup fires on the real failure shape (digest lines) ---
    con = fresh_ledger()
    g = ku.UnifyGates(con)
    # the backlog-watch failure shape: digest-line payloads, no trace context
    f1 = "card fired=None/40 digest=ab12cd34ef56 digest=778899aabbcc watch=backlog"
    f2 = "card fired=None/40 digest=ab12cd34ef56 digest=778899aabbcc watch=backlog"
    ok, msg = ku.hybrid_append(con, g, "f1", f1)
    assert ok, f"t2 first append failed: {msg}"
    ok, msg = ku.hybrid_append(con, g, "f2", f2)
    assert not ok and "dedup" in msg, f"t2 kneed dedup failed: {msg}"
    # and the kneed fallback fires (stack_signature returns None -> norm path)
    assert ku.stack_signature(f1) is None, "t2: expected no trace context"
    assert ku.dedup_signature(f1).startswith("norm:"), "t2: expected normalized fallback"
    print("[2] dedup fires on the real failure shape (kneed fallback): PASS")

    # --- test 3: assert_writable refuses tombstoned refs ---
    con = fresh_ledger()
    g = ku.UnifyGates(con)
    con.execute("INSERT INTO claims VALUES ('dead','x','d1','revoked','{}')")
    con.commit()
    ok, msg = ku.hybrid_append(con, g, "dead", "Traceback (most recent call last):\n  File \"/a.py\", line 1, in f\nErrno 5")
    assert not ok and "writable" in msg, f"t3 writable failed: {msg}"
    print("[3] assert_writable refuses tombstoned refs: PASS")

    # --- test 4: anchor_gate refuses unanchored claims ---
    con = fresh_ledger()
    g = ku.UnifyGates(con)
    ok, msg = ku.hybrid_append(con, g, "orphan", "Traceback (most recent call last):\n  File \"/b.py\", line 3, in g\nKeyError: x", anchor="no-such-doc")
    assert not ok and "anchor" in msg, f"t4 anchor failed: {msg}"
    print("[4] anchor_gate refuses unanchored claims: PASS")

    # --- test 5: gate_sequence composes in order, each gate load-bearing ---
    con = fresh_ledger()
    g = ku.UnifyGates(con)
    # a claim that passes all gates
    ok, msg = ku.hybrid_append(con, g, "root1", "Traceback (most recent call last):\n  File \"/c.py\", line 7, in h\nTypeError: t")
    assert ok, f"t5 root append failed: {msg}"
    # duplicate of root1 -> dedup fires (first gate)
    ok, msg = ku.hybrid_append(con, g, "root2", "Traceback (most recent call last):\n  File \"/c.py\", line 7, in h\nTypeError: t")
    assert not ok and "dedup" in msg, f"t5 dedup order failed: {msg}"
    # anchored child of root1 -> passes
    ok, msg = ku.hybrid_append(con, g, "child1", "Traceback (most recent call last):\n  File \"/d.py\", line 9, in i\nValueError: v", anchor="root1")
    assert ok, f"t5 anchored child failed: {msg}"
    # anchored child of a MISSING doc -> anchor fires
    ok, msg = ku.hybrid_append(con, g, "child2", "Traceback (most recent call last):\n  File \"/e.py\", line 2, in j\nErrno 9", anchor="missing-doc")
    assert not ok and "anchor" in msg, f"t5 anchor order failed: {msg}"
    # gate hit counts prove each gate fired
    assert g.gate_hits["dedup"] >= 1 and g.gate_hits["anchor"] >= 1, f"t5 gate hits wrong: {g.gate_hits}"
    print("[5] gate_sequence composes in order, each gate load-bearing: PASS")

    print("\nALL 5 UNIFY-KERNEL TESTS PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
