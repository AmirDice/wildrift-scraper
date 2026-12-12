/** Run by scripts.audit_combat_usage against the production TypeScript modules. */
const fs = require("node:fs");
const Module = require("node:module");
const path = require("node:path");
const ts = require(process.argv[2]);

const root = path.join(__dirname, "..");
const resolveModule = Module._resolveFilename;
Module._resolveFilename = function (request, ...rest) {
  const resolved = request.startsWith("@/") ? path.join(root, "src", request.slice(2)) : request;
  return resolveModule.call(this, resolved, ...rest);
};
require.extensions[".ts"] = (mod, file) => {
  const options = { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020, esModuleInterop: true };
  mod._compile(ts.transpileModule(fs.readFileSync(file, "utf8"), { compilerOptions: options }).outputText, file);
};
const { championTarget, kitSustain, resolveStats, rotationDetail } = require("../src/lib/engine.ts");
const { hweiTimeline } = require("../src/lib/hwei.ts");
const data = require("../src/data/engine.json");
const request = JSON.parse(fs.readFileSync(0, "utf8"));
const windows = [0.25, 0.6, 1.5, 4, 8, 24];

function attack(result) {
  const casts = Object.fromEntries(Object.entries(result.casts).map(([slot, cast]) => [slot, cast.casts]));
  return [result.damage, result.autos, result.byType, result.bySlot, casts];
}

function snapshot(name, slot, choice) {
  const output = {};
  function record(key, value) {
    (output[key] ??= []).push(value);
  }
  for (const { level, items, target } of request.scenarios) {
    const stats = resolveStats(name, level, items, []);
    if (!stats) throw new Error(`${name} did not resolve`);
    const clock = { ...stats, fightClock: true };
    if (choice && choice !== "R") clock.hweiChoices = { [slot]: choice };
    record("stats", request.stats.map(key => stats[key]));
    for (const seconds of windows) {
      record("default rotation", attack(rotationDetail(name, clock, target, seconds, level)));
    }
    if (["1", "2", "3", "4"].includes(slot) && name !== "Hwei") {
      const force = { ...clock, comboOverride: [slot, "auto", slot, "auto", slot] };
      for (const seconds of [0.6, 1.5, 8, 24]) {
        record("forced opener", attack(rotationDetail(name, force, target, seconds, level)));
      }
    }
    record("duel opponent", championTarget(name, level, items));
    const ref = rotationDetail(name, clock, target, 8, level);
    for (const who of ["self", "ally"]) {
      for (const kind of ["heal", "shield"]) {
        record(`${who} ${kind} helper`, kitSustain(name, clock, level, 8, who, ref.bySlot, target, kind));
      }
    }
    if (name === "Hwei") {
      const { events, ...result } = hweiTimeline(data.formulas[name].hwei, clock, target, 8, level);
      record("Hwei timeline", result);
    }
  }
  return Object.fromEntries(Object.entries(output).map(([key, value]) => [
    key, JSON.stringify(value, (_field, n) => typeof n === "number" && Number.isFinite(n)
      ? Math.round(n * 1e7) / 1e7 : n),
  ]));
}

const baseline = new Map();
const results = request.cases.map((entry, index) => {
  const { champion, slot, path: fields, scope, choice, value } = entry;
  if (index % (request.progressEvery ?? 250) === 0) {
    console.error(`Browser probe ${index + 1}/${request.cases.length} (${champion}, case ${entry.id})`);
  }
  try {
    const key = JSON.stringify([champion, slot, choice]);
    if (!baseline.has(key)) baseline.set(key, snapshot(champion, slot, choice));
    let node = data[scope][champion];
    for (const parent of fields.slice(0, -1)) node = node[parent];
    const field = fields.at(-1);
    const original = node[field];
    node[field] = value;
    try {
      const changed = snapshot(champion, slot, choice);
      return { changed: Object.keys(changed).filter(output => changed[output] !== baseline.get(key)[output]) };
    } finally {
      node[field] = original;
    }
  } catch (error) {
    return { changed: [], error: `${error.name}: ${error.message}` };
  }
});
console.log(JSON.stringify(results));
