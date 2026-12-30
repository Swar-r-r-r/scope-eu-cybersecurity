// The page has two states: the start screen and a reply. The coloured side shows the laws:
// the three of them on the start screen, the paragraph that answers in a reply.

import { WORDS } from "./words.js";

const $ = (id) => document.getElementById(id);
const body = document.body;
const reply = $("reply");
const source = $("source");
const input = $("question");
const submit = $("submit");
const find = $("find");
const chapter = $("chapter");

// The language is part of the address, so a link always opens the page the way its sender saw it.
const lang = new URLSearchParams(location.search).get("lang") === "de" ? "de" : "en";
const w = WORDS[lang];
const LAWS = w.lawList;
const CHAPTERS = new Map(Object.entries(w.chapters).map(([key, [name, about, ...questions]]) => [key, { name, about, questions }]));
// The online demo has no server: it replays the answers recorded in the evaluation.
const recorded = "recorded" in body.dataset;
const startPage = lang === "de" ? `${location.pathname}?lang=de` : location.pathname;
const placeholder = recorded ? w.placeholderRecorded : w.placeholder;
const still = matchMedia("(prefers-reduced-motion: reduce)");
const replies = new Map(); // question -> reply, so Back never asks twice
let library = [];
let byId = new Map();
let current = "What is covered";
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

const nameOf = (item) => item.label;

/* The source field ------------------------------------------------------- */

/** The paragraph a reference points to. A whole article opens at its first paragraph. */
function target(reference, item) {
  const law = item.id.split(":")[0];
  const [, article, part] = reference.match(w.article) ?? [];
  if (article && law === "cra") return byId.get(part ? `cra:${article}.${part}` : `cra:${article}`) ?? byId.get(`cra:${article}.1`);
  const [number] = reference.match(/\d+(?:\.\d+)+/) ?? [];
  return number && law !== "cra" ? byId.get(`${law}:${number}`) : undefined;
}

/** Text with every reference to another paragraph turned into a way to reach it, and found words marked. */
function linked(text, item, go, word = "") {
  return text.split(w.reference).flatMap((piece, at) => {
    const found = at % 2 ? target(piece, item) : undefined;
    if (!found || found.id === item.id) return marked(piece, word);
    const [, name, punctuation] = piece.match(/^(.*?)([.,;]?)$/);
    return [el("span", { className: "keep" }, el("button", { type: "button", onclick: () => go(found.id) }, name), punctuation)];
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
  const text = el("div", { className: "field-body" }, ...item.body.map((block) => el("p", {}, ...linked(block, item, showSource))));
  const length = item.body.join("").length;
  text.dataset.length = length > 900 ? "full" : length > 320 ? "long" : "short";
  return el("div", { className: "field", tabIndex: 0, role: "group", "aria-label": nameOf(item) },
    el("div", { className: "field-top" }, el("span", {}, `${item.law}, ${item.place}`),
      el("button", { type: "button", onclick: () => reveal(item.id) }, w.showInChapter)),
    el("h2", { className: "field-title", "data-size": item.title.split(/[\s-]/).some((word) => word.length > 14) ? "long" : "short" }, item.title), text, item.note ? el("p", { className: "field-note" }, item.note) : "");
}

function contents() {
  return el("div", { className: "field" },
    el("div", { className: "field-top" }, el("span", {}, w.fieldTop)),
    el("ul", { className: "contents" }, ...LAWS.map(([name, about, first]) =>
      el("li", {}, el("button", { type: "button", onclick: () => openChapter(first) }, el("strong", {}, name), el("span", {}, about))))),
    el("dl", { className: "dates" },
      ...w.dates.map(([date, meaning]) => el("div", {}, el("dt", {}, date), el("dd", {}, meaning)))));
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
  const questions = (CHAPTERS.get(name)?.questions ?? w.starters).filter((q) => q !== asked);
  $("tries").replaceChildren(...questions.map(questionItem));
}

const questionItem = (question) => el("li", {}, el("button", { type: "button", onclick: () => ask(question) }, question));

function sourceNote(data) {
  if (!data.cited.length) return w.noSource;
  if (!data.complete) return w.openEnd;
  return w.checkSource;
}

const emptyField = (text = "") => el("div", { className: "field empty" }, el("p", {}, text));

function renderAnswer(question, data) {
  const plain = data.parts.map((part) => part.text ?? "").join("");
  const answer = el("p", { className: "answer" });
  answer.dataset.length = plain.length > 240 ? "long" : "short";
  for (const part of data.parts) {
    answer.append("text" in part ? part.text : sourceButton(part.cite, "cite", nameOf(byId.get(part.cite))));
  }

  const copy = el("button", { type: "button" }, w.copy);
  copy.onclick = async () => {
    try {
      await navigator.clipboard.writeText(data.parts.map((part) => part.text ?? ` (${nameOf(byId.get(part.cite))})`).join("").trim());
      copy.textContent = w.copied;
    } catch {
      copy.textContent = w.copyFailed;
    }
    setTimeout(() => { copy.textContent = w.copy; }, 1600);
  };

  const consulted = data.consulted.slice(0, 3);
  const also = consulted.length
    ? el("div", { className: "also" }, el("h3", {}, w.also),
        el("ul", {}, ...consulted.map((id) => {
          const item = byId.get(id);
          return el("li", {}, sourceButton(id, "", el("b", {}, nameOf(item)), el("span", {}, item.title)));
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
  else show(emptyField(w.noSourceField)); // never put a clause beside an answer that did not cite it
  suggest(byId.get(data.cited[0])?.section, question);
}

function renderNothing(question, title, text, isError = false) {
  const actions = el("div", { className: "actions" });
  if (isError) actions.append(el("button", { type: "button", onclick: () => ask(question, { push: false }) }, w.again));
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
    renderNothing(question, w.notFound, w.notFoundText);
  } else renderAnswer(question, data);
}

/** The recorded answer to this very question, whatever its capitals and punctuation. */
function sameWords(question) {
  const plain = (text) => text.toLowerCase().replace(/[^\p{L}\d]+/gu, " ").trim();
  return [...replies].find(([known]) => plain(known) === plain(question))?.[1];
}

/** Recorded questions that share the most words with this one, counting their answers too. */
function closest(question) {
  const words = (text) => new Set((text.toLowerCase().match(/[\p{L}\d]{4,}/gu) ?? []).map((word) => word.slice(0, 5)));
  const common = words(w.common);
  const asked = [...words(question)].filter((word) => !common.has(word));
  return [...replies].map(([known, data]) => {
    const inQuestion = words(known);
    const inAnswer = words(data.parts.map((part) => part.text ?? "").join(" "));
    return { known, score: asked.reduce((sum, word) => sum + (inQuestion.has(word) ? 2 : inAnswer.has(word) ? 1 : 0), 0) };
  }).filter(({ score }) => score > 0).sort((a, b) => b.score - a.score).slice(0, 3).map(({ known }) => known);
}

function renderNotRecorded(question) {
  const near = closest(question);
  renderNothing(question, w.notRecorded, w.notRecordedText(replies.size, near.length > 0));
  if (near.length) $("tries").replaceChildren(...near.map(questionItem));
}

function renderWaiting(question) {
  const status = el("p", { className: "note" }, w.reading);
  reply.replaceChildren(el("p", { className: "asked" }, question), el("div", { className: "waiting" }), status);
  $("tries").replaceChildren();
  const mine = run;
  setTimeout(() => { if (mine === run && status.isConnected) status.textContent = w.stillReading; }, 6000);
}

async function ask(question, { push = true } = {}) {
  question = question.trim();
  if (!question) return input.focus();
  const mine = ++run;
  if (push) history.pushState({ question }, "", `?${lang === "de" ? "lang=de&" : ""}q=${encodeURIComponent(question)}`);
  document.title = `${question} - Scope`;
  input.value = "";
  input.placeholder = w.another;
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
      body: JSON.stringify({ question, lang }),
    });
    if (!response.ok) throw new Error(String(response.status));
    const data = await response.json();
    replies.set(question, data);
    if (mine === run) render(question, data);
  } catch {
    if (mine === run) renderNothing(question, w.failed, w.failedText, true);
  } finally {
    if (mine === run) submit.disabled = false;
  }
}

function home() {
  run += 1;
  submit.disabled = false;
  document.title = "Scope";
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

/** One row per paragraph. The heading appears once, above the first paragraph that carries it. */
function clause(item, word = "", heading = true) {
  const text = el("div", {}, ...item.body.map((block) => el("p", {}, ...linked(block, item, reveal, word))));
  const title = el("h4", {}, ...(heading ? marked(item.title, word) : []), item.note ? el("small", {}, item.note) : "");
  return el("article", { className: heading ? "clause" : "clause follows", "data-id": item.id }, el("span", {}, word ? nameOf(item) : item.place), title, text);
}

const rows = (items) => items.map((item, at) => clause(item, "", item.title !== items[at - 1]?.title));

function paint(...children) {
  chapter.replaceChildren(...children);
  chapter.classList.remove("enter");
  void chapter.offsetWidth; // restart the entrance
  chapter.classList.add("enter");
}

function renderIndex() {
  const chapters = (law) => [...CHAPTERS.keys()].filter((name) => inChapter(name)[0]?.law === law);
  $("chapters").replaceChildren(...LAWS.map(([law]) =>
    el("li", {}, el("h3", {}, law), el("ul", {}, ...chapters(law).map((name) =>
      el("li", {}, el("button", { type: "button", "aria-current": String(name === current && !find.value.trim()), onclick: () => openChapter(name) },
        el("span", {}, CHAPTERS.get(name).name))))))));
}

function renderChapter() {
  const { name, about, questions } = CHAPTERS.get(current);
  const names = [...CHAPTERS.keys()];
  const next = names[names.indexOf(current) + 1];
  paint(
    el("header", { className: "chapter-head" }, el("h3", {}, name), el("p", {}, about)),
    ...rows(inChapter(current)),
    el("footer", { className: "chapter-foot" },
      questions.length
        ? el("div", {}, el("h4", {}, w.askChapter), el("ul", { className: "tries" }, ...questions.map(questionItem))) : el("div"),
      next ? el("div", { className: "actions" }, el("button", { type: "button", onclick: () => openChapter(next) }, w.nextChapter)) : ""),
  );
  renderIndex();
}

/** Every clause containing the word, across all chapters. An empty box returns to the open chapter. */
function renderFound() {
  const word = find.value.trim().toLowerCase();
  if (!word) return renderChapter();
  const hits = library.filter((item) => CHAPTERS.has(item.section)
    && [item.label, item.title, ...item.body].join(" ").toLowerCase().includes(word));
  const shown = hits.slice(0, 60);
  paint(
    el("header", { className: "chapter-head" }, el("h3", {}, hits.length ? w.results(hits.length) : w.nothing),
      el("p", {}, hits.length ? w.containing(find.value.trim(), hits.length > shown.length && shown.length) : w.exactWord)),
    ...shown.map((item) => clause(item, word)),
  );
  renderIndex();
}

/** On a wide screen the chapter sits beside the index; on a phone it is below it. */
function toChapter() {
  const target = matchMedia("(max-width: 760px)").matches ? chapter : $("laws");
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
document.querySelectorAll(".nav a").forEach((link) => link.addEventListener("click", (event) => { if (link.dataset.section) { event.preventDefault(); openChapter(link.dataset.section); } }));
addEventListener("popstate", () => {
  const question = new URLSearchParams(location.search).get("q");
  if (question) ask(question, { push: false });
  else if (body.dataset.view === "reply") home();
});

/** The page is written in English; German replaces the words before anything is shown. */
function translate() {
  document.documentElement.lang = lang;
  for (const node of document.querySelectorAll("[data-word]")) node.textContent = w[node.dataset.word];
  for (const node of document.querySelectorAll("[data-label]")) node.setAttribute("aria-label", w[node.dataset.label]);
  $("legal").replaceChildren(w.legal[0], el("a", { className: "plain", href: "https://eur-lex.europa.eu" }, "eur-lex.europa.eu"), w.legal[1]);
  find.placeholder = w.findExample;
  input.placeholder = placeholder;
  document.querySelectorAll("[data-lang]").forEach((link) => link.setAttribute("aria-current", String(link.dataset.lang === lang)));
}

async function start() {
  translate();
  try {
    library = await (await fetch(recorded ? (lang === "de" ? "library-de.json" : "library.json") : `/api/library?lang=${lang}`)).json();
    if (recorded) {
      for (const [question, data] of Object.entries(await (await fetch(lang === "de" ? "answers-de.json" : "answers.json")).json())) replies.set(question, data);
      document.querySelector("label[for=question]").textContent = w.pickRecorded(replies.size);
      document.querySelector(".foot").prepend(el("p", {}, w.recordedFoot(replies.size),
        el("a", { className: "plain", href: "https://github.com/Swar-r-r-r/scope-eu-cybersecurity" }, w.getApp)));
    }
    input.placeholder = placeholder;
  } catch {
    reply.replaceChildren(el("p", { className: "note error" }, w.noLaws));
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
