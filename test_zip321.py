import unittest

import zip321
from zip321 import Payment, Zip321Error, build_uri, parse_uri

# Fake-looking test strings: only prefixes are checked, not bech32 checksums.
SAPLING = "zs1" + "q" * 40
UNIFIED_T = "utest1" + "q" * 40
TRANSP_T = "tm" + "Q" * 33
MAIN_T = "t1" + "Q" * 33


class Build(unittest.TestCase):
    def test_amount_accepts_ascii_digits_only(self):
        for bad in ("\uff11\uff12", "\u0661", "1\n2"):  # full-width, Arabic-Indic, newline inside
            with self.assertRaises(Zip321Error, msg=repr(bad)):
                zip321.validate_amount(bad)

    def test_simple(self):
        self.assertEqual(build_uri([Payment(UNIFIED_T, "0.125")]),
                         f"zcash:{UNIFIED_T}?amount=0.125")

    def test_memo_base64url_no_padding(self):
        uri = build_uri([Payment(SAPLING, "1", memo="This is a simple memo.")])
        self.assertIn("memo=VGhpcyBpcyBhIHNpbXBsZSBtZW1vLg", uri)
        self.assertNotIn("=", uri.split("memo=")[1])

    def test_label_message_percent_encoded(self):
        uri = build_uri([Payment(SAPLING, "1", label="Кафе", message="a b&c")])
        self.assertNotIn(" ", uri)
        self.assertIn("message=a%20b%26c", uri)

    def test_multiple_indexed(self):
        uri = build_uri([Payment(MAIN_T, "1"), Payment(SAPLING, "2", memo="x")])
        self.assertTrue(uri.startswith("zcash:?address.1="))
        self.assertIn("address.2=", uri)
        self.assertEqual(len(parse_uri(uri)), 2)

    def test_memo_on_transparent_rejected(self):
        with self.assertRaises(Zip321Error):
            build_uri([Payment(TRANSP_T, "1", memo="no")])

    def test_mixed_networks_rejected(self):
        with self.assertRaises(Zip321Error):
            build_uri([Payment(MAIN_T, "1"), Payment(UNIFIED_T, "1")])

    def test_bad_amounts(self):
        for bad in ("50.", ".5", "1,5", "0.123456789", "-1", "21000000.1", "abc"):
            with self.assertRaises(Zip321Error, msg=bad):
                build_uri([Payment(UNIFIED_T, bad)])

    def test_memo_too_long(self):
        with self.assertRaises(Zip321Error):
            build_uri([Payment(SAPLING, "1", memo="a" * 513)])

    def test_placeholder_addresses_rejected(self):
        for bad in ("utest1…ТВОЙ_НАСТОЯЩИЙ_АДРЕС", "utest1ABCDEFGHIJKLMNOPQRSTUVWXYZ",
                    "utest1" + "b" * 40, "utest1qqqq", "tm_YOUR_ADDRESS",
                    "zs1" + "q" * 40 + "!"):
            with self.assertRaises(Zip321Error, msg=bad):
                build_uri([Payment(bad, "1")])

    def test_unknown_address(self):
        with self.assertRaises(Zip321Error):
            build_uri([Payment("hello", "1")])


class Parse(unittest.TestCase):
    def test_roundtrip(self):
        p = Payment(SAPLING, "1.5", memo="Привет", label="Кафе", message="спасибо")
        got = parse_uri(build_uri([p]))[0]
        self.assertEqual((got.address, got.amount, got.memo, got.label, got.message),
                         (p.address, p.amount, p.memo, p.label, p.message))

    def test_address_param_equals_path(self):
        a = parse_uri(f"zcash:{SAPLING}?amount=1")[0]
        b = parse_uri(f"zcash:?address={SAPLING}&amount=1")[0]
        self.assertEqual(a, b)

    def test_invalid_cases_from_spec(self):
        bad = [
            f"zcash://{SAPLING}",                       # '//' not allowed
            f"zcash:?address.0={SAPLING}",              # leading zero index
            f"zcash:?amount.1=1",                       # missing address.1
            f"zcash:{SAPLING}?amount=1&amount=2",       # duplicate
            f"zcash:{SAPLING}?req-unknown=1",           # unknown required param
            f"bitcoin:{SAPLING}",                       # wrong scheme
            f"zcash:{SAPLING}?memo=VGhpcw==",           # padding not allowed
        ]
        for uri in bad:
            with self.assertRaises(Zip321Error, msg=uri):
                parse_uri(uri)

    def test_unknown_optional_param_ignored(self):
        self.assertEqual(parse_uri(f"zcash:{SAPLING}?foo=bar&amount=1")[0].amount, "1")

    def test_detect_network(self):
        self.assertEqual(zip321.detect_network(UNIFIED_T), "testnet")
        self.assertEqual(zip321.detect_network(SAPLING), "mainnet")


# --- checksum tests -------------------------------------------------------
_B32 = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
_B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def _b32_encode(hrp: str, data: list[int], const: int) -> str:
    exp = [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]
    mod = zip321._bech32_polymod(exp + data + [0] * 6) ^ const
    check = [(mod >> 5 * (5 - i)) & 31 for i in range(6)]
    return hrp + "1" + "".join(_B32[d] for d in data + check)


def _b58check_encode(payload: bytes) -> str:
    import hashlib
    raw = payload + hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4]
    n = int.from_bytes(raw, "big")
    out = ""
    while n:
        n, r = divmod(n, 58)
        out = _B58[r] + out
    return "1" * (len(raw) - len(raw.lstrip(b"\x00"))) + out


class Checksum(unittest.TestCase):
    def test_standard_vectors(self):
        for s in ("A12UEL5L", "abcdef1qpzry9x8gf2tvdw0s3jn54khce6mua7lmqqqxw"):
            self.assertTrue(zip321.bech32_verify(s, 1), s)
        self.assertTrue(zip321.bech32_verify("A1LQFN3A", zip321._BECH32M_CONST))
        self.assertFalse(zip321.bech32_verify("A12UEL5L", zip321._BECH32M_CONST))
        self.assertFalse(zip321.bech32_verify("a12uel5m", 1))
        self.assertEqual(len(zip321.base58check_decode("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa")), 21)
        self.assertIsNone(zip321.base58check_decode("1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNb"))

    def test_zcash_address_types(self):
        data = [i % 32 for i in range(3, 80)]
        cases = {
            "u": ("u", zip321._BECH32M_CONST), "utest": ("utest", zip321._BECH32M_CONST),
            "zs": ("zs", 1), "ztestsapling": ("ztestsapling", 1),
        }
        for hrp, (name, const) in cases.items():
            addr = _b32_encode(name, data, const)
            self.assertIs(zip321.verify_checksum(addr), True, addr[:12])
            bad = addr[:-1] + ("q" if addr[-1] != "q" else "p")
            self.assertIs(zip321.verify_checksum(bad), False, bad[:12])
        for prefix, pb in zip321._T_ADDR_PREFIX.items():
            addr = _b58check_encode(pb + bytes(range(20)))
            self.assertTrue(addr.startswith(prefix), addr)
            self.assertIs(zip321.verify_checksum(addr), True)
            bad = addr[:-1] + ("2" if addr[-1] != "2" else "3")
            self.assertIs(zip321.verify_checksum(bad), False)

    def test_demo_address_is_valid_and_testnet(self):
        a = zip321.make_demo_address()
        self.assertIs(zip321.verify_checksum(a), True)
        self.assertEqual(zip321.detect_network(a), "testnet")
        self.assertTrue(build_uri([Payment(a, "0.125", memo="hi")]).startswith("zcash:"))

    def test_checksum_never_blocks_building(self):
        # fake-looking but well-formed address: link is built, checksum reported False
        self.assertIs(zip321.verify_checksum(UNIFIED_T), False)
        self.assertTrue(build_uri([Payment(UNIFIED_T, "1")]).startswith("zcash:"))


class PrivacySecurity(unittest.TestCase):
    """Checks behind the claims in the README 'Privacy and security' section."""

    def test_page_has_no_external_resources(self):
        import re
        import app
        urls = re.findall(r"""(?:src|href|action)\s*=\s*["']?(https?:)?//""", app.PAGE)
        self.assertEqual(urls, [])
        self.assertNotRegex(app.PAGE, r"(?i)<script[^>]+src=|<link[^>]+href=|@import|url\(\s*[\"']?https?:")

    def test_server_binds_localhost_only(self):
        import app
        self.assertEqual(app.HOST, "127.0.0.1")

    def test_transparent_address_is_flagged_public(self):
        import app
        self.assertTrue(app.build({"address": [MAIN_T], "amount": ["1"]})["public"])
        self.assertFalse(app.build({"address": [SAPLING], "amount": ["1"]})["public"])

    def test_foreign_host_header_is_refused(self):
        import http.client
        import threading
        from http.server import HTTPServer
        import app
        srv = HTTPServer(("127.0.0.1", 0), app.Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            for host, want in (("evil.example", 403), ("127.0.0.1:8321", 200), ("localhost", 200)):
                c = http.client.HTTPConnection("127.0.0.1", srv.server_port)
                c.putrequest("GET", "/", skip_host=True)
                c.putheader("Host", host)
                c.endheaders()
                self.assertEqual(c.getresponse().status, want, host)
                c.close()
        finally:
            srv.shutdown()
            srv.server_close()




class StaticSiteIsOffline(unittest.TestCase):
    """The pages in docs/ (for GitHub Pages) must not talk to any server."""

    def test_docs_have_no_network_code_or_external_resources(self):
        import re
        from pathlib import Path
        docs = Path(__file__).parent / "docs"
        for name in ("index.html", "shop.html", "zip321.js", "qrcode.js", "style.css"):
            text = (docs / name).read_text(encoding="utf-8")
            self.assertNotRegex(text, r"fetch\s*\(|XMLHttpRequest|sendBeacon|WebSocket|EventSource|importScripts", name)
            if name.endswith((".html", ".css")):
                self.assertEqual(re.findall(r"""(?:src|href)\s*=\s*["']https?://""", text), [], name)
                self.assertNotRegex(text, r"@import|url\(\s*[\"']?https?:", name)


if __name__ == "__main__":
    unittest.main()
