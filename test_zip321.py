import unittest

import zip321
from zip321 import Payment, Zip321Error, build_uri, parse_uri

# Fake-looking test strings: only prefixes are checked, not bech32 checksums.
SAPLING = "zs1" + "q" * 40
UNIFIED_T = "utest1" + "q" * 40
TRANSP_T = "tm" + "Q" * 33
MAIN_T = "t1" + "Q" * 33


class Build(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
