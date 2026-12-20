# zip321-gen

Small tool for making and checking Zcash payment links ([ZIP 321](https://zips.z.cash/zip-0321)) and their QR codes. Built for Zcash Build Weekend (Developer Tools & Infrastructure).

Status: working prototype. Library, CLI and a local web page (dark/gold theme) work. The QR code was decoded back to the exact link in a headless browser, but it has not been scanned by a real wallet yet.

## What it does

- `build`: makes a `zcash:` link from an address, amount, memo, label and message, and can save a QR code (.svg or .png).
- `check`: validates a `zcash:` link against the ZIP 321 rules and shows what is inside.
- Supports several payments in one link (indexed form, `address.1`, `amount.1`, ...) in the library.

## Web page

```bash
pip install segno   # for the QR code
python3 app.py      # then open http://127.0.0.1:8321
```

Fill in the address and amount: the link and QR update as you type. The page shows the network (testnet/mainnet), the address type, whether the address checksum matches, and has Copy, Download QR (.svg) and Open in wallet buttons. "Демо-данные" fills in a demo address that is NOT a real wallet. It listens on localhost only and sends nothing to the internet.

## Use (command line)

No install needed for links. For QR codes: `pip install segno`.

```bash
python3 cli.py build ADDRESS --amount 0.125 --memo "order 42" --label "Cafe" --qr pay.svg
python3 cli.py check "zcash:ADDRESS?amount=1"
python3 -m unittest
```

## Checks it makes

- Amount: dot only, up to 8 decimals, at most 21,000,000 ZEC, no `50.` or `.5`.
- Memo: UTF-8, at most 512 bytes, base64url without `=` padding, not allowed with transparent addresses.
- Label and message are percent-encoded.
- Rejects `zcash://`, duplicate parameters, index with a leading zero, unknown `req-` parameters, mixed mainnet/testnet addresses.

## Limits

- Addresses are checked by prefix, allowed characters and length (`u1`, `zs1`, `t1`, `t3`, `utest1`, `ztestsapling1`, `tm`, `t2`). The checksum (Bech32/Bech32m, base58check) is also checked, but only as a warning: a mismatch is shown but does not block the link. The Unified-address checksum code is tested against standard Bech32/Bech32m vectors and generated addresses, not yet against a real wallet address.
- Only the checksum is checked, not whether the address really exists or belongs to anyone.
- Sprout addresses and custom assets (`req-asset`) are not supported.
- Use testnet (TAZ) for experiments.
