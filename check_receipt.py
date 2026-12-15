import hashlib, os, sys

EXPECTED = "9b4e1ca4519306206166cc31cd265610574f31aab301eb65d08519534311d294"
p = os.path.join("results", "lean_verdict.json")
b = open(p, "rb").read()
raw = hashlib.sha256(b).hexdigest()
lf = hashlib.sha256(b.replace(b"\r\n", b"\n")).hexdigest()

print("receipt raw sha256:", raw)
print("receipt lf  sha256:", lf)
print("expected           :", EXPECTED)
print("raw matches        :", raw == EXPECTED)
print("lf-normalised match:", lf == EXPECTED)

# The invariant this harness enforces: content identity after newline normalisation.
# (On Windows the file is written in text mode, so raw bytes carry CRLF.)
sys.exit(0 if lf == EXPECTED else 1)
