# -*- coding: utf-8 -*-
"""OMEGA design system, one stylesheet and one shell for every public page.

3.5.707: the site had four visual languages in four places (the chat app's 41KB inline
block, _AUTH_CSS for the public pages, _PLANS_TPL, _PRODUCT_CSS) and each page carried its
own copy of the same tokens. This module holds the one system: OMX_CSS is the whole
stylesheet, and the helpers below emit the shell that every page shares - the wordmark bar,
the phone tab bar, the footer.

Nothing here reads the store, the model or the request. It is HTML and CSS, so a page can be
rendered from this module alone and looked at before it ships.

Numbers rule: a stat on a page is a measured number or it is not on the page. The helpers take
the figures as arguments; they never invent one.
"""

OMX_CSS = r"""
/* ============================================================ tokens */
:root{
  --omx-bg:#07040f; --omx-bg-2:#0b0716;
  --omx-panel:#120c22; --omx-panel-2:#0d0819; --omx-panel-3:#170f2b;
  --omx-ink:#f4f0ff; --omx-mut:#a79fc4; --omx-dim:#7d7499;
  --omx-line:rgba(152,122,255,.16); --omx-line-2:rgba(152,122,255,.34);
  --omx-brand:#8b5cf6; --omx-brand-2:#a855f7; --omx-brand-3:#c084fc;
  --omx-cyan:#22d3ee; --omx-green:#34d399; --omx-amber:#fbbf24; --omx-pink:#f472b6;
  --omx-r:14px; --omx-r-2:20px; --omx-r-3:26px;
  --omx-glow:0 18px 50px -20px rgba(139,92,246,.65);
  --omx-top-h:58px;
  --omx-font:"Cairo",system-ui,-apple-system,"Segoe UI",Tahoma,sans-serif;
}
html[data-theme="light"]{
  --omx-bg:#f6f4ff; --omx-bg-2:#ffffff;
  --omx-panel:#ffffff; --omx-panel-2:#f3f0fd; --omx-panel-3:#ece7fb;
  --omx-ink:#171129; --omx-mut:#5f5878; --omx-dim:#8a83a2;
  --omx-line:rgba(90,60,200,.14); --omx-line-2:rgba(90,60,200,.28);
  --omx-brand:#6d28d9; --omx-brand-2:#7c3aed; --omx-brand-3:#8b5cf6;
  --omx-glow:0 16px 40px -22px rgba(109,40,217,.55);
}

/* ============================================================ base */
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;overflow-x:clip}
body{
  margin:0;color:var(--omx-ink);font-family:var(--omx-font);
  font-size:15px;line-height:1.75;-webkit-font-smoothing:antialiased;
  background:
    radial-gradient(900px 460px at 50% -160px,rgba(139,92,246,.30),rgba(139,92,246,0) 62%),
    radial-gradient(620px 420px at 100% 6%,rgba(34,211,238,.07),rgba(34,211,238,0) 60%),
    linear-gradient(180deg,var(--omx-bg-2) 0%,var(--omx-bg) 46%,var(--omx-bg) 100%);
  background-attachment:fixed;
}
html[data-theme="light"] body{
  background:
    radial-gradient(900px 460px at 50% -180px,rgba(139,92,246,.16),rgba(139,92,246,0) 62%),
    linear-gradient(180deg,#fbfaff 0%,var(--omx-bg) 50%);
}
body::before{ /* the faint grid that keeps the black from reading as empty */
  content:"";position:fixed;inset:0;z-index:0;pointer-events:none;
  background-image:
    linear-gradient(rgba(168,85,247,.055) 1px,transparent 1px),
    linear-gradient(90deg,rgba(168,85,247,.055) 1px,transparent 1px);
  background-size:44px 44px;
  -webkit-mask-image:radial-gradient(70% 50% at 50% 0%,#000 0%,transparent 72%);
  mask-image:radial-gradient(70% 50% at 50% 0%,#000 0%,transparent 72%);
}
html[data-theme="light"] body::before{opacity:.5}
img{max-width:100%}
a{color:var(--omx-brand-3)}
::selection{background:rgba(139,92,246,.35);color:#fff}

/* ============================================================ wordmark bar */
.omx-top{
  position:sticky;top:0;z-index:40;height:var(--omx-top-h);
  display:flex;align-items:center;gap:12px;padding:0 14px;
  background:rgba(8,5,18,.78);backdrop-filter:blur(18px) saturate(140%);
  -webkit-backdrop-filter:blur(18px) saturate(140%);
  border-bottom:1px solid var(--omx-line);
}
html[data-theme="light"] .omx-top{background:rgba(255,255,255,.82)}
.omx-brand{display:flex;align-items:center;gap:10px;text-decoration:none;color:inherit;min-width:0}
.omx-mark{
  flex:0 0 auto;width:34px;height:34px;border-radius:11px;display:grid;place-items:center;
  background:linear-gradient(150deg,#a855f7,#6d28d9 70%);
  box-shadow:0 0 0 1px rgba(196,181,253,.35),0 10px 22px -12px rgba(139,92,246,.9);
  color:#fff;font-weight:800;font-size:19px;line-height:1;
  font-family:"Cairo",system-ui,sans-serif;
}
.omx-mark span{transform:translateY(-1px)}
.omx-lock{display:flex;flex-direction:column;min-width:0;line-height:1.15}
.omx-wm{font-size:15px;font-weight:800;letter-spacing:.02em;color:var(--omx-ink);white-space:nowrap}
.omx-tag{font-size:10px;font-weight:600;color:var(--omx-dim);letter-spacing:.06em;white-space:nowrap}
.omx-top .omx-nav{display:none;align-items:center;gap:4px;margin-inline-start:14px}
.omx-top .omx-nav a{
  padding:8px 12px;border-radius:10px;text-decoration:none;color:var(--omx-mut);
  font-size:13px;font-weight:600;white-space:nowrap;
}
.omx-top .omx-nav a:hover{color:var(--omx-ink);background:rgba(139,92,246,.12)}
.omx-top .omx-nav a[aria-current="page"]{color:var(--omx-ink);background:rgba(139,92,246,.18)}
.omx-top .omx-sp{flex:1 1 auto}
.omx-top .omx-auth{display:flex;align-items:center;gap:8px}
@media (min-width:860px){
  .omx-top{height:66px;padding:0 22px}
  .omx-top .omx-nav{display:flex}
  .omx-mark{width:38px;height:38px;border-radius:12px;font-size:21px}
  .omx-wm{font-size:16px}
  .omx-tag{font-size:10.5px}
}

/* ============================================================ page frame */
.omx-page{position:relative;z-index:1;max-width:1080px;margin:0 auto;padding:18px 14px 96px}
.omx-page > .omx-sec + .omx-sec{margin-top:26px}
.omx-sec-h{display:flex;align-items:center;gap:9px;margin:0 0 12px}
.omx-sec-h h2{margin:0;font-size:17px;font-weight:800;letter-spacing:-.01em}
.omx-sec-h .omx-k{flex:0 0 auto;width:26px;height:26px;border-radius:9px;display:grid;place-items:center;
  background:rgba(139,92,246,.16);color:var(--omx-brand-3);font-size:13px}
.omx-sec-h .omx-n{margin-inline-start:auto;font-size:12px;color:var(--omx-dim);font-weight:600}
.omx-lead{margin:0 0 18px;color:var(--omx-mut);font-size:13.5px;line-height:1.7}

/* ============================================================ hero */
.omx-hero{position:relative;padding:22px 0 6px;text-align:center}
.omx-hero .omx-kicker{
  display:inline-flex;align-items:center;gap:7px;padding:5px 12px 5px 10px;border-radius:999px;
  background:rgba(139,92,246,.12);border:1px solid var(--omx-line-2);
  color:var(--omx-brand-3);font-size:11.5px;font-weight:700;margin:0 0 14px;
}
.omx-hero .omx-kicker i{width:6px;height:6px;border-radius:50%;background:var(--omx-green);
  box-shadow:0 0 0 3px rgba(52,211,153,.18);font-style:normal}
.omx-hero h1{
  margin:0 0 10px;font-size:27px;line-height:1.32;font-weight:800;letter-spacing:-.015em;
  background:linear-gradient(180deg,#fff 30%,#cbb8ff 100%);
  -webkit-background-clip:text;background-clip:text;color:transparent;
}
html[data-theme="light"] .omx-hero h1{background:linear-gradient(180deg,#1b1233,#4c1d95);
  -webkit-background-clip:text;background-clip:text;color:transparent}
.omx-hero p{margin:0 auto;max-width:34em;color:var(--omx-mut);font-size:13.5px;line-height:1.75}
.omx-hero .omx-cta{display:flex;flex-wrap:wrap;gap:9px;justify-content:center;margin:18px 0 0}

/* ============================================================ buttons */
.omx-btn{
  display:inline-flex;align-items:center;justify-content:center;gap:8px;
  min-height:44px;padding:0 18px;border-radius:999px;border:1px solid transparent;
  font-family:inherit;font-size:14px;font-weight:700;text-decoration:none;cursor:pointer;
  color:#fff;background:linear-gradient(135deg,#a855f7 0%,#7c3aed 55%,#6d28d9 100%);
  box-shadow:0 14px 30px -16px rgba(139,92,246,.95);
  transition:transform .12s ease,box-shadow .12s ease,background .12s ease;
}
.omx-btn:active{transform:translateY(1px)}
.omx-btn.ghost{
  background:rgba(139,92,246,.10);color:var(--omx-ink);border-color:var(--omx-line-2);
  box-shadow:none;backdrop-filter:blur(6px);
}
.omx-btn.ghost:hover{background:rgba(139,92,246,.18)}
.omx-btn.sm{min-height:34px;padding:0 13px;font-size:12.5px;font-weight:700}

/* ============================================================ stat strip */
.omx-stats{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:9px;margin:20px 0 0}
.omx-stat{
  position:relative;padding:12px 11px;border-radius:var(--omx-r);
  background:linear-gradient(180deg,rgba(28,19,48,.92),rgba(16,11,30,.92));
  border:1px solid var(--omx-line);overflow:hidden;
}
html[data-theme="light"] .omx-stat{background:linear-gradient(180deg,#fff,#f7f4ff)}
.omx-stat::after{content:"";position:absolute;inset-inline-end:-30px;top:-30px;width:80px;height:80px;
  border-radius:50%;background:var(--c,rgba(139,92,246,.35));filter:blur(26px);opacity:.55}
.omx-stat .omx-ic{
  width:30px;height:30px;border-radius:9px;display:grid;place-items:center;margin:0 0 8px;
  background:var(--bgc,rgba(139,92,246,.16));color:var(--c2,#c4b5fd);
}
.omx-stat .omx-v{font-size:19px;font-weight:800;line-height:1.1;letter-spacing:-.01em}
.omx-stat .omx-l{font-size:11px;color:var(--omx-mut);font-weight:600;margin-top:3px;line-height:1.35}
@media (min-width:620px){.omx-stats{grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}
  .omx-stat{padding:14px}
  .omx-hero h1{font-size:34px}}

/* ============================================================ phone tab bar */
.omx-tabbar{
  position:fixed;inset-inline:0;bottom:0;z-index:45;display:grid;
  grid-template-columns:repeat(4,1fr);gap:2px;
  padding:6px 6px calc(6px + env(safe-area-inset-bottom));
  background:rgba(8,5,18,.90);backdrop-filter:blur(20px) saturate(150%);
  -webkit-backdrop-filter:blur(20px) saturate(150%);
  border-top:1px solid var(--omx-line);
}
html[data-theme="light"] .omx-tabbar{background:rgba(255,255,255,.92)}
.omx-tabbar a{
  display:flex;flex-direction:column;align-items:center;gap:3px;padding:6px 2px 4px;
  border-radius:12px;text-decoration:none;color:var(--omx-dim);font-size:10.5px;font-weight:700;
}
.omx-tabbar a svg{width:21px;height:21px;stroke-width:1.7}
.omx-tabbar a[aria-current="page"]{color:var(--omx-brand-3);background:rgba(139,92,246,.13)}
.omx-tabbar a[aria-current="page"] svg{filter:drop-shadow(0 0 7px rgba(168,85,247,.75))}
@media (min-width:860px){.omx-tabbar{display:none}}

/* ============================================================ footer */
.omx-foot{
  position:relative;z-index:1;margin-top:34px;padding:22px 16px calc(84px + env(safe-area-inset-bottom));
  border-top:1px solid var(--omx-line);text-align:center;
}
.omx-foot .omx-fbrand{display:inline-flex;align-items:center;gap:8px;margin-bottom:10px}
.omx-foot .omx-fbrand .omx-mark{width:26px;height:26px;border-radius:8px;font-size:14px}
.omx-foot .omx-fbrand b{font-size:13px}
.omx-foot .omx-fl{display:flex;flex-wrap:wrap;justify-content:center;gap:6px 16px;margin:0 0 10px}
.omx-foot a{color:var(--omx-mut);font-size:12.5px;font-weight:600;text-decoration:none}
.omx-foot a:hover{color:var(--omx-brand-3)}
.omx-foot .omx-cp{color:var(--omx-dim);font-size:11.5px;margin:0}
@media (min-width:860px){.omx-foot{padding-bottom:28px}}

/* ============================================================ search + chips */
.omx-search{
  display:flex;align-items:center;gap:9px;padding:0 14px;height:46px;margin:0 0 12px;
  border-radius:14px;background:rgba(20,13,36,.85);border:1px solid var(--omx-line-2);
}
html[data-theme="light"] .omx-search{background:#fff}
.omx-search svg{width:18px;height:18px;color:var(--omx-dim);flex:0 0 auto}
.omx-search input{
  flex:1 1 auto;min-width:0;height:100%;border:0;outline:none;background:transparent;
  color:var(--omx-ink);font-family:inherit;font-size:14px;
}
.omx-search input::placeholder{color:var(--omx-dim)}
.omx-chips{display:flex;gap:7px;overflow-x:auto;padding:0 2px 4px;margin:0 0 14px;
  scrollbar-width:none;-webkit-overflow-scrolling:touch;
  -webkit-mask-image:linear-gradient(90deg,transparent 0,#000 10px,#000 calc(100% - 10px),transparent 100%);
  mask-image:linear-gradient(90deg,transparent 0,#000 10px,#000 calc(100% - 10px),transparent 100%)}
.omx-chips::-webkit-scrollbar{display:none}
.omx-chip{
  flex:0 0 auto;min-height:34px;padding:0 13px;border-radius:999px;cursor:pointer;
  background:rgba(139,92,246,.08);border:1px solid var(--omx-line);color:var(--omx-mut);
  font-family:inherit;font-size:12.5px;font-weight:700;white-space:nowrap;
  display:inline-flex;align-items:center;gap:6px;
}
.omx-chip[aria-pressed="true"]{
  background:linear-gradient(135deg,rgba(168,85,247,.95),rgba(109,40,217,.95));
  color:#fff;border-color:transparent;box-shadow:0 10px 22px -14px rgba(139,92,246,.9);
}
.omx-chip .omx-cn{opacity:.7;font-size:11px}

/* ============================================================ tool cards */
.omx-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}
.omx-tool{
  position:relative;display:flex;flex-direction:column;gap:6px;padding:12px 11px 10px;
  border-radius:var(--omx-r);text-decoration:none;color:inherit;overflow:hidden;
  background:linear-gradient(180deg,rgba(26,18,45,.92),rgba(15,10,28,.94));
  border:1px solid var(--omx-line);
  transition:transform .14s ease,border-color .14s ease,box-shadow .14s ease;
}
html[data-theme="light"] .omx-tool{background:linear-gradient(180deg,#fff,#f8f6ff)}
.omx-tool:active{transform:scale(.985)}
.omx-tool:hover{border-color:var(--omx-line-2);box-shadow:0 16px 34px -24px rgba(139,92,246,.9)}
.omx-tool .omx-tic{
  width:36px;height:36px;border-radius:11px;display:grid;place-items:center;flex:0 0 auto;
  background:var(--bgc,rgba(139,92,246,.16));color:var(--c2,#c4b5fd);
}
.omx-tool .omx-tic svg{width:19px;height:19px}
.omx-tool .omx-tt{font-size:13.5px;font-weight:700;line-height:1.35}
.omx-tool .omx-td{font-size:11.5px;color:var(--omx-mut);line-height:1.5;
  display:block;overflow:hidden;max-height:3em;flex:0 0 auto}
.omx-tool .omx-tgo{
  margin-top:auto;display:inline-flex;align-items:center;gap:4px;align-self:flex-start;
  padding:3px 8px;border-radius:999px;background:rgba(139,92,246,.14);color:var(--omx-brand-3);
  font-size:10px;font-weight:700;line-height:1.6;
}
@media (min-width:620px){
  .omx-grid{grid-template-columns:repeat(3,minmax(0,1fr));gap:12px}
  .omx-tool{padding:15px}
}
@media (min-width:980px){.omx-grid{grid-template-columns:repeat(4,minmax(0,1fr))}}

/* ============================================================ plan cards */
.omx-plans{display:grid;gap:12px}
.omx-plan{
  position:relative;padding:18px 16px;border-radius:var(--omx-r-2);
  background:linear-gradient(180deg,rgba(26,18,45,.94),rgba(14,9,26,.96));
  border:1px solid var(--omx-line);
}
html[data-theme="light"] .omx-plan{background:linear-gradient(180deg,#fff,#faf8ff)}
.omx-plan.hot{
  border-color:transparent;
  background:
    linear-gradient(180deg,rgba(32,20,58,.98),rgba(17,11,32,.98)) padding-box,
    linear-gradient(150deg,#c084fc,#7c3aed 45%,#22d3ee) border-box;
  border:1.5px solid transparent;
  box-shadow:0 24px 60px -30px rgba(139,92,246,.9);
}
.omx-plan .omx-badge{
  position:absolute;top:-11px;inset-inline-start:16px;padding:3px 10px;border-radius:999px;
  background:linear-gradient(135deg,#a855f7,#6d28d9);color:#fff;font-size:10.5px;font-weight:800;
  box-shadow:0 8px 18px -10px rgba(139,92,246,.9);
}
.omx-plan .omx-pn{display:flex;align-items:center;gap:8px;font-size:14px;font-weight:800;color:var(--omx-mut)}
.omx-plan .omx-pr{display:flex;align-items:baseline;gap:6px;margin:6px 0 2px}
.omx-plan .omx-pr b{font-size:34px;font-weight:800;letter-spacing:-.02em;line-height:1}
.omx-plan .omx-pr span{font-size:12px;color:var(--omx-mut);font-weight:600}
.omx-plan .omx-quota{
  margin:12px 0;padding:9px 12px;border-radius:12px;font-size:12px;font-weight:700;
  color:#a5f3fc;background:rgba(34,211,238,.09);border:1px solid rgba(34,211,238,.22);
}
html[data-theme="light"] .omx-plan .omx-quota{color:#0e7490}
.omx-plan ul{list-style:none;margin:0 0 16px;padding:0;display:flex;flex-direction:column;gap:8px}
.omx-plan li{display:flex;gap:8px;font-size:12.5px;line-height:1.6;color:var(--omx-ink)}
.omx-plan li::before{
  content:"";flex:0 0 auto;width:16px;height:16px;margin-top:3px;border-radius:50%;
  background:rgba(52,211,153,.16) url("data:image/svg+xml;charset=utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%2334d399' stroke-width='3.4' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M4 12.5 9.5 18 20 6.5'/%3E%3C/svg%3E") center/11px no-repeat;
}
.omx-plan .omx-btn{width:100%}
@media (min-width:820px){.omx-plans{grid-template-columns:repeat(3,minmax(0,1fr));align-items:start;gap:14px}
  .omx-plan.hot{transform:translateY(-6px)}}

/* ============================================================ gate (sign in / sign up) */
.omx-gate{position:relative;z-index:1;min-height:100dvh;display:flex;align-items:center;
  justify-content:center;padding:18px 14px calc(20px + env(safe-area-inset-bottom))}
.omx-gate .stage{width:100%;max-width:420px;padding:0;margin:0}
.omx-gate .card{
  position:relative;width:100%;padding:26px 20px 18px;border-radius:var(--omx-r-3);text-align:center;
  background:linear-gradient(180deg,rgba(30,20,54,.96),rgba(15,10,28,.98));
  border:1px solid var(--omx-line-2);box-shadow:0 40px 90px -40px rgba(0,0,0,.95),var(--omx-glow);
}
html[data-theme="light"] .omx-gate .card{background:linear-gradient(180deg,#fff,#faf8ff)}
.omx-gate .card::before{display:none}
.omx-gate .mark{width:54px;height:54px;margin:0 auto 14px}
.omx-gate .mark img{width:54px;height:54px;border-radius:16px}
.omx-gate .word{font-size:20px;font-weight:800;margin:0 0 6px;color:var(--omx-ink)}
.omx-gate .sub{margin:0 0 18px;color:var(--omx-mut);font-size:12.5px;line-height:1.65}
.omx-gate .cfoot{margin-top:18px;padding-top:14px;border-top:1px solid var(--omx-line);
  display:flex;flex-wrap:wrap;justify-content:center;gap:6px 14px}
.omx-gate .cfoot a{color:var(--omx-brand-3);font-size:12px;font-weight:700;text-decoration:none}
.omx-gate .note{color:var(--omx-mut);font-size:12.5px;line-height:1.7}

/* ============================================================ forms */
.omx-form,form.omx-form{display:flex;flex-direction:column;gap:9px;text-align:right}
.omx-lbl,label.omx-lbl{font-size:11.5px;font-weight:700;color:var(--omx-mut);margin:0 3px -3px}
.omx-inp,input.omx-inp,textarea.omx-inp,select.omx-inp{
  width:100%;min-height:46px;padding:10px 13px;border-radius:12px;
  border:1px solid var(--omx-line-2);background:rgba(12,8,24,.9);color:var(--omx-ink);
  font-family:inherit;font-size:14px;outline:none;transition:border-color .15s,box-shadow .15s;
}
html[data-theme="light"] .omx-inp,html[data-theme="light"] input.omx-inp,html[data-theme="light"] textarea.omx-inp{background:#fff}
.omx-inp:focus{border-color:var(--omx-brand-2);box-shadow:0 0 0 3px rgba(139,92,246,.20)}
.omx-inp::placeholder{color:var(--omx-dim)}
textarea.omx-inp{resize:vertical;line-height:1.7}
.omx-form .omx-btn{margin-top:4px;width:100%}
.omx-msg{min-height:16px;margin:0 2px;color:#fda4af;font-size:12px;line-height:1.6}
.omx-msg.ok{color:#6ee7b7}

/* ============================================================ product pages */
.omx-prod{position:relative;z-index:1;max-width:720px;margin:0 auto;padding:20px 15px 96px}
.omx-prod h1{font-size:25px;line-height:1.35;font-weight:800;margin:14px 0 8px;letter-spacing:-.015em}
.omx-prod .omx-lead{font-size:14px}
.omx-prod ul{list-style:none;padding:0;margin:0 0 16px;display:flex;flex-direction:column;gap:9px}
.omx-prod li{position:relative;padding-inline-start:24px;font-size:13px;line-height:1.7;color:var(--omx-ink)}
.omx-prod li::before{content:"";position:absolute;inset-inline-start:0;top:7px;width:14px;height:14px;
  border-radius:50%;background:rgba(52,211,153,.16) url("data:image/svg+xml;charset=utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%2334d399' stroke-width='3.4' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M4 12.5 9.5 18 20 6.5'/%3E%3C/svg%3E") center/9px no-repeat}
.omx-prod .omx-card{padding:16px;border-radius:var(--omx-r-2);margin:0 0 14px;
  background:linear-gradient(180deg,rgba(28,19,48,.94),rgba(15,10,28,.96));
  border:1px solid var(--omx-line-2)}
html[data-theme="light"] .omx-prod .omx-card{background:#fff}
.omx-theme{display:inline-flex;align-items:center;justify-content:center;width:34px;height:34px;padding:0;margin-inline-start:6px;border-radius:50%;border:1px solid var(--omx-line);background:var(--omx-panel-2);color:var(--omx-ink);cursor:pointer;flex:0 0 auto;-webkit-tap-highlight-color:transparent}
.omx-theme:active{transform:scale(.96)}
.omx-theme .omx-i-moon{display:none}
.omx-theme .omx-i-sun{display:inline-flex}
html[data-theme="light"] .omx-theme .omx-i-sun{display:none}
html[data-theme="light"] .omx-theme .omx-i-moon{display:inline-flex}
.omx-prod .omx-price{margin:0;font-size:30px;font-weight:800;letter-spacing:-.02em}
.omx-prod .omx-price small{font-size:12.5px;font-weight:600;color:var(--omx-mut);margin-inline-start:5px}
.omx-prod .omx-pnote{margin:6px 0 10px;font-size:12px;color:var(--omx-mut);line-height:1.6}
.omx-prod .omx-pay{margin:0;font-size:12.5px;color:var(--omx-mut);line-height:1.75;
  padding:10px 12px;border-radius:12px;background:rgba(34,211,238,.07);border:1px solid rgba(34,211,238,.18)}
.omx-prod .omx-pay b{color:var(--omx-ink);font-size:15px;letter-spacing:.06em}
.omx-prod .omx-proof{margin:0 0 14px;padding:12px 14px;border-radius:12px;font-size:12px;
  color:var(--omx-mut);line-height:1.8;background:rgba(139,92,246,.07);border:1px dashed var(--omx-line-2)}
.omx-prod .omx-proof b{display:block;color:var(--omx-brand-3);font-size:11px;margin-bottom:4px}

/* ============================================================ prose pages */
.omx-prose{position:relative;z-index:1;max-width:720px;margin:0 auto;padding:20px 16px 96px}
.omx-prose h1{font-size:24px;font-weight:800;margin:0 0 14px}
.omx-prose h2{font-size:16px;font-weight:800;margin:24px 0 8px;color:var(--omx-ink)}
.omx-prose p,.omx-prose li{font-size:13.5px;line-height:1.95;color:var(--omx-mut)}
.omx-prose a{color:var(--omx-brand-3)}
.omx-prose .back{display:inline-flex;align-items:center;gap:6px;margin-top:24px;
  padding:10px 16px;border-radius:999px;background:rgba(139,92,246,.12);
  border:1px solid var(--omx-line-2);text-decoration:none;font-size:12.5px;font-weight:700}

/* ============================================================ misc */
.omx-hide{display:none!important}
.omx-row{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.omx-mt{margin-top:16px}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
"""

# --------------------------------------------------------------------------- icons
_ICON = {
    "chat": '<path d="M21 11.5a8.4 8.4 0 0 1-9 8.4 9.4 9.4 0 0 1-2.8-.5L4 21l1.3-3.9A8.3 8.3 0 0 1 3.6 11.5a8.4 8.4 0 0 1 8.4-8.4 8.4 8.4 0 0 1 9 8.4z"/>',
    "grid": '<rect x="3" y="3" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="3" width="7.5" height="7.5" rx="2"/><rect x="3" y="13.5" width="7.5" height="7.5" rx="2"/><rect x="13.5" y="13.5" width="7.5" height="7.5" rx="2"/>',
    "card": '<rect x="2.5" y="5" width="19" height="14" rx="3"/><path d="M2.5 10h19"/>',
    "star": '<path d="m12 3.6 2.6 5.3 5.9.9-4.3 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8L3.5 9.8l5.9-.9z"/>',
    "user": '<circle cx="12" cy="8" r="3.6"/><path d="M4.8 20.4a7.2 7.2 0 0 1 14.4 0"/>',
    "search": '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m20 20-4.6-4.6"/>',
    "spark": '<path d="M12 3v3.2M12 17.8V21M3 12h3.2M17.8 12H21M5.6 5.6l2.3 2.3M16.1 16.1l2.3 2.3M18.4 5.6l-2.3 2.3M7.9 16.1l-2.3 2.3"/>',
    "shop": '<path d="M4 9.5h16l-1.2 9a2 2 0 0 1-2 1.8H7.2a2 2 0 0 1-2-1.8z"/><path d="M8.5 9.5V7a3.5 3.5 0 0 1 7 0v2.5"/>',
    "social": '<circle cx="17.5" cy="6" r="2.6"/><circle cx="6" cy="12" r="2.6"/><circle cx="17.5" cy="18" r="2.6"/><path d="m8.4 10.8 6.7-3.4M8.4 13.2l6.7 3.4"/>',
    "work": '<rect x="3" y="7.5" width="18" height="12.5" rx="2.5"/><path d="M9 7.5V6a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v1.5M3 12.5h18"/>',
    "study": '<path d="M3 7.5 12 4l9 3.5-9 3.5z"/><path d="M7 10.5v5.2c0 1.6 2.2 2.8 5 2.8s5-1.2 5-2.8v-5.2"/>',
    "papers": '<path d="M6 3.5h7.5L19 9v11.5H6z"/><path d="M13.2 3.7V9H19M9 13h7M9 16.5h5"/>',
    "translate": '<path d="M3.5 5.5h9M8 3.5v2M9.8 5.5c0 4-2.7 7.2-6.3 8.8M5.2 9.8c.9 2.2 2.6 3.9 4.8 4.7"/><path d="m12.5 20.5 4-10 4 10M14 17.2h5"/>',
    "life": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',
    "code": '<path d="m8.5 8.5-4.5 3.5 4.5 3.5M15.5 8.5 20 12l-4.5 3.5"/>',
    "health": '<path d="M12 20.5S3.8 15.4 3.8 9.9A4.4 4.4 0 0 1 12 7.3a4.4 4.4 0 0 1 8.2 2.6c0 5.5-8.2 10.6-8.2 10.6z"/>',
    "check": '<path d="M4 12.5 9.5 18 20 6.5"/>',
    "bolt": '<path d="M13.5 3 5 13.5h5.5L9.8 21 19 10.5h-5.6z"/>',
    "shield": '<path d="M12 3.2 5 6v6c0 4.3 3 7.6 7 8.8 4-1.2 7-4.5 7-8.8V6z"/>',
    "clock": '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.6V12l3.4 2"/>',
    "arrow": '<path d="M15 6.5 9.5 12l5.5 5.5"/>',
    "moon": '<path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.2 5.2l1.4 1.4M17.4 17.4l1.4 1.4M18.8 5.2l-1.4 1.4M6.6 17.4l-1.4 1.4"/>',
}

CATS = {
    "shop": ("shop", "rgba(251,191,36,.16)", "#fcd34d"),
    "social": ("social", "rgba(244,114,182,.16)", "#f9a8d4"),
    "work": ("work", "rgba(34,211,238,.14)", "#67e8f9"),
    "study": ("study", "rgba(52,211,153,.15)", "#6ee7b7"),
    "papers": ("papers", "rgba(139,92,246,.18)", "#c4b5fd"),
    "translate": ("translate", "rgba(34,211,238,.14)", "#67e8f9"),
    "life": ("life", "rgba(52,211,153,.15)", "#6ee7b7"),
    "code": ("code", "rgba(139,92,246,.18)", "#c4b5fd"),
    "health": ("health", "rgba(244,114,182,.16)", "#f9a8d4"),
}

NAV = (("/", "المحادثة", "chat"), ("/tools", "الأدوات", "grid"),
       ("/plans", "الخطط", "card"), ("/services", "الخدمات", "star"),
       ("/account", "حسابي", "user"))
TABS = NAV[:3] + (("/account", "حسابي", "user"),)


def icon(name, size=20):
    return ('<svg viewBox="0 0 24 24" width="%d" height="%d" fill="none" stroke="currentColor" '
            'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">%s</svg>'
            % (int(size), int(size), _ICON.get(name, _ICON["spark"])))


def esc(s):
    return (str(s if s is not None else "").replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;").replace("'", "&#39;"))


def mark(cls="omx-mark"):
    return '<span class="%s"><span>Ω</span></span>' % cls


def _theme_btn():
    """The one theme switch: an icon in the bar, on every page, same storage key as the
    drawer. aria-label says what the tap will do, not what the page is now."""
    return ('<button type="button" class="omx-theme" id="omxTheme" onclick="omxTheme()"'
            ' aria-label="التبديل للوضع الفاتح" title="الوضع">'
            '<span class="omx-i-moon">' + icon("moon", 17) + '</span>'
            '<span class="omx-i-sun">' + icon("sun", 17) + '</span></button>')


def topbar(active="", auth=""):
    links = "".join(
        '<a href="%s"%s>%s</a>' % (href, ' aria-current="page"' if href == active else "", esc(label))
        for href, label, _ in NAV)
    return ('<header class="omx-top">'
            '<a class="omx-brand" href="/">' + mark() +
            '<span class="omx-lock"><span class="omx-wm">OMEGA AI</span>'
            '<span class="omx-tag">فكّر · ابتكر · أنجز</span></span></a>'
            '<nav class="omx-nav" aria-label="أقسام الموقع">' + links + '</nav>'
            '<span class="omx-sp"></span>'
            '<div class="omx-auth">' + (auth or
                '<a class="omx-btn sm ghost" href="/">' + icon("chat", 14) + ' المحادثة</a>')
            + '</div>' + _theme_btn() + '</header>')


def tabbar(active=""):
    items = "".join(
        '<a href="%s"%s>%s<span>%s</span></a>'
        % (href, ' aria-current="page"' if href == active else "", icon(ic, 21), esc(label))
        for href, label, ic in TABS)
    return '<nav class="omx-tabbar" aria-label="تنقل سريع">' + items + '</nav>'


def footer():
    return ('<footer class="omx-foot">'
            '<div class="omx-fbrand">' + mark() + '<b>OMEGA AI</b></div>'
            '<div class="omx-fl"><a href="/tools">الأدوات</a><a href="/plans">الخطط</a>'
            '<a href="/services">الخدمات</a><a href="/contact">تواصل معانا</a>'
            '<a href="/privacy">الخصوصية</a><a href="/terms">الشروط</a>'
            '<a href="https://t.me/gscbnebot" target="_blank" rel="noopener">تليجرام</a></div>'
            '<p class="omx-cp">© 2026 OMEGA AI — عمر عبده عوض</p></footer>')

_THEME_BTN_JS = ("function omxThemeLabel(){var b=document.getElementById('omxTheme');"
                "if(!b)return;var l=document.documentElement.getAttribute('data-theme')==='light';"
                "b.setAttribute('aria-label',l?'التبديل للوضع الغامق':'التبديل للوضع الفاتح');}"
                "function omxTheme(){var d=document.documentElement;"
                "var n=d.getAttribute('data-theme')==='light'?'dark':'light';"
                "d.setAttribute('data-theme',n);"
                "try{localStorage.setItem('omega_theme',n)}catch(e){}"
                "var m=document.querySelector('meta[name=theme-color]');"
                "if(m)m.setAttribute('content',n==='light'?'#f6f4ff':'#07040f');"
                "omxThemeLabel();}"
                "document.addEventListener('DOMContentLoaded',omxThemeLabel);omxThemeLabel();")

_THEME_JS = ("(function(){try{var t=localStorage.getItem('omega_theme');"
             "if(t==='light'||t==='dark'){document.documentElement.setAttribute('data-theme',t);}}"
             "catch(e){}})();")


def _head(title, desc="", index=False, extra=""):
    return ('<!doctype html><html lang="ar" dir="rtl" data-theme="dark"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
            '<meta name="theme-color" content="#07040f">'
            + ('<meta name="robots" content="index,follow">' if index
               else '<meta name="robots" content="noindex">')
            + (('<meta name="description" content="' + esc(desc) + '">') if desc else "")
            + '<title>' + esc(title) + ' | OMEGA AI</title>'
            '<link rel="icon" href="/icon-192.png" sizes="192x192">'
            '<link rel="apple-touch-icon" href="/icon-192.png">'
            '<link rel="preconnect" href="https://fonts.googleapis.com">'
            '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
            '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Cairo:wght@400;600;700;800&display=swap">'
            '<script>' + _THEME_JS + _THEME_BTN_JS + '</script>'
            '<style id="omx-css">' + OMX_CSS + '</style>' + extra + '</head>')


def page(title, body, active="", desc="", index=False, script="", auth="", cls="omx-page"):
    """A public page: the shared bar, the content, the footer, the phone tabs."""
    return (_head(title, desc, index) + '<body>' + topbar(active, auth)
            + '<main class="' + cls + '">' + body + '</main>' + footer() + tabbar(active)
            + (('<script>' + script + '</script>') if script else '')
            + '</body></html>')


def gate(title, inner, script="", desc=""):
    """A sign-in style page: the same bar, one centred card, no tab bar."""
    return (_head(title, desc, False, '<style>' + OMX_GATE_CSS + '</style>')
            + '<body>' + topbar("", "")
            + '<main class="omx-gate"><section class="stage"><div class="card">' + inner
            + '</div></section></main>'
            + (('<script>' + script + '</script>') if script else '')
            + '</body></html>')


def stat(value, label, ic="spark", bg="rgba(139,92,246,.16)", fg="#c4b5fd", glow="rgba(139,92,246,.4)"):
    return ('<div class="omx-stat" style="--bgc:%s;--c2:%s;--c:%s">'
            '<div class="omx-ic">%s</div><div class="omx-v">%s</div>'
            '<div class="omx-l">%s</div></div>'
            % (bg, fg, glow, icon(ic, 16), esc(value), esc(label)))


def stats(items):
    return '<div class="omx-stats">' + "".join(stat(*it) for it in items) + '</div>'


def hero(kicker, h1, sub, cta=""):
    return ('<section class="omx-hero">'
            '<p class="omx-kicker"><i></i>' + esc(kicker) + '</p>'
            '<h1>' + h1 + '</h1><p>' + sub + '</p>'
            + (('<div class="omx-cta">' + cta + '</div>') if cta else '')
            + '</section>')


def extra_card(title, lead, href, cat="work", cta="افتحها"):
    """A card for something that is not in TOOLS: a paid product page, a business tool."""
    ic, bg, fg = CATS.get(cat, ("spark", "rgba(139,92,246,.16)", "#c4b5fd"))
    return ('<a class="omx-tool" href="%s" data-cat="%s" style="--bgc:%s;--c2:%s">'
            '<span class="omx-tic">%s</span><span class="omx-tt">%s</span>'
            '<span class="omx-td">%s</span><span class="omx-tgo">%s %s</span></a>'
            % (esc(href), esc(cat), bg, fg, icon(ic, 19), esc(title), esc(lead),
               esc(cta), icon("arrow", 11)))


def tool_card(t, href=None):
    ic, bg, fg = CATS.get(t.get("cat"), ("spark", "rgba(139,92,246,.16)", "#c4b5fd"))
    return ('<a class="omx-tool" href="%s" data-cat="%s" style="--bgc:%s;--c2:%s">'
            '<span class="omx-tic">%s</span>'
            '<span class="omx-tt">%s</span><span class="omx-td">%s</span>'
            '<span class="omx-tgo">%s %s</span></a>'
            % (esc(href or ("/tools/" + str(t.get("id")))), esc(t.get("cat")),
               bg, fg, icon(ic, 19), esc(t.get("title")), esc(t.get("lead")),
               "استخدمها الآن", icon("arrow", 11)))


_TOOLS_JS = r"""
(function(){
  var box=document.getElementById('omxTools'); if(!box){return;}
  var q=document.getElementById('omxQ'), chips=[].slice.call(document.querySelectorAll('.omx-chip[data-cat]'));
  var cards=[].slice.call(box.querySelectorAll('.omx-tool')), empty=document.getElementById('omxEmpty');
  var cat='all';
  function norm(s){return (s||'').replace(/[\u064B-\u0652\u0670\u0640]/g,'')
    .replace(/[أإآ]/g,'ا').replace(/ى/g,'ي').replace(/ة/g,'ه').toLowerCase();}
  function apply(){
    var term=norm(q&&q.value), shown=0;
    cards.forEach(function(c){
      var okCat = cat==='all' || c.getAttribute('data-cat')===cat;
      var okTerm = !term || norm(c.textContent).indexOf(term)>-1;
      var show = okCat && okTerm;
      c.style.display = show ? '' : 'none';
      if(show){shown++;}
    });
    if(empty){empty.style.display = shown ? 'none' : '';}
  }
  if(q){q.addEventListener('input',apply);}
  chips.forEach(function(ch){
    ch.addEventListener('click',function(){
      cat=ch.getAttribute('data-cat');
      chips.forEach(function(o){o.setAttribute('aria-pressed', o===ch ? 'true':'false');});
      apply();
    });
  });
})();
"""


def tools_index(cats, tools, extra_tools=(), lead="", hero_html=""):
    """The public tools directory: search, category chips, and a card per tool."""
    total = len(tools) + len(extra_tools)
    chips = ['<button type="button" class="omx-chip" data-cat="all" aria-pressed="true">'
             'الكل <span class="omx-cn">%d</span></button>' % total]
    for cid, cname in cats:
        n = len([t for t in tools if t.get("cat") == cid])
        if not n:
            continue
        chips.append('<button type="button" class="omx-chip" data-cat="%s" aria-pressed="false">%s '
                     '<span class="omx-cn">%d</span></button>' % (esc(cid), esc(cname), n))
    head = hero_html or hero(
        "أدوات مجانية · بدون تسجيل",
        'أدوات أوميجا <span style="color:#c4b5fd">في مكان واحد</span>',
        lead or ("أدوات عربية تشتغل على طول من غير حساب: وصف منتج، بوست، "
                 "ملخص سيرة، ترجمة، وأكتر."),
        '<a class="omx-btn" href="/">' + icon("chat", 16) + ' ابدأ محادثة</a>'
        '<a class="omx-btn ghost" href="#tools">' + icon("grid", 16) + ' تصفّح الأدوات</a>')
    band = stats([
        (str(total), "أداة مجانية", "bolt", "rgba(139,92,246,.18)", "#c4b5fd", "rgba(139,92,246,.45)"),
        (str(len(cats)), "قسم", "grid", "rgba(34,211,238,.14)", "#67e8f9", "rgba(34,211,238,.35)"),
        ("0", "جنيه للبدء", "star", "rgba(52,211,153,.15)", "#6ee7b7", "rgba(52,211,153,.35)"),
        ("500", "رسالة مجانية في اليوم", "chat", "rgba(251,191,36,.15)", "#fcd34d", "rgba(251,191,36,.35)"),
    ])
    sec = ('<section class="omx-sec" id="tools" style="margin-top:26px">'
           '<div class="omx-sec-h"><span class="omx-k">' + icon("grid", 15)
           + '</span><h2>كل الأدوات</h2><span class="omx-n">' + str(total) + ' أداة</span></div>'
           '<div class="omx-search">' + icon("search", 18)
           + '<input id="omxQ" type="search" placeholder="ابحث عن أداة…" aria-label="ابحث في الأدوات">'
           + '</div><div class="omx-chips">' + "".join(chips) + '</div>'
           + '<div class="omx-grid" id="omxTools">'
           + "".join(tool_card(t) for t in tools)
           + "".join(extra_tools) + '</div>'
           '<p id="omxEmpty" class="omx-lead" style="display:none;text-align:center;margin-top:18px">'
           'مفيش أداة بالاسم ده. جرّب كلمة تانية، أو اسأل أوميجا في المحادثة.</p></section>')
    return head + band + sec, _TOOLS_JS

# --------------------------------------------------------------------------- the chat screen
# The chat page keeps its own layout engine (sidebar, thread, composer) and its own 41KB of
# rules. This layer repaints it in the same system: the same bar, the same chips, the same
# composer, without moving anything the chat script depends on.
OMX_CHAT_CSS = r"""
body.omx-chat{background:
  radial-gradient(760px 420px at 50% -120px,rgba(139,92,246,.34),rgba(139,92,246,0) 62%),
  radial-gradient(520px 380px at 100% 4%,rgba(34,211,238,.07),rgba(34,211,238,0) 60%),
  linear-gradient(180deg,#0b0716 0%,#07040f 55%)!important;background-attachment:fixed!important}
body.omx-chat::before{content:"";position:fixed;inset:0;z-index:0;pointer-events:none;
  background-image:linear-gradient(rgba(168,85,247,.055) 1px,transparent 1px),
    linear-gradient(90deg,rgba(168,85,247,.055) 1px,transparent 1px);
  background-size:44px 44px;
  -webkit-mask-image:radial-gradient(70% 46% at 50% 0%,#000,transparent 74%);
  mask-image:radial-gradient(70% 46% at 50% 0%,#000,transparent 74%)}
body.omx-chat main.main>.top{
  display:flex!important;direction:rtl!important;height:58px!important;padding:0 10px!important;
  gap:8px!important;flex-wrap:nowrap!important;align-items:center!important;
  justify-content:flex-start!important;
  background:rgba(8,5,18,.80)!important;backdrop-filter:blur(18px) saturate(140%);
  -webkit-backdrop-filter:blur(18px) saturate(140%);
  border-bottom:1px solid rgba(152,122,255,.16)!important}
body.omx-chat .top::after{display:none!important}
body.omx-chat .top .omx-lockup{display:flex;align-items:center;gap:8px;min-width:0;flex:0 1 auto}
body.omx-chat .top .omx-wm2{display:flex;flex-direction:column;line-height:1.1}
body.omx-chat .top .omx-wm2 b{font-size:14px;font-weight:800;letter-spacing:.02em;color:#f4f0ff;white-space:nowrap}
body.omx-chat .top .omx-wm2 i{font-size:9px;font-style:normal;font-weight:600;color:#7d7499;letter-spacing:.04em;white-space:nowrap}
body.omx-chat .top .omx-mark{width:32px;height:32px;border-radius:10px;font-size:18px}
body.omx-chat .top .sgn{
  min-height:34px!important;padding:0 11px!important;border-radius:999px!important;white-space:nowrap!important;
  background:linear-gradient(135deg,#a855f7,#6d28d9)!important;color:#fff!important;
  border:0!important;font-weight:700!important;font-size:12px!important;
  box-shadow:0 12px 26px -16px rgba(139,92,246,.95)!important}
body.omx-chat .top .sgn .g{background:#fff;border-radius:50%!important}
body.omx-chat .iconbtn{background:rgba(139,92,246,.10)!important;border:1px solid rgba(152,122,255,.20)!important;
  border-radius:11px!important;color:#c4b5fd!important}
body.omx-chat .welcome{padding:0 14px!important;max-width:660px;margin:0 auto}
body.omx-chat .w-inner{max-width:100%!important}
body.omx-chat .w-mark{
  width:62px!important;height:62px!important;border-radius:20px!important;margin:0 auto 16px!important;
  display:grid!important;place-items:center!important;font-size:32px!important;font-weight:800!important;
  background:linear-gradient(150deg,#a855f7,#6d28d9 72%)!important;color:#fff!important;
  box-shadow:0 0 0 1px rgba(196,181,253,.30),0 18px 44px -16px rgba(139,92,246,.95)!important}
body.omx-chat .w-hello{
  font-size:21px!important;line-height:1.55!important;font-weight:800!important;
  margin:0 0 8px!important;letter-spacing:-.01em!important;color:#f4f0ff!important;
  background:none!important;-webkit-text-fill-color:currentColor!important}
body.omx-chat .w-sub{color:#a79fc4!important;font-size:13px!important;line-height:1.75!important;
  margin:0 0 18px!important;max-width:32em;margin-inline:auto!important}
body.omx-chat .w-chips{display:grid!important;grid-template-columns:1fr!important;gap:8px!important;
  margin:0 0 16px!important}
body.omx-chat .chip{
  display:flex!important;align-items:center!important;gap:10px!important;
  min-height:52px!important;padding:12px 14px!important;border-radius:14px!important;
  background:linear-gradient(180deg,rgba(26,18,45,.92),rgba(15,10,28,.94))!important;
  border:1px solid rgba(152,122,255,.16)!important;text-align:start!important;
  color:#f4f0ff!important;box-shadow:none!important;
  transition:border-color .14s ease,transform .14s ease!important}
body.omx-chat .chip:hover{border-color:rgba(152,122,255,.36)!important;transform:translateY(-1px)!important}
body.omx-chat .chip .ct{font-size:13.5px!important;font-weight:700!important;line-height:1.5!important}
body.omx-chat .chip svg{color:#a78bfa!important;flex:0 0 auto!important}
body.omx-chat .composer{
  padding:8px 12px calc(12px + env(safe-area-inset-bottom))!important;
  background:linear-gradient(180deg,rgba(7,4,15,0),rgba(7,4,15,.92) 40%)!important}
body.omx-chat .cbox{
  border-radius:999px!important;padding:6px 6px 6px 6px!important;
  background:rgba(20,13,36,.94)!important;border:1px solid rgba(152,122,255,.28)!important;
  box-shadow:0 18px 44px -26px rgba(139,92,246,.9),inset 0 1px 0 rgba(255,255,255,.04)!important}
body.omx-chat .cbox:focus-within{border-color:rgba(168,85,247,.72)!important;
  box-shadow:0 0 0 3px rgba(139,92,246,.18),0 18px 44px -26px rgba(139,92,246,.9)!important}
body.omx-chat .cbox textarea{font-size:15px!important;color:#f4f0ff!important}
body.omx-chat .cbox textarea::placeholder{color:#8b83a8!important}
body.omx-chat .cbtn{width:38px!important;height:38px!important;border-radius:50%!important;
  background:rgba(139,92,246,.12)!important;color:#c4b5fd!important;border:0!important}
body.omx-chat .send{width:40px!important;height:40px!important;border-radius:50%!important;
  background:linear-gradient(135deg,#a855f7,#6d28d9)!important;color:#fff!important;
  box-shadow:0 12px 26px -14px rgba(139,92,246,.95)!important;border:0!important}
body.omx-chat .send[disabled]{opacity:.5!important}
body.omx-chat .side{background:linear-gradient(180deg,#0d0819,#080510)!important;
  border-inline-end:1px solid rgba(152,122,255,.14)!important}
body.omx-chat .side .foot a,body.omx-chat .side .foot button,
body.omx-chat .side .foot2 a,body.omx-chat .side .foot2 button{
  display:block!important;width:100%!important;background:transparent!important;border:0!important;
  border-radius:9px!important;color:#a79fc4!important;font-size:12.5px!important;font-weight:600!important;
  text-align:start!important;padding:7px 9px!important;min-height:34px!important;line-height:1.4!important;
  text-decoration:none!important;box-shadow:none!important}
body.omx-chat .side .foot a:hover,body.omx-chat .side .foot button:hover,
body.omx-chat .side .foot2 a:hover{background:rgba(139,92,246,.12)!important;color:#e9e3ff!important}
body.omx-chat .side .foot2{display:grid!important;grid-template-columns:1fr 1fr!important;
  gap:2px!important;margin:0 0 8px!important}
body.omx-chat .side h4{font-size:11px!important;letter-spacing:.04em!important;color:#7d7499!important;
  font-weight:700!important;margin:14px 9px 6px!important}
body.omx-chat .side .newchat{
  background:linear-gradient(135deg,#a855f7,#6d28d9)!important;border-radius:12px!important;
  font-weight:700!important;box-shadow:0 12px 26px -16px rgba(139,92,246,.9)!important}
body.omx-chat #om-svc summary{border-radius:12px!important;border:1px solid rgba(152,122,255,.16)!important;
  background:rgba(20,13,36,.7)!important}
body.omx-chat .w-facts{display:flex;flex-wrap:wrap;gap:6px;justify-content:center;margin:0 0 6px}
body.omx-chat .w-facts span{
  display:inline-flex;align-items:center;gap:5px;padding:4px 10px;border-radius:999px;
  background:rgba(139,92,246,.08);border:1px solid rgba(152,122,255,.16);
  color:#a79fc4;font-size:10.5px;font-weight:700}
body.omx-chat .w-facts b{color:#e9e3ff;font-weight:800}
body.omx-chat #capnotice{
  background:rgba(20,13,36,.85)!important;border:1px solid rgba(152,122,255,.16)!important;
  border-radius:14px!important;color:#a79fc4!important;font-size:11.5px!important;line-height:1.7!important;
  margin:0 14px 6px!important;padding:10px 12px!important}
body.omx-chat #om-svc{border-radius:14px!important;border:1px solid rgba(152,122,255,.14)!important;
  background:rgba(16,11,28,.7)!important;margin:0 12px 4px!important}
body.omx-chat #om-svc summary{font-size:11.5px!important;color:#a79fc4!important;padding:8px 12px!important;
  min-height:36px!important;background:transparent!important;border:0!important}
@media (min-width:900px){
  /* one wordmark on the screen: the bar's, so the sidebar starts with the new-chat button */
  body.omx-chat .side .brand{display:none!important}
  body.omx-chat .side{padding-top:12px!important}
}
@media (min-width:720px){
  body.omx-chat .w-hello{font-size:27px!important}
  body.omx-chat .w-chips{grid-template-columns:1fr 1fr!important}
}
"""

import re as _re

_DIV_OPEN = _re.compile(r"<div\b", _re.I)
_DIV_ANY = _re.compile(r"<div\b|</div>", _re.I)


def _block_end(html, start):
    """Index just past the </div> that closes the <div> beginning at `start`."""
    depth = 0
    for m in _DIV_ANY.finditer(html, start):
        depth += -1 if m.group(0).lower() == "</div>" else 1
        if depth == 0:
            return m.end()
    return -1


def enhance_landing(html, facts=None):
    """Repaint the chat screen in the shared system without moving anything it depends on.

    Only three things change in the markup: the bar's wordmark becomes the lockup with the
    tagline, the welcome gains a kicker and one line under the greeting, and the stat strip
    goes under the suggestion chips. Everything else is CSS over the existing classes, so the
    chat script's element ids and handlers are untouched.
    """
    if 'id="omx-css"' in html:
        return html
    h = html.replace("<body>", '<body class="omx-chat">', 1)
    old_bar = ('<span class="title">OMEGA AI</span>\n'
               '      <span class="badge">مساعد ذكاء اصطناعي</span>')
    new_bar = ('<span class="omx-lockup">' + mark() +
               '<span class="omx-wm2"><b>OMEGA AI</b><i>فكّر · ابتكر · أنجز</i></span></span>')
    if old_bar in h:
        h = h.replace(old_bar, new_bar, 1)
    else:
        h = h.replace('<span class="title">OMEGA AI</span>', new_bar, 1)
        h = h.replace('<span class="badge">مساعد ذكاء اصطناعي</span>', "", 1)
    kick = ('<p class="omx-kicker"><i></i>منصة الذكاء الاصطناعي بالعربي</p>')
    if '<h2 class="w-hello">' in h:
        h = h.replace('<h2 class="w-hello">', kick + '<h2 class="w-hello">', 1)
        k = h.index('</h2>', h.index('<h2 class="w-hello">')) + 5
        h = h[:k] + ('<p class="w-sub">اكتب اللي محتاجه بالعربي، وأوميجا تشتغل عليه: '
                     'ترجمة، كتابة، تحليل صورة، بحث بمصادر، أو كود.</p>') + h[k:]
    if facts:
        m = _DIV_OPEN.search(h, h.index('class="w-chips"') - 60)
        if m:
            end = _block_end(h, m.start())
            if end > 0:
                row = ('<p class="w-facts">' + "".join(
                    '<span><b>%s</b> %s</span>' % (esc(a), esc(b)) for a, b in facts) + '</p>')
                h = h[:end] + row + h[end:]
    css = '<style id="omx-css">' + OMX_CSS + OMX_CHAT_CSS + '</style>'
    if "</head>" in h:
        h = h.replace("</head>", css + "</head>", 1)
    return h

# --------------------------------------------------------------------------- legacy page classes
# The public pages that were written before this system use the same handful of classes:
# .pbar (their own bar), .wrap (the column), .card, .go, and on the plans page .plan/.gets/
# .metric/.cta. These rules repaint those names so a page keeps its markup and its script.
OMX_LEGACY_CSS = r"""
body.omx-pub{background:
  radial-gradient(760px 420px at 50% -140px,rgba(139,92,246,.30),rgba(139,92,246,0) 62%),
  linear-gradient(180deg,#0b0716 0%,#07040f 52%)!important;background-attachment:fixed!important;
  padding-bottom:calc(66px + env(safe-area-inset-bottom))}
body.omx-pub::before{content:"";position:fixed;inset:0;z-index:0;pointer-events:none;
  background-image:linear-gradient(rgba(168,85,247,.055) 1px,transparent 1px),
    linear-gradient(90deg,rgba(168,85,247,.055) 1px,transparent 1px);
  background-size:44px 44px;
  -webkit-mask-image:radial-gradient(70% 46% at 50% 0%,#000,transparent 74%);
  mask-image:radial-gradient(70% 46% at 50% 0%,#000,transparent 74%)}
body.omx-pub .bg{display:none!important}
body.omx-pub .wrap{
  position:relative;z-index:1;max-width:760px!important;margin:0 auto!important;
  padding:18px 15px 8px!important}
body.omx-pub .wrap>h1{
  font-size:26px!important;line-height:1.35!important;font-weight:800!important;margin:6px 0 8px!important;
  letter-spacing:-.015em!important;
  background:linear-gradient(180deg,#fff 28%,#cbb8ff 100%);
  -webkit-background-clip:text;background-clip:text;color:transparent!important}
body.omx-pub .wrap>.sub,body.omx-pub .wrap .sub{
  color:var(--omx-mut)!important;font-size:13.5px!important;line-height:1.75!important;
  margin:0 0 18px!important}
body.omx-pub .card{
  background:linear-gradient(180deg,rgba(28,19,48,.94),rgba(15,10,28,.96))!important;
  border:1px solid var(--omx-line)!important;border-radius:var(--omx-r-2)!important;
  box-shadow:none!important;color:var(--omx-ink)!important}
body.omx-pub .go{
  display:inline-flex!important;align-items:center!important;justify-content:center!important;
  min-height:44px!important;padding:0 18px!important;border-radius:999px!important;
  background:linear-gradient(135deg,#a855f7,#6d28d9)!important;color:#fff!important;
  border:0!important;font-family:inherit!important;font-size:13.5px!important;font-weight:700!important;
  text-decoration:none!important;box-shadow:0 14px 30px -18px rgba(139,92,246,.95)!important;
  cursor:pointer!important}
body.omx-pub .go.ghost{background:rgba(139,92,246,.10)!important;color:var(--omx-ink)!important;
  border:1px solid var(--omx-line-2)!important;box-shadow:none!important}
body.omx-pub .card{padding:15px 16px!important;margin:0 0 10px!important;
  display:flex!important;flex-direction:column!important;gap:2px!important}
body.omx-pub .card .nm{font-size:14.5px!important;font-weight:800!important;color:var(--omx-ink)!important}
body.omx-pub .card .pr{font-size:12.5px!important;color:var(--omx-mut)!important;line-height:1.7!important;
  margin:0 0 10px!important}
body.omx-pub .row{border-bottom:1px solid var(--omx-line)!important;padding:11px 0!important}
body.omx-pub .row .k{color:var(--omx-mut)!important;font-size:12.5px!important;font-weight:700!important}
body.omx-pub .row .v{color:var(--omx-ink)!important;font-size:13.5px!important}
body.omx-pub .row .v a{color:var(--omx-brand-3)!important;text-decoration:none!important}
body.omx-pub .about{
  margin:16px 0!important;padding:13px 15px!important;border-radius:var(--omx-r)!important;
  background:rgba(139,92,246,.07)!important;border:1px solid var(--omx-line)!important;
  color:var(--omx-mut)!important;font-size:12.5px!important;line-height:1.8!important}
body.omx-pub .about b{display:block!important;color:var(--omx-brand-3)!important;
  font-size:11.5px!important;margin-bottom:5px!important}
body.omx-pub #tf{position:relative;z-index:1;padding:16px!important;border-radius:var(--omx-r-2)!important;
  background:linear-gradient(180deg,rgba(28,19,48,.94),rgba(15,10,28,.96))!important;
  border:1px solid var(--omx-line)!important}
body.omx-pub #tf label{color:var(--omx-mut)!important;font-size:11.5px!important;font-weight:700!important;
  margin:12px 2px 5px!important}
body.omx-pub #tf input,body.omx-pub #tf textarea{
  width:100%!important;min-height:46px!important;padding:11px 13px!important;border-radius:12px!important;
  border:1px solid var(--omx-line-2)!important;background:rgba(12,8,24,.9)!important;
  color:var(--omx-ink)!important;font-family:inherit!important;font-size:14px!important;outline:none!important}
body.omx-pub #tf textarea{min-height:104px!important;resize:vertical!important}
body.omx-pub #go{min-height:46px!important;padding:0 26px!important;border:0!important;
  border-radius:999px!important;background:linear-gradient(135deg,#a855f7,#6d28d9)!important;
  color:#fff!important;font-family:inherit!important;font-size:14px!important;font-weight:700!important;
  cursor:pointer!important;box-shadow:0 14px 30px -18px rgba(139,92,246,.95)!important}
body.omx-pub #copy{border-radius:10px!important;border:1px solid var(--omx-line-2)!important;
  background:rgba(139,92,246,.10)!important;color:var(--omx-ink)!important;font-family:inherit!important}
body.omx-pub #supf{position:relative;z-index:1;max-width:620px;margin:22px auto 0!important;
  padding:16px!important;border-radius:var(--omx-r-2)!important;
  background:linear-gradient(180deg,rgba(28,19,48,.94),rgba(15,10,28,.96))!important;
  border:1px solid var(--omx-line)!important}
body.omx-pub #supf input,body.omx-pub #supf textarea{
  width:100%!important;min-height:46px!important;margin:0 0 9px!important;padding:11px 13px!important;
  border-radius:12px!important;border:1px solid var(--omx-line-2)!important;
  background:rgba(12,8,24,.9)!important;color:var(--omx-ink)!important;
  font-family:inherit!important;font-size:14px!important;outline:none!important}
body.omx-pub #supf textarea{min-height:96px!important;resize:vertical!important}
body.omx-pub #supf input::placeholder,body.omx-pub #supf textarea::placeholder{color:var(--omx-dim)!important}
body.omx-pub #supf button{min-height:46px!important;padding:0 22px!important;border:0!important;
  border-radius:999px!important;background:linear-gradient(135deg,#a855f7,#6d28d9)!important;
  color:#fff!important;font-family:inherit!important;font-size:13.5px!important;font-weight:700!important;
  cursor:pointer!important;box-shadow:0 14px 30px -18px rgba(139,92,246,.95)!important}
body.omx-pub .wrap h2{position:relative;z-index:1}
body.omx-pub .go[href*="wa.me"]{background:linear-gradient(135deg,#25d366,#0f9d58)!important}
body.omx-pub .card .go{width:auto!important;align-self:flex-start!important}
body.omx-pub .back{display:inline-flex!important;align-items:center!important;gap:6px!important;
  margin-top:16px!important;padding:10px 16px!important;border-radius:999px!important;
  background:rgba(139,92,246,.12)!important;border:1px solid var(--omx-line-2)!important;
  color:var(--omx-brand-3)!important;text-decoration:none!important;font-size:12.5px!important;
  font-weight:700!important}
/* ---- plans ---- */
body.omx-pub .plans{display:grid!important;gap:12px!important;margin:0!important;padding:0!important;
  list-style:none!important;border:0!important}
body.omx-pub .plan{
  position:relative!important;padding:18px 16px!important;border-radius:var(--omx-r-2)!important;
  overflow:visible!important;
  background:linear-gradient(180deg,rgba(26,18,45,.94),rgba(14,9,26,.96))!important;
  border:1px solid var(--omx-line)!important;margin:0!important}
body.omx-pub .plan[data-plan="pro"]{
  border:1.5px solid transparent!important;
  background:
    linear-gradient(180deg,rgba(32,20,58,.98),rgba(17,11,32,.98)) padding-box,
    linear-gradient(150deg,#c084fc,#7c3aed 45%,#22d3ee) border-box!important;
  box-shadow:0 24px 60px -30px rgba(139,92,246,.9)!important}
body.omx-pub .plan[data-plan="pro"]::before{
  content:"موصى به";position:absolute;top:-11px;inset-inline-start:16px;
  padding:3px 10px;border-radius:999px;background:linear-gradient(135deg,#a855f7,#6d28d9);
  color:#fff;font-size:10.5px;font-weight:800;box-shadow:0 8px 18px -10px rgba(139,92,246,.9)}
body.omx-pub .ph{display:flex!important;align-items:center!important;gap:8px!important}
body.omx-pub .step{
  width:22px;height:22px;border-radius:7px;display:grid;place-items:center;font-size:11px;
  font-weight:800;background:rgba(139,92,246,.16);color:var(--omx-brand-3)}
body.omx-pub .pname{font-size:14.5px!important;font-weight:800!important;margin:0!important;color:var(--omx-mut)!important}
body.omx-pub .price{display:flex!important;align-items:baseline!important;gap:6px!important;
  margin:6px 0 2px!important}
body.omx-pub .price .n{font-size:34px!important;font-weight:800!important;letter-spacing:-.02em!important;
  line-height:1!important;color:var(--omx-ink)!important}
body.omx-pub .price .u{font-size:12px!important;color:var(--omx-mut)!important;font-weight:600!important}
body.omx-pub .metric{
  margin:12px 0!important;padding:9px 12px!important;border-radius:12px!important;
  font-size:12px!important;font-weight:700!important;color:#a5f3fc!important;
  background:rgba(34,211,238,.09)!important;border:1px solid rgba(34,211,238,.22)!important}
body.omx-pub .adds{display:flex!important;align-items:center!important;gap:6px!important;
  margin:12px 0 8px!important;font-size:12px!important;color:var(--omx-mut)!important;font-weight:700!important}
body.omx-pub .adds .plus{color:var(--omx-green)!important;font-weight:800!important}
body.omx-pub .gets{list-style:none!important;margin:0 0 16px!important;padding:0!important;
  display:flex!important;flex-direction:column!important;gap:8px!important}
body.omx-pub .gets li{position:relative!important;padding-inline-start:24px!important;
  font-size:12.5px!important;line-height:1.65!important;color:var(--omx-ink)!important}
body.omx-pub .gets li::before{content:"";position:absolute;inset-inline-start:0;top:4px;
  width:16px;height:16px;border-radius:50%;background:rgba(52,211,153,.16) url("data:image/svg+xml;charset=utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%2334d399' stroke-width='3.4' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M4 12.5 9.5 18 20 6.5'/%3E%3C/svg%3E") center/11px no-repeat}
body.omx-pub .cta{
  display:flex!important;align-items:center!important;justify-content:center!important;width:100%!important;
  min-height:46px!important;border-radius:999px!important;border:0!important;cursor:pointer!important;
  background:linear-gradient(135deg,#a855f7,#6d28d9)!important;color:#fff!important;
  font-family:inherit!important;font-size:13.5px!important;font-weight:700!important;
  text-decoration:none!important;box-shadow:0 14px 30px -18px rgba(139,92,246,.95)!important}
body.omx-pub .cta.ghost{background:rgba(139,92,246,.10)!important;color:var(--omx-ink)!important;
  border:1px solid var(--omx-line-2)!important;box-shadow:none!important}
body.omx-pub .steps{display:none!important}
body.omx-pub .hero,body.omx-pub .plans,body.omx-pub .wrap{border-top:0!important;border-bottom:0!important}
body.omx-pub .hero{padding:6px 0 4px!important;text-align:start!important}
body.omx-pub .wrap>.sub+hr,body.omx-pub .plans>hr{display:none!important}
@media (min-width:860px){
  body.omx-pub{padding-bottom:0}
  body.omx-pub .plans{grid-template-columns:repeat(3,minmax(0,1fr))!important;gap:14px!important;
    align-items:start!important}
  body.omx-pub .plan[data-plan="pro"]{transform:translateY(-6px)}
  body.omx-pub .wrap{padding-top:24px!important}
  body.omx-pub .wrap>h1{font-size:32px!important}
}
"""

OMX_GATE_CSS = r"""
body.omx-gate-body{display:block!important;background:
  radial-gradient(700px 400px at 50% -120px,rgba(139,92,246,.34),rgba(139,92,246,0) 62%),
  linear-gradient(180deg,#0b0716 0%,#07040f 55%)!important;background-attachment:fixed!important}
body.omx-gate-body .bg{display:none!important}
body.omx-gate-body .stage{
  width:100%!important;max-width:420px!important;margin:0 auto!important;padding:22px 14px 40px!important;
  display:block!important}
body.omx-gate-body .card{
  min-height:0!important;height:auto!important;display:block!important;justify-content:flex-start!important;
  border-radius:24px!important;padding:24px 20px 18px!important;text-align:center!important;
  background:linear-gradient(180deg,rgba(30,20,54,.96),rgba(15,10,28,.98))!important;
  border:1px solid rgba(152,122,255,.34)!important;
  box-shadow:0 40px 90px -40px rgba(0,0,0,.95),0 18px 50px -24px rgba(139,92,246,.6)!important}
body.omx-gate-body .card::before{display:none!important}
body.omx-gate-body .card>a[href="/"]{
  position:static!important;display:inline-flex!important;margin:0 0 14px!important;
  padding:7px 13px!important;border-radius:999px!important;
  background:rgba(139,92,246,.10)!important;border:1px solid rgba(152,122,255,.26)!important;
  color:#c4b5fd!important;font-size:11.5px!important;font-weight:700!important}
body.omx-gate-body .mark{width:54px!important;height:54px!important;margin:0 auto 12px!important;
  border-radius:16px!important;display:grid!important;place-items:center!important;
  background:linear-gradient(150deg,#a855f7,#6d28d9 72%)!important;
  box-shadow:0 0 0 1px rgba(196,181,253,.30),0 16px 36px -18px rgba(139,92,246,.95)!important}
body.omx-gate-body .mark img{display:none!important}
body.omx-gate-body .mark::before{content:"Ω";color:#fff;font-size:30px;font-weight:800;line-height:1;
  font-family:"Cairo",system-ui,sans-serif;transform:translateY(-1px)}
body.omx-gate-body .word{font-size:20px!important;font-weight:800!important;margin:0 0 6px!important}
body.omx-gate-body .sub{margin:0 0 16px!important;color:#a79fc4!important;font-size:12.5px!important;
  line-height:1.7!important}
body.omx-gate-body .form{gap:9px!important}
body.omx-gate-body .lbl{font-size:11.5px!important;color:#a79fc4!important;font-weight:700!important}
body.omx-gate-body .inp{
  height:46px!important;border-radius:12px!important;border:1px solid rgba(152,122,255,.34)!important;
  background:rgba(12,8,24,.9)!important;color:#f4f0ff!important;font-size:14px!important}
body.omx-gate-body .inp:focus{border-color:#a855f7!important;box-shadow:0 0 0 3px rgba(139,92,246,.20)!important}
body.omx-gate-body .pbtn{
  height:48px!important;border-radius:14px!important;
  background:linear-gradient(135deg,#a855f7,#6d28d9)!important;font-size:14px!important;
  box-shadow:0 16px 34px -20px rgba(139,92,246,.95)!important}
body.omx-gate-body .gbtn{border-radius:14px!important;height:50px!important;
  box-shadow:0 14px 30px -20px rgba(196,181,253,.5)!important}
body.omx-gate-body .glabel{font-size:14px!important}
body.omx-gate-body .or{color:#7d7499!important;font-size:11.5px!important}
body.omx-gate-body .row a{color:#c4b5fd!important;font-size:12px!important;font-weight:700!important;
  text-decoration:none!important}
body.omx-gate-body .cfoot{border-top:1px solid rgba(152,122,255,.16)!important;
  margin-top:16px!important;padding-top:12px!important}
body.omx-gate-body .cfoot a{color:#c4b5fd!important;font-size:12px!important}
"""

_PBAR = _re.compile(r'<header class="pbar">.*?</header>', _re.S)
_BTOP = _re.compile(r'<div class="top">.*?</div>\s*(?=<h1)', _re.S)

_PREFIXES = (("/tools", "/tools"), ("/plans", "/plans"), ("/services", "/services"),
             ("/account", "/account"), ("/business", "/services"))


def active_for(path):
    p = (path or "/").split("?")[0]
    for pre, nav in _PREFIXES:
        if p == pre or p.startswith(pre + "/"):
            return nav
    return "/" if p in ("/", "/login", "/signup", "/welcome") else ""


_BODY_OPEN = _re.compile(r"(<body[^>]*>)", _re.I)
_HTML_OPEN = _re.compile(r"<html([^>]*)>", _re.I)
_HEAD_OPEN = _re.compile(r"(<head[^>]*>)", _re.I)


def inject_page(html, path="/", auth=""):
    """One pass over any public page: shared bar, shared tokens, footer and phone tabs.

    Idempotent and inert on anything that is not an HTML page with a </head>. A page keeps its
    own markup and script; only its bar is swapped and the stylesheet is appended last.
    """
    if not html or "omx-css" in html or "</head>" not in html:
        return html
    active = active_for(path)
    gate = ('class="stage"' in html or "class='stage'" in html)
    had_footer = "<footer" in html
    h = html
    if "<body>" in h:
        h = h.replace("<body>", '<body class="%s">' % ("omx-gate-body" if gate else "omx-pub"), 1)
    barred = False
    if "<!--omx-->" in h:
        h = h.replace("<!--omx-->", topbar(active, auth), 1)
        barred = True
    elif _PBAR.search(h):
        h = _PBAR.sub(lambda m: topbar(active, auth), h, count=1)
        barred = True
    elif _BTOP.search(h):
        h = _BTOP.sub(lambda m: topbar(active, auth), h, count=1)
        barred = True
    elif gate:
        h = h.replace('<main class="stage">', topbar(active, auth) + '<main class="stage">', 1)
        h = h.replace("<main class='stage'>", topbar(active, auth) + "<main class='stage'>", 1)
        barred = True
    if not barred:
        # a page with no bar of its own still gets the shared one, right after <body>
        h = _BODY_OPEN.sub(lambda m: m.group(1) + topbar(active, auth), h, count=1)
    if "data-theme=" not in h[:400]:
        # the page brought its own <html>; the theme is the layer's, not the page's
        h = _HTML_OPEN.sub(lambda m: '<html' + m.group(1) + ' data-theme="dark">', h, count=1)
    if 'id="omx-theme"' not in h:
        h = _HEAD_OPEN.sub(lambda m: (m.group(1) + '<meta name="theme-color" content="#07040f">'
                                      + '<script id="omx-theme">' + _THEME_JS + _THEME_BTN_JS
                                      + '</script>'), h, count=1)
    css = OMX_CSS + (OMX_GATE_CSS if gate else OMX_LEGACY_CSS)
    h = h.replace("</head>", '<style id="omx-css">' + css + '</style></head>', 1)
    # 3.5.735: a page that already prints its own footer keeps it. /plans carried one and the
    # layer appended a second, so the live page ended with the same footer twice.
    if not gate and "</body>" in h:
        tail = tabbar(active) if had_footer else footer() + tabbar(active)
        h = h.replace("</body>", tail + "</body>", 1)
    return h
