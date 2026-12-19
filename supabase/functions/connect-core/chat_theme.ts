// The in-chat look: the Ryagram website's own design system (assets/ryagram-ds.css, WEB v1.1) carried into the pages Ryagram shows INSIDE an AI chat (CONNECT, 2026-12-18; Ryan: "as polished as the redesigned website: same dark look, colours, type, buttons").
// ONE place for it, so the home panel, the three cards and (by tools/chat-editor/chat-extra.css, which repeats the same values) the chat editor can not drift apart.
// What is taken from the site, value for value: the dark ground and surface (--paper #1b1b23, --soft #23232d, as the release has them), the ink and muted greys, the hairline lines, the ONE orange accent (#ff8a3d, its light #ffb27a, dark ink #1a1008),
// the sans stack, 800-weight headings with -.03em tracking, the small caps eyebrow, the pill buttons (surface gradient; the primary one an orange gradient with a glow), the 28 px pill badge, 20 px / 12 px corners.
// What is NOT taken: nothing animated (no hover lift, no shine sweep: a chat panel stays still), no web font and no image (the page's rules allow neither), no backdrop blur.
// The panel's own ground is solid (the surface gradient laid over --paper) because the host's chat colour shows through a transparent page: a light chat must still read the dark panel.
// Pure strings; no dependencies. tests/connect-chat-theme.test.mjs pins the values against assets/ryagram-ds.css.

export const THEME_TOKENS = ":root{color-scheme:dark;--paper:#1b1b23;--soft:#23232d;--ink:#f4f3ef;--ink-2:#c9c8c2;--muted:#9a99a3;--line:rgba(255,255,255,.09);--line-2:rgba(255,255,255,.16);" +
  "--accent:#ff8a3d;--accent-2:#ffb27a;--accent-ink:#1a1008;--ok:#8fe3cf;--glow:rgba(255,138,61,.28);" +
  "--sans:ui-sans-serif,system-ui,-apple-system,\"Segoe UI\",Roboto,\"Helvetica Neue\",Arial,sans-serif}";

/** The page ground and the type: transparent page, the site's sans, its ink. */
export const THEME_BASE = "*{box-sizing:border-box}html,body{margin:0;background:transparent}body{font:15px/1.5 var(--sans);color:var(--ink);-webkit-font-smoothing:antialiased}";

/** The raised panel every page sits in (the site's .card): solid ground + the faint top-light surface, a hairline, the site's soft shadow, a 20 px corner. */
export const themePanel = (sel: string, maxWidth: number): string =>
  sel + "{position:relative;min-width:0;max-width:" + maxWidth + "px;padding:20px;border-radius:20px;border:1px solid var(--line);background:linear-gradient(180deg,rgba(255,255,255,.06),rgba(255,255,255,.02)),var(--paper);box-shadow:0 1px 0 rgba(255,255,255,.05) inset,0 8px 24px rgba(0,0,0,.35)}" +
  "@media (max-width:420px){" + sel + "{padding:16px;border-radius:16px}}";

/** Headings and the small caps eyebrow, as the site sets them. */
export const THEME_TYPE = "h1{margin:0;font:800 22px/1.15 var(--sans);letter-spacing:-.03em;color:var(--ink)}" +
  "h2{margin:18px 0 8px;font:600 12px/1.3 var(--sans);letter-spacing:.16em;text-transform:uppercase;color:var(--accent-2)}" +
  "h3{margin:0 0 4px;font:700 16px/1.25 var(--sans);letter-spacing:-.01em;color:var(--ink)}" +
  ".hint,.rule,.meta{color:var(--muted);font-size:13px}.hint{margin:10px 0 0}";

/** The site's buttons: a pill, 44 px tall, the surface gradient on a hairline; .primary the orange one with its glow; .quiet bare. */
export const THEME_BUTTONS = "button{min-height:44px;padding:0 20px;border-radius:999px;border:1px solid var(--line-2);background:linear-gradient(180deg,rgba(255,255,255,.09),rgba(255,255,255,.03)),var(--soft);color:var(--ink);font:600 14px/1 var(--sans);cursor:pointer}" +
  "button:hover{border-color:rgba(255,255,255,.28)}" +
  "button.primary{background:linear-gradient(180deg,#ffa05c,#ff7a26);border-color:rgba(255,200,150,.55);color:var(--accent-ink);box-shadow:0 1px 0 rgba(255,255,255,.4) inset,0 10px 30px var(--glow)}" +
  "button.primary:hover{filter:brightness(1.06)}" +
  "button.quiet{background:transparent;border-color:transparent;color:var(--ink-2)}button.quiet:hover{border-color:var(--line-2)}" +
  "button:focus-visible{outline:2px solid var(--accent-2);outline-offset:2px}button[disabled]{opacity:.55;cursor:default}";

/** The site's 28 px pill badge (.badge .soon: the accent on a faint accent ground). */
export const THEME_BADGE = ".tag{display:inline-flex;align-items:center;height:24px;padding:0 10px;border-radius:999px;font:650 11px/1 var(--sans);letter-spacing:.04em;color:var(--accent-2);background:rgba(255,138,61,.1);border:1px solid rgba(255,138,61,.28)}";

/** Everything the pages share, in one string, for a page that only needs the common part. */
export const THEME_COMMON = THEME_TOKENS + THEME_BASE + THEME_TYPE + THEME_BUTTONS + THEME_BADGE;
