"""Measures the text contrast on every screen of the running page, in headless Chrome.

Playbook rules: UI-05, UI-11
WCAG AA: 4.5:1 for normal text, 3:1 for large text. Disabled and locked items are skipped.
Usage: start the page (main.py web), then: python web/check_contrast.py http://127.0.0.1:8765
Add --talk to also send one sentence in a conversation (shows corrections). It writes to the
database the server uses, so only use --talk against a test server, not your real progress.
Needs playwright (pip install playwright) and Google Chrome. Not part of the app.
"""
import sys

from playwright.sync_api import sync_playwright

args = [a for a in sys.argv[1:] if not a.startswith("--")]
base = args[0] if args else "http://127.0.0.1:8765"
talk = "--talk" in sys.argv
JS = r"""
() => {
  const lum = (c) => { const [r,g,b] = c.map(v => { v/=255; return v<=.03928? v/12.92 : ((v+.055)/1.055)**2.4; }); return .2126*r+.7152*g+.0722*b; };
  const parse = (s) => { const m = s.match(/[\d.]+/g).map(Number); return {c:m.slice(0,3), a: m.length>3? m[3]:1}; };
  const bgOf = (el) => { let layers=[]; for (let e=el; e; e=e.parentElement) { const b = parse(getComputedStyle(e).backgroundColor); if (b.a>0) { layers.push(b); if (b.a>=1) break; } }
    let col=[255,235,208]; for (const l of layers.reverse()) col = col.map((v,i)=> v*(1-l.a)+l.c[i]*l.a); return col; };
  const out = [];
  for (const el of document.querySelectorAll("body *")) {
    if (![...el.childNodes].some(n => n.nodeType===3 && n.textContent.trim())) continue;
    const r = el.getBoundingClientRect(); if (!r.width || !r.height) continue;
    let op = 1, dis = false; for (let e=el; e; e=e.parentElement) { op *= +getComputedStyle(e).opacity; if (e.disabled || e.classList?.contains("locked")) dis = true; }
    if (dis) continue;
    const st = getComputedStyle(el); const fg = parse(st.color); const bg = bgOf(el);
    const f = fg.c.map((v,i)=> v*fg.a*op + bg[i]*(1-fg.a*op));
    const L1 = lum(f), L2 = lum(bg); const ratio = (Math.max(L1,L2)+.05)/(Math.min(L1,L2)+.05);
    const px = parseFloat(st.fontSize), w = +st.fontWeight; const large = px>=24 || (px>=18.66 && w>=700);
    const need = large? 3 : 4.5;
    if (ratio < need) out.push(`${ratio.toFixed(2)} <${need}  ${el.tagName.toLowerCase()}.${[...el.classList].join(".")}  ${st.color} on rgb(${bg.map(Math.round)})  "${el.textContent.trim().slice(0,40)}"`);
  }
  return [...new Set(out)];
}
"""
pages = ["", "falar", "ouvir", "rever", "progresso", "conversa/namorada-ola", "cena/mesa-almoco"]
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    pg = b.new_page(viewport={"width": 1100, "height": 900})
    seen = set()
    for hsh in pages:
        pg.goto(f"{base}/#{hsh}"); pg.wait_for_timeout(1800)
        if talk and hsh.startswith("conversa"):
            pg.fill(".talkbar input", "Estou fazendo o jantar"); pg.keyboard.press("Enter"); pg.wait_for_timeout(1500)
            for btn in pg.query_selector_all(".tool.tr"): btn.click()
        pg.evaluate("document.getAnimations().forEach((a) => a.finish())")  # fade-ins measured at the end
        for line in pg.evaluate(JS):
            if line not in seen: seen.add(line); print(f"#{hsh:24} {line}")
    b.close()
print("failures:", len(seen))
sys.exit(1 if seen else 0)
