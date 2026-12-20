# PROJECT_CHARTER — OMEGA AI

<!-- stamp:begin -->
**Stamped by build 3.5.634, generated on top of commit `e82233d`, 2026-12-20 13:19.** The build stamp is generated. The content below was last re-derived against **3.5.578**; if that is older than the live `/ready` version, this document is stale - trust the live number, not the prose.
<!-- stamp:end -->

Owner: عمر عبده (Omar Abdo). Written 19 December 2026 from the owner's own instructions and from
the repository as it stands at `f3fa770` (live 3.5.563). Every claim here is either the owner's
words with a date, or something in this repository.

## 1. What the product is

One FastAPI application in one file, `app/omega/api.py`, served by uvicorn, that is four products
behind one Arabic interface:

- **A chat assistant in Egyptian Arabic** (`/`, `/api/webchat`, `/api/webchat/stream`) with tools,
  memory, search with sources, voice, file reading, image generation and a code runner.
- **A site builder** for small businesses (`/code-lab`, `/api/codelab/*`, `/build/{tok}`): a
  visitor describes their business, the engine builds a page, the owner publishes it to a link.
- **Paid products** (`/business/guard`, `/business/books`, `/business/check`) sold to small
  Egyptian businesses, and three subscription plans (`/plans`: 0 / 299 / 999 EGP per month,
  measured live 19 Dec 11:26).
- **A support bot and store tools** a shop owner sets up for their own shop (`/api/store/*`,
  `/api/shop/*`, `/secret/{token}`).

Plus the operational surface that makes it sellable: accounts, sessions, MFA, roles, an audit log,
LeakWatch (secret scanning), a security scan page, jobs/monitoring, invoices and an owner
dashboard.

Measured size at `f3fa770`: `api.py` 64,867 lines / 3.90 MB, 276 declared routes, 31 Python files
in `app/`, 72,219 lines across `app/omega/*.py` (the line count was taken at `8bcc96e`; 3.5.563 adds
29 lines to `api.py` and changes no structure).

## 2. Why it exists

The owner's goal, in his words across sessions:

- 19 Dec 2026, master prompt: «تطوير المشروع إلى مستوى منتجات البرمجيات العالمية من حيث الوظائف،
  والتصميم، والأمان، والاستقرار، وسهولة الاستخدام، وجودة التنفيذ» — take OMEGA to the level of
  world software products in function, design, security, stability, usability and execution.
- The standing instruction that outranks everything else in practice: «اهم حاجه تتطوير اوميجا
  ميقفش» — the one thing that matters is that development never stops.
- The commercial goal: «عايز اشوف نتيجه» and «عايزه يجيب فلوس» — he wants it to earn. The route to
  that is Egyptian-Arabic specialty, tools a shop owner or freelancer actually needs, and speed,
  not a general-purpose assistant competing with the big labs.

## 3. Who it is for

- **Primary:** an Egyptian small-business owner or freelancer with a phone, no computer, no card,
  and no patience for English dashboards. The product's own copy is written for him.
- **Secondary:** a shop's customer, who meets OMEGA through the shop's own page or support bot and
  never signs up.
- **The owner himself**, as operator: he reads `/owner`, `/diagnostics`, the audit log and the
  deploy runbook.

That audience decides most engineering questions. It is why the app must work on a 390-px screen,
why Egyptian mobile CGNAT made per-address rate limiting wrong (D-003), why the transfer number
matters more than a payment gateway, and why every answer has to be in the language it was asked
in.

## 4. Scope of this charter

In scope: everything served from `https://omega-ai-z5fx.onrender.com`, its image
`ghcr.io/mrb282020-dev/omega`, the browser service (`omega-browser`), and the LIFE API
(`omega-life-api`) where it shares this repository's build.

Out of scope, and why:

- **Card payments / online gateways.** No card, no bank account, no commercial register. Payment
  is a mobile-wallet transfer the owner confirms by hand (see `KNOWN_ISSUES.md` K-001 for what that
  means for the guard product). Nothing in this repository may imply the site can take or refund a
  card.
- **Paid infrastructure.** Every service is a free tier. The limit is real and measured: on
  16 December the workspace read 500/500 included pipeline minutes with no card on file, which
  disabled the Manual Deploy button on every service. Deploys today go through an image pull plus
  the deploy hook (D-008); whether that path consumes pipeline minutes is unproven on this account
  and is a number to read before and after a deploy, not to assume (`DEPLOY_RUNBOOK.md` §6).
- **A trained model of its own.** OMEGA runs on free-tier providers (Gemini primary, Groq and
  OpenRouter as the pool). It is not building a model.
- **Multiple regions / horizontal scale.** The audit chain head is per process; two instances
  against one audit table are not supported (KNOWN-LIMITS).

## 5. The operating rules this project holds itself to

These are decisions already taken and proven by the events that produced them, not aspirations.
Each has its entry in `DECISIONS.md`.

1. **One version, one push** (D-001). The version lives in two places — the first line of the
   `Dockerfile` and `VERSION` in `api.py` — and CI fails when they disagree. It caught exactly that
   at 08:56 UTC today.
2. **A gate measured from outside, not a claim from inside** (D-005). Every version today was
   proven at the endpoint, not by a function returning True in isolation. Today's two most
   valuable findings — a shared key that could write a GitHub token, and a page that promised
   customers things the client never said — were both found by measuring the product from outside.
3. **Deny by default** (D-002). A route that is not in `_ROUTE_DECL` is a 404. A gate that raises is
   a closed gate. A store that cannot answer denies.
4. **Nothing is called done on the strength of code** (master prompt, section 11). The five-step
   ladder in `README.md` is the only accepted evidence.
5. **Free tier, no card, no money commitments without the owner** (his standing limit; master
   prompt, section 1: «لا تشترِ خدمات أو تنشئ التزامات مالية أو حسابات مدفوعة دون إذن صريح»).

## 6. What success looks like

Not "a project that looks complete" — his words: «لا أريد مشروعًا يبدو مكتملًا؛ أريد مشروعًا يمكن
إثبات أنه مكتمل وفق متطلباته واختباراته». Concretely, for the next period:

- A stranger's first visit answers in under 30 seconds, in Egyptian Arabic, with a source when it
  answers a fact.
- A shop owner can describe his business, get a page that says only what he said, and publish it —
  with the publish path proven on production, not only locally (today it is not; K-012).
- Nothing on the site takes money for something the code does not do (today one page does;
  K-001).
- The build stays reproducible from the repository alone, and every deploy states its version in
  `/health`.
- A new session can start from `docs/` and know what is true without asking anyone.

## 7. The roles the owner asked the team to hold

The master prompt names eleven roles (CTO, product, backend, frontend, mobile, AI/API, UI/UX,
DevOps, security, QA, performance, documentation, final review). In practice this project is one
owner plus agent sessions, so the roles are a checklist applied to each change rather than a team.
The one with a hard veto is the last one: a reviewer that refuses incomplete work. Its mechanical
form here is CI — `verify.yml` fails a build that is not reproducible, a version that disagrees
with itself, a tree that adds a new swallowed exception, or a page a stranger cannot load.
