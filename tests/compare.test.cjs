const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const { test } = require("node:test");
const path = require("node:path");
const { compareSources } = require("../ui/compare.js");

const cwd = path.join(__dirname, "..");
const events = fs
  .readFileSync(path.join(cwd, "fixtures/demo.ndjson"), "utf8")
  .trim()
  .split("\n")
  .map((line) => JSON.parse(line));
const cases = JSON.parse(
  execFileSync(
    "python3",
    [
      "-B",
      "-c",
      "from build import FIXTURE, make_shift; import json; print(json.dumps(make_shift(FIXTURE)['cases']))",
    ],
    { cwd, encoding: "utf8" },
  ),
);

for (const incident of cases) {
  test(`browser agrees with Python for ${incident.rule}`, () => {
    const cli = JSON.parse(
      execFileSync("python3", ["-B", "context_ip.py", "--case", incident.id], {
        cwd,
        encoding: "utf8",
      }),
    );
    assert.deepEqual(compareSources(events, incident), cli.comparison);
  });
}

test("ignore later successes and other accounts, include both case boundaries", () => {
  const row = events.find((e) => e.id === "evt-0003");
  const c = { ...cases[0], start: row.ts, end: row.ts };
  const ctx = compareSources(
    [row, { ...row, actor: "other" }, { ...row, ts: c.end.slice(0, 17) + "55Z" }],
    c,
  );
  assert.equal(ctx.prior_count, 0);
  assert.deepEqual(ctx.other_during, [row.id]);
});
