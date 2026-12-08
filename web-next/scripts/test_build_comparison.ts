import assert from "node:assert/strict";
import { test } from "node:test";

test("the public build comparison sends the loadouts to the advisor", async (t) => {
  const { ADVISOR_URL, ADVISOR_SECRET } = process.env;
  t.after(() => {
    if (ADVISOR_URL === undefined) delete process.env.ADVISOR_URL;
    else process.env.ADVISOR_URL = ADVISOR_URL;
    if (ADVISOR_SECRET === undefined) delete process.env.ADVISOR_SECRET;
    else process.env.ADVISOR_SECRET = ADVISOR_SECRET;
  });
  process.env.ADVISOR_URL = "https://advisor.example/api/advisor";
  process.env.ADVISOR_SECRET = "test-advisor-secret";

  const requests: { task: string; prompt: string }[] = [];
  t.mock.method(globalThis, "fetch", async (input: string, init?: RequestInit) => {
    assert.equal(input, process.env.ADVISOR_URL);
    assert.equal(new Headers(init?.headers).get("x-advisor-secret"), "test-advisor-secret");
    requests.push(JSON.parse(String(init?.body)));
    return Response.json({ winner: "right", rightScore: 80, usage: { calls: 1 } });
  });

  const { POST } = await import("../src/app/api/compare-builds/route");
  const request = new Request("https://wrtruemeta.com/api/compare-builds", {
    method: "POST",
    body: JSON.stringify({
      champion: "Annie",
      goal: "burst",
      left: { itemSlugs: ["trinity-force"] },
      right: { itemSlugs: ["bloodthirster"] },
    }),
  });
  const result = await POST(request);
  assert.equal(result.status, 200);
  assert.deepEqual(await result.json(), { winner: "right", rightScore: 80 });
  assert.equal(requests.length, 1);
  assert.equal(requests[0].task, "compare-builds");
  assert.match(requests[0].prompt, /Annie/);
  assert.match(requests[0].prompt, /trinity-force/);
  assert.match(requests[0].prompt, /bloodthirster/);
});
