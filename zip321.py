"""ZIP 321 payment request URIs: build and parse.

Spec: https://zips.z.cash/zip-0321
Only the standard library is needed. QR output (optional) uses `segno`.
"""
from __future__ import annotations

import base64
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from urllib.parse import quote, unquote

MAX_ZEC = Decimal("21000000")
MAX_MEMO_BYTES = 512

# Address check by prefix, characters and length. Does NOT verify the checksum.
_ADDR_PREFIXES = {
    "mainnet": ("u1", "zs1", "t1", "t3"),
    "testnet": ("utest1", "ztestsapling1", "tm", "t2"),
}
_AMOUNT_RE = re.compile(r"^[0-9]+(\.[0-9]{1,8})?$")  # ASCII digits only; rejects "50." and ".5"
_BECH32_CHARS = set("qpzry9x8gf2tvdw0s3jn54khce6mua7l")
_BASE58_CHARS = set("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")
_BECH32_HRPS = ("utest", "ztestsapling", "u", "zs")


class Zip321Error(ValueError):
    pass


@dataclass
class Payment:
    address: str
    amount: str | None = None  # decimal ZEC as text, e.g. "0.125"
    memo: str | None = None  # plain text, encoded to base64url on build
    label: str | None = None
    message: str | None = None


def detect_network(address: str) -> str | None:
    # check testnet first: "utest1" / "ztestsapling1" are distinct from mainnet
    for net in ("testnet", "mainnet"):
        if address.startswith(_ADDR_PREFIXES[net]):
            return net
    return None


def is_transparent(address: str) -> bool:
    return address.startswith(("t1", "t3", "tm", "t2"))


def validate_amount(amount: str) -> str:
    amount = amount.strip()
    if not _AMOUNT_RE.match(amount):
        raise Zip321Error(
            f"bad amount {amount!r}: use a dot, up to 8 decimals, no '50.' or '.5'"
        )
    try:
        value = Decimal(amount)
    except InvalidOperation as e:  # pragma: no cover
        raise Zip321Error(f"bad amount {amount!r}") from e
    if value > MAX_ZEC:
        raise Zip321Error("amount is above 21,000,000 ZEC")
    return amount


def encode_memo(text: str) -> str:
    raw = text.encode("utf-8")
    if len(raw) > MAX_MEMO_BYTES:
        raise Zip321Error(f"memo is {len(raw)} bytes, max {MAX_MEMO_BYTES}")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_memo(b64: str) -> str:
    if "=" in b64:
        raise Zip321Error("memo must be base64url without '=' padding")
    padded = b64 + "=" * (-len(b64) % 4)
    try:
        raw = base64.urlsafe_b64decode(padded)
    except Exception as e:
        raise Zip321Error("memo is not valid base64url") from e
    if len(raw) > MAX_MEMO_BYTES:
        raise Zip321Error("memo is longer than 512 bytes")
    return raw.rstrip(b"\x00").decode("utf-8", errors="replace")


def check_address_chars(address: str) -> None:
    """Reject addresses with impossible characters or length.

    Bech32 types (u1, utest1, zs1, ztestsapling1): lowercase, data part only
    from the bech32 alphabet. Transparent (t1, t3, tm, t2): base58, 34-36 chars.
    The checksum itself is NOT verified.
    """
    if is_transparent(address):
        if not 34 <= len(address) <= 36 or not set(address) <= _BASE58_CHARS:
            raise Zip321Error("transparent address has wrong length or characters")
        return
    hrp, sep, data = address.rpartition("1")
    if not sep or hrp not in _BECH32_HRPS:
        raise Zip321Error("address has an unknown prefix")
    if address != address.lower():
        raise Zip321Error("address must be lowercase")
    if len(data) < 20 or not set(data) <= _BECH32_CHARS:
        raise Zip321Error("address contains characters that cannot be in an address")


def _check_payment(p: Payment) -> None:
    if detect_network(p.address) is None:
        raise Zip321Error(
            f"unknown address format {p.address[:12]!r}... "
            "(expected u1/zs1/t1/t3 or testnet utest1/ztestsapling1/tm)"
        )
    check_address_chars(p.address)
    if p.memo is not None and is_transparent(p.address):
        raise Zip321Error("memo is not allowed with a transparent address")


def build_uri(payments: list[Payment]) -> str:
    """Build a zcash: URI. One payment -> short form, several -> indexed."""
    if not payments:
        raise Zip321Error("no payments given")
    nets = set()
    for p in payments:
        _check_payment(p)
        nets.add(detect_network(p.address))
    if len(nets) > 1:
        raise Zip321Error("mixed mainnet and testnet addresses in one request")

    def params(p: Payment, idx: str) -> list[str]:
        out = []
        if p.amount is not None:
            out.append(f"amount{idx}={validate_amount(p.amount)}")
        if p.memo is not None:
            out.append(f"memo{idx}={encode_memo(p.memo)}")
        if p.label:
            out.append(f"label{idx}={quote(p.label, safe='')}")
        if p.message:
            out.append(f"message{idx}={quote(p.message, safe='')}")
        return out

    if len(payments) == 1:
        p = payments[0]
        q = params(p, "")
        return f"zcash:{p.address}" + ("?" + "&".join(q) if q else "")

    parts = []
    for i, p in enumerate(payments, start=1):
        parts.append(f"address.{i}={p.address}")
        parts.extend(params(p, f".{i}"))
    return "zcash:?" + "&".join(parts)


def parse_uri(uri: str) -> list[Payment]:
    """Parse and validate a zcash: URI. Raises Zip321Error if invalid."""
    if not uri.startswith("zcash:"):
        raise Zip321Error("must start with 'zcash:'")
    rest = uri[len("zcash:"):]
    if rest.startswith("//"):
        raise Zip321Error("'//' is not allowed after 'zcash:'")
    path, _, query = rest.partition("?")

    items: list[tuple[str, str]] = []
    if path:
        items.append(("address", path))
    if query:
        for pair in query.split("&"):
            key, sep, value = pair.partition("=")
            if not sep:
                raise Zip321Error(f"parameter without value: {pair!r}")
            items.append((key, value))

    by_index: dict[str, dict[str, str]] = {}
    seen = set()
    key_re = re.compile(r"^([a-z][a-z0-9+\-]*)(?:\.([1-9][0-9]{0,3}))?$")
    for key, value in items:
        m = key_re.match(key)
        if not m:
            raise Zip321Error(f"bad parameter name {key!r} (leading zero in index?)")
        name, idx = m.group(1), m.group(2) or ""
        if (name, idx) in seen:
            raise Zip321Error(f"duplicate parameter {key!r}")
        seen.add((name, idx))
        if name.startswith("req-"):
            raise Zip321Error(f"unsupported required parameter {name!r}")
        by_index.setdefault(idx, {})[name] = value

    if "" in by_index and "1" in by_index:
        raise Zip321Error("mixing non-indexed and indexed parameters is ambiguous")

    payments = []
    for idx in sorted(by_index, key=lambda s: int(s) if s else 0):
        d = by_index[idx]
        if "address" not in d:
            raise Zip321Error(f"payment {idx or '0'} has no address")
        p = Payment(address=d["address"])
        if "amount" in d:
            p.amount = validate_amount(d["amount"])
        if "memo" in d:
            p.memo = decode_memo(d["memo"])
        if "label" in d:
            p.label = unquote(d["label"])
        if "message" in d:
            p.message = unquote(d["message"])
        _check_payment(p)
        payments.append(p)
    return payments


def make_qr(uri: str, path: str, scale: int = 8) -> None:
    """Save a QR code (.svg or .png). Needs `pip install segno`."""
    try:
        import segno
    except ImportError as e:
        raise Zip321Error("QR needs segno: pip install segno") from e
    segno.make(uri, error="m").save(path, scale=scale, border=2)


# ---------------------------------------------------------------------------
# Checksum verification (soft check: used for warnings, never blocks a link)
# ---------------------------------------------------------------------------
_BECH32_ALPHABET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
_BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
_BECH32_CONST = 1
_BECH32M_CONST = 0x2BC830A3
_T_ADDR_PREFIX = {"t1": b"\x1c\xb8", "t3": b"\x1c\xbd", "tm": b"\x1d\x25", "t2": b"\x1c\xba"}


def _bech32_polymod(values: list[int]) -> int:
    gen = (0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3)
    chk = 1
    for v in values:
        top = chk >> 25
        chk = (chk & 0x1FFFFFF) << 5 ^ v
        for i in range(5):
            chk ^= gen[i] if (top >> i) & 1 else 0
    return chk


def bech32_verify(s: str, const: int) -> bool:
    """True if `s` is a valid bech32 (const=1) or bech32m string. No length limit."""
    if s != s.lower() and s != s.upper():
        return False
    s = s.lower()
    hrp, sep, data = s.rpartition("1")
    if not sep or not hrp or len(data) < 6:
        return False
    try:
        values = [_BECH32_ALPHABET.index(c) for c in data]
    except ValueError:
        return False
    hrp_exp = [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]
    return _bech32_polymod(hrp_exp + values) == const


def base58check_decode(s: str) -> bytes | None:
    """Return the payload (without the 4 checksum bytes) or None if invalid."""
    import hashlib

    n = 0
    for c in s:
        i = _BASE58_ALPHABET.find(c)
        if i < 0:
            return None
        n = n * 58 + i
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big")
    raw = b"\x00" * (len(s) - len(s.lstrip("1"))) + raw
    if len(raw) < 5:
        return None
    payload, check = raw[:-4], raw[-4:]
    if hashlib.sha256(hashlib.sha256(payload).digest()).digest()[:4] != check:
        return None
    return payload


def verify_checksum(address: str) -> bool | None:
    """True/False if the address checksum is right/wrong, None if type unknown."""
    if is_transparent(address):
        payload = base58check_decode(address)
        if payload is None or len(payload) != 22:
            return False
        return payload[:2] == _T_ADDR_PREFIX[address[:2]]
    if address.startswith(("u1", "utest1")):
        return bech32_verify(address, _BECH32M_CONST)
    if address.startswith(("zs1", "ztestsapling1")):
        return bech32_verify(address, _BECH32_CONST)
    return None


def make_demo_address() -> str:
    """A syntactically valid testnet unified-looking address for demos.

    It has a correct Bech32m checksum but is NOT a real wallet address: nobody
    holds its keys. Never send funds to it.
    """
    hrp = "utest"
    data = [(i * 7 + 3) % 32 for i in range(100)]
    exp = [ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp]
    mod = _bech32_polymod(exp + data + [0] * 6) ^ _BECH32M_CONST
    check = [(mod >> 5 * (5 - i)) & 31 for i in range(6)]
    return hrp + "1" + "".join(_BECH32_ALPHABET[d] for d in data + check)
