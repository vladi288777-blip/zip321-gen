// Reads JSON cases on stdin, prints JSON results on stdout. Used by test_parity.py.
const z = require("./docs/zip321.js");
const cases = JSON.parse(require("fs").readFileSync(0, "utf8"));
const out = cases.map((c) => {
  const r = {};
  try { r.uri = z.buildUri([c]); } catch (e) { r.uri = "ERR:" + e.message; }
  r.checksum = z.verifyChecksum(c.address);
  try { const d = z.describe(c); r.d = { network: d.network, kind: d.kind, public: d.public, memo: d.memo }; }
  catch (e) { r.d = "ERR:" + e.message; }
  return r;
});
process.stdout.write(JSON.stringify(out));
