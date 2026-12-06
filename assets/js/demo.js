// The demo controller: pointer, touch and keyboard input on the drawn phone go to the gesture
// engine; its outputs go to the scene. During a hold, the pointer is also the phone: its slow
// movement aims the laser or the spotlight (relative, like phone motion), and the aim stays still
// during a flick.

import { Attract } from "./attract.js";
import { PresenterEngine, demoThresholds } from "./gesture.js";
import { Scene } from "./scene.js";

/** Aim gain: moving the pointer this many slide widths moves the aim across the whole slide. */
const AIM_GAIN = 1.1;
const KEY_STEP = 0.04;
/** Pointer speed (px/s, over the last 60 ms) above which aim waits: the move may be a flick. */
const FAST = 300;
const SPEED_WINDOW = 0.06;
const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

const SAY = {
  next: "Next slide",
  previous: "Previous slide",
  laser: "Laser on",
  spotlight: "Spotlight",
  locked: "Spotlight locked",
  unlocked: "Unlocked",
  off: "Laser off",
  bigger: "Bigger",
  smaller: "Smaller",
};

export function startDemo(root, { autoplay = true } = {}) {
  const scene = new Scene(root);
  const surface = scene.surface;
  const engine = new PresenterEngine(demoThresholds(320), 600);
  const off = [];
  let pointer = null; // {id, x, y}: the pointer that holds the phone, in client pixels
  let frame = 0;
  let keyLaser = false;
  let attract = null;
  let aims = []; // the aim of the last half second: {t, u, v}
  let trace = []; // pointer positions of the last SPEED_WINDOW: {t, x, y}
  let held = { dx: 0, dy: 0, t: 0 }; // aim movement that waits while the pointer is fast
  let flicking = false; // a flick changed the tool: its moves are the thumb, never aim
  let stillFrame = true; // the markup's still frame (laser on) shows until the first input

  const now = () => performance.now() / 1000;
  const local = (e) => {
    const r = scene.surfaceRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top, r };
  };

  const fit = () => {
    const r = scene.surfaceRect();
    if (!r.width) return;
    engine.t = demoThresholds(r.width);
    engine.surfaceHeight = r.height;
  };
  fit();
  const resize = new ResizeObserver(fit);
  resize.observe(surface);
  off.push(
    () => resize.disconnect(),
    () => scene.resize.disconnect(),
  );

  // Outputs

  function apply(outputs, from) {
    for (const o of outputs) {
      switch (o.type) {
        case "slide": {
          scene.slide(scene.index + (o.dir === "next" ? 1 : -1));
          const how = from === "up" ? "TAP" : o.dir === "next" ? "SWIPE →" : "SWIPE ←";
          scene.label(`${how} · ${o.dir === "next" ? "NEXT" : "BACK"}`);
          scene.say(SAY[o.dir]);
          break;
        }
        case "tool":
          scene.tool(o.tool, o.locked);
          if (o.tool === "laser") {
            scene.label("HOLD · LASER");
            scene.say(SAY.laser);
          } else if (o.tool === "spotlight") {
            scene.label(o.locked ? "FLICK ↑ · LOCKED" : "FLICK ↑ · SPOTLIGHT");
            scene.say(o.locked ? SAY.locked : SAY.spotlight);
          } else {
            const unlock = from === "up";
            scene.label(unlock ? "TAP · UNLOCKED" : "");
            scene.say(unlock ? SAY.unlocked : SAY.off);
          }
          break;
        case "resize":
          scene.size(scene.level + o.steps);
          scene.label(`SIZE ${scene.level + 1} / 10`);
          scene.say(o.steps > 0 ? SAY.bigger : SAY.smaller);
          break;
        case "haptic":
          scene.haptic(o.kind);
          navigator.vibrate?.(o.kind === "strong" ? 18 : 8);
          break;
        case "hint":
          scene.hint(o.hint);
          break;
      }
    }
  }

  function loop() {
    frame = 0;
    if (!engine.isTracking) return;
    const t = now();
    apply(engine.tick(t), "tick");
    // The pointer stopped after a fast move that was not a flick: the held aim moves now.
    if (t - held.t > SPEED_WINDOW && (held.dx || held.dy || flicking)) releaseAim();
    frame = requestAnimationFrame(loop);
  }

  /** Before the first input, the still frame's laser goes away. */
  function leaveStillFrame() {
    if (!stillFrame) return;
    stillFrame = false;
    if (!attract) scene.clear();
  }

  function aimBy(dx, dy) {
    const s = scene.slideRect();
    scene.aim(scene.u + (dx / s.width) * AIM_GAIN, scene.v + (dy / s.height) * AIM_GAIN);
    aims.push({ t: now(), u: scene.u, v: scene.v });
    aims = aims.filter((a) => now() - a.t < 0.5);
  }

  function releaseAim() {
    const { dx, dy } = held;
    held = { dx: 0, dy: 0, t: 0 };
    if (flicking) {
      flicking = false;
      return;
    }
    if (engine.tool && engine.phase.kind === "holding" && !engine.isSliding) aimBy(dx, dy);
  }

  // Pointer

  function down(e) {
    if (pointer || e.button > 0) return;
    attract?.interrupt();
    leaveStillFrame();
    e.preventDefault();
    surface.setPointerCapture?.(e.pointerId);
    pointer = { id: e.pointerId, x: e.clientX, y: e.clientY };
    const p = local(e);
    scene.thumb(p.x, p.y);
    aims = [{ t: now(), u: scene.u, v: scene.v }];
    trace = [{ t: now(), x: e.clientX, y: e.clientY }];
    held = { dx: 0, dy: 0, t: 0 };
    flicking = false;
    apply(engine.down(p.x, p.y, now()), "down");
    if (!frame) frame = requestAnimationFrame(loop);
  }

  function move(e) {
    if (!pointer || e.pointerId !== pointer.id) return;
    const p = local(e);
    const inside = p.x >= 0 && p.y >= 0 && p.x <= p.r.width && p.y <= p.r.height;
    scene.thumb(inside ? p.x : null, p.y);
    const dx = e.clientX - pointer.x;
    const dy = e.clientY - pointer.y;
    pointer.x = e.clientX;
    pointer.y = e.clientY;
    const t = now();
    // Keep the last point before the window too, at the window's edge: after a still pointer,
    // the first move happened within the window, not over the whole still time.
    trace.push({ t, x: e.clientX, y: e.clientY });
    while (trace.length > 2 && t - trace[1].t > SPEED_WINDOW) trace.shift();
    if (t - trace[0].t > SPEED_WINDOW) trace[0] = { ...trace[0], t: t - SPEED_WINDOW };
    const wasSliding = engine.isSliding;
    const outputs = engine.move(p.x, p.y, t);
    apply(outputs, "move");
    if (engine.isSliding || outputs.some((o) => o.type === "tool")) flicking = true;
    if (!engine.tool || engine.phase.kind !== "holding") return;
    if (engine.isSliding) {
      // A flick is the thumb, not the phone: the aim stays where the flick started.
      held = { dx: 0, dy: 0, t: 0 };
      if (!wasSliding) {
        const from = aims.findLast((a) => a.t <= engine.slideStartedAt) ?? aims[0];
        if (from) scene.aim(from.u, from.v);
      }
      return;
    }
    // A fast pointer may be the start of a flick: hold the aim until the move is known.
    const first = trace[0];
    const span = t - first.t;
    const speed = span > 0 ? Math.hypot(e.clientX - first.x, e.clientY - first.y) / span : 0;
    if (speed > FAST) {
      held = flicking ? { dx: 0, dy: 0, t } : { dx: held.dx + dx, dy: held.dy + dy, t };
      return;
    }
    flicking = false;
    aimBy(held.dx + dx, held.dy + dy);
    held = { dx: 0, dy: 0, t: 0 };
  }

  function up(e) {
    if (!pointer || e.pointerId !== pointer.id) return;
    const p = local(e);
    const from = engine.phase.kind === "holding" ? "release" : "up";
    pointer = null;
    scene.thumb(null);
    apply(e.type === "pointercancel" ? engine.cancel(now()) : engine.up(p.x, p.y, now()), from);
    attract?.idle();
  }

  surface.addEventListener("pointerdown", down);
  surface.addEventListener("pointermove", move);
  surface.addEventListener("pointerup", up);
  surface.addEventListener("pointercancel", up);
  // A long press must not open a menu or select text.
  surface.addEventListener("contextmenu", (e) => e.preventDefault());
  off.push(() => {
    surface.removeEventListener("pointerdown", down);
    surface.removeEventListener("pointermove", move);
    surface.removeEventListener("pointerup", up);
    surface.removeEventListener("pointercancel", up);
  });

  // Keyboard: arrows and Space change slides; hold L for the laser (arrows aim while it is on);
  // S locks or unlocks the spotlight; + and - resize.

  /** The action for a key, or null for a key the demo does not use (Tab, Shift, Esc ...). */
  function keyAction(e) {
    const key = e.key.toLowerCase();
    const aiming = keyLaser || engine.locked;
    const slide = (dir) => () =>
      apply(
        [
          { type: "slide", dir },
          { type: "haptic", kind: "tick" },
        ],
        "up",
      );
    if (aiming && key.startsWith("arrow")) {
      const d = { arrowleft: [-1, 0], arrowright: [1, 0], arrowup: [0, -1], arrowdown: [0, 1] }[
        key
      ];
      return () => scene.aim(scene.u + d[0] * KEY_STEP, scene.v + d[1] * KEY_STEP);
    }
    if (key === "arrowright" || key === " " || key === "pagedown") return slide("next");
    if (key === "arrowleft" || key === "pageup") return slide("previous");
    if (key === "l" && !e.repeat && !engine.locked) {
      return () => {
        keyLaser = true;
        apply(
          [
            { type: "tool", tool: "laser", locked: false },
            { type: "haptic", kind: "toolOn" },
          ],
          "key",
        );
      };
    }
    if (key === "s" && !e.repeat) {
      return () => {
        if (engine.locked) {
          engine.reset();
          apply([{ type: "tool", tool: null, locked: false }], "up");
        } else {
          apply(engine.lock(), "key");
        }
      };
    }
    if (key === "+" || key === "=" || key === "-") {
      return () => apply([{ type: "resize", steps: key === "-" ? -1 : 1 }], "key");
    }
    return null;
  }

  function keydown(e) {
    if (e.target !== root || e.metaKey || e.ctrlKey || e.altKey) return;
    const action = keyAction(e);
    if (!action) return; // Tab and the other keys keep their normal job, and the loop plays on.
    e.preventDefault();
    attract?.interrupt();
    leaveStillFrame();
    action();
    if (!keyLaser) attract?.idle();
  }

  function keyup(e) {
    if (e.key.toLowerCase() !== "l" || !keyLaser) return;
    releaseKeyLaser();
  }

  function releaseKeyLaser() {
    keyLaser = false;
    // A spotlight locked with S stays on, as a locked tool stays on when the thumb lifts.
    if (!engine.locked) apply([{ type: "tool", tool: null, locked: false }], "release");
    attract?.idle();
  }

  // Focus left the demo while L was down: the keyup never comes here.
  function blur() {
    if (keyLaser) releaseKeyLaser();
  }

  root.addEventListener("keydown", keydown);
  root.addEventListener("keyup", keyup);
  root.addEventListener("blur", blur);
  off.push(() => {
    root.removeEventListener("keydown", keydown);
    root.removeEventListener("keyup", keyup);
    root.removeEventListener("blur", blur);
  });

  // The live link line: a small jitter, like a real link.
  if (!still()) {
    const id = setInterval(() => {
      if (!document.hidden) scene.ping(7 + Math.floor(Math.random() * 6));
    }, 1300);
    off.push(() => clearInterval(id));
  }

  const demo = {
    engine,
    scene,
    get attract() {
      return attract;
    },
    /** Clears the gesture state when the visitor takes over from the attract loop. */
    resetInput() {
      engine.reset();
      keyLaser = false;
    },
    destroy() {
      cancelAnimationFrame(frame);
      attract?.interrupt();
      off.forEach((f) => f());
    },
  };

  if (autoplay && !still()) startAttract();

  function startAttract() {
    attract = new Attract(scene, { onInterrupt: () => demo.resetInput() });
    const toggle = root.querySelector("[data-mr-attract-toggle]");
    if (toggle) {
      toggle.hidden = false;
      const press = () => {
        const paused = !attract.userPaused;
        attract.setUserPaused(paused);
        // The label says the action; a pressed state would say it a second time.
        toggle.textContent = paused ? "Play" : "Pause";
      };
      toggle.addEventListener("click", press);
      off.push(() => toggle.removeEventListener("click", press));
    }
    // The loop stands still when the hero is off screen or the tab is hidden. Tracked on
    // scroll, as facet does.
    const hero = scene.hero ?? root;
    const check = () => {
      const r = hero.getBoundingClientRect();
      attract.setHidden(document.hidden || r.bottom < 120 || r.top > innerHeight - 80);
    };
    addEventListener("scroll", check, { passive: true });
    addEventListener("resize", check);
    document.addEventListener("visibilitychange", check);
    off.push(() => {
      removeEventListener("scroll", check);
      removeEventListener("resize", check);
      document.removeEventListener("visibilitychange", check);
    });
    check();
    attract.start();
  }

  return demo;
}

const root = document.getElementById("demo");
if (root) {
  const params = new URLSearchParams(location.search);
  const demo = startDemo(root, { autoplay: !params.has("noauto") });
  if (params.has("test")) window.__mrDemo = demo;
}
