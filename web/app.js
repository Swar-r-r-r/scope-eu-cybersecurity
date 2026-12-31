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
let shown = ""; // the question on the page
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

/**
 * What the word search looks for. English words match from their start. German joins words, so longer ones match
 * anywhere. Up to three letters ("CE") must be the whole word.
 */
function finder(word) {
  const literal = word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const start = word.length > 3 && lang === "de" ? "" : "(?<![\\p{L}\\d])";
  return new RegExp(`(${start}${literal}${word.length > 3 ? "" : "(?![\\p{L}\\d])"})`, "giu");
}

function marked(text, word) {
  if (!word) return [text];
  return text.split(finder(word)).map((part, at) => (at % 2 ? el("mark", {}, part) : part));
}

function field(item) {
  const text = el("div", { className: "field-body" }, ...item.body.map((block) => el("p", {}, ...linked(block, item, showSource))));
  const length = item.body.join("").length;
  text.dataset.length = length > 900 ? "full" : length > 320 ? "long" : "short";
  return el("div", { className: "field", tabIndex: 0, role: "group", "aria-label": nameOf(item) },
    el("div", { className: "field-top" }, el("span", {}, `${item.law}, ${item.place}`),
      el("button", { type: "button", onclick: () => reveal(item.id) }, w.showInChapter)),
    el("h2", { className: "field-title", "data-size": item.title.split(/[\s-]/).some((word) => word.length > 14) ? "long" : "short" }, item.title), text, item.note ? el("p", { className: "field-note" }, item.note) : "", moreButton());
}

/** Shown over the end of a paragraph that is longer than the field, until its end is in view. */
function moreButton() {
  return el("button", { type: "button", className: "more", hidden: true, tabIndex: -1, onclick: (event) => {
    const box = event.currentTarget.parentElement;
    box.scrollBy({ top: box.clientHeight * 0.8, behavior: still.matches ? "auto" : "smooth" });
  } }, w.more);
}

function watchEnd(box) {
  const more = box.querySelector(".more");
  if (!more) return;
  const update = () => { more.hidden = box.scrollHeight - box.clientHeight - box.scrollTop < 24; };
  box.addEventListener("scroll", update, { passive: true });
  new ResizeObserver(update).observe(box);
}

function contents(quiet = "") {
  return el("div", { className: `field ${quiet}`.trim() },
    el("ul", { className: "contents" }, ...LAWS.map(([name, about, first]) =>
      el("li", {}, el("button", { type: "button", onclick: () => openChapter(first) }, el("strong", {}, name), el("span", {}, about))))),
    el("dl", { className: "dates" },
      ...w.dates.map(([date, meaning]) => el("div", {}, el("dt", {}, date), el("dd", {}, meaning)))));
}

/** Wipe a new field over the old one, then drop the old one. */
function show(next, { animate = true } = {}) {
  const old = [...source.children];
  source.append(next);
  watchEnd(next);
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

/** A correction found by reading the recorded answer against the law. */
function correction(review) {
  return el("p", { className: "correction" }, el("b", {}, w.review), review.text, " ", sourceButton(review.cite, "cite", nameOf(byId.get(review.cite))));
}

const appLink = () => el("a", { className: "plain", href: "https://github.com/Swar-r-r-r/scope-eu-cybersecurity" }, w.getApp);

function renderAnswer(question, data) {
  const plain = data.parts.map((part) => part.text ?? "").join("");
  const answer = el("p", { className: "answer" });
  answer.dataset.length = plain.length > 240 ? "long" : "short";
  for (const part of data.parts) {
    answer.append("text" in part ? part.text : sourceButton(part.cite, "cite", nameOf(byId.get(part.cite))));
  }

  reply.replaceChildren(
    el("p", { className: "asked" }, question),
    answer,
    el("p", { className: "note" }, sourceNote(data)),
    ...(data.review ? [correction(data.review)] : []),
    el("div", { className: "actions" }, el("button", { type: "button", className: "to-source", onclick: () => source.scrollIntoView() }, w.readSource)),
  );
  if (data.review) showSource(data.review.cite);
  else if (data.cited.length) showSource(data.cited[0]);
  else show(emptyField(w.noSourceField)); // never put a clause beside an answer that did not cite it
  suggest(byId.get(data.cited[0])?.section, question);
  settleFocus();
}

/** Move the reading position to the new content when the button that led here is gone. */
function settleFocus(node = reply.querySelector(".answer")) {
  if (document.activeElement !== body && document.activeElement?.isConnected) return;
  node.tabIndex = -1;
  node.focus({ preventScroll: true });
}

function renderNothing(question, title, text, { isError = false, extra = [] } = {}) {
  const actions = el("div", { className: "actions" });
  if (isError) actions.append(el("button", { type: "button", onclick: () => ask(question, { push: false }) }, w.again));
  reply.replaceChildren(
    el("p", { className: "asked" }, question),
    el("p", { className: isError ? "answer error" : "answer" }, title),
    ...extra,
    el("p", { className: "note" }, text),
    actions,
  );
  show(contents("quiet"));
  suggest();
  settleFocus();
}

function render(question, data) {
  if (data.refused && data.review) {
    const answer = el("p", { className: "answer" }, data.review.text, " ", sourceButton(data.review.cite, "cite", nameOf(byId.get(data.review.cite))));
    answer.dataset.length = data.review.text.length > 160 ? "long" : "short";
    reply.replaceChildren(el("p", { className: "asked" }, question), el("p", { className: "note" }, w.modelSilent), answer,
      el("div", { className: "actions" }, el("button", { type: "button", className: "to-source", onclick: () => source.scrollIntoView() }, w.readSource)));
    showSource(data.review.cite);
    suggest(byId.get(data.review.cite).section, question);
    settleFocus();
  } else if (data.refused) {
    renderNothing(question, w.notFound, w.notFoundText);
  } else renderAnswer(question, data);
}

/** The recorded answer to this very question, whatever its capitals and punctuation. */
function sameWords(question) {
  const plain = (text) => text.toLowerCase().replace(/[^\p{L}\d]+/gu, " ").trim();
  return [...replies].find(([known]) => plain(known) === plain(question))?.[1];
}

/** Recorded questions that share the most words with this one, counting their answers too. */
function closest(question, most = 3) {
  const words = (text) => [...new Set(text.toLowerCase().match(/[\p{L}\d]{2,}/gu) ?? [])];
  const common = new Set(words(w.common));
  const asked = words(words(question).map((word) => w.sameMeaning[word] ?? word).join(" ")).filter((word) => !common.has(word));
  const alike = (a, b) => (Math.min(a.length, b.length) < 4 ? a === b || (a.length > 1 && b === `${a}s`) : a.startsWith(b) || b.startsWith(a) || a.slice(0, 6) === b.slice(0, 6));
  return [...replies].map(([known, data]) => {
    const inQuestion = words(known);
    const inAnswer = words(data.parts.map((part) => part.text ?? "").join(" "));
    return { known, score: asked.reduce((sum, word) => sum + (inQuestion.some((other) => alike(word, other)) ? 2 : inAnswer.some((other) => alike(word, other)) ? 1 : 0), 0) };
  }).filter(({ score }) => score > 0).sort((a, b) => b.score - a.score).slice(0, most).map(({ known }) => known);
}

/** The online version cannot answer new questions, so it offers the recorded ones that fit while you type. */
function offer() {
  const near = closest(input.value, 5);
  if (near.length) $("tries").replaceChildren(...near.map(questionItem));
  else suggest(byId.get(replies.get(shown)?.cited[0])?.section, shown);
  if (input.value.trim()) $("tries").scrollIntoView({ block: "nearest" });
}

function renderNotRecorded(question) {
  const near = closest(question);
  renderNothing(question, w.notRecorded, w.notRecordedText(replies.size, near.length > 0), { extra: [el("p", { className: "actions" }, appLink())] });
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
  shown = question;
  back.textContent = w.back;
  if (push) history.pushState({ question }, "", `?${lang === "de" ? "lang=de&" : ""}q=${encodeURIComponent(question)}`);
  document.title = `${question} - Scope`;
  input.value = "";
  input.placeholder = w.another;
  fit();
  scrollTo({ top: 0, behavior: "instant" });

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
    if (mine === run) renderNothing(question, w.failed, w.failedText, { isError: true });
  } finally {
    if (mine === run) submit.disabled = false;
  }
}

function home() {
  run += 1;
  shown = "";
  back.textContent = w.askLink;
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
  scrollTo({ top: 0, behavior: "instant" });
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

/** Jump list of a chapter's headings, for chapters with enough of them. */
function sections(items) {
  const first = items.filter((item, at) => item.title !== items[at - 1]?.title);
  if (first.length < 4) return [];
  return [el("details", { className: "sections" }, el("summary", {}, w.inChapter(first.length)),
    el("ul", {}, ...first.map((item) => el("li", {}, el("button", { type: "button", onclick: () => reveal(item.id) }, item.title)))))];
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
    el("header", { className: "chapter-head" }, el("h3", {}, name), el("p", {}, about), ...sections(inChapter(current))),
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
  body.classList.toggle("finding", Boolean(word));
  $("found").textContent = "";
  if (!word) return renderChapter();
  const pattern = finder(word);
  const hits = library.filter((item) => CHAPTERS.has(item.section)
    && [item.label, item.title, ...item.body].some((text) => text.search(pattern) >= 0));
  const shown = hits.slice(0, 60);
  $("found").textContent = hits.length ? w.results(hits.length) : w.nothing;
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

/** Remember where in the laws the reader is, so that Back returns to the paragraph or answer before it. */
function remember(place) {
  history.replaceState({ ...history.state, y: scrollY, find: find.value }, "");
  history.pushState(place, "", location.href);
}

/** Put the reader back where a history entry was left. */
function restore(place) {
  if (place?.find) { find.value = place.find; renderFound(); }
  else if (place?.clause) reveal(place.clause, { push: false });
  else if (place?.chapter) openChapter(place.chapter, { push: false });
  if (place?.y !== undefined || !(place?.clause || place?.chapter)) scrollTo({ top: place?.y ?? 0, behavior: "instant" });
}

function openChapter(name, { push = true } = {}) {
  if (push) remember({ chapter: name });
  current = name;
  find.value = "";
  renderFound();
  toChapter();
  settleFocus(chapter.querySelector("h3"));
}

/** Open a clause where it lives and point it out for a moment. */
function reveal(id, { push = true } = {}) {
  if (push) remember({ clause: id });
  current = byId.get(id).section;
  find.value = "";
  renderFound();
  const row = chapter.querySelector(`[data-id="${id}"]`);
  // Keep the chapter title in view when the clause fits below it.
  const fits = row.getBoundingClientRect().bottom - chapter.getBoundingClientRect().top < innerHeight * 0.85;
  if (fits) toChapter();
  else row.scrollIntoView({ block: "center" });
  row.tabIndex = -1;
  row.focus({ preventScroll: true });
  row.classList.add("found");
  setTimeout(() => row.classList.remove("found"), 2400);
}

/* Wiring ----------------------------------------------------------------- */

history.scrollRestoration = "manual"; // Back is handled below

function fit() { // grow the question box with its text
  input.style.height = "auto";
  input.style.height = `${input.scrollHeight}px`;
}

input.addEventListener("input", () => { fit(); if (recorded) offer(); });
input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    if (!submit.disabled) ask(input.value);
  }
});
$("ask-form").addEventListener("submit", (event) => { event.preventDefault(); ask(input.value); });
find.addEventListener("input", () => {
  renderFound();
  if (chapter.getBoundingClientRect().top < 0 && !matchMedia("(max-width: 760px)").matches) $("laws").scrollIntoView();
});
document.querySelector("[data-home]").addEventListener("click", (event) => { event.preventDefault(); goHome(); });
document.querySelectorAll(".nav a").forEach((link) => link.addEventListener("click", (event) => {
  if (link.dataset.lang) return;
  event.preventDefault();
  $("laws").scrollIntoView();
}));
addEventListener("popstate", (event) => {
  const question = new URLSearchParams(location.search).get("q");
  if (question && question !== shown) ask(question, { push: false });
  else if (!question && body.dataset.view === "reply") home();
  restore(event.state);
});

// "Back to the answer" follows the reader through the laws.
const back = $("back");
back.addEventListener("click", (event) => {
  event.preventDefault();
  scrollTo({ top: 0, behavior: "instant" });
  (reply.querySelector(".answer") ?? input).focus({ preventScroll: true });
});
new IntersectionObserver(([entry]) => body.classList.toggle("in-laws", entry.isIntersecting), { rootMargin: "0px 0px -60% 0px" }).observe($("laws"));

/** The page is written in English; German replaces the words before anything is shown. */
function translate() {
  document.documentElement.lang = lang;
  for (const node of document.querySelectorAll("[data-word]")) node.textContent = w[node.dataset.word];
  for (const node of document.querySelectorAll("[data-label]")) node.setAttribute("aria-label", w[node.dataset.label]);
  $("legal").replaceChildren(w.legal[0], el("a", { className: "plain", href: "https://eur-lex.europa.eu" }, "eur-lex.europa.eu"), w.legal[1]);
  find.placeholder = w.findExample;
  input.placeholder = placeholder;
  document.querySelectorAll("[data-lang]").forEach((link) => {
    link.setAttribute("aria-current", String(link.dataset.lang === lang));
    link.addEventListener("click", switchLanguage);
  });
}

/** The other language opens the same recorded question, or keeps a question that is still being written. */
function switchLanguage(event) {
  const target = new URLSearchParams(event.currentTarget.dataset.lang === "de" ? { lang: "de" } : {});
  const at = [...replies.keys()].findIndex((known) => known === shown);
  if (recorded && at >= 0) target.set("n", at);
  else if (input.value.trim() || shown) target.set("draft", input.value.trim() || shown);
  event.currentTarget.href = `?${target}`;
}

async function start() {
  translate();
  try {
    library = await (await fetch(recorded ? (lang === "de" ? "library-de.json" : "library.json") : `/api/library?lang=${lang}`)).json();
    if (recorded) {
      for (const [question, data] of Object.entries(await (await fetch(lang === "de" ? "answers-de.json" : "answers.json")).json())) replies.set(question, data);
      document.querySelector(".foot").prepend(el("p", {}, w.recordedFoot(replies.size),
        appLink()));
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
  const address = new URLSearchParams(location.search);
  const same = recorded ? [...replies.keys()][address.get("n") ?? -1] : undefined;
  if (same) history.replaceState({}, "", `?${lang === "de" ? "lang=de&" : ""}q=${encodeURIComponent(same)}`);
  const question = same ?? address.get("q");
  if (address.get("draft")) { input.value = address.get("draft"); if (recorded) offer(); }
  fit();
  if (question) ask(question, { push: false });
  if (history.state?.clause || history.state?.chapter) restore(history.state); // the page was reloaded in the laws
  else if (question) return;
  else if (matchMedia("(pointer: fine)").matches && !location.hash) input.focus({ preventScroll: true });
}

start();
