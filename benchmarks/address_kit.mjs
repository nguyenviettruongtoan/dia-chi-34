// Score vietnam-address-kit on the same addresses as results/benchmark.csv.
// npm install --prefix /tmp/kit vietnam-address-kit@1.2.2
// node benchmarks/address_kit.mjs /tmp/kit/node_modules/vietnam-address-kit/dist/index.js
import fs from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const { convertAddressText } = await import(pathToFileURL(path.resolve(process.argv[2])));
const parse = (line) => [...line.matchAll(/("(?:[^"]|"")*"|[^,]*)(?:,|$)/g)].map((m) => m[1].replace(/^"|"$/g, "").replaceAll('""', '"'));
const [header, ...lines] = fs.readFileSync("results/benchmark.csv", "utf8").trim().split("\n").map(parse);
const totals = {};
for (const line of lines) {
  const row = Object.fromEntries(header.map((name, i) => [name, line[i]]));
  const t = (totals[row.kind] ??= { count: 0, correct: 0, wrong: 0 });
  const code = convertAddressText(row.address).newAddress?.wardCode;
  const truth = row.new_codes.split("|");
  t.count += 1;
  if (code) t[truth.includes(code) ? "correct" : "wrong"] += 1;
}
const result = Object.fromEntries(Object.entries(totals).map(([k, t]) => [k, { correct: t.correct / t.count, wrong: t.wrong / t.count }]));
fs.writeFileSync("results/address_kit.json", JSON.stringify(result, null, 1) + "\n");
console.log(result);
