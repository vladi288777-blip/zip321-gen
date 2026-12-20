#!/usr/bin/env python3
"""zip321 CLI: build or check Zcash payment links (ZIP 321).

Examples:
  python3 cli.py build ADDRESS --amount 0.125 --memo "order 42" --qr pay.svg
  python3 cli.py check "zcash:ADDRESS?amount=1"
"""
import argparse
import sys

import zip321


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="make a zcash: link")
    b.add_argument("address")
    b.add_argument("--amount", help="ZEC, e.g. 0.125")
    b.add_argument("--memo", help="text memo (shielded addresses only)")
    b.add_argument("--label")
    b.add_argument("--message")
    b.add_argument("--qr", metavar="FILE", help="save QR as .svg or .png (needs segno)")

    c = sub.add_parser("check", help="validate and decode a zcash: link")
    c.add_argument("uri")

    args = ap.parse_args()
    try:
        if args.cmd == "build":
            p = zip321.Payment(args.address, args.amount, args.memo, args.label, args.message)
            uri = zip321.build_uri([p])
            if zip321.verify_checksum(args.address) is False:
                print("WARNING: address checksum does not match - check the address", file=sys.stderr)
            print(uri)
            if args.qr:
                zip321.make_qr(uri, args.qr)
                print(f"QR saved: {args.qr}", file=sys.stderr)
        else:
            for i, p in enumerate(zip321.parse_uri(args.uri), 1):
                net = zip321.detect_network(p.address)
                print(f"#{i} [{net}] {p.address}")
                if zip321.verify_checksum(p.address) is False:
                    print("   WARNING: address checksum does not match", file=sys.stderr)
                for k in ("amount", "memo", "label", "message"):
                    v = getattr(p, k)
                    if v is not None:
                        print(f"   {k}: {v}")
            print("OK: valid ZIP 321 link")
    except zip321.Zip321Error as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
