// The page has two states: the start screen and a reply. The green side shows the documents:
// their contents on the start screen, the clause that answers in a reply.

const $ = (id) => document.getElementById(id);
const body = document.body;
const reply = $("reply");
const source = $("source");
const input = $("question");
const submit = $("submit");
const find = $("find");
const chapter = $("chapter");

// What each chapter answers, in plain words, and questions that lead into it (all from the evaluation set).
const CHAPTERS = new Map([
  ["Purpose and Scope", {
    about: "Which buildings are covered, and which document wins in a conflict",
    questions: ["Who wins if the contract and the requirements document contradict each other?"],
  }],
  ["Roles and Responsibilities", {
    about: "Who approves deliveries, who coordinates, and where files are exchanged",
    questions: ["Can I send the models to the client by email?"],
  }],
  ["Information Content", {
    about: "Which data must be stored in the model, from fire ratings to carbon",
    questions: ["Which fire resistance ratings may a door carry?", "What details must be stored for plant equipment at handover?"],
  }],
  ["Naming and File Formats", {
    about: "How files are named, coded and saved",
    questions: ["How should a drawing file be named?", "In what file format must drawings be submitted?"],
  }],
  ["Delivery Milestones", {
    about: "What is due, and when",
    questions: ["When is the delivery for the technical design stage due?", "On which weekday and at what time is the combined model due every fortnight?"],
  }],
  ["Quality Checks", {
    about: "How deliveries are checked, rejected and sent again, and who may see them",
    questions: ["How long does the information manager have to check a submission?", "What happens to a file with a wrong name?"],
  }],
  ["Guide", {
    about: "EIRs explained in plain language, for readers new to them",
    questions: ["What separates the client's information requirements from the supplier's delivery plan?", "What mistakes do people make when writing requirements?"],
  }],
]);
const STARTERS = ["When is the delivery for the technical design stage due?", "Which fire resistance ratings may a door carry?", "What happens to a file with a wrong name?"];
// The online demo has no server: it replays the answers recorded in the evaluation.
const recorded = "recorded" in body.dataset;
const startPage = location.pathname;
const placeholder = recorded ? "Ask about email, deadlines or fire ratings" : "Can I send models by email?";
const still = matchMedia("(prefers-reduced-motion: reduce)");
const replies = new Map(); // question -> reply, so Back never asks twice
let library = [];
let byId = new Map();
let current = "Purpose and Scope";
let run = 0; // identifies the newest question; older replies are dropped

/** Build an element. Text always goes in as text, never as markup. */
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key in node) node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.filter((child) => child !== null && child !== ""));
  return node;
}

const transition = (change) =>
  document.startViewTransition && !still.matches ? document.startViewTransition(change).updateCallbackDone : change();

const nameOf = (item) => (item.number ? `EIR-${item.number}` : item.title);

/* The clause field ------------------------------------------------------- */

/** Clause text with every "EIR-4.1" turned into a way to reach that clause, and found words marked. */
function linked(text, go, word = "") {
  return text.split(/(EIR-\d+\.\d+[.,;]?)/).flatMap((piece) => {
    const [, name, punctuation] = piece.match(/^(EIR-\d+\.\d+)([.,;]?)$/) ?? [];
    const target = byId.get(`pdf:${name}`);
    if (!target) return marked(piece, word);
    const button = el("button", { type: "button", onclick: () => go(target.id) }, name);
    return [el("span", { className: "keep" }, button, punctuation)]; // the full stop stays on the same line
  });
}

function marked(text, word) {
  if (!word) return [text];
  const parts = [];
  const lower = text.toLowerCase();
  let from = 0;
  for (let at = lower.indexOf(word); at >= 0; at = lower.indexOf(word, from)) {
    parts.push(text.slice(from, at), el("mark", {}, text.slice(at, at + word.length)));
    from = at + word.length;
  }
  return [...parts, text.slice(from)];
}

function field(item) {
  const name = item.number ? `EIR-${item.number}, page ${item.where.replace("Page ", "")}` : item.where;
  const text = el("div", { className: "field-body" }, ...item.body.map((block) => el("p", {}, ...linked(block, showSource))));
  text.dataset.length = item.body.join("").length > 320 ? "long" : "short";
  const place = CHAPTERS.has(item.section)
    ? el("button", { type: "button", onclick: () => reveal(item.id) }, "Show in chapter") : "";
  return el("div", { className: "field", tabIndex: 0, role: "group", "aria-label": nameOf(item) },
    el("div", { className: "field-top" }, el("span", {}, name), place),
    el("h2", { className: "field-title" }, item.title), text);
}

function contents() {
  return el("div", { className: "field" },
    el("div", { className: "field-top" }, el("span", {}, "What the documents cover")),
    el("ul", { className: "contents" }, ...[...CHAPTERS].map(([name, { about }]) =>
      el("li", {}, el("button", { type: "button", onclick: () => openChapter(name) }, el("strong", {}, name), el("span", {}, about))))));
}

/** Wipe a new field over the old one, then drop the old one. */
function show(next, { animate = true } = {}) {
  const old = [...source.children];
  source.append(next);
  const settle = () => { old.forEach((node) => node.remove()); next.classList.remove("enter"); };
  if (!old.length || !animate || still.matches) return settle();
  next.classList.add("enter");
  next.addEventListener("animationend", settle, { once: true });
  setTimeout(settle, 1200); // if the tab was hidden the animation may never end
}

function showSource(id) {
  show(field(byId.get(id)));
  reply.querySelectorAll("[data-source]").forEach((node) => node.setAttribute("aria-current", node.dataset.source === id));
}

/* Replies ---------------------------------------------------------------- */

function sourceButton(id, className, ...children) {
  return el("button", { type: "button", className, "data-source": id, onclick: () => {
    showSource(id);
    if (matchMedia("(max-width: 760px)").matches) source.scrollIntoView(); // stacked: the clause is below the reply
  } }, ...children);
}

/** Questions to try next: for the chapter just cited, or the starters. */
function suggest(name, asked = "") {
  const questions = (CHAPTERS.get(name)?.questions ?? STARTERS).filter((q) => q !== asked);
  $("tries").replaceChildren(...questions.map(questionItem));
}

const questionItem = (question) => el("li", {}, el("button", { type: "button", onclick: () => ask(question) }, question));

function sourceNote(data) {
  if (!data.cited.length) return "Written by a language model, with no source cited. Check the documents before you act on it.";
  if (!data.complete) return "Written by a language model. The end of this answer has no source, so check it in the documents.";
  return "Written by a language model. Check the source before you act on it.";
}

const emptyField = (text = "") => el("div", { className: "field empty" }, el("p", {}, text));

function renderAnswer(question, data) {
  const plain = data.parts.map((part) => part.text ?? "").join("");
  const answer = el("p", { className: "answer" });
  answer.dataset.length = plain.length > 240 ? "long" : "short";
  for (const part of data.parts) {
    answer.append("text" in part ? part.text : sourceButton(part.cite, "cite", nameOf(byId.get(part.cite))));
  }

  const copy = el("button", { type: "button" }, "Copy");
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText(data.parts.map((part) => part.text ?? ` (${nameOf(byId.get(part.cite))})`).join("").trim());
      copy.textContent = "Copied";
    } catch {
      copy.textContent = "Copy failed";
    }
    setTimeout(() => { copy.textContent = "Copy"; }, 1600);
  };

  const also = data.consulted.length
    ? el("div", { className: "also" }, el("h3", {}, "Also checked"),
        el("ul", {}, ...data.consulted.map((id) => {
          const item = byId.get(id);
          return el("li", {}, sourceButton(id, "", el("b", {}, item.number ? nameOf(item) : "Guide"), el("span", {}, item.title)));
        })))
    : null;

  reply.replaceChildren(
    el("p", { className: "asked" }, question),
    answer,
    el("p", { className: "note" }, sourceNote(data)),
    el("div", { className: "actions" }, copy),
    ...(also ? [also] : []),
  );
  if (data.cited.length) showSource(data.cited[0]);
  else show(emptyField("No source cited")); // never put a clause beside an answer that did not cite it
  suggest(byId.get(data.cited[0])?.section, question);
}

function renderNothing(question, title, text, isError = false) {
  const actions = el("div", { className: "actions" });
  if (isError) actions.append(el("button", { type: "button", onclick: () => ask(question, { push: false }) }, "Try again"));
  reply.replaceChildren(
    el("p", { className: "asked" }, question),
    el("p", { className: isError ? "answer error" : "answer" }, title),
    el("p", { className: "note" }, text),
    actions,
  );
  show(emptyField());
  suggest();
}

function render(question, data) {
  if (data.refused) {
    renderNothing(question, "No answer found in these documents",
      "They cover the Spreeblick Office Campus requirements and a short guide to EIRs. Try other words, or browse the documents below.");
  } else renderAnswer(question, data);
}

/** The recorded answer to this very question, whatever its capitals and punctuation. */
function sameWords(question) {
  const plain = (text) => text.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
  return [...replies].find(([known]) => plain(known) === plain(question))?.[1];
}

/** Recorded questions that share the most words with this one, counting their answers too. */
function closest(question) {
  const words = (text) => new Set((text.toLowerCase().match(/[a-z0-9]{4,}/g) ?? []).map((word) => word.slice(0, 5)));
  const common = words("what when which does should must have with that this from they there about your need needed project");
  const asked = [...words(question)].filter((word) => !common.has(word));
  return [...replies].map(([known, data]) => {
    const inQuestion = words(known);
    const inAnswer = words(data.parts.map((part) => part.text ?? "").join(" "));
    return { known, score: asked.reduce((sum, word) => sum + (inQuestion.has(word) ? 2 : inAnswer.has(word) ? 1 : 0), 0) };
  }).filter(({ score }) => score > 0).sort((a, b) => b.score - a.score).slice(0, 3).map(({ known }) => known);
}

function renderNotRecorded(question) {
  const near = closest(question);
  renderNothing(question, "This question was not recorded",
    `This online version replays real answers to ${replies.size} test questions. The full app, linked below, answers new ones. ${near.length ? "The closest recorded questions are below." : "Try one of the questions below."}`);
  if (near.length) $("tries").replaceChildren(...near.map(questionItem));
}

function renderWaiting(question) {
  const status = el("p", { className: "note" }, "Reading the documents");
  reply.replaceChildren(el("p", { className: "asked" }, question), el("div", { className: "waiting" }), status);
  $("tries").replaceChildren();
  const mine = run;
  setTimeout(() => { if (mine === run && status.isConnected) status.textContent = "Still reading. The first question after a start takes longer."; }, 6000);
}

async function ask(question, { push = true } = {}) {
  question = question.trim();
  if (!question) return input.focus();
  const mine = ++run;
  if (push) history.pushState({ question }, "", `?q=${encodeURIComponent(question)}`);
  document.title = `${question} - EIR assistant`;
  input.value = "";
  input.placeholder = "Ask another question";
  fit();
  scrollTo({ top: 0, behavior: "auto" });

  const known = replies.get(question) ?? (recorded ? sameWords(question) : undefined);
  await transition(() => {
    body.dataset.view = "reply";
    if (!known) renderWaiting(question);
  });
  if (known) return render(question, known);

  if (recorded) return renderNotRecorded(question);

  submit.disabled = true;
  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    });
    if (!response.ok) throw new Error(String(response.status));
    const data = await response.json();
    replies.set(question, data);
    if (mine === run) render(question, data);
  } catch {
    if (mine === run) renderNothing(question, "No answer came back", "Something went wrong before an answer was ready. Try again in a moment.", true);
  } finally {
    if (mine === run) submit.disabled = false;
  }
}

function home() {
  run += 1;
  submit.disabled = false;
  document.title = "EIR assistant";
  input.placeholder = placeholder;
  transition(() => { body.dataset.view = "home"; reply.replaceChildren(); });
  show(contents());
  suggest();
}

function goHome() {
  history.pushState({}, "", startPage);
  home();
  scrollTo({ top: 0, behavior: "auto" });
  input.focus({ preventScroll: true });
}

/* The library ------------------------------------------------------------ */

const inChapter = (name) => library.filter((item) => item.section === name);

function clause(item, word = "") {
  const text = el("div", {}, ...item.body.map((block) => el("p", {}, ...linked(block, reveal, word))));
  const title = el("h4", {}, ...marked(item.title, word), item.note ? el("small", {}, item.note) : "");
  const row = el("article", { className: item.number ? "clause" : "clause guide", "data-id": item.id }, item.number ? el("span", {}, nameOf(item)) : "", title, text);
  return row;
}

function paint(...children) {
  chapter.replaceChildren(...children);
  chapter.classList.remove("enter");
  void chapter.offsetWidth; // restart the entrance
  chapter.classList.add("enter");
}

function renderIndex() {
  $("chapters").replaceChildren(...[...CHAPTERS.keys()].map((name, at) =>
    el("li", {}, el("button", { type: "button", "aria-current": String(name === current && !find.value.trim()), onclick: () => openChapter(name) },
      el("small", {}, name === "Guide" ? "" : String(at + 1)), el("span", {}, name)))));
}

function renderChapter() {
  const { about, questions } = CHAPTERS.get(current);
  const names = [...CHAPTERS.keys()];
  const next = names[names.indexOf(current) + 1];
  paint(
    el("header", { className: "chapter-head" }, el("h3", {}, current), el("p", {}, about)),
    ...inChapter(current).map((item) => clause(item)),
    el("footer", { className: "chapter-foot" },
      el("div", {}, el("h4", {}, "Ask about this chapter"), el("ul", { className: "tries" }, ...questions.map(questionItem))),
      next ? el("div", { className: "actions" }, el("button", { type: "button", onclick: () => openChapter(next) }, "Next chapter")) : ""),
  );
  renderIndex();
}

/** Every clause containing the word, across all chapters. An empty box returns to the open chapter. */
function renderFound() {
  const word = find.value.trim().toLowerCase();
  if (!word) return renderChapter();
  const hits = library.filter((item) => CHAPTERS.has(item.section)
    && [item.number && `EIR-${item.number}`, item.title, ...item.body].join(" ").toLowerCase().includes(word));
  const count = hits.length === 1 ? "1 result" : `${hits.length} results`;
  paint(
    el("header", { className: "chapter-head" }, el("h3", {}, hits.length ? count : "Nothing found"),
      el("p", {}, hits.length ? `Containing \u201c${find.value.trim()}\u201d, across all chapters` : "This looks for the exact word. For a question in your own words, ask above.")),
    ...hits.map((item) => clause(item, word)),
  );
  renderIndex();
}

/** On a wide screen the chapter sits beside the index; on a phone it is below it. */
function toChapter() {
  const target = matchMedia("(max-width: 760px)").matches ? chapter : $("requirements");
  target.scrollIntoView();
}

function openChapter(name) {
  current = name;
  find.value = "";
  renderChapter();
  toChapter();
}

/** Open a clause where it lives and point it out for a moment. */
function reveal(id) {
  current = byId.get(id).section;
  find.value = "";
  renderChapter();
  const row = chapter.querySelector(`[data-id="${id}"]`);
  // Keep the chapter title in view when the clause fits below it.
  const fits = row.getBoundingClientRect().bottom - chapter.getBoundingClientRect().top < innerHeight * 0.85;
  if (fits) toChapter();
  else row.scrollIntoView({ block: "center" });
  row.classList.add("found");
  setTimeout(() => row.classList.remove("found"), 2400);
}

/* Wiring ----------------------------------------------------------------- */

function fit() { // grow the question box with its text
  input.style.height = "auto";
  input.style.height = `${input.scrollHeight}px`;
}

input.addEventListener("input", fit);
input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    if (!submit.disabled) ask(input.value);
  }
});
$("ask-form").addEventListener("submit", (event) => { event.preventDefault(); ask(input.value); });
find.addEventListener("input", renderFound);
document.querySelector("[data-home]").addEventListener("click", (event) => { event.preventDefault(); goHome(); });
document.querySelectorAll(".nav a").forEach((link) => link.addEventListener("click", (event) => { event.preventDefault(); openChapter(link.dataset.section); }));
addEventListener("popstate", () => {
  const question = new URLSearchParams(location.search).get("q");
  if (question) ask(question, { push: false });
  else if (body.dataset.view === "reply") home();
});

async function start() {
  try {
    library = await (await fetch(recorded ? "library.json" : "/api/library")).json();
    if (recorded) {
      for (const [question, data] of Object.entries(await (await fetch("answers.json")).json())) replies.set(question, data);
      document.querySelector("label[for=question]").textContent = `Pick a question, or search the ${replies.size} recorded ones`;
      document.querySelector(".foot").prepend(el("p", {}, `Online version with ${replies.size} recorded answers. `,
        el("a", { className: "plain", href: "https://github.com/Swar-r-r-r/eir-assistant" }, "Get the full app on GitHub")));
    }
    input.placeholder = placeholder;
  } catch {
    reply.replaceChildren(el("p", { className: "note error" }, "The documents did not load. Reload the page."));
    return;
  }
  byId = new Map(library.map((item) => [item.id, item]));
  renderChapter();
  suggest();
  show(contents(), { animate: false });
  const question = new URLSearchParams(location.search).get("q");
  if (question) ask(question, { push: false });
  else if (matchMedia("(pointer: fine)").matches && !location.hash) input.focus({ preventScroll: true });
}

start();
