// Injected into the live dashboard while recording: chapter tag, caption, console and full-frame cards.
(() => {
  if (window.stage) return;
  const css = document.createElement('style');
  css.textContent = `
  #st-chap{position:fixed;left:40px;top:30px;z-index:900;font:600 24px -apple-system,sans-serif;letter-spacing:3px;
    text-transform:uppercase;color:#ffb020;background:#0d0e11cc;border:1px solid #ffb02055;border-radius:12px;padding:10px 18px;display:none}
  #st-cap{position:fixed;left:50%;transform:translateX(-50%);top:24px;z-index:900;max-width:1000px;text-align:center;
    font:500 31px/1.3 -apple-system,sans-serif;color:#fff;background:#0d0e11dd;border-radius:16px;padding:14px 26px;display:none}
  #st-con{position:fixed;left:50%;transform:translateX(-50%);top:792px;width:1280px;z-index:900;
    font:500 23px/1.45 ui-monospace,Menlo,monospace;color:#cfd2d8;background:#0b0c0fe6;border:1px solid #262a30;border-radius:16px;padding:12px 20px;display:none}
  #st-con div{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  #st-con .ear b{color:#6fb7ff} #st-con .qnx b{color:#ffb020} #st-con .ok{color:#5fd38a} #st-con .no{color:#ff6b6b}
  #st-panel{position:fixed;left:50%;transform:translateX(-50%);top:150px;width:1240px;z-index:950;display:none;
    font:500 36px/1.3 -apple-system,sans-serif;color:#e9eaec;background:#0b0c0ff2;border:1px solid #ffb02066;border-radius:24px;padding:34px 44px}
  #st-panel .big{font-size:96px;font-weight:800;color:#ffb020;letter-spacing:-2px;line-height:1}
  #st-panel .src{font-size:22px;color:#8d9098;margin-top:6px}
  body.eng #st-cap{left:40px;transform:none;max-width:990px;width:auto;text-align:left;top:96px}
  body.eng #st-con{left:40px;transform:none;width:990px;top:680px}
  body.eng #st-chap{top:30px}`;
  document.head.appendChild(css);
  const mk = (id) => { const d = document.createElement('div'); d.id = id; document.body.appendChild(d); return d; };
  const chap = mk('st-chap'), cap = mk('st-cap'), con = mk('st-con'), pan = mk('st-panel');
  const cards = document.createElement('div'); document.body.appendChild(cards);
  window.stage = {
    chapter(t) { chap.textContent = t; chap.style.display = t ? 'block' : 'none'; },
    caption(t) { cap.innerHTML = t; cap.style.display = t ? 'block' : 'none'; },
    log(html) { con.style.display = 'block'; const d = document.createElement('div'); d.innerHTML = html; con.appendChild(d);
      while (con.children.length > 4) con.firstChild.remove(); },
    panel(h) { pan.innerHTML = h; pan.style.display = h ? 'block' : 'none'; },
    clear() { con.innerHTML = ''; con.style.display = 'none'; },
    cards(html) { cards.innerHTML = html; },
    card(id) { cards.querySelectorAll('.card').forEach(c => c.classList.toggle('on', c.id === id)); },
    eng(on) { document.body.classList.toggle('eng', on); },
    click(sel) { const b = document.querySelector(sel); if (!b) return false; b.classList.add('press'); b.click();
      b.animate([{ outline: '4px solid #ffb020', outlineOffset: '2px' }, { outline: '4px solid transparent' }], 900); return true; },
  };
})();
