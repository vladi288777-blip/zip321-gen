/* zip321.js - ZIP 321 payment links for Zcash, in plain JavaScript (no dependencies).
 * Same rules as zip321.py in this repository; docs/parity checks compare the two.
 * Spec: https://zips.z.cash/zip-0321
 * Works in a browser (window.Zip321) and in Node (require("./zip321.js")).
 */
(function (root) {
  "use strict";

  const MAX_MEMO_BYTES = 512;
  const MAX_ZEC_INT = 21000000n;
  const ADDR_PREFIXES = {
    mainnet: ["u1", "zs1", "t1", "t3"],
    testnet: ["utest1", "ztestsapling1", "tm", "t2"],
  };
  const AMOUNT_RE = /^[0-9]+(\.[0-9]{1,8})?$/; // rejects "50." and ".5"
  const BECH32_ALPHABET = "qpzry9x8gf2tvdw0s3jn54khce6mua7l";
  const BASE58_ALPHABET = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
  const BECH32_HRPS = ["utest", "ztestsapling", "u", "zs"];
  const BECH32_CONST = 1;
  const BECH32M_CONST = 0x2bc830a3;
  const T_ADDR_PREFIX = { t1: [0x1c, 0xb8], t3: [0x1c, 0xbd], tm: [0x1d, 0x25], t2: [0x1c, 0xba] };

  class Zip321Error extends Error {
    constructor(message) { super(message); this.name = "Zip321Error"; }
  }

  const startsWithAny = (s, list) => list.some((p) => s.startsWith(p));
  const len = (s) => Array.from(s).length;

  function detectNetwork(address) {
    for (const net of ["testnet", "mainnet"]) {
      if (startsWithAny(address, ADDR_PREFIXES[net])) return net;
    }
    return null;
  }

  function isTransparent(address) { return startsWithAny(address, ["t1", "t3", "tm", "t2"]); }

  function validateAmount(amount) {
    amount = amount.trim();
    if (!AMOUNT_RE.test(amount)) {
      throw new Zip321Error(`bad amount '${amount}': use a dot, up to 8 decimals, no '50.' or '.5'`);
    }
    const [i, f = ""] = amount.split(".");
    const ip = BigInt(i);
    if (ip > MAX_ZEC_INT || (ip === MAX_ZEC_INT && /[1-9]/.test(f))) {
      throw new Zip321Error("amount is above 21,000,000 ZEC");
    }
    return amount;
  }

  function utf8(text) { return new TextEncoder().encode(text); }

  function encodeMemo(text) {
    const raw = utf8(text);
    if (raw.length > MAX_MEMO_BYTES) throw new Zip321Error(`memo is ${raw.length} bytes, max ${MAX_MEMO_BYTES}`);
    let bin = "";
    for (const b of raw) bin += String.fromCharCode(b);
    return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }

  function checkAddressChars(address) {
    if (isTransparent(address)) {
      const n = len(address);
      if (n < 34 || n > 36 || !Array.from(address).every((c) => BASE58_ALPHABET.includes(c))) {
        throw new Zip321Error("transparent address has wrong length or characters");
      }
      return;
    }
    const cut = address.lastIndexOf("1");
    const hrp = cut < 0 ? "" : address.slice(0, cut);
    const data = cut < 0 ? "" : address.slice(cut + 1);
    if (cut < 0 || !BECH32_HRPS.includes(hrp)) throw new Zip321Error("address has an unknown prefix");
    if (address !== address.toLowerCase()) throw new Zip321Error("address must be lowercase");
    if (len(data) < 20 || !Array.from(data).every((c) => BECH32_ALPHABET.includes(c))) {
      throw new Zip321Error("address contains characters that cannot be in an address");
    }
  }

  function checkPayment(p) {
    if (detectNetwork(p.address) === null) {
      throw new Zip321Error(
        `unknown address format '${Array.from(p.address).slice(0, 12).join("")}'... ` +
        "(expected u1/zs1/t1/t3 or testnet utest1/ztestsapling1/tm)");
    }
    checkAddressChars(p.address);
    if (p.memo != null && isTransparent(p.address)) {
      throw new Zip321Error("memo is not allowed with a transparent address");
    }
  }

  // Python quote(s, safe=''): everything except A-Z a-z 0-9 _ . - ~ is percent-encoded.
  function quote(s) {
    return encodeURIComponent(s).replace(/[!'()*]/g, (c) => "%" + c.charCodeAt(0).toString(16).toUpperCase());
  }

  /** payments: array of {address, amount?, memo?, label?, message?} -> "zcash:..." */
  function buildUri(payments) {
    if (!payments || payments.length === 0) throw new Zip321Error("no payments given");
    const nets = new Set();
    for (const p of payments) { checkPayment(p); nets.add(detectNetwork(p.address)); }
    if (nets.size > 1) throw new Zip321Error("mixed mainnet and testnet addresses in one request");

    const params = (p, idx) => {
      const out = [];
      if (p.amount != null) out.push(`amount${idx}=${validateAmount(p.amount)}`);
      if (p.memo != null) out.push(`memo${idx}=${encodeMemo(p.memo)}`);
      if (p.label) out.push(`label${idx}=${quote(p.label)}`);
      if (p.message) out.push(`message${idx}=${quote(p.message)}`);
      return out;
    };
    if (payments.length === 1) {
      const p = payments[0];
      const q = params(p, "");
      return `zcash:${p.address}` + (q.length ? "?" + q.join("&") : "");
    }
    const parts = [];
    payments.forEach((p, k) => { parts.push(`address.${k + 1}=${p.address}`); parts.push(...params(p, `.${k + 1}`)); });
    return "zcash:?" + parts.join("&");
  }

  // ---- checksums (soft check: used for warnings, never blocks a link) ----
  function polymod(values) {
    const gen = [0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3];
    let chk = 1;
    for (const v of values) {
      const top = chk >>> 25;
      chk = (((chk & 0x1ffffff) << 5) ^ v) >>> 0;
      for (let i = 0; i < 5; i++) if ((top >>> i) & 1) chk = (chk ^ gen[i]) >>> 0;
    }
    return chk;
  }
  const hrpExpand = (hrp) => [...hrp].map((c) => c.charCodeAt(0) >> 5).concat([0], [...hrp].map((c) => c.charCodeAt(0) & 31));

  function bech32Verify(s, cnst) {
    if (s !== s.toLowerCase() && s !== s.toUpperCase()) return false;
    s = s.toLowerCase();
    const cut = s.lastIndexOf("1");
    if (cut <= 0) return false; // no separator or empty hrp
    const hrp = s.slice(0, cut), data = s.slice(cut + 1);
    if (data.length < 6) return false;
    const values = [];
    for (const c of data) { const i = BECH32_ALPHABET.indexOf(c); if (i < 0) return false; values.push(i); }
    return polymod(hrpExpand(hrp).concat(values)) === cnst;
  }

  function sha256(bytes) {
    const K = new Uint32Array([
      0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
      0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
      0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
      0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2]);
    const h = new Uint32Array([0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19]);
    const n = bytes.length, total = (((n + 9 + 63) >> 6) << 6);
    const buf = new Uint8Array(total); buf.set(bytes); buf[n] = 0x80;
    const dv = new DataView(buf.buffer);
    dv.setUint32(total - 8, Math.floor((n * 8) / 4294967296)); dv.setUint32(total - 4, (n * 8) >>> 0);
    const w = new Uint32Array(64), rotr = (x, r) => (x >>> r) | (x << (32 - r));
    for (let off = 0; off < total; off += 64) {
      for (let i = 0; i < 16; i++) w[i] = dv.getUint32(off + i * 4);
      for (let i = 16; i < 64; i++) {
        const s0 = rotr(w[i-15], 7) ^ rotr(w[i-15], 18) ^ (w[i-15] >>> 3);
        const s1 = rotr(w[i-2], 17) ^ rotr(w[i-2], 19) ^ (w[i-2] >>> 10);
        w[i] = (w[i-16] + s0 + w[i-7] + s1) >>> 0;
      }
      let [a, b, c, d, e, f, g, hh] = h;
      for (let i = 0; i < 64; i++) {
        const t1 = (hh + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + w[i]) >>> 0;
        const t2 = ((rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) >>> 0;
        hh = g; g = f; f = e; e = (d + t1) >>> 0; d = c; c = b; b = a; a = (t1 + t2) >>> 0;
      }
      h[0] += a; h[1] += b; h[2] += c; h[3] += d; h[4] += e; h[5] += f; h[6] += g; h[7] += hh;
    }
    const out = new Uint8Array(32), odv = new DataView(out.buffer);
    h.forEach((x, i) => odv.setUint32(i * 4, x));
    return out;
  }

  /** Payload (without the 4 checksum bytes) as an array of numbers, or null if invalid. */
  function base58checkDecode(s) {
    let n = 0n;
    for (const c of s) {
      const i = BASE58_ALPHABET.indexOf(c);
      if (i < 0) return null;
      n = n * 58n + BigInt(i);
    }
    let hex = n.toString(16); if (hex.length % 2) hex = "0" + hex;
    let body = n === 0n ? [] : hex.match(/../g).map((x) => parseInt(x, 16));
    const zeros = s.length - s.replace(/^1+/, "").length;
    const raw = new Array(zeros).fill(0).concat(body);
    if (raw.length < 5) return null;
    const payload = raw.slice(0, -4), check = raw.slice(-4);
    const h = sha256(sha256(Uint8Array.from(payload)));
    for (let i = 0; i < 4; i++) if (h[i] !== check[i]) return null;
    return payload;
  }

  /** true / false if the address checksum is right / wrong, null if the type is unknown. */
  function verifyChecksum(address) {
    if (isTransparent(address)) {
      const payload = base58checkDecode(address);
      if (payload === null || payload.length !== 22) return false;
      const want = T_ADDR_PREFIX[address.slice(0, 2)];
      return payload[0] === want[0] && payload[1] === want[1];
    }
    if (startsWithAny(address, ["u1", "utest1"])) return bech32Verify(address, BECH32M_CONST);
    if (startsWithAny(address, ["zs1", "ztestsapling1"])) return bech32Verify(address, BECH32_CONST);
    return null;
  }

  /** A checksum-valid but fake testnet address for demos. Nobody holds its keys. */
  function makeDemoAddress() {
    const hrp = "utest";
    const data = Array.from({ length: 100 }, (_, i) => (i * 7 + 3) % 32);
    const mod = (polymod(hrpExpand(hrp).concat(data, [0, 0, 0, 0, 0, 0])) ^ BECH32M_CONST) >>> 0;
    const check = Array.from({ length: 6 }, (_, i) => (mod >>> (5 * (5 - i))) & 31);
    return hrp + "1" + data.concat(check).map((d) => BECH32_ALPHABET[d]).join("");
  }

  /** Everything the pages show about one payment. Throws Zip321Error on invalid input. */
  function describe(p) {
    const uri = buildUri([{
      address: p.address || "", amount: p.amount || null, memo: p.memo || null,
      label: p.label || null, message: p.message || null,
    }]);
    const addr = p.address;
    const kind = isTransparent(addr) ? "transparent" : startsWithAny(addr, ["u1", "utest1"]) ? "unified" : "sapling";
    return {
      uri, address: addr, amount: p.amount || null, label: p.label || null, message: p.message || null,
      memo: !!p.memo, network: detectNetwork(addr), kind, checksum: verifyChecksum(addr), public: kind === "transparent",
    };
  }

  /** QR code as an SVG string (needs qrcode.js loaded first). */
  function qrSvg(text) {
    const make = root.qrcode || (typeof require === "function" ? require("./qrcode.js") : null);
    if (!make) throw new Zip321Error("QR library is not loaded");
    const q = make(0, "M"); q.addData(text); q.make();
    return q.createSvgTag({ cellSize: 4, margin: 4, scalable: true }).replace("<svg ", '<svg shape-rendering="crispEdges" ');
  }

  const api = { Zip321Error, detectNetwork, isTransparent, validateAmount, encodeMemo, checkAddressChars,
    buildUri, verifyChecksum, bech32Verify, base58checkDecode, sha256, makeDemoAddress, describe, qrSvg };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.Zip321 = api;
})(typeof window !== "undefined" ? window : globalThis);
