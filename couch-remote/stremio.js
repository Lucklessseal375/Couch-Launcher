// Couch runs this in Stremio's page (apps.json "page_script") every half second until it returns true.
(() => {
  // Not waiting for the Board: Stremio can open on "Who's watching?" first, and nothing here worked there.
  if (!window.core || !document.head || !document.body) return false;  // not loaded yet
  if (window.couchReady) return true;  // already set up (its tile pressed again while it was open)
  window.couchReady = true;
  // The selection as a soft glow and a lift, as in Couch, instead of Stremio's white ring and outlines.
  // Class names are matched by prefix: Stremio adds a hash to each.
  const css = document.createElement('style');
  css.textContent = `
    [class*=poster-container] { transition: transform 150ms ease-out, box-shadow 150ms ease-out; }
    [class*=meta-item-container]:focus-within [class*=poster-container] {
      box-shadow: 0 0.5rem 2.2rem 0.3rem rgba(123, 91, 245, 0.8) !important;
      transform: scale(1.06);
    }
    [data-couch-click]:focus { outline: none !important; }
    [data-couch-click] [class*=avatar-wrapper] { transition: transform 150ms ease-out, box-shadow 150ms ease-out; border-radius: 50%; }
    [data-couch-click]:focus [class*=avatar-wrapper] {
      box-shadow: 0 0 2.2rem 0.4rem rgba(123, 91, 245, 0.9) !important;
      transform: scale(1.08);
    }
    [data-couch-click]:focus [class*=header] { color: #fff !important; opacity: 1 !important; }
    [class*=button-container]:not([class*=meta-item-link]):focus,
    [class*=button-container]:not([class*=meta-item-link]):focus-visible {
      outline: none !important;
      box-shadow: 0 0 1.4rem 0.25rem rgba(123, 91, 245, 0.85) !important;
    }`;
  document.head.append(css);
  // Selected by keys, an item with a title shows it in a white-bordered box under it; the title is
  // already printed there. Strip titles, including the ones Stremio adds or sets again later.
  const untitle = n => {
    if (n.removeAttribute) n.removeAttribute('title');
    if (n.querySelectorAll) n.querySelectorAll('[title]').forEach(e => e.removeAttribute('title'));
  };
  untitle(document.body);
  new MutationObserver(ms => ms.forEach(m => m.type === 'attributes' ? untitle(m.target) : m.addedNodes.forEach(untitle)))
    .observe(document.body, {childList: true, subtree: true, attributes: true, attributeFilter: ['title']});
  // Arrow keys move the selection to the nearest item that way anywhere on the page, as on a TV, and the
  // page glides to keep it in the middle. Stremio's own arrows only reach items already on screen: Up
  // stalled once the row above had scrolled away, and the side menu and search were out of reach.
  // Its video player keeps its arrows (seek, volume); a text box keeps left and right for its caret.
  if (!window.couchNav) {
    window.couchNav = true;
    const DIRS = {ArrowUp: [0, -1], ArrowDown: [0, 1], ArrowLeft: [-1, 0], ArrowRight: [1, 0]};
    // not the invisible file drop zone that covers the page (Enter there opens a file picker)
    // nor links out to websites (the IMDb rating, store sources): they open a web browser over the TV
    const FOCUSABLE = 'a[href]:not([href^="http"]), button, input:not([type=file]), textarea, select, ' +
      '[tabindex]:not([tabindex="-1"]):not([href^="http"])';
    const LAYER = '[role=dialog], [role=menu], [class*=modal-container], [class*=menu-container]';  // open menus keep the selection in
    const usable = e => {
      const r = e.getBoundingClientRect();
      return r.width > 0 && r.height > 0 && r.left >= -2 && r.right <= innerWidth + 2 && !e.disabled &&
        getComputedStyle(e).visibility !== 'hidden' && !e.closest('[aria-hidden=true]');
    };
    addEventListener('keydown', ev => {
      const d = DIRS[ev.key];
      if (!d || ev.altKey || ev.ctrlKey || location.hash.startsWith('#/player')) return;
      const a = document.activeElement && document.activeElement !== document.body ? document.activeElement : null;
      if (a && d[0] && /^(INPUT|TEXTAREA)$/.test(a.tagName)) return;
      const NAV = '[class*=nav-tab-button]';  // the side menu: reached with Left only, never by falling into it
      const inNav = a && a.matches(NAV);  // up and down in the side menu stay in it
      const all = [...((a && a.closest(LAYER)) || document).querySelectorAll(FOCUSABLE)]
        .filter(e => e !== a && usable(e) && (inNav ? !d[1] || e.matches(NAV) : d[0] < 0 || !e.matches(NAV)));
      let next;
      if (!a) {  // nothing selected yet: the first title
        next = all.find(e => e.matches('[class*=meta-item-link]')) || all[0];
      } else {
        const r = a.getBoundingClientRect(), cx = r.left + r.width / 2, cy = r.top + r.height / 2;
        let ways = all.map(e => {
          const c = e.getBoundingClientRect();
          const gap = d[0] > 0 ? c.left - r.right : d[0] < 0 ? r.left - c.right : d[1] > 0 ? c.top - r.bottom : r.top - c.bottom;
          const off = d[0] ? Math.abs(c.top + c.height / 2 - cy) : Math.abs(c.left + c.width / 2 - cx);
          // in line: shares some height (moving sideways) or width (moving up or down) with the current item
          const inline = d[0] ? c.top < r.bottom && c.bottom > r.top : c.left < r.right && c.right > r.left;
          return {e, gap, off, inline};
        }).filter(w => w.gap >= -4);  // wholly on that side
        // stay in this row or column if anything that way is in it, else the nearest item not far out of line
        // (up from the first row reaches the search bar, which sits well to the side)
        ways = ways.some(w => w.inline) ? ways.filter(w => w.inline) : ways.filter(w => w.off < (d[0] ? innerHeight / 2 : innerWidth * 0.6));
        if (ways.length) {  // the nearest row or column that way, then the item in it most in line
          const band = Math.min(...ways.map(w => w.gap)) + (d[0] ? r.width : r.height) / 2;
          next = ways.filter(w => w.gap <= band).sort((p, q) => p.off - q.off || p.gap - q.gap)[0].e;
        }
      }
      // Right at the end of a Board row: its See All (it sits above the row's end, out of the d-pad's way)
      if (!next && d[0] > 0 && a) next = a.closest('[class*=board-row]')?.querySelector('[class*=see-all]');
      ev.preventDefault();
      ev.stopImmediatePropagation();
      if (!next) {  // nothing that way: up and down glide the page (long text), sideways stays put
        let s = a && a.parentElement;
        while (s && !(s.scrollHeight > s.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(s).overflowY))) s = s.parentElement;
        if (d[1]) (s || document.scrollingElement).scrollBy({top: d[1] * innerHeight * 0.4, behavior: 'smooth'});
        return;
      }
      next.focus({preventScroll: true});
      // a single press glides; a held direction (moves under 150 ms apart) keeps up instead of trailing
      const now = performance.now(), held = now - (window.couchLastMove || 0) < 150;
      window.couchLastMove = now;
      next.scrollIntoView({behavior: held ? 'instant' : 'smooth', block: 'center', inline: 'nearest'});
    }, true);

    // Every page starts with something selected: back on a page, the item you left it from (back from a
    // title, the poster you opened); on a new one, its first item. Stremio selects nothing after a move.
    const sig = e => (e.getAttribute('aria-label') || e.textContent || '').trim().slice(0, 60);
    const left = {};  // page address: the selected item there, by position and label
    addEventListener('focusin', ev => {
      if (ev.target.tagName === 'INPUT' || ev.target.closest('#couch-kb')) return;  // the search box and keyboard aren't places to come back to
      left[location.hash] ={i: [...document.querySelectorAll(FOCUSABLE)].indexOf(ev.target), sig: sig(ev.target)};
    }, true);
    // Anything selected off screen comes into view: Stremio selects the source you used last once its add-on
    // answers, seconds after the page opens, without scrolling to it (it was 13,000 px down a long list).
    addEventListener('focusin', ev => requestAnimationFrame(() => {
      const r = ev.target.getBoundingClientRect();
      if (document.activeElement === ev.target && r.height && (r.bottom < 0 || r.top > innerHeight)) {
        ev.target.scrollIntoView({block: 'center', inline: 'nearest'});
      }
    }), true);
    const settle = () => {
      let tries = 0, stable = 0, shape = '';
      const old = document.activeElement;  // the item pressed on the page being left; it lingers a moment
      const t = setInterval(() => {
        const a = document.activeElement, m = left[location.hash];
        // something is selected, unless it's only the search box Stremio selects by itself, back on a page
        // where you had picked a result
        // (the player needs nothing selected; an empty search page keeps its box, for the keyboard)
        if (++tries > 30 || location.hash.startsWith('#/player') || location.hash === '#/search') return clearInterval(t);
        if (a && a !== document.body && a !== old && a.isConnected && !(m && a.tagName === 'INPUT')) {
          // Stremio's own pick (the source you used last) can be far down a long list: bring it into view
          const r = a.getBoundingClientRect();
          if (r.top < 0 || r.bottom > innerHeight) a.scrollIntoView({block: 'center', inline: 'nearest'});
          return clearInterval(t);
        }
        const every = [...document.querySelectorAll(FOCUSABLE)], all = every.filter(usable);
        let e = m && every[m.i] && sig(every[m.i]) === m.sig && usable(every[m.i]) ? every[m.i] : m && all.find(x => sig(x) === m.sig);
        if (!e) {
          // the page may still be filling in (sources arrive add-on by add-on): wait until it holds still
          const now = all.length + '|' + (all[0] ? sig(all[0]) : '');
          stable = now === shape ? stable + 1 : 0;
          shape = now;
          if (tries < 8 || (stable < 4 && tries < 30)) return;
          // the first poster, episode or source in reading order (not a link out to a website, which opens a
          // browser), else the first item past the side menu and header
          const box = x => x.getBoundingClientRect();
          const main = all.filter(x => box(x).left > 90 && box(x).top > 70).sort((p, q) => box(p).top - box(q).top || box(p).left - box(q).left);
          e = main.find(x => x.matches('[data-couch-click][class*=selected]')) ||  // "Who's watching?": the profile in use
            main.find(x => x.matches('[class*=meta-item-link], [class*=label-container]:not([href^=http])')) || main[0];
        }
        if (!e) return;
        clearInterval(t);
        e.focus({preventScroll: true});
        e.scrollIntoView({block: 'center', inline: 'nearest'});
      }, 100);
    };
    let page = location.hash, pageAt = 0, keyAt = 0;  // Stremio opens pages with pushState, which fires no event: watch the address
    addEventListener('keydown', ev => { if (ev.isTrusted) keyAt = performance.now(); }, true);
    let boardSeen = false;
    setInterval(() => {
      if (location.hash !== page) { page = location.hash; pageAt = performance.now(); settle(); }
      // "Who's watching?": its profiles are plain boxes the d-pad can't reach; make them selectable (✕ picks one)
      const tiles = [...document.querySelectorAll('[class*=profiles-wrapper] > [class*=profile-]:not([data-couch-click])')];
      tiles.forEach(e => { e.tabIndex = 0; e.dataset.couchClick = '1'; });
      // The Board, once it shows (after the profiles, if they came first): Stremio loads a row only once scrolling
      // rests for 0.3 s, so a held d-pad stopped at the last loaded row. Load them all.
      const board = !boardSeen && document.querySelector('[class*=board-row]');
      if (board) {
        boardSeen = true;
        core.dispatch({action: 'CatalogsWithExtra', args: {action: 'LoadRange', args: {start: 0, end: 1000}}}, 'board');
      }
      // the profiles or the Board appeared without the address changing: select something there
      if ((tiles.length || board) && (!document.activeElement || document.activeElement === document.body)) {
        pageAt = performance.now();
        settle();
      }
      // while a page fills in, before you press anything, the selection stays in view: sources arriving
      // above Stremio's pick (the one you used last) pushed it off screen
      const a = document.activeElement, now = performance.now();
      if (a && a !== document.body && keyAt < pageAt && now - pageAt < 8000) {
        const r = a.getBoundingClientRect();
        if (r.height && (r.bottom < 0 || r.top > innerHeight)) a.scrollIntoView({block: 'center', inline: 'nearest'});
      }
    }, 150);
    settle();
  }

  // ○ (Backspace) goes back on every page. Stremio's own Backspace does nothing on some (See All lists),
  // so you were stuck there; an open menu or dialog still gets it first, to close. The keyboard, open,
  // takes it before this.
  if (!window.couchBack) {
    window.couchBack = true;
    // ✕ never opens a website (a browser would cover the TV, out of the controller's reach), even on a
    // link Stremio selected itself
    addEventListener('keydown', ev => {
      const a = document.activeElement;
      if (ev.key === 'Enter' && a && a.closest('a[href^="http"]')) { ev.preventDefault(); ev.stopImmediatePropagation(); }
      // ✕ on a box made selectable here (a profile) clicks it, as the mouse would
      if (ev.key === 'Enter' && a && a.dataset.couchClick) { ev.preventDefault(); ev.stopImmediatePropagation(); a.click(); }
    }, true);
    addEventListener('keydown', ev => {
      if (ev.key !== 'Backspace' || !ev.isTrusted || document.getElementById('couch-kb')) return;
      const layer = [...document.querySelectorAll('[role=dialog], [class*=modal-container], [class*=menu-layer]')]
        .some(e => e.getBoundingClientRect().height > 0);
      if (layer) return;
      ev.preventDefault();
      ev.stopImmediatePropagation();
      const from = location.hash;
      history.back();
      // nothing to go back to (Stremio can open a side-menu page in place of the last one): the Board
      setTimeout(() => { if (location.hash === from) location.replace('#/'); }, 400);
    }, true);
  }

  // In the player, △ turns subtitles on and off and R1 plays the next episode: Couch sends F13 and F14 for
  // them (apps.json keys), and they become Stremio's own shortcuts, C and Shift+N.
  if (!window.couchPlayerKeys) {
    window.couchPlayerKeys = true;
    const PLAYER = {F13: {key: 'c', code: 'KeyC', keyCode: 67}, F14: {key: 'N', code: 'KeyN', keyCode: 78, shiftKey: true}};
    addEventListener('keydown', ev => {
      const k = PLAYER[ev.key];
      if (!k) return;
      ev.preventDefault();
      ev.stopImmediatePropagation();
      if (location.hash.startsWith('#/player')) {
        (document.activeElement || document.body).dispatchEvent(new KeyboardEvent('keydown', {...k, bubbles: true}));
      }
    }, true);
  }

  // An on-screen keyboard for text boxes (search), PS5-style: ✕ on a text box opens it (an empty search
  // page opens it by itself), the arrows move over the keys, ✕ types, □ deletes, ○ closes. It types into
  // Stremio's own box, so Stremio searches as if typed on a real keyboard.
  if (!window.couchKeyboard) {
    window.couchKeyboard = true;
    const ROWS = ['1234567890', 'qwertyuiop', "asdfghjkl'", 'zxcvbnm,.-'];
    const kcss = document.createElement('style');
    kcss.textContent = `
      #couch-kb { position: fixed; left: 50%; bottom: 4vh; transform: translateX(-50%); z-index: 2147483647;
        padding: 1.6rem 1.8rem 1.2rem; border-radius: 1.6rem; background: rgba(20, 16, 44, 0.9);
        backdrop-filter: blur(24px); box-shadow: 0 1.5rem 4rem rgba(0, 0, 0, 0.6); font-family: inherit;
        animation: couch-kb-in 180ms ease-out; }
      @keyframes couch-kb-in { from { opacity: 0; transform: translate(-50%, 2rem); } }
      #couch-kb .text { min-height: 2.6rem; margin: 0 0.3rem 1.1rem; padding: 0.5rem 1rem; border-radius: 0.8rem;
        background: rgba(255, 255, 255, 0.08); color: #fff; font-size: 1.7rem; white-space: pre; overflow: hidden; }
      #couch-kb .text::after { content: ''; display: inline-block; width: 2px; height: 1.6rem; margin-left: 2px;
        vertical-align: -0.2rem; background: #a58bff; animation: couch-kb-caret 1s steps(1) infinite; }
      @keyframes couch-kb-caret { 50% { opacity: 0; } }
      #couch-kb .row { display: flex; justify-content: center; gap: 0.5rem; margin-bottom: 0.5rem; }
      #couch-kb button { width: 4.4rem; height: 4.4rem; border: 0; border-radius: 0.9rem; font: inherit;
        font-size: 1.6rem; color: #fff; background: rgba(255, 255, 255, 0.1); outline: none;
        transition: transform 120ms ease-out, box-shadow 120ms ease-out, background 120ms; }
      #couch-kb button.wide { width: 14rem; font-size: 1.3rem; }
      #couch-kb button.go { background: #7b5bf5; }
      #couch-kb button:focus { background: rgba(165, 139, 255, 0.45); transform: scale(1.1);
        box-shadow: 0 0 1.4rem 0.25rem rgba(123, 91, 245, 0.85); }
      #couch-kb button.go:focus { background: #8f74ff; }
      #couch-kb .hint { margin-top: 0.7rem; text-align: center; color: rgba(255, 255, 255, 0.55); font-size: 1.1rem; }`;
    document.head.append(kcss);
    let kb = null, box = null;
    const setValue = v => {  // as typing would: React only notices an input event
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(box, v);
      box.dispatchEvent(new Event('input', {bubbles: true}));
      kb.querySelector('.text').textContent = v;
    };
    const close = () => {
      if (!kb) return;
      kb.remove();
      kb = null;
      box.focus({preventScroll: true});
    };
    const submit = () => {
      const b = box, q = b.value.trim();
      close();
      b.blur();  // the results get the selection
      if (location.hash.startsWith('#/search')) {
        // in place of the search page, not on top of it: one ○ from the results goes back where you came from
        location.replace('#/search?search=' + encodeURIComponent(q));
      } else {  // another text box: as Enter would
        b.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true}));
      }
    };
    const press = k => {
      if (k === 'space') setValue(box.value + ' ');
      else if (k === 'delete') setValue(box.value.slice(0, -1));
      else if (k === 'search') submit();
      else setValue(box.value + k);
    };
    const open = input => {
      box = input;
      kb = document.createElement('div');
      kb.id = 'couch-kb';
      kb.setAttribute('role', 'dialog');  // the arrows stay inside it
      const text = document.createElement('div');
      text.className = 'text';
      text.textContent = input.value;
      kb.append(text);
      const key = (k, label, cls) => {
        const b = document.createElement('button');
        b.textContent = label;
        if (cls) b.className = cls;
        b.addEventListener('click', () => press(k));
        return b;
      };
      for (const r of [...ROWS.map(s => [...s].map(c => key(c, c))),
                       [key('space', 'Space', 'wide'), key('delete', '⌫', ''), key('search', 'Search', 'wide go')]]) {
        const row = document.createElement('div');
        row.className = 'row';
        row.append(...r);
        kb.append(row);
      }
      const hint = document.createElement('div');
      hint.className = 'hint';
      hint.textContent = '✕ type  ·  □ delete  ·  ○ close';
      hint.style.whiteSpace = 'pre';
      kb.append(hint);
      document.body.append(kb);
      kb.querySelectorAll('.row')[1].firstChild.focus({preventScroll: true});  // q
    };
    const isText = e => e && e.tagName === 'INPUT' && /^(text|search|)$/.test(e.type) || (e && e.tagName === 'TEXTAREA');
    addEventListener('keydown', ev => {
      if (!ev.isTrusted) return;  // our own Enter that submits the search
      if (kb) {
        if (ev.key === 'Backspace' || ev.key === 'Escape') close();  // ○
        else if (ev.key === ' ') press('delete');  // □
        else if (ev.key !== 'Enter' && !ev.key.startsWith('Arrow')) return;  // ✕ is Enter: the key's own click
        if (ev.key !== 'Enter' && !ev.key.startsWith('Arrow')) ev.preventDefault();
        if (!ev.key.startsWith('Arrow')) ev.stopImmediatePropagation();  // not Stremio's (Backspace is its back)
      } else if (ev.key === 'Enter' && isText(document.activeElement)) {
        ev.preventDefault();
        ev.stopImmediatePropagation();
        open(document.activeElement);
      }
    }, true);
    addEventListener('keyup', ev => { if (kb && ev.key === ' ') ev.preventDefault(); }, true);  // no click from □
    // an empty search page: straight to typing
    let was = '';
    setInterval(() => {
      if (location.hash === was) return;
      was = location.hash;
      if (was === '#/search') setTimeout(() => {
        const a = document.activeElement;
        if (!kb && location.hash === '#/search' && isText(a) && !a.value) open(a);
      }, 900);
    }, 150);
  }
  return true;
})()
