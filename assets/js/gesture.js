// The presenter gestures of the demo: a port of the app's PresenterGestureEngine
// (MacRemote/Packages/MacRemoteKit/Sources/MacRemoteKit/PresenterGestureEngine.swift) for one
// pointer. Keep the rules in step with it. Palms, second fingers, motion and Draw are left out.
//
// The engine has no clock: each call takes the time in seconds. Each call returns outputs:
//   {type: "slide", dir: "next" | "previous"}
//   {type: "tool", tool: null | "laser" | "spotlight", locked}
//   {type: "resize", tool, steps: 1 | -1}
//   {type: "haptic", kind: "tick" | "toolOn" | "double" | "strong" | "step"}
//   {type: "hint", hint: null | {map: {tool, locked}} | {sizeBar: tool}}

/** The app's limits, in points on a 390 pt wide phone surface and in seconds. */
export const APP = Object.freeze({
  tapDuration: 0.25,
  tapDistance: 10,
  swipeStart: 0.15,
  swipeDistance: 40,
  swipeWindow: 0.35,
  holdDuration: 0.3,
  slop: 10,
  slideStart: 20,
  slideWindow: 0.25,
  restDistance: 3,
  restDuration: 0.15,
  toolDistance: 60,
  edgeZone: 0.12,
  resizeStep: 24,
});

const DISTANCES = [
  "tapDistance",
  "swipeDistance",
  "slop",
  "slideStart",
  "restDistance",
  "toolDistance",
  "resizeStep",
];
/** The smallest tap and slop distance in CSS pixels, so that a tap still allows mouse jitter. */
const TAP_FLOOR = 6;

/** The app's limits scaled to a drawn surface of this width, in CSS pixels. */
export function scaledThresholds(surfaceWidth) {
  const scale = surfaceWidth / 390;
  const t = { ...APP };
  for (const key of DISTANCES) t[key] = APP[key] * scale;
  t.slop = Math.max(t.slop, TAP_FLOOR);
  t.tapDistance = Math.max(t.tapDistance, TAP_FLOOR);
  return t;
}

/**
 * The limits for the web demo. Taps, swipes and holds happen on the drawn phone screen, so they
 * scale with it. During a hold, one pointer is both the phone (slow movement aims) and the thumb
 * (a flick changes the tool), and it moves over the whole demo: a flick needs pointer speed
 * (80 px within 0.12 s), and there is no edge zone. A slide ends as soon as the pointer slows to
 * aiming speed (under 14 px in 0.07 s, about 200 px/s), so the slow aim after a flick never
 * counts as more slide. A tool change also ends the slide, so a second flick up locks the
 * spotlight (in the app, one long slide up can lock it too).
 */
export function demoThresholds(surfaceWidth) {
  return {
    ...scaledThresholds(surfaceWidth),
    slideStart: 80,
    slideWindow: 0.12,
    toolDistance: 60,
    resizeStep: 48,
    restDistance: 14,
    restDuration: 0.07,
    edgeZone: -Infinity,
    endSlideOnTool: true,
  };
}

const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);

export class PresenterEngine {
  constructor(thresholds = APP, surfaceHeight = 600) {
    this.t = thresholds;
    this.surfaceHeight = surfaceHeight;
    this.reset();
  }

  /** Forgets the touch, the tool and the lock. */
  reset() {
    this.tracking = false;
    this.phase = { kind: "idle" };
    this.currentTool = null;
    this.lockedTool = null;
  }

  /** True while a slide is active during a hold. The aim stays where it is during a slide. */
  get isSliding() {
    return this.phase.kind === "holding" && this.phase.axis !== null;
  }

  /** The time of the point that the current slide counts from, or null without a slide. */
  get slideStartedAt() {
    return this.isSliding ? this.phase.slideFrom : null;
  }

  get tool() {
    return this.lockedTool ?? this.currentTool;
  }

  get locked() {
    return this.lockedTool !== null;
  }

  get isTracking() {
    return this.tracking;
  }

  /** Locks the spotlight without a gesture (the demo's keyboard path). */
  lock() {
    this.lockedTool = "spotlight";
    this.currentTool = "spotlight";
    return [
      { type: "tool", tool: "spotlight", locked: true },
      { type: "haptic", kind: "strong" },
    ];
  }

  down(x, y, time) {
    if (this.tracking) return [];
    this.tracking = true;
    const p = { x, y };
    this.phase = { kind: "pending", origin: p, last: p, start: time, movedAt: null };
    return [];
  }

  move(x, y, time) {
    if (!this.tracking) return [];
    const p = { x, y };
    const phase = this.phase;
    if (phase.kind === "pending") {
      phase.last = p;
      return this.#movePending(phase, p, time);
    }
    if (phase.kind === "holding") {
      return [...this.#moveHold(phase, p, time), ...this.#rest(phase, time)];
    }
    return [];
  }

  up(x, y, time) {
    if (!this.tracking) return [];
    const ended = this.phase;
    this.tracking = false;
    this.phase = { kind: "idle" };
    if (ended.kind === "pending") {
      const moved = distance({ x, y }, ended.origin);
      if (ended.movedAt !== null || time - ended.start > this.t.tapDuration) return [];
      if (moved >= this.t.tapDistance) return [];
      if (this.lockedTool !== null) {
        this.lockedTool = null;
        this.currentTool = null;
        return [
          { type: "tool", tool: null, locked: false },
          { type: "haptic", kind: "tick" },
        ];
      }
      return [
        { type: "slide", dir: "next" },
        { type: "haptic", kind: "tick" },
      ];
    }
    if (ended.kind === "holding") return this.#release();
    return [];
  }

  cancel() {
    if (!this.tracking) return [];
    const cancelled = this.phase;
    this.tracking = false;
    this.phase = { kind: "idle" };
    return cancelled.kind === "holding" ? this.#release() : [];
  }

  tick(time) {
    const phase = this.phase;
    if (phase.kind === "pending") return this.#startHoldIfStill(phase, time);
    if (phase.kind === "holding") return this.#rest(phase, time);
    return [];
  }

  // Before a hold

  #movePending(pending, p, time) {
    const dx = p.x - pending.origin.x;
    const dy = p.y - pending.origin.y;
    if (pending.movedAt === null) {
      if (distance(p, pending.origin) <= this.t.slop) return this.#startHoldIfStill(pending, time);
      if (time - pending.start > this.t.swipeStart) {
        this.phase = { kind: "spent" };
        return [];
      }
      pending.movedAt = time;
    }
    if (Math.max(Math.abs(dx), Math.abs(dy)) >= this.t.swipeDistance) {
      this.phase = { kind: "spent" };
      if (time - pending.start > this.t.swipeWindow || Math.abs(dx) <= Math.abs(dy)) return [];
      // Swipe right goes forward, like the right arrow key. Swipe left goes back.
      return [
        { type: "slide", dir: dx > 0 ? "next" : "previous" },
        { type: "haptic", kind: "tick" },
      ];
    }
    if (time - pending.start > this.t.swipeWindow) this.phase = { kind: "spent" };
    return [];
  }

  #startHoldIfStill(pending, time) {
    if (pending.movedAt !== null || time - pending.start < this.t.holdDuration) return [];
    const p = pending.last;
    this.phase = {
      kind: "holding",
      origin: { ...p },
      recent: [{ p, time }],
      restAnchor: p,
      restSince: time,
      axis: null,
      showsSizeBar: false,
    };
    if (this.lockedTool !== null) {
      return [{ type: "hint", hint: { map: { tool: this.lockedTool, locked: true } } }];
    }
    this.currentTool = "laser";
    return [
      { type: "tool", tool: "laser", locked: false },
      { type: "haptic", kind: "toolOn" },
      { type: "hint", hint: { map: { tool: "laser", locked: false } } },
    ];
  }

  // During a hold

  #moveHold(hold, p, time) {
    if (distance(p, hold.restAnchor) > this.t.restDistance) {
      hold.restAnchor = p;
      hold.restSince = time;
    }
    if (hold.axis === null) {
      hold.recent.push({ p, time });
      // Keep the last point before the window, so that a quick slide after a rest counts from
      // the rest point.
      while (hold.recent.length > 2 && time - hold.recent[1].time > this.t.slideWindow) {
        hold.recent.shift();
      }
      const start = hold.recent[0].p;
      if (distance(p, start) <= this.t.slideStart) return [];
      hold.slideFrom = hold.recent[0].time;
      hold.origin = { ...start };
      hold.recent = [];
      const dx = p.x - start.x;
      const dy = p.y - start.y;
      hold.axis = Math.abs(dx) >= Math.abs(dy) ? "horizontal" : "vertical";
    }
    return hold.axis === "vertical" ? this.#slideVertically(hold, p, time) : this.#resize(hold, p);
  }

  #slideVertically(hold, p, time) {
    if (this.lockedTool !== null || this.currentTool === null) return [];
    const up = hold.origin.y - p.y;
    const locked = [
      { type: "tool", tool: "spotlight", locked: true },
      { type: "haptic", kind: "strong" },
      { type: "hint", hint: { map: { tool: "spotlight", locked: true } } },
    ];
    // A slide up into the top edge zone locks the spotlight from either tool.
    if (p.y < this.surfaceHeight * this.t.edgeZone && up > this.t.slop) {
      this.lockedTool = "spotlight";
      this.currentTool = "spotlight";
      return locked;
    }
    if (this.currentTool === "laser") {
      if (up < this.t.toolDistance) return []; // Down from the laser is Draw, not built yet.
      this.currentTool = "spotlight";
      this.#toolChanged(hold, p, time);
      return [
        { type: "tool", tool: "spotlight", locked: false },
        { type: "haptic", kind: "double" },
        { type: "hint", hint: { map: { tool: "spotlight", locked: false } } },
      ];
    }
    if (up >= this.t.toolDistance) {
      this.lockedTool = "spotlight";
      return locked;
    }
    if (-up >= this.t.toolDistance) {
      this.currentTool = "laser";
      this.#toolChanged(hold, p, time);
      return [
        { type: "tool", tool: "laser", locked: false },
        { type: "haptic", kind: "toolOn" },
        { type: "hint", hint: { map: { tool: "laser", locked: false } } },
      ];
    }
    return [];
  }

  /** The next tool step counts from here. In the demo, the slide also ends here. */
  #toolChanged(hold, p, time) {
    hold.origin = { ...p };
    if (!this.t.endSlideOnTool) return;
    hold.axis = null;
    hold.recent = [{ p, time }];
  }

  #resize(hold, p) {
    const tool = this.lockedTool ?? this.currentTool;
    if (tool === null) return [];
    const outputs = [];
    while (Math.abs(p.x - hold.origin.x) >= this.t.resizeStep) {
      const steps = p.x > hold.origin.x ? 1 : -1;
      hold.origin.x += steps * this.t.resizeStep;
      if (!hold.showsSizeBar) {
        hold.showsSizeBar = true;
        outputs.push({ type: "hint", hint: { sizeBar: tool } });
      }
      outputs.push({ type: "resize", tool, steps }, { type: "haptic", kind: "step" });
    }
    return outputs;
  }

  /** Ends a slide when the pointer rests. The origin moves to the rest point. */
  #rest(hold, time) {
    if (hold.axis === null || time - hold.restSince < this.t.restDuration) return [];
    hold.axis = null;
    hold.origin = { ...hold.restAnchor };
    hold.recent = [{ p: hold.restAnchor, time }];
    const tool = this.lockedTool ?? this.currentTool;
    if (!hold.showsSizeBar || tool === null) return [];
    hold.showsSizeBar = false;
    return [{ type: "hint", hint: { map: { tool, locked: this.lockedTool !== null } } }];
  }

  #release() {
    const outputs = [];
    if (this.lockedTool === null) {
      this.currentTool = null;
      outputs.push({ type: "tool", tool: null, locked: false });
    }
    outputs.push({ type: "hint", hint: null });
    return outputs;
  }
}
