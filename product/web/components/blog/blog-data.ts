export type BlogBlock =
  | { type: "p"; text: string }
  | { type: "h2"; text: string }
  | { type: "list"; items: string[] }
  | { type: "quote"; text: string }
  | { type: "code"; language: string; code: string };

export type BlogPost = {
  slug: string;
  title: string;
  excerpt: string;
  category: string;
  date: string;
  readTime: string;
  author: { name: string; role: string };
  content: BlogBlock[];
};

export const BLOG_POSTS: BlogPost[] = [
  {
    slug: "designing-a-restaurant-agent-control-pane",
    title: "Designing an agent control pane for a 200-seat restaurant",
    excerpt:
      "What we learned running hundreds of kitchen, inventory, and accounting agents from a single pane of glass.",
    category: "Operations",
    date: "2026-12-14",
    readTime: "6 min read",
    author: { name: "CTX11 Engineering", role: "Platform team" },
    content: [
      {
        type: "p",
        text: "A busy restaurant does not need one clever model. It needs dozens of small, boring agents that each own a narrow job — watch the pass, count the walk-in, reconcile an invoice — and a single place to see whether they did it.",
      },
      { type: "h2", text: "Start with the work, not the model" },
      {
        type: "p",
        text: "Every agent in CTX11 starts as a short job description: what it watches, what it is allowed to change, and who signs off when it is unsure. That contract is what makes it safe to run hundreds of them at once.",
      },
      {
        type: "list",
        items: [
          "Name the trigger — a ticket, a delivery, a table seating, a closing shift.",
          "Bound the actions — draft, notify, or commit, and to which systems.",
          "Define the success metric before the agent goes live.",
        ],
      },
      { type: "h2", text: "Evaluating agents in production" },
      {
        type: "p",
        text: "Agents are evaluated on the same runs they execute. Each evaluation checks a sample of recent runs against the agent's contract and surfaces drift, regressions, and opportunities to tighten the prompt or the tools.",
      },
      {
        type: "quote",
        text: "If an operator cannot explain what an agent did in the last hour, it should not be running in their restaurant.",
      },
      { type: "h2", text: "What we would do next" },
      {
        type: "p",
        text: "The next iteration is about hand-offs: letting a kitchen agent flag a shortage and hand it to an inventory agent with full context, while both stay visible in the same control pane.",
      },
    ],
  },
  {
    slug: "voice-and-vision-on-the-kitchen-line",
    title: "Voice and vision agents on the kitchen line",
    excerpt:
      "Handsfree operation means the agent has to hear the ticket station and see the pass — here is the architecture we landed on.",
    category: "Engineering",
    date: "2026-12-02",
    readTime: "8 min read",
    author: { name: "CTX11 Engineering", role: "Platform team" },
    content: [
      {
        type: "p",
        text: "Line cooks do not have a free hand for a tablet. Voice and vision agents let the kitchen ask questions and receive updates without breaking rhythm, which means latency and noise tolerance matter more than model size.",
      },
      { type: "h2", text: "One loop, two sensors" },
      {
        type: "p",
        text: "The kitchen agent runs a single loop that fuses short voice commands with a low-frame-rate camera feed at the pass. Events are fused before reasoning so the agent never answers a question about a plate it can no longer see.",
      },
      {
        type: "list",
        items: [
          "Voice: wake-word gated, 600ms end-of-speech detection.",
          "Vision: on-device cropping, only frame diffs to the model.",
          "State: ticket queue merged with the live pass view.",
        ],
      },
      { type: "h2", text: "Latency budgets" },
      {
        type: "p",
        text: "We budget 1.2 seconds end to end for spoken answers and 4 seconds for pass-state updates. Anything slower gets queued as a notification instead of interrupting the line.",
      },
      {
        type: "quote",
        text: "The best kitchen agent is the one a cook forgets is there until they need it.",
      },
      { type: "h2", text: "Failure modes" },
      {
        type: "p",
        text: "A crowded kitchen produces false wakes and occluded plates. Every voice command above the noise threshold is confirmed with a short spoken echo, and vision-driven actions are always reversible.",
      },
    ],
  },
  {
    slug: "tracing-every-agent-run",
    title: "360 tracing: debugging an agent run end to end",
    excerpt:
      "Every tool call, observation, and decision in one timeline — how we made agent runs reproducible.",
    category: "Engineering",
    date: "2026-11-20",
    readTime: "5 min read",
    author: { name: "CTX11 Engineering", role: "Platform team" },
    content: [
      {
        type: "p",
        text: "Logs tell you that something happened. Traces tell you why. For every agent run we record a single span tree covering the trigger, every model request, every tool call, and the final action taken.",
      },
      { type: "h2", text: "Why traces beat logs" },
      {
        type: "p",
        text: "When a purchase order is wrong, the question is rarely what happened — it is which observation produced the bad decision. A trace keeps the inputs and outputs of each step side by side so that question answers itself.",
      },
      {
        type: "code",
        language: "json",
        code: `{
  "run": "inv_2041",
  "agent": "ledger",
  "steps": [
    { "op": "fetch_invoice", "ms": 120 },
    { "op": "match_po", "ms": 84, "match": true },
    { "op": "code_gl", "ms": 41, "account": "produce" },
    { "op": "queue_payment", "ms": 63 }
  ]
}`,
      },
      { type: "h2", text: "Reading a trace" },
      {
        type: "list",
        items: [
          "Filter by agent, restaurant, or time window.",
          "Expand any step to see the exact prompt and tool payload.",
          "Replay from any step against the current agent version.",
        ],
      },
      {
        type: "p",
        text: "Traces are retained per workspace so operators and engineers can review the same run from the same page of glass.",
      },
    ],
  },
  {
    slug: "forecasting-covers-without-over-ordering",
    title: "Forecasting covers without over-ordering produce",
    excerpt:
      "A practical loop for pairing POS history, reservations, and inventory counts inside one agent.",
    category: "Playbooks",
    date: "2026-11-08",
    readTime: "4 min read",
    author: { name: "CTX11 Engineering", role: "Platform team" },
    content: [
      {
        type: "p",
        text: "Most forecasting tools fail at the same place: they produce a number, and someone still has to translate it into prep lists and purchase orders. A forecasting agent closes that gap by owning the follow-through.",
      },
      { type: "h2", text: "The weekly prep loop" },
      {
        type: "list",
        items: [
          "Pull covers from POS history and upcoming reservations.",
          "Adjust for weather, events, and last week's actuals.",
          "Compare against walk-in counts and draft a prep + order plan.",
          "Send the plan for a one-tap approval before anything is ordered.",
        ],
      },
      { type: "h2", text: "Guardrails" },
      {
        type: "p",
        text: "Ordering is always a draft by default. The agent can move faster only for items the operator has explicitly marked as safe to auto-order, and every change is traceable back to the forecast that caused it.",
      },
    ],
  },
];

export function getPost(slug: string) {
  return BLOG_POSTS.find((post) => post.slug === slug);
}

export function formatPostDate(date: string) {
  return new Date(date).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}
