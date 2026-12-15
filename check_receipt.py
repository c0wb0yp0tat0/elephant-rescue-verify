import hashlib, os, sys
p = os.path.join("results", "lean_verdict.json")
b = open(p, "rb").read()
raw = hashlib.sha256(b).hexdigest()
lf = hashlib.sha256(b.replace(b"\r\n", b"\n")).hexdigest()
print("receipt raw sha256:", raw)
print("receipt lf  sha256:", lf)
print("EXPECTED_POSIX    :", "9b4e1ca4519306206166cc31cd265610574f31aab301eb65d08519534311d294")
print("MATCH_AFTER_NORM  :", lf == "9b4e1ca4519306206166cc31cd265610574f31aab301eb65d08519534311d294")
