"""The JavaScript port (docs/zip321.js) must give the same answers as zip321.py.

Skipped if `node` is not installed. Run: python3 -m unittest test_parity
"""
import json
import random
import shutil
import subprocess
import unittest
from pathlib import Path

import app
import zip321
from test_zip321 import _b32_encode, _b58check_encode

HERE = Path(__file__).parent

REAL = [  # real mainnet addresses (from a wallet), public by nature
    "u1qlxgeq6ztde3kmv9ezqnr5t0mzsdtyuj4uq0lve0mruaujftqjkrjwxadyg3j77thsjudcdql72n5fa3ydjjl0nsf3lpuqj4pwdpqa2j48tum2glrn8vw22sw4sq4403a8nd7dadd9kw6hqguxtkva348vjuvvufwn90ak033u95tr30",
    "zs1qnddlzpfvtquulxfemtd07mn3tj8m7cflcxxs2hcgw6s8pag7f7cef5uedzwcqxl3dg95646zen",
    "t1UYXXGewvjdrh7ZtMwmboNPjRBsWd46FwB",
]


def addresses():
    data = [i % 32 for i in range(3, 80)]
    out = list(REAL) + [
        zip321.make_demo_address(),
        "utest1" + "q" * 40, "zs1" + "q" * 40, "t1" + "Q" * 33, "tm" + "Q" * 33,
        _b32_encode("u", data, zip321._BECH32M_CONST), _b32_encode("zs", data, 1),
        _b32_encode("ztestsapling", data, 1), _b32_encode("utest", data, zip321._BECH32M_CONST),
    ]
    out += [_b58check_encode(pb + bytes(range(20))) for pb in zip321._T_ADDR_PREFIX.values()]
    out += ["", "hello", "utest1…ТВОЙ_НАСТОЯЩИЙ_АДРЕС", "UTEST1" + "Q" * 40, "t1abc", "t1" + "0" * 33,
            "u1" + "b" * 30, "zs1" + "q" * 10, "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa"]
    rng = random.Random(321)
    base = out[:]
    for a in base[:14]:  # flip one character at a random position
        for _ in range(4):
            i = rng.randrange(len(a))
            out.append(a[:i] + rng.choice("qpzry9x8gf2tvdw0s3jn54kh") + a[i + 1:])
    return out


AMOUNTS = [None, "0", "0.125", "1", "0.00000001", "21000000", "21000000.00000000", "21000000.00000001",
           "21000001", ".5", "50.", "1,5", "0.123456789", " 1 ", "１２", "-1", "1e3", "00.5", "abc", ""]
MEMOS = [None, "", "order 42", "Привет 👋", "a" * 512, "a" * 513, "я" * 256, "я" * 257]
TEXTS = [None, "", "Кафе «Нур»", "a b&c", "!'()*~._-", "100% & more", "a/b?c=d#e", "emoji 😀"]


def cases():
    out = []
    rng = random.Random(7)
    addrs = addresses()
    for a in addrs:
        for amt in AMOUNTS:
            out.append({"address": a, "amount": amt, "memo": None, "label": None, "message": None})
    for a in addrs[:12]:
        for m in MEMOS:
            out.append({"address": a, "amount": "1", "memo": m, "label": None, "message": None})
        for t in TEXTS:
            out.append({"address": a, "amount": None, "memo": None, "label": t, "message": t})
    for _ in range(300):
        out.append({"address": rng.choice(addrs), "amount": rng.choice(AMOUNTS), "memo": rng.choice(MEMOS),
                    "label": rng.choice(TEXTS), "message": rng.choice(TEXTS)})
    return out


def python_result(c):
    r = {}
    try:
        r["uri"] = zip321.build_uri([zip321.Payment(c["address"], c["amount"], c["memo"], c["label"], c["message"])])
    except zip321.Zip321Error as e:
        r["uri"] = "ERR:" + str(e)
    r["checksum"] = zip321.verify_checksum(c["address"])
    try:  # the same call the local page makes, with empty strings treated as "not given"
        d = app.build({k: [v] for k, v in c.items() if v})
        r["d"] = {"network": d["network"], "kind": d["kind"], "public": d["public"], "memo": d["memo"]}
    except zip321.Zip321Error as e:
        r["d"] = "ERR:" + str(e)
    return r


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class JsMatchesPython(unittest.TestCase):
    def test_same_answers(self):
        cs = cases()
        run = subprocess.run(["node", str(HERE / "parity_runner.js")], input=json.dumps(cs),
                             capture_output=True, text=True, cwd=HERE, check=True)
        js = json.loads(run.stdout)
        self.assertEqual(len(js), len(cs))
        bad = [(c, python_result(c), j) for c, j in zip(cs, js) if python_result(c) != j]
        self.assertEqual(bad[:3], [], f"{len(bad)} of {len(cs)} cases differ")
        ok = sum(1 for j in js if not str(j["uri"]).startswith("ERR:"))
        self.assertGreater(ok, 100)          # many valid links were compared...
        self.assertGreater(len(js) - ok, 100)  # ...and many rejected ones


if __name__ == "__main__":
    unittest.main()
