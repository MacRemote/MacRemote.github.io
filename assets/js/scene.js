// The demo scene: draws what the controller and the attract loop ask for. It holds no gesture
// rules. The markup's default state is the still frame (slide 2, laser on the peak bar), so the
// page shows it before this script runs and when motion is reduced.

const LEVELS = 10;
const TRAIL_MS = 260;
const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/** The ripple patterns of the haptics on the phone edge, as in the app's haptic kinds. */
const RIPPLES = {
  tick: [{ width: 1.2, delay: 0 }],
  toolOn: [{ width: 1.6, delay: 0 }],
  double: [
    { width: 1.2, delay: 0 },
    { width: 1.2, delay: 110 },
  ],
  strong: [{ width: 2.6, delay: 0 }],
  step: [{ width: 0.6, delay: 0 }],
};

export class Scene {
  constructor(root) {
    this.root = root;
    this.hero = root.closest(".mr-hero");
    const part = (name) => root.querySelector(`[data-part="${name}"]`);
    this.slides = [...root.querySelectorAll('[data-part="slide"]')];
    this.screen = part("screen");
    this.surface = part("surface");
    this.phoneBody = root.querySelector(".mr-phone__body");
    this.laser = part("laser");
    this.trail = part("trail");
    this.thumbEl = part("thumb");
    this.ghostEl = part("ghost");
    this.labelEl = part("label");
    this.timerEl = part("timer");
    this.pingEl = part("ping");
    this.live = part("live");
    this.bars = [...part("sizebar").children];
    this.index = Math.max(
      0,
      this.slides.findIndex((s) => s.classList.contains("is-on")),
    );
    this.level = 4;
    this.points = [];
    this.trailFrame = 0;
    this.timerStart = null;
    // Layout read once and kept until a resize: the slide's place in the hero, the stage width and
    // the trail canvas size. aim() then never forces a layout in an animation frame.
    this.geometry = null;
    this.resize = new ResizeObserver(() => (this.geometry = null));
    this.resize.observe(root);
    if (this.hero) this.resize.observe(this.hero);
    this.u = Number(getComputedStyle(root).getPropertyValue("--aim-x")) || 0.5;
    this.v = Number(getComputedStyle(root).getPropertyValue("--aim-y")) || 0.5;
    this.#showSize();
    this.#syncHero();
  }

  get slideCount() {
    return this.slides.length;
  }

  /** Shows a slide by index; it wraps at both ends. */
  slide(index) {
    const n = this.slides.length;
    this.index = ((index % n) + n) % n;
    this.slides.forEach((s, i) => s.classList.toggle("is-on", i === this.index));
    this.#clearTrail();
    if (this.timerStart === null) this.#startTimer();
  }

  /** Moves the laser or the spotlight: (u, v) from 0 to 1 on the slide. */
  aim(u, v) {
    this.u = Math.min(1, Math.max(0, u));
    this.v = Math.min(1, Math.max(0, v));
    this.root.style.setProperty("--aim-x", this.u.toFixed(4));
    this.root.style.setProperty("--aim-y", this.v.toFixed(4));
    if (this.root.dataset.tool === "laser" && !still()) {
      this.points.push({ u: this.u, v: this.v, t: performance.now() });
      this.#drawTrail();
    }
    this.#syncHero();
  }

  /** The tool on the Mac: null, "laser" or "spotlight". */
  tool(tool, locked = false) {
    if (tool) this.root.dataset.tool = tool;
    else delete this.root.dataset.tool;
    this.root.toggleAttribute("data-locked", Boolean(tool && locked));
    if (tool !== "laser") this.#clearTrail();
    this.#syncHero();
  }

  /** The tool size, 0 to 9. */
  size(level) {
    this.level = Math.min(LEVELS - 1, Math.max(0, level));
    this.#showSize();
    this.#syncHero();
  }

  /** The red thumb ring, at (x, y) in surface pixels, or null to hide it. */
  thumb(x, y) {
    this.#place(this.thumbEl, x, y);
  }

  /** The translucent ghost thumb of the attract loop, or null to hide it. */
  ghost(x, y, down = false) {
    this.#place(this.ghostEl, x, y);
    this.ghostEl.classList.toggle("is-down", down);
  }

  /** The phone-only hint: null, {map: {tool, locked}} or {sizeBar: tool}. */
  hint(hint) {
    const d = this.root.dataset;
    if (!hint) {
      delete d.hint;
      return;
    }
    if (hint.map) {
      d.hint = "map";
      d.mapTool = hint.map.tool;
      this.root.toggleAttribute("data-map-locked", hint.map.locked);
    } else if (hint.sizeBar) {
      d.hint = "size";
    }
  }

  /** The gesture label on the phone, for example "HOLD · LASER". Empty hides it. */
  label(text) {
    this.labelEl.textContent = text;
  }

  /** Tells screen readers what happened. */
  say(text) {
    this.live.textContent = "";
    // A new node each time, so that the same text is read again.
    requestAnimationFrame(() => (this.live.textContent = text));
  }

  /** A ripple on the phone edge, one pattern per haptic kind. */
  haptic(kind) {
    if (still() || !this.phoneBody.animate) return;
    for (const { width, delay } of RIPPLES[kind] ?? []) {
      const ring = `0 0 0 ${width}cqw`;
      this.phoneBody.animate(
        [
          { boxShadow: `0 0 0 0 color-mix(in oklch, var(--mr-accent) 70%, transparent)` },
          { boxShadow: `${ring} transparent` },
        ],
        { duration: 380, delay, easing: "ease-out" },
      );
    }
  }

  /** The phone's link line: a small jitter, like a live link. */
  ping(ms) {
    if (this.pingEl) this.pingEl.textContent = String(ms);
  }

  surfaceRect() {
    return this.surface.getBoundingClientRect();
  }

  slideRect() {
    return this.screen.getBoundingClientRect();
  }

  /** The (u, v) point of an element on the current slide, at its top center. */
  pointOf(selector) {
    const el = this.slides[this.index].querySelector(selector);
    if (!el) return { u: 0.5, v: 0.5 };
    const s = this.slideRect();
    const r = el.getBoundingClientRect();
    return { u: (r.left + r.width / 2 - s.left) / s.width, v: (r.top - s.top) / s.height };
  }

  /** Turns everything off: the tool, the hints, the label, the thumbs and the trail. */
  clear() {
    this.tool(null);
    this.hint(null);
    this.label("");
    this.thumb(null);
    this.ghost(null);
  }

  // Private

  #place(el, x, y) {
    if (x === null || x === undefined) {
      el.hidden = true;
      return;
    }
    const r = this.surfaceRect();
    el.hidden = false;
    el.style.setProperty("--tx", (x / r.width).toFixed(4));
    el.style.setProperty("--ty", (y / r.height).toFixed(4));
  }

  #showSize() {
    this.root.style.setProperty("--size", String(this.level));
    this.bars.forEach((b, i) => b.classList.toggle("is-on", i <= this.level));
  }

  /** The hero follows the tool: the light spill around the laser, the dim around the spotlight. */
  #syncHero() {
    if (!this.hero) return;
    const tool = this.root.dataset.tool;
    if (tool) this.hero.dataset.tool = tool;
    else delete this.hero.dataset.tool;
    const g = this.#geometry();
    if (!g.width) return;
    const x = g.left + this.u * g.width;
    const y = g.top + this.v * g.height;
    this.hero.style.setProperty("--spill-x", `${x.toFixed(1)}px`);
    this.hero.style.setProperty("--spill-y", `${y.toFixed(1)}px`);
    const spot = (g.stage / 100) * 9 * (0.6 + this.level * 0.1);
    this.hero.style.setProperty("--spill-r", `${spot.toFixed(1)}px`);
  }

  /** The cached layout; offsets are hero-relative, so scrolling does not change them. */
  #geometry() {
    if (this.geometry?.width) return this.geometry;
    const h = (this.hero ?? this.root).getBoundingClientRect();
    const s = this.slideRect();
    this.geometry = {
      left: s.left - h.left,
      top: s.top - h.top,
      width: s.width,
      height: s.height,
      stage: this.root.querySelector(".mr-stage").getBoundingClientRect().width,
      canvasWidth: this.trail.clientWidth,
      canvasHeight: this.trail.clientHeight,
    };
    return this.geometry;
  }

  #startTimer() {
    if (!this.timerEl) return;
    this.timerStart = performance.now();
    const tick = () => {
      const s = Math.floor((performance.now() - this.timerStart) / 1000);
      this.timerEl.textContent = `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
    };
    tick();
    this.timerId = setInterval(tick, 1000);
  }

  #clearTrail() {
    this.points = [];
    const c = this.trail;
    c.getContext("2d")?.clearRect(0, 0, c.width, c.height);
  }

  #drawTrail() {
    if (this.trailFrame) return;
    const frame = () => {
      this.trailFrame = 0;
      const c = this.trail;
      const ctx = c.getContext("2d");
      if (!ctx) return;
      const dpr = devicePixelRatio || 1;
      const g = this.#geometry();
      const w = Math.round(g.canvasWidth * dpr);
      const h = Math.round(g.canvasHeight * dpr);
      if (c.width !== w || c.height !== h) {
        c.width = w;
        c.height = h;
      }
      const now = performance.now();
      this.points = this.points.filter((p) => now - p.t < TRAIL_MS);
      ctx.clearRect(0, 0, w, h);
      if (this.points.length < 2 || this.root.dataset.tool !== "laser") return;
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      const base = (w / 100) * 0.9 * (0.6 + this.level * 0.1);
      for (let i = 1; i < this.points.length; i++) {
        const a = this.points[i - 1];
        const b = this.points[i];
        const age = (now - b.t) / TRAIL_MS;
        ctx.strokeStyle = `rgb(255 59 59 / ${(0.55 * (1 - age)).toFixed(3)})`;
        ctx.lineWidth = base * (1 - age * 0.7);
        ctx.beginPath();
        ctx.moveTo(a.u * w, a.v * h);
        ctx.lineTo(b.u * w, b.v * h);
        ctx.stroke();
      }
      this.trailFrame = requestAnimationFrame(frame);
    };
    this.trailFrame = requestAnimationFrame(frame);
  }
}
