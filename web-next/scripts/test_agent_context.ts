import assert from "node:assert/strict";
import { test } from "node:test";
import { buildAgentContext, championSlugFromQuestion, resolveAgentAnswer } from "../src/lib/agent-context";
import { CN_META, cnChampionsWithoutData } from "../src/lib/cn";
import { regionBoard } from "../src/lib/data";
import { CURRENT_PATCH } from "../src/lib/patch";

function answer(question: string) {
  const context = buildAgentContext("/tier-list", championSlugFromQuestion(question), question);
  const result = resolveAgentAnswer(question, context);
  assert.ok(result);
  assert.equal(result.source, "data");
  return result;
}

for (const [region, role, question] of [
  ["EU", "Jungle", "Who is the best jungler in EU right now?"],
  ["NA", "Mid", "Who is the best mid laner in NA?"],
  ["SEA", "Dragon", "Which ADC is strongest in SEA?"],
] as const) {
  test(`top ${role} follows the ${region} board`, () => {
    const board = regionBoard(region);
    const top = board.champions.filter((c) => c.role === role && Number.isFinite(c.wr))
      .sort((a, b) => b.wr - a.wr)[0];
    assert.ok(top);
    const reply = answer(question);
    assert.ok(reply.answer.includes(`1. ${top.name}:`));
    assert.ok(reply.evidence?.includes(`${region} collected ${board.collectedOn}`));
    assert.equal(reply.actions?.[0].href, `/tier-list?region=${region}`);
  });
}

test("China Legendary rankings use only Legendary bracket rows", () => {
  const reply = answer("Who is the best jungler in China Legendary?");
  assert.match(reply.answer, /Jungle champions on China's Legendary bracket/);
  assert.equal(reply.actions?.[0].href, "/tier-list?region=CN&bracket=4");
  assert.ok(reply.evidence?.includes(`China data: ${CN_META.date}`));
  for (const champion of cnChampionsWithoutData("4")) {
    assert.ok(!reply.evidence?.some((fact) => fact.includes(`. ${champion}:`)));
  }
});

test("an unsupported region or historical ranking is disclosed", () => {
  assert.match(answer("Who is the best jungler in Japan?").answer, /don’t have a tier-list board/);
  assert.match(answer("Who is the best jungler in EU on patch 7.3b?").answer, /don’t have a tier-list snapshot for patch 7\.3b/);
  assert.match(answer("Who is the best jungler right now?").answer, /Global list/);
});

test("ranking named champions uses the requested regional board", () => {
  const reply = answer("Rank Jinx and Ashe in SEA");
  assert.match(reply.answer, /SEA's top-player board/);
  assert.match(reply.answer, /Jinx:/);
  assert.match(reply.answer, /Ashe:/);
  assert.equal(reply.actions?.[0].href, "/tier-list?region=SEA");
});

test("patch summaries match the explicit patch or the current patch", () => {
  const historical = answer("What changed in patch 7.3b?");
  assert.match(historical.answer, /^Balance changes in patch 7\.3b\./);
  assert.match(historical.answer, /Volibear's Frenzied Maul/);
  assert.match(historical.actions?.[0].href ?? "", /patch-notes-7-3b\//);
  assert.match(answer("What changed in patch 7.3?").answer, /^Balance changes in patch 7\.3\./);
  assert.ok(answer("What changed in the latest patch?").answer.startsWith(`Patch ${CURRENT_PATCH} is live.`));
  assert.match(answer("What changed in patch 99.3b?").answer, /don’t have recorded balance notes for patch 99\.3b/);
});

test("the champion patch lookup uses full history", () => {
  assert.match(answer("What changed for Nocturne in patch 7.3b?").answer, /^Nocturne was changed in patch 7\.3b/);
  assert.match(answer("What changed for Nocturne in patch 99.3b?").answer, /recorded standard-mode change for Nocturne in patch 99\.3b/);
});
