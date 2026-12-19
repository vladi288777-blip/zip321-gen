# zip321-gen

Small tool for making and checking Zcash payment links ([ZIP 321](https://zips.z.cash/zip-0321)) and their QR codes. Built for Zcash Build Weekend (Developer Tools & Infrastructure).

Status: early draft. The library, CLI and a local web page work. Not yet checked with a real wallet.

## What it does

- `build`: makes a `zcash:` link from an address, amount, memo, label and message, and can save a QR code (.svg or .png).
- `check`: validates a `zcash:` link against the ZIP 321 rules and shows what is inside.
- Supports several payments in one link (indexed form, `address.1`, `amount.1`, ...) in the library.

## Web page

```bash
pip install segno   # for the QR code
python3 app.py      # then open http://127.0.0.1:8321
```

Fill in the address and amount: the link and QR update as you type. It listens on localhost only and sends nothing to the internet.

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

- Addresses are checked by prefix, allowed characters and length (`u1`, `zs1`, `t1`, `t3`, `utest1`, `ztestsapling1`, `tm`, `t2`). The checksum is not verified, so a mistyped address made of valid characters can pass. Wallets do verify it.
- Sprout addresses and custom assets (`req-asset`) are not supported.
- Use testnet (TAZ) for experiments.
