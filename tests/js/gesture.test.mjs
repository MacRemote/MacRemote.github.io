// The demo's presenter gestures: a port of the app's PresenterGestureEngine for one pointer.
import assert from "node:assert/strict";
import { test } from "node:test";

import { APP, PresenterEngine, scaledThresholds } from "../../assets/js/gesture.js";

const HEIGHT = 600;
const engine = () => new PresenterEngine(APP, HEIGHT);
const types = (outputs) => outputs.map((o) => o.type);
const tools = (outputs) => outputs.filter((o) => o.type === "tool");

// Puts the pointer down at (x, y) at time 0 and holds it until the laser is on.
function holding(x = 100, y = 400) {
  const e = engine();
  e.down(x, y, 0);
  e.tick(0.31);
  return e;
}

test("tap gives next slide", () => {
  const e = engine();
  e.down(100, 300, 0);
  assert.deepEqual(e.up(102, 301, 0.1), [
    { type: "slide", dir: "next" },
    { type: "haptic", kind: "tick" },
  ]);
});

test("slow press is not a tap", () => {
  const e = engine();
  e.down(100, 300, 0);
  assert.deepEqual(e.up(100, 300, 0.29), []);
});

test("swipe right is next, swipe left is previous", () => {
  const right = engine();
  right.down(100, 300, 0);
  right.move(115, 300, 0.05);
  assert.deepEqual(right.move(150, 300, 0.2)[0], { type: "slide", dir: "next" });
  const left = engine();
  left.down(200, 300, 0);
  left.move(185, 300, 0.05);
  assert.deepEqual(left.move(150, 300, 0.2)[0], { type: "slide", dir: "previous" });
});

test("a vertical swipe changes no slide", () => {
  const e = engine();
  e.down(100, 300, 0);
  e.move(100, 285, 0.05);
  assert.deepEqual(e.move(100, 250, 0.2), []);
});

test("a late move spends the touch", () => {
  const e = engine();
  e.down(100, 300, 0);
  assert.deepEqual(e.move(115, 300, 0.2), []);
  assert.deepEqual(e.up(115, 300, 0.25), []);
});

test("hold turns the laser on", () => {
  const e = engine();
  e.down(100, 300, 0);
  assert.deepEqual(e.tick(0.2), []);
  const out = e.tick(0.31);
  assert.deepEqual(tools(out), [{ type: "tool", tool: "laser", locked: false }]);
  assert.ok(out.some((o) => o.type === "haptic" && o.kind === "toolOn"));
  assert.deepEqual(out.at(-1), { type: "hint", hint: { map: { tool: "laser", locked: false } } });
  assert.equal(e.tool, "laser");
});

test("slow drift during a hold keeps the laser and is not a slide", () => {
  const e = holding(100, 400);
  for (let i = 1; i <= 20; i++) {
    const out = e.move(100, 400 - 2 * i, 0.31 + 0.05 * i);
    assert.deepEqual(tools(out), []);
    assert.equal(e.isSliding, false);
  }
  assert.equal(e.tool, "laser");
});

test("a quick flick up turns the spotlight on", () => {
  const e = holding(100, 400);
  e.move(100, 385, 0.4);
  assert.equal(e.isSliding, false);
  const out = e.move(100, 330, 0.45);
  assert.equal(e.isSliding, true);
  assert.deepEqual(tools(out), [{ type: "tool", tool: "spotlight", locked: false }]);
  assert.ok(out.some((o) => o.type === "haptic" && o.kind === "double"));
});

test("a flick into the edge zone locks the spotlight", () => {
  const e = holding(100, 200);
  e.move(100, 185, 0.4);
  const out = e.move(100, 60, 0.45); // 0.12 * 600 = 72
  assert.deepEqual(tools(out), [{ type: "tool", tool: "spotlight", locked: true }]);
  assert.ok(out.some((o) => o.type === "haptic" && o.kind === "strong"));
  assert.equal(e.locked, true);
  assert.deepEqual(tools(e.up(100, 60, 0.6)), []);
  assert.equal(e.tool, "spotlight");
});

test("a second flick up from the spotlight locks it", () => {
  const e = holding(100, 500);
  e.move(100, 470, 0.4);
  e.move(100, 430, 0.42); // spotlight
  const out = e.move(100, 360, 0.48);
  assert.deepEqual(tools(out), [{ type: "tool", tool: "spotlight", locked: true }]);
});

test("a tap in a lock unlocks without a slide", () => {
  const e = holding(100, 200);
  e.move(100, 185, 0.4);
  e.move(100, 60, 0.45);
  e.up(100, 60, 0.6);
  e.down(100, 300, 1);
  assert.deepEqual(e.up(100, 300, 1.1), [
    { type: "tool", tool: null, locked: false },
    { type: "haptic", kind: "tick" },
  ]);
  assert.equal(e.locked, false);
  assert.equal(e.tool, null);
});

test("a swipe in a lock still changes the slide", () => {
  const e = holding(100, 200);
  e.move(100, 185, 0.4);
  e.move(100, 60, 0.45);
  e.up(100, 60, 0.6);
  e.down(100, 300, 1);
  e.move(115, 300, 1.05);
  assert.deepEqual(e.move(150, 300, 1.2)[0], { type: "slide", dir: "next" });
  assert.equal(e.locked, true);
});

test("a flick down from the spotlight returns to the laser", () => {
  const e = holding(100, 400);
  e.move(100, 385, 0.4);
  e.move(100, 330, 0.45); // spotlight, origin now 330
  const out = e.move(100, 400, 0.5);
  assert.deepEqual(tools(out), [{ type: "tool", tool: "laser", locked: false }]);
});

test("a sideways flick resizes in steps and shows the size bar once", () => {
  const e = holding(100, 400);
  e.move(115, 400, 0.4);
  const out = e.move(150, 400, 0.45);
  assert.deepEqual(
    out.filter((o) => o.type === "resize"),
    [
      { type: "resize", tool: "laser", steps: 1 },
      { type: "resize", tool: "laser", steps: 1 },
    ],
  );
  assert.deepEqual(out[0], { type: "hint", hint: { sizeBar: "laser" } });
  assert.equal(out.filter((o) => o.type === "hint").length, 1);
  const back = e.move(100, 400, 0.5);
  assert.equal(back.filter((o) => o.type === "resize" && o.steps === -1).length, 2);
});

test("a rest ends a slide, and then slow drift does nothing", () => {
  const e = holding(100, 400);
  e.move(115, 400, 0.4);
  e.move(150, 400, 0.45);
  assert.equal(e.isSliding, true);
  const rest = e.tick(0.61);
  assert.equal(e.isSliding, false);
  assert.deepEqual(rest, [{ type: "hint", hint: { map: { tool: "laser", locked: false } } }]);
  for (let i = 1; i <= 10; i++) {
    assert.deepEqual(
      e.move(150 + 2 * i, 400, 0.61 + 0.05 * i).filter((o) => o.type === "resize"),
      [],
    );
  }
});

test("release turns the tool off and hides the hint", () => {
  const e = holding();
  assert.deepEqual(e.up(100, 400, 1), [
    { type: "tool", tool: null, locked: false },
    { type: "hint", hint: null },
  ]);
});

test("a hold in a lock keeps the spotlight and shows the locked map", () => {
  const e = holding(100, 200);
  e.move(100, 185, 0.4);
  e.move(100, 60, 0.45);
  e.up(100, 60, 0.6);
  e.down(100, 300, 1);
  const out = e.tick(1.31);
  assert.deepEqual(tools(out), []);
  assert.deepEqual(out, [{ type: "hint", hint: { map: { tool: "spotlight", locked: true } } }]);
  assert.deepEqual(tools(e.up(100, 300, 2)), []);
});

test("cancel ends a hold like a release", () => {
  const e = holding();
  assert.deepEqual(types(e.cancel(1)), ["tool", "hint"]);
});

test("reset clears a lock and a hold", () => {
  const e = holding(100, 200);
  e.move(100, 185, 0.4);
  e.move(100, 60, 0.45);
  e.reset();
  assert.equal(e.tool, null);
  assert.equal(e.locked, false);
  assert.equal(e.isSliding, false);
  e.down(100, 300, 1);
  assert.deepEqual(e.up(100, 300, 1.1)[0], { type: "slide", dir: "next" });
});

test("scaled thresholds follow the drawn surface width, with a floor for taps", () => {
  const half = scaledThresholds(195);
  assert.equal(half.swipeDistance, 20);
  assert.equal(half.toolDistance, 30);
  assert.equal(half.resizeStep, 12);
  assert.equal(half.slideStart, 10);
  assert.equal(half.slop, 6);
  assert.equal(half.tapDistance, 6);
  assert.equal(half.holdDuration, APP.holdDuration);
  assert.equal(half.edgeZone, APP.edgeZone);
  assert.equal(scaledThresholds(390).slop, 10);
});

test("demo thresholds: taps and swipes scale, flicks need pointer speed, no edge zone", async () => {
  const { demoThresholds } = await import("../../assets/js/gesture.js");
  const t = demoThresholds(195);
  assert.equal(t.swipeDistance, 20);
  assert.equal(t.slop, 6);
  assert.equal(t.slideStart, 80);
  assert.equal(t.slideWindow, 0.12);
  assert.equal(t.toolDistance, 60);
  assert.equal(t.resizeStep, 48);
  assert.equal(t.restDistance, 14);
  assert.equal(t.restDuration, 0.07);
  assert.equal(t.edgeZone, -Infinity);
});

test("demo: a slow move after a flick ends the slide and never changes the tool", async () => {
  const { demoThresholds } = await import("../../assets/js/gesture.js");
  const e = new PresenterEngine(demoThresholds(320), 600);
  e.down(160, 400, 0);
  e.tick(0.35); // laser
  let t = 0.4;
  let y = 400;
  for (let i = 0; i < 6; i++) e.move(160, (y -= 25), (t += 0.012)); // flick up: spotlight
  assert.equal(e.tool, "spotlight");
  for (let i = 0; i < 40; i++) {
    t += 0.03;
    e.move(160, (y -= 4), t); // about 130 px/s, up
    e.tick(t);
  }
  assert.equal(e.tool, "spotlight");
  assert.equal(e.locked, false);
});

test("demo: aiming at mouse speed is not a flick; a fast flick up twice locks", async () => {
  const { demoThresholds } = await import("../../assets/js/gesture.js");
  const e = new PresenterEngine(demoThresholds(170), 300);
  e.down(100, 150, 0);
  e.tick(0.31);
  // 300 px/s, 10 ms steps, for half a second: aiming, not a flick.
  let t = 0.31;
  for (let i = 1; i <= 50; i++) {
    t += 0.01;
    assert.deepEqual(tools(e.move(100 + 3 * i, 150 - i, t)), []);
  }
  assert.equal(e.tool, "laser");
  // A flick up at 1500 px/s turns the spotlight on. The tool change ends the slide, so the
  // rest of the same flick does not lock.
  let y = 100;
  const flick = () => {
    const out = [];
    for (let i = 0; i < 10; i++) {
      t += 0.01;
      y -= 15;
      out.push(...e.move(250, y, t));
    }
    return tools(out);
  };
  assert.deepEqual(flick(), [{ type: "tool", tool: "spotlight", locked: false }]);
  // A second flick locks.
  assert.deepEqual(flick(), [{ type: "tool", tool: "spotlight", locked: true }]);
});

test("lock() locks the spotlight; a tap then unlocks", () => {
  const e = engine();
  assert.deepEqual(e.lock(), [
    { type: "tool", tool: "spotlight", locked: true },
    { type: "haptic", kind: "strong" },
  ]);
  assert.equal(e.locked, true);
  e.down(100, 300, 1);
  assert.deepEqual(e.up(100, 300, 1.1)[0], { type: "tool", tool: null, locked: false });
});

test("slideStartedAt is the time of the point the flick counts from", () => {
  const e = holding(100, 400);
  assert.equal(e.slideStartedAt, null);
  e.move(100, 385, 0.4);
  e.move(100, 330, 0.45);
  assert.equal(e.slideStartedAt, 0.31);
});
