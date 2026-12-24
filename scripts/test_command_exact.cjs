const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const crypto = require("node:crypto");

const root = path.resolve(__dirname, "..");
const html = fs.readFileSync(path.join(root, "index.html"), "utf8");
const js = fs.readFileSync(path.join(root, "wizard.js"), "utf8");
const start = js.indexOf("\nvar CMD=");
assert(start >= 0, "one shared installer command");
const end = js.indexOf(",wl=null", start);
assert(end > start);
const cmd = JSON.parse(js.slice(start + "\nvar CMD=".length, end));
const raw = cmd + "\n";
assert.equal(Buffer.byteLength(raw), 847);
assert.equal(crypto.createHash("sha256").update(raw).digest("hex"),
  "37864acd715e5c9ed36b57d7e03597441da72491af7af9bf6f38b2d4aa830b82");
assert(!/[\r\n]/.test(cmd), "one physical line");
if (process.env.MIRSA_COMMAND_FILE) {
  assert.equal(fs.readFileSync(process.env.MIRSA_COMMAND_FILE, "utf8"), raw);
}
const escape = s => s.replace(/&/g, "&amp;").replace(/"/g, "&quot;")
  .replace(/'/g, "&#x27;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
assert(html.includes('<code dir="ltr">' + escape(cmd) + "</code>"));
assert(html.includes('data-copy="' + escape(cmd) + '"'));
const ctx = vm.createContext({document: {documentElement: {lang: "ar"}}});
vm.runInContext(js.slice(js.indexOf("{") + 1, js.indexOf("\nvar CMD=")), ctx);
for (const lang of ["ar", "en", "de", "kmr", "ckb"]) {
  assert.equal(ctx.P[lang][1].filter(step => step[1] === "cmd").length, 1, lang);
}
assert(js.includes('class="mw-cmd" dir="ltr">\'+CMD+\'</code>'));
assert(js.includes("var c=cp.previousElementSibling.textContent"));
for (const source of [html, js]) {
  assert(!source.includes("03aed15043c5e74337415a3f384bfec738da6def42dbfec358c6d60c7b763e08"));
  assert(!source.includes("m69-61633da037a7fca7b3993123a1b1dd57/m69-entry.py"));
}
console.log("Exact command pin, HTML code/copy, all five command steps and shared copy binding PASS");
