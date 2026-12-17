import assert from "node:assert/strict";
import {
  appendDelta,
  clearTranscript,
  following,
  historyAhead,
  items,
  mergePage,
  overflow,
  unread,
  updateItem,
} from "../../frontend/src/agent/transcript.ts";

const page = (start) => [
  {
    id: "turn",
    items: Array.from({ length: 20 }, (_, offset) => ({
      id: String(start + offset),
      type: "agentMessage",
      turnId: "turn",
      text: "message " + (start + offset),
    })),
  },
];

for (let start = 0; start < 10000; start += 20) {
  mergePage(page(start), String(start - 20), String(start + 20));
  assert.ok(items.length <= 200);
}
assert.equal(items.at(-1).id, "9999");
for (let start = 9780; start >= 0; start -= 20) {
  mergePage(
    page(start),
    start ? String(start - 20) : null,
    String(start + 20),
    true,
  );
  assert.ok(items.length <= 200);
}
assert.equal(items[0].id, "0");
clearTranscript();
following.value = true;
historyAhead.value = false;
for (let index = 0; index < 1000; index++) {
  updateItem({
    id: String(index),
    turnId: "turn",
    type: "agentMessage",
    text: "x".repeat(20000),
  });
}
assert.ok(overflow.value);
assert.ok(items.length <= 200);
assert.ok(
  items.reduce((total, item) => total + item.text.length * 2, 0) <=
    2 * 1024 * 1024,
);
assert.ok(items[0].deferred);
appendDelta("0", "extra");
assert.equal(items[0].text.length, 16384);
updateItem({
  id: "0",
  turnId: "turn",
  type: "agentMessage",
  text: "Complete reply",
});
assert.equal(items[0].deferred, false);
clearTranscript();
following.value = false;
updateItem({
  id: "offscreen",
  type: "agentMessage",
  turnId: "turn",
  text: "latest",
});
assert.equal(items.length, 0);
assert.ok(unread.value);
console.log(
  "Chat window smoke: 10,000 items, reverse paging and memory bounds passed",
);
