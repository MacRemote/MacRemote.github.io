// The attract loop: until the visitor takes over, a ghost thumb plays the main gestures on the
// drawn phone and the scene answers, about 12 seconds per loop. It drives the scene only, never
// the gesture engine. One clock moves it, and the clock stands still while the loop is paused,
// so a return from another tab or from further down the page never plays a burst of steps.

const MAX_FRAME = 0.1; // seconds: a long frame (a busy tab) moves the clock at most this much
const CENTER = { x: 0.5, y: 0.64 };

const lerp = (a, b, p) => a + (b - a) * p;
const ease = (p) => 1 - (1 - p) ** 3;

/** One step: a name, a duration in seconds, and run(ctx, p, first) with p from 0 to 1. */
export const STEPS = [
  {
    name: "reset",
    dur: 0.7,
    run(c, p, first) {
      if (!first) return;
      c.scene.clear();
      c.scene.size(4);
      c.scene.slide(0);
      c.scene.label("");
      c.ghost(CENTER);
    },
  },
  {
    name: "tap",
    dur: 0.8,
    run(c, p) {
      c.once("down", p >= 0, () => c.ghost(CENTER, true));
      c.once("up", p >= 0.14, () => {
        c.ghost(CENTER);
        c.scene.slide(c.scene.index + 1);
        c.scene.label("TAP · NEXT");
        c.scene.haptic("tick");
      });
    },
  },
  { name: "wait", dur: 0.5, run() {} },
  {
    name: "hold",
    dur: 0.45,
    run(c, p) {
      c.once("down", p >= 0, () => {
        c.ghost(CENTER, true);
        c.scene.label("HOLD …");
      });
      c.once("laser", p >= 0.75, () => {
        c.path = c.measureBars();
        const first = c.path[0];
        c.scene.aim(first.u, first.v - 0.04);
        c.scene.tool("laser");
        c.scene.hint({ map: { tool: "laser", locked: false } });
        c.scene.label("HOLD · LASER");
        c.scene.haptic("toolOn");
      });
    },
  },
  {
    name: "aim",
    dur: 2.4,
    run(c, p) {
      // The laser walks over the bar tops to the peak; the thumb rolls a little.
      const path = c.path ?? (c.path = c.measureBars());
      const at = ease(p) * (path.length - 1);
      const i = Math.min(path.length - 2, Math.floor(at));
      const f = at - i;
      const wobble = Math.sin(p * Math.PI * 3) * 0.012;
      c.scene.aim(
        lerp(path[i].u, path[i + 1].u, f),
        lerp(path[i].v, path[i + 1].v, f) - 0.04 + wobble,
      );
      c.ghost({ x: CENTER.x + Math.sin(p * Math.PI) * 0.03, y: CENTER.y }, true);
    },
  },
  {
    name: "flick",
    dur: 0.6,
    run(c, p) {
      c.ghost({ x: CENTER.x + 0.03, y: lerp(CENTER.y, 0.4, ease(Math.min(1, p * 4))) }, true);
      c.once("spot", p >= 0.25, () => {
        c.scene.tool("spotlight");
        c.scene.hint({ map: { tool: "spotlight", locked: false } });
        c.scene.label("FLICK ↑ · SPOTLIGHT");
        c.scene.haptic("double");
      });
    },
  },
  { name: "show", dur: 0.9, run() {} },
  {
    name: "lock",
    dur: 0.6,
    run(c, p) {
      c.ghost({ x: CENTER.x + 0.03, y: lerp(0.4, 0.16, ease(Math.min(1, p * 4))) }, true);
      c.once("lock", p >= 0.25, () => {
        c.scene.tool("spotlight", true);
        c.scene.hint({ map: { tool: "spotlight", locked: true } });
        c.scene.label("FLICK ↑ · LOCKED");
        c.scene.haptic("strong");
      });
    },
  },
  {
    name: "lift",
    dur: 1.3,
    run(c, p, first) {
      if (!first) return;
      c.ghost(null);
      c.scene.hint(null);
      c.scene.label("LIFT · STAYS ON");
    },
  },
  {
    name: "unlock",
    dur: 0.9,
    run(c, p) {
      c.once("down", p >= 0, () => c.ghost(CENTER, true));
      c.once("up", p >= 0.15, () => {
        c.ghost(CENTER);
        c.scene.tool(null);
        c.scene.label("TAP · UNLOCKED");
        c.scene.haptic("tick");
      });
    },
  },
  {
    name: "swipe-next",
    dur: 0.9,
    run(c, p) {
      const q = Math.min(1, p * 4);
      c.ghost({ x: lerp(0.3, 0.72, ease(q)), y: CENTER.y }, q < 1);
      c.once("slide", p >= 0.22, () => {
        c.scene.slide(c.scene.index + 1);
        c.scene.label("SWIPE → · NEXT");
        c.scene.haptic("tick");
      });
    },
  },
  {
    name: "swipe-back",
    dur: 0.9,
    run(c, p) {
      const q = Math.min(1, p * 4);
      c.ghost({ x: lerp(0.72, 0.3, ease(q)), y: CENTER.y }, q < 1);
      c.once("slide", p >= 0.22, () => {
        c.scene.slide(c.scene.index - 1);
        c.scene.label("SWIPE ← · BACK");
        c.scene.haptic("tick");
      });
    },
  },
  {
    name: "rest",
    dur: 1.6,
    run(c, p, first) {
      if (first) c.ghost(null);
    },
  },
];

export class Attract {
  /**
   * @param scene the Scene
   * @param options.onInterrupt called when the visitor takes over (the controller clears its input)
   * @param options.idleDelay seconds without input before the loop plays again
   */
  constructor(scene, { onInterrupt = () => {}, idleDelay = 8 } = {}) {
    this.scene = scene;
    this.onInterrupt = onInterrupt;
    this.idleDelay = idleDelay;
    this.running = false;
    this.userPaused = false;
    this.hiddenPaused = false;
    this.stepIndex = 0;
    this.elapsed = 0;
    this.done = new Set();
    this.frame = 0;
    this.last = 0;
    this.idleTimer = 0;
  }

  get stepName() {
    return STEPS[this.stepIndex].name;
  }

  start() {
    if (this.running) return;
    this.running = true;
    this.stepIndex = 0;
    this.elapsed = 0;
    this.entered = false;
    this.done.clear();
    this.#context();
    this.#schedule();
  }

  /** The visitor took over: stop at once and clear what the loop drew. */
  interrupt() {
    clearTimeout(this.idleTimer);
    if (!this.running) return;
    this.running = false;
    cancelAnimationFrame(this.frame);
    this.frame = 0;
    this.scene.clear();
    this.onInterrupt();
  }

  /** The visitor stopped: play again after a while, unless the visitor paused the loop. */
  idle() {
    clearTimeout(this.idleTimer);
    this.idleTimer = setTimeout(() => {
      if (!this.userPaused) this.start();
    }, this.idleDelay * 1000);
  }

  /** The Pause button: a pause that sticks until the visitor presses Play. */
  setUserPaused(paused) {
    this.userPaused = paused;
    if (!paused && !this.running) this.start();
    else this.#schedule();
  }

  /** Off screen or in a hidden tab: the clock stands still. */
  setHidden(hidden) {
    this.hiddenPaused = hidden;
    this.#schedule();
  }

  // Private

  get #paused() {
    return this.userPaused || this.hiddenPaused;
  }

  #schedule() {
    if (!this.running || this.#paused) {
      cancelAnimationFrame(this.frame);
      this.frame = 0;
      return;
    }
    if (this.frame) return;
    this.last = performance.now();
    this.frame = requestAnimationFrame((t) => this.#tick(t));
  }

  #tick(t) {
    this.frame = 0;
    if (!this.running || this.#paused) return;
    this.elapsed += Math.min(MAX_FRAME, Math.max(0, (t - this.last) / 1000));
    this.last = t;
    let step = STEPS[this.stepIndex];
    while (this.elapsed >= step.dur) {
      step.run(this.ctx, 1, !this.entered);
      this.elapsed -= step.dur;
      this.stepIndex = (this.stepIndex + 1) % STEPS.length;
      this.done.clear();
      this.entered = false;
      step = STEPS[this.stepIndex];
    }
    step.run(this.ctx, this.elapsed / step.dur, !this.entered);
    this.entered = true;
    this.frame = requestAnimationFrame((n) => this.#tick(n));
  }

  /** What the steps can use: the scene, ghost(), once() and measureBars(). */
  #context() {
    const scene = this.scene;
    this.ctx = {
      scene,
      path: null,
      /** The bar tops of the chart slide, as (u, v) points on the slide. */
      measureBars: () => {
        const s = scene.slideRect();
        return [...scene.slides[1].querySelectorAll(".mr-bars i")].map((bar) => {
          const r = bar.getBoundingClientRect();
          return { u: (r.left + r.width / 2 - s.left) / s.width, v: (r.top - s.top) / s.height };
        });
      },
      ghost: (pos, down = false) => {
        if (!pos) return scene.ghost(null);
        const r = scene.surfaceRect();
        scene.ghost(pos.x * r.width, pos.y * r.height, down);
      },
      once: (key, when, fn) => {
        if (!when || this.done.has(key)) return;
        this.done.add(key);
        fn();
      },
    };
  }
}
