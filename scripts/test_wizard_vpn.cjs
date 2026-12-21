const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const path = require("node:path");
const source = fs.readFileSync(path.join(__dirname, "../wizard.js"), "utf8");
const ctx = vm.createContext({document:{documentElement:{lang:"ar"}}});
vm.runInContext(source.slice(source.indexOf("{")+1, source.indexOf("\nvar CMD=")), ctx);
for (const lang of ["ar","en","de","kmr","ckb"]) {
  ctx.wl = lang;
  const html = vm.runInContext("appCards()", ctx);
  assert.equal((html.match(/class="mw-app"/g)||[]).length, 3, lang);
  assert(html.includes("id6744321968"), lang);
  assert(html.includes("id6755608044"), lang);
  assert(html.includes("id1543537943"), lang);
  assert(html.includes("clashmi://install-config?url=https%3A%2F%2Fmirsa-app.mooo.com%2Floopback.yaml&amp;name=Mirsa&amp;overwrite=false"),lang);
  assert(html.includes(ctx.CI[lang]),lang);
  assert(html.includes(ctx.CT[lang]),lang);
  assert(!html.includes("undefined"),lang);
  assert(ctx.D[lang].m[1].d.includes("Clash Mi"));
  assert.equal(ctx.P[lang][1][0][0],ctx.AI[lang]);
  assert.equal(ctx.P[lang][1][1][0],ctx.VN[lang]);
  assert.equal(ctx.P[lang][1].length,6);
  console.log(lang + " third card, import link, translated copy and 7-step flow PASS");
}
assert(source.includes("3b4cf89ce17849cb36fbc283c35ac4faeaee39fbbc5cfe016323decdecec491f"));
