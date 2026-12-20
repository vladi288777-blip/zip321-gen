# zip321-gen

Tool and library for making and checking Zcash payment links ([ZIP 321](https://zips.z.cash/zip-0321)) and their QR codes. Built for Zcash Build Weekend, category Developer Tools & Infrastructure.

It is a standalone tool. It is not part of any wallet or of the Zcash website. Any wallet that supports ZIP 321 opens its links.

## Try it (no install, no terminal)

- **Web page:** open `docs/index.html` in a browser (double click). Or use the GitHub Pages version: https://vladi288777-blip.github.io/zip321-gen/ (works once Pages is enabled for the `docs/` folder of this repo).
- **Demo shop:** `docs/shop.html` ("Nur Cafe"). Pick items, the page builds a payment link and a QR code for that exact order. This is the example of how a shop plugs the library in.
- Russian and English, switch in the top right corner.

Everything is computed in your browser. The pages have no server and send nothing anywhere.

## Use it in your own page

```html
<script src="qrcode.js"></script>
<script src="zip321.js"></script>
<script>
  const d = Zip321.describe({address: "u1…", amount: "0.0065", memo: "order 1042",
                             label: "Nur Cafe", message: "Order #1042"});
  payButton.href = d.uri;                 // opens the wallet on a phone
  qrBox.innerHTML = Zip321.qrSvg(d.uri);  // QR code for another device
</script>
```

`describe` also returns the network, the address type and whether the address checksum is valid. It throws `Zip321.Zip321Error` for invalid input. `docs/zip321.js` also works in Node (`require("./docs/zip321.js")`).

## Python version

Same rules in Python: library `zip321.py`, command line `cli.py`, and a small local web server `app.py`.

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install segno        # only needed for QR codes in Python
python3 app.py           # open http://127.0.0.1:8321
python3 cli.py build ADDRESS --amount 0.125 --memo "order 42" --label "Cafe" --qr pay.svg
python3 cli.py check "zcash:ADDRESS?amount=1"
python3 -m unittest
```

## What was checked

- 26 tests pass. They cover links, checksums, privacy and security claims, and that the pages in `docs/` have no network code.
- The JavaScript and Python versions give the same answer on 2112 generated cases (valid and invalid addresses, amounts, memos, labels, Unicode, one-character mutations). This test found and fixed a real bug in the Python version: it accepted non-ASCII digits in amounts. It needs `node`; without it the test is skipped.
- The QR code of both pages was decoded back to the exact link in a headless browser.
- A link for a real mainnet Unified address, pasted into the Zkool wallet (Linux Flatpak, send screen), filled in the address and the amount correctly. Nothing was sent.
- The address checksum code was checked on real Unified, Sapling and Transparent mainnet addresses from Zkool.

**Not checked yet:** scanning the QR with a phone camera and opening the link on a phone, Sapling and transparent links in a wallet, `label`/`message`/`memo` in a wallet, other amounts (for example 8 decimals), and testnet with a real wallet. The demo shop cannot confirm that a payment arrived: it does not read the blockchain.

## Where it fits

ZIP 321 is built around two sides: a merchant generates the payment request and a wallet consumes it. Wallets already read these links, so this tool is for the merchant side.

- **Good fit:** donation pages, small shops, event tickets and similar pages where a link and QR code with a preset address, amount and memo are enough. `docs/shop.html` shows this with a demo cafe.
- **Not a replacement for a payment processor.** Services such as the BTCPay Server Zcash plugin or CipherPay also notice that a payment arrived and update the order. This tool only builds the link. A shop that needs automatic order confirmation should use such a service, and can use this library for the link part.
- **Not integrated into any wallet or plugin.** `docs/shop.html` is an example inside this repository, not a connection to a real shop or wallet.
- Unified addresses are supported, as well as Sapling and transparent ones.

## What it does

- Builds a `zcash:` link from an address, amount, memo, label and message, and draws a QR code.
- Checks a `zcash:` link against the ZIP 321 rules (Python `check`).
- Shows the network (testnet/mainnet), the address type and whether the address checksum matches.
- Supports several payments in one link (indexed form, `address.1`, `amount.1`, ...) in the libraries.

## Checks it makes

- Amount: ASCII digits and a dot, up to 8 decimals, at most 21,000,000 ZEC, no `50.` or `.5`.
- Memo: UTF-8, at most 512 bytes, base64url without `=` padding, not allowed with transparent addresses.
- Label and message are percent-encoded.
- Rejects `zcash://`, duplicate parameters, index with a leading zero, unknown `req-` parameters, mixed mainnet/testnet addresses.
- Addresses: prefix, allowed characters and length (`u1`, `zs1`, `t1`, `t3`, `utest1`, `ztestsapling1`, `tm`, `t2`), then the checksum (Bech32/Bech32m, base58check). The checksum is a warning only: a mismatch is shown but does not block the link.

## Privacy and security

What the tool does with your data:
- The pages in `docs/` have no server code, no analytics, no account, and load no external scripts, fonts or images. They never call the network after loading, and they cannot send funds. (Tests: no network code and no external resources in `docs/`. Headless browser run: zero external requests.)
- The Python server listens on `127.0.0.1` only and refuses requests whose `Host` header is not `127.0.0.1` or `localhost` (protection against DNS rebinding). (Tests: localhost bind, foreign Host gets 403.)
- It never asks for a seed phrase, viewing key or private key. It only builds a text link.

Risks that remain, and what to know:
- A payment link is plain text. The memo is only base64url-encoded, **not encrypted**: anyone who sees the link or the QR code can read the address, amount, label, message and memo. A shielded address encrypts the memo only after the payment is sent on-chain.
- A transparent address (`t1`, `t3`, `tm`) is public on the blockchain. The pages show a warning badge for it, and memo is refused for it.
- The checksum only catches typos. It does not prove the address belongs to the person you think. Check the address through another channel before paying a large amount.
- A Unified address can contain a transparent receiver. The tool does not look inside it, so it makes no claim about which receiver a wallet will use.
- A shop that uses this must still detect incoming payments by itself (for example with a wallet or a payment service). Never put a seed phrase or a spending key into a web page.
- The Python server is a local development tool, not a hardened public web service: do not expose it to the internet.

## Limits

- Only the checksum is checked, not whether the address really exists or belongs to anyone.
- Sprout addresses, custom assets (`req-asset`) and other address types (for example `tu1` post-quantum addresses) are not supported.
- Use testnet (TAZ) for experiments. The demo address in the pages is generated: it has a valid checksum but nobody holds its keys, never send money to it.
