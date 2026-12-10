// Apple Music's web player, driven like an Apple TV: arrows move a highlight, Enter opens or plays, Escape goes
// back (and closes it from the first screen), S opens search, the controller's Options button opens a keyboard.
// Couch injects this (apps.json "tv_script").
(() => {
  if (window.top !== window || window.couchNav) return;
  window.couchNav = true;
  const ROW = '[data-testid="track-list-item"], .songs-list-row';
  const TARGETS = 'a[href], button, input, textarea, [role="button"], [role="link"], [role="menuitem"], ' +
    '[role="option"], [role="tab"], ' + ROW;
  let current = null, ring = null, moved = false;

  // every match, inside web components' shadow roots too
  const deep = (root, selector, out = []) => {
    for (const el of root.querySelectorAll("*")) {
      if (el.matches(selector)) out.push(el);
      if (el.shadowRoot) deep(el.shadowRoot, selector, out);
    }
    return out;
  };
  const up = el => el.parentNode || el.host;
  const shown = el => {
    const r = el.getBoundingClientRect();
    return r.width > 8 && r.height > 8 && !el.disabled &&
      el.checkVisibility({ opacityProperty: true, visibilityProperty: true });
  };
  const dialog = () => deep(document, 'dialog[open], [aria-modal="true"], [role="dialog"]').find(shown);
  // only the outermost of nested targets: a song row, not each little button in it
  const targets = () => {
    const found = new Set(deep(dialog() || document, TARGETS).filter(shown));
    return [...found].filter(el => {
      for (let n = up(el); n; n = up(n)) if (found.has(n)) return false;
      return true;
    });
  };
  const focused = () => {
    let a = document.activeElement;
    while (a?.shadowRoot?.activeElement) a = a.shadowRoot.activeElement;
    return a;
  };
  const typing = () => !!focused()?.matches("input, textarea");
  // where the highlight starts: the first thing on screen in the page itself, not the sidebar or player bar
  const first = list => {
    const onScreen = el => {
      const r = el.getBoundingClientRect();
      return r.top >= 0 && r.bottom <= innerHeight && r.left >= 0;
    };
    return list.find(el => el.closest("main") && onScreen(el)) || list.find(onScreen) || list[0];
  };

  const nearest = (from, list, dir) => {
    const a = from.getBoundingClientRect(), sideways = dir === "left" || dir === "right";
    let best = null, bestScore = Infinity;
    for (const el of list) {
      if (el === from) continue;
      const b = el.getBoundingClientRect();
      const gap = { left: a.left - b.right, right: b.left - a.right, up: a.top - b.bottom, down: b.top - a.bottom }[dir];
      const dx = (b.left + b.right - a.left - a.right) / 2, dy = (b.top + b.bottom - a.top - a.bottom) / 2;
      const ahead = { left: -dx, right: dx, up: -dy, down: dy }[dir];
      const size = sideways ? Math.min(a.width, b.width) : Math.min(a.height, b.height);
      if (ahead < 4 || gap < -size / 2) continue;
      const apart = sideways ? Math.max(0, b.top - a.bottom, a.top - b.bottom)
        : Math.max(0, b.left - a.right, a.left - b.right);
      const score = Math.max(0, gap) + apart * (sideways ? 10 : 3) + Math.abs(sideways ? dy : dx) * 0.1;
      if (score < bestScore) { best = el; bestScore = score; }
    }
    return best;
  };

  const point = el => {
    if (typing() && focused() !== el) focused().blur();
    current = el;
    el.scrollIntoView({ block: "center", inline: "nearest", behavior: "smooth" });
    if (el.matches("input, textarea")) el.focus({ preventScroll: true });
  };
  const alive = () => {
    if (!current?.isConnected || !shown(current)) return false;
    const d = dialog();
    if (!d) return true;
    for (let n = current; n; n = up(n)) if (n === d) return true;
    return false;
  };

  const search = () => {
    const box = () => deep(document, 'input[type="search"], input[data-testid="search-input__text-field"]').find(shown);
    if (!box()) deep(document, 'a[href*="/search"]').find(shown)?.click();
    setTimeout(() => { const b = box(); if (b) point(b); }, 700);
  };

  // On-screen keyboard for signing in and searching. Couch calls couchKeyboard with each controller button:
  // Options opens it, and while it's open it takes them all. It only says what to type; Couch sends the real
  // keystroke, which also reaches Apple's sign-in frame (another site, closed to this script).
  const CHARS = [["1234567890", "qwertyuiop", "asdfghjkl@", "zxcvbnm._-"],
    ["!@#$%^&*()", "-_=+[]{}\\|", ";:'\"`~<>?/", ",."]];
  const COMMANDS = [["Shift (L1)", "shift"], ["#+= (L2)", "symbols"], ["Space (△)", "space"],
    ["Delete (□)", "backspace"], ["Next box (R1)", "tab"], ["Enter (R2)", "enter"], ["Close (○)", "close"]];
  const BUTTONS = { b: "close", options: "close", x: "backspace", y: "space", l1: "shift", l2: "symbols",
    r1: "tab", r2: "enter" };
  let kb = null;
  const keys = () => CHARS[+kb.symbols]
    .map(row => [...(kb.shift ? row.toUpperCase() : row)].map(c => [c, c])).concat([COMMANDS]);
  const draw = () => kb.box.replaceChildren(...keys().map((row, r) => {
    const line = document.createElement("div");
    line.style.cssText = "display:flex;gap:6px;justify-content:center";
    line.append(...row.map(([label], c) => {
      const key = document.createElement("div"), on = r === kb.row && c === kb.col;
      key.textContent = label;
      key.style.cssText = "min-width:56px;padding:0 10px;line-height:38px;text-align:center;border-radius:8px;" +
        (on ? "background:#fff;color:#000" : "background:#3a3a3c;color:#fff");
      return key;
    }));
    return line;
  }));
  // fields showing now; a pop-up frame of this site (sign-in) comes before the page behind it
  const fields = root => deep(root, "iframe").filter(f => f.contentDocument && shown(f))
    .flatMap(f => fields(f.contentDocument))
    .concat(deep(root, "input:not([type=hidden]), textarea").filter(shown));
  const focusField = () => {
    for (let a = document.activeElement; a; a = a.shadowRoot?.activeElement || a.contentDocument?.activeElement) {
      if (a.matches("input, textarea")) return;  // already in one
      if (a.tagName === "IFRAME" && !a.contentDocument && a.getBoundingClientRect().height) return;  // Apple's own
    }
    fields(document)[0]?.focus();
  };
  window.couchKeyboard = button => {
    if (!kb) {
      if (button !== "options") return null;
      kb = { row: 1, col: 0, shift: false, symbols: false, box: document.createElement("div") };
      kb.box.id = "couch-keyboard";
      kb.box.popover = "manual";  // the top layer: over the site's own pop-ups, without taking focus
      kb.box.style.cssText = "position:fixed;inset:auto 0 0 0;width:auto;margin:0;border:0;padding:10px;" +
        "display:flex;flex-direction:column;gap:6px;background:rgba(20,20,22,.96);pointer-events:none;" +
        "font:600 19px -apple-system,'Segoe UI',sans-serif";
      document.documentElement.append(kb.box);
      kb.box.showPopover();
      focusField();
      draw();
      return { open: true };
    }
    let rows = keys();
    if (button === "up" || button === "down") {
      const width = rows[kb.row].length;
      kb.row = (kb.row + (button === "up" ? rows.length - 1 : 1)) % rows.length;
      kb.col = Math.floor((kb.col + 0.5) / width * rows[kb.row].length);  // stay under the same spot
    } else if (button === "left" || button === "right") {
      const width = rows[kb.row].length;
      kb.col = (kb.col + (button === "left" ? width - 1 : 1)) % width;
    }
    const does = button === "a" ? rows[kb.row][kb.col][1] : BUTTONS[button];
    const said = { open: true };
    if (does === "close") {
      kb.box.remove();
      kb = null;
      return { open: false };
    } else if (does === "shift") kb.shift = !kb.shift;
    else if (does === "symbols") {
      kb.symbols = !kb.symbols;
      rows = keys();
      kb.col = Math.min(kb.col, rows[kb.row].length - 1);
    } else if (does === "space") said.text = " ";
    else if (does?.length === 1) {
      said.text = does;
      kb.shift = false;  // one capital, like a phone
    } else if (does) said.key = does;
    draw();
    return said;
  };

  addEventListener("keydown", e => {
    if (!e.isTrusted || e.ctrlKey || e.altKey || e.metaKey) return;
    const dir = { ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right" }[e.key];
    if (dir) {
      moved = true;
      if (typing() && (dir === "left" || dir === "right")) return;
      const list = targets();
      const next = alive() ? nearest(current, list, dir) : first(list);
      if (next) point(next);
    } else if (e.key === "Enter") {
      if (typing() || !alive()) return;
      if (current.matches(ROW)) current.dispatchEvent(new MouseEvent("dblclick", { bubbles: true, composed: true }));
      else current.click();
    } else if (e.key === "Escape") {
      if (dialog()) return;  // the page closes its own pop-up
      if (typing()) focused().blur();
      else if (/^\/([a-z]{2}\/?)?(home|new)?\/?$/.test(location.pathname)) window.couchExit?.("");
      else history.back();
    } else if (e.key.toLowerCase() === "s" && !typing()) {
      search();
    } else return;
    e.preventDefault();
    e.stopImmediatePropagation();
  }, true);

  // shortcut: a pop-up opened with showModal() draws over the highlight; move the ring inside it if that happens
  setInterval(() => {
    if (!document.body) return;
    if (!ring) {
      ring = document.createElement("div");
      ring.id = "couch-ring";
      ring.style.cssText = "position:fixed;pointer-events:none;z-index:2147483647;border:4px solid #fff;" +
        "border-radius:12px;box-shadow:0 0 0 2px rgba(0,0,0,.6),0 10px 34px rgba(0,0,0,.7);transition:all .12s ease-out";
    }
    if (!ring.isConnected) document.documentElement.append(ring);
    // until the first press, follow the page as it loads (the sidebar appears before the content)
    if (!moved || !current?.isConnected) current = first(targets()) || null;
    // no ring behind the keyboard or a pop-up frame
    const on = !kb && document.activeElement?.tagName !== "IFRAME" && !!current && shown(current);
    ring.style.display = on ? "block" : "none";
    if (!on) return;
    const r = current.getBoundingClientRect();
    Object.assign(ring.style, { left: `${r.left - 6}px`, top: `${r.top - 6}px`,
      width: `${r.width + 4}px`, height: `${r.height + 4}px` });
  }, 150);
})();
