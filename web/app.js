"use strict";
const $ = (id) => document.getElementById(id);
const MODERATOR = "MODERATOR-1";
let waitingFor = null; // the route question that still needs a place

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text; // never HTML
  if (className) node.className = className;
  return node;
}
function button(text, onClick, primary) {
  const node = el("button", text, primary ? "primary" : "");
  node.type = "button";
  node.addEventListener("click", onClick);
  return node;
}
async function api(path, data) {
  const options = data && { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) };
  const response = await fetch(path, options).catch(() => { throw new Error("UTM Buddy is not running. Start it again."); });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  return result;
}

// Chats are kept in this browser only.
const STARTERS = [
  ["🚌", "How do I get from KDSE to N28A?"],
  ["🏢", "Is the faculty office open now?"],
  ["🎓", "How do I choose an FYP supervisor?"],
  ["📅", "What events are coming up?"],
];
const SAVED = "utm-buddy-chats";
let chats = [];
try { chats = JSON.parse(localStorage.getItem(SAVED)) || []; } catch { /* start fresh */ }
let current = null;

function save() {
  chats = chats.slice(0, 30);
  try { localStorage.setItem(SAVED, JSON.stringify(chats)); } catch { /* storage is full or off */ }
}
function addMessage(who) {
  const box = el("div", null, `message ${who}`);
  $("messages").append(box);
  return box;
}
function link(text, onClick) {
  const node = button(text, onClick);
  node.classList.add("link");
  return node;
}
function askStudents(question) {
  const ask = link("Need more? Ask other students", async () => {
    try {
      await api("/api/forum/ask", { question });
      ask.replaceWith(el("p", "Asked. Your name isn't shown. Look in the student forum later.", "small"));
    } catch (error) { ask.replaceWith(el("p", error.message, "small")); }
  });
  return ask;
}
function showReply(reply, box = addMessage("buddy"), question = "") {
  box.replaceChildren();
  if (reply.label) box.append(el("span", reply.label, `tag ${reply.suggestion || reply.knowledge_status === "synthetic_demo" ? "wait" : "good"}`));
  const text = el("p", reply.answer);
  text.lang = reply.reply_language;
  box.append(text);
  for (const source of reply.sources) {
    if (!/^https?:\/\//.test(source.url || "")) { box.append(el("span", `Source: ${source.title}`, "source")); continue; }
    const link = el("a", source.checked_at ? `Source: ${source.title}` : `Open ${source.title}`, "source");
    link.href = source.url; link.target = "_blank"; link.rel = "noopener noreferrer";
    if (source.checked_at) link.title = `Checked ${source.checked_at}`;
    box.append(link);
  }
  if (reply.ask) {
    const open = button(reply.ask.question, async () => {
      try { open.replaceWith(await wayForm(reply.ask)); } catch (error) { open.after(el("p", error.message, "small")); }
    });
    open.classList.add("ask-way");
    open.lang = reply.reply_language;
    box.append(open);
  }
  if (reply.ask_word) {
    const open = button(reply.ask_word.question, () => { const form = wordForm(reply.ask_word.term); open.replaceWith(form); form.querySelector("input").focus(); });
    open.classList.add("ask-way");
    open.lang = reply.reply_language;
    box.append(open);
  }
  if (reply.gap_task_id) box.append(link("See the student forum", () => { location.hash = "forum"; }));
  else if (reply.can_ask && question) box.append(askStudents(question));
}
// A student teaches the app a quicker way. Two other students and a moderator check it before anyone sees it.
let places = null;
async function wayForm(ask) {
  places = places || await api("/api/places");
  await loadReview(); // fills the demo student list
  const form = el("form", null, "card way");
  const pick = (name, chosen) => {
    const label = el("label", name), list = el("select");
    for (const p of places) list.append(new Option(p.name, p.id, false, p.id === chosen));
    label.append(list);
    return [label, list];
  };
  const [fromLabel, from] = pick("From", ask.from_id), [toLabel, to] = pick("To", ask.to_id);
  const how = el("textarea"), minutes = el("input"), consent = el("input"), note = el("p", "", "notice");
  how.required = true; how.maxLength = 500; how.placeholder = "For example: take the stairs behind the block";
  minutes.type = "number"; minutes.min = 1; minutes.max = 30;
  consent.type = "checkbox"; consent.required = true;
  note.setAttribute("role", "status");
  const howLabel = el("label", "How do you go?"), minutesLabel = el("label", "Minutes on foot (leave empty if your way uses a bus)"), agree = el("label");
  howLabel.append(how); minutesLabel.append(minutes); agree.append(consent, " You can share my tip with students");
  form.append(fromLabel, toLabel, howLabel, minutesLabel, agree, note, actions(el("button", "Send my way", "primary")));
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await api("/api/way", { person: $("student").value, from_id: from.value, to_id: to.value, how: how.value, minutes: minutes.value ? Number(minutes.value) : null, consent: consent.checked });
      form.replaceWith(el("p", "Thank you! Two other students will check it first.", "small"));
    } catch (error) { note.textContent = error.message; }
  });
  return form;
}
// A student explains a new word. Two other students and a moderator check it before the chat uses it.
function wordForm(term) {
  const form = el("form", null, "card way"), meaning = el("input"), label = el("label", `“${term}” means`), note = el("p", "", "notice");
  meaning.required = true; meaning.maxLength = 40; meaning.placeholder = "Write it in plain words";
  note.setAttribute("role", "status");
  label.append(meaning);
  form.append(label, note, actions(el("button", "Teach this word", "primary")));
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    try {
      await loadReview(); // fills the demo student list
      await api("/api/word", { person: $("student").value, term, meaning: meaning.value });
      form.replaceWith(el("p", "Thank you! Two other students will check it first.", "small"));
    } catch (error) { note.textContent = error.message; }
  });
  return form;
}
function toBottom() { $("scroll").scrollTop = $("scroll").scrollHeight; }
function showHistory() {
  $("history").replaceChildren(...chats.map((chat) => {
    const item = button(chat.items[0].question, () => openChat(chat));
    if (chat === current && !$("chat").hidden) item.setAttribute("aria-current", "page");
    return item;
  }));
}
function openChat(chat) {
  current = chat;
  $("messages").replaceChildren();
  $("welcome").hidden = Boolean(chat);
  for (const { question, reply } of chat ? chat.items : []) {
    addMessage("you").append(question);
    if (reply) showReply(reply, undefined, question);
  }
  const last = chat && chat.items[chat.items.length - 1];
  waitingFor = last && last.reply && last.reply.status === "clarify" ? last.question : null;
  closeMenu();
  if (location.hash.slice(1)) location.hash = ""; else showHistory();
  toBottom();
  $("question").focus();
}
let busy = false;
async function send(question) {
  question = question.trim();
  if (!question || busy) return;
  busy = true;
  $("question").value = "";
  $("welcome").hidden = true;
  if (!current) { current = { items: [] }; chats.unshift(current); }
  const chat = current, item = { question };
  chat.items.push(item);
  showHistory();
  addMessage("you").append(question);
  const box = addMessage("buddy");
  box.append(el("p", "Thinking…", "small"));
  toBottom();
  try {
    item.reply = await api("/api/ask", { question, previous: waitingFor, language: $("language").value, demo: $("demo").checked });
    if (chat === current) waitingFor = item.reply.status === "clarify" ? question : null;
    showReply(item.reply, box, question);
  } catch (error) {
    box.replaceChildren(el("p", error.message));
  }
  busy = false;
  save();
  toBottom();
}
$("ask").addEventListener("submit", (event) => { event.preventDefault(); send($("question").value); });
for (const [icon, text] of STARTERS) {
  const starter = button("", () => send(text));
  const picture = el("span", icon);
  picture.setAttribute("aria-hidden", "true");
  starter.append(picture, text);
  $("starters").append(starter);
}
// One open question on the start page, so students see they can help.
async function showHelpOthers() {
  const { questions } = await api("/api/forum").catch(() => ({ questions: [] }));
  const gap = questions.find((q) => !q.replies.length);
  $("help-others").replaceChildren(...(gap ? [el("p", "Can you help another student?", "small"), button(`“${gap.question}”`, () => { location.hash = "forum"; })] : []));
}
$("new-chat").addEventListener("click", () => openChat(null));

// Side menu on small screens
function setMenu(open) {
  document.body.classList.toggle("menu-open", open);
  $("shade").hidden = !open;
  $("menu").setAttribute("aria-expanded", String(open));
}
function closeMenu() { setMenu(false); }
$("menu").addEventListener("click", () => setMenu(true));
$("shade").addEventListener("click", closeMenu);
addEventListener("keydown", (event) => { if (event.key === "Escape") closeMenu(); });

// Student tips and review
function card(...lines) {
  const box = el("div", null, "card");
  lines.filter(Boolean).forEach(([text, className]) => box.append(el("p", text, className)));
  return box;
}
function fill(id, cards, empty) {
  $(id).replaceChildren(...(cards.length ? cards : [el("p", empty, "small")]));
}
function actions(...buttons) {
  const row = el("div", null, "actions");
  row.append(...buttons);
  return row;
}
async function act(notice, path, data, done) {
  try {
    await api(path, data);
    $(notice).textContent = done;
    await loadReview();
  } catch (error) { $(notice).textContent = error.message; }
}
const asked = (gap) => gap.times_asked > 1 ? `Asked ${gap.times_asked} times` : "Asked once";
const walk = (tip) => tip.minutes && [`${tip.minutes} min on foot. ${tip.map_minutes ? `The map says ${tip.map_minutes} min.` : "The map has no time for this walk."}`, "small"];
const checks = (tip) => tip.status === "disputed" ? "A student disputed this tip" : `Student checks: ${tip.confirms} of 2`;

// Forum: students answer each other. Three who agree make a suggestion in the chat.
const people = (n) => n === 1 ? "1 student says this" : `${n} students agree`;
function answerForm(gap) {
  const form = el("form"), content = el("textarea"), consent = el("input"), label = el("label");
  content.maxLength = 500; content.minLength = 3; content.required = true; content.setAttribute("aria-label", "Your answer"); content.placeholder = "Write what you know";
  consent.type = "checkbox"; consent.required = true;
  label.append(consent, " You can share my answer with students");
  form.append(content, label, actions(el("button", "Send answer", "primary")));
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    act("forum-notice", "/api/forum/reply", { gap_id: gap.gap_task_id, person: $("student").value, content: content.value, consent: consent.checked }, "Thank you! Your answer is posted.");
  });
  return form;
}
function replyBox(reply, me) {
  const box = el("div", null, "reply"), rate = (decision, done) => () => act("forum-notice", "/api/forum/react", { reply_id: reply.reply_id, person: me, decision }, done);
  box.append(el("p", reply.content), el("p", people(1 + reply.agrees) + (reply.disagrees ? `, ${reply.disagrees} disagree` : ""), "small"));
  if (reply.suggested) box.append(el("p", "The chat suggests this now", "small good"));
  if (reply.contributor_id === me) box.append(el("p", "This is your answer.", "small"));
  else {
    const row = actions(button("👍 I agree", rate("agree", "Thanks. You agree with this answer.")), button("👎 I disagree", rate("disagree", "Thanks. You disagree with this answer.")));
    [...row.children].forEach((b, i) => b.setAttribute("aria-pressed", String(reply.votes[me] === ["agree", "disagree"][i])));
    box.append(row);
  }
  return box;
}
$("forum-ask").addEventListener("submit", async (event) => {
  event.preventDefault();
  await act("forum-notice", "/api/forum/ask", { question: $("forum-question").value }, "Posted. Other students can answer it now.");
  if ($("forum-notice").textContent.startsWith("Posted")) event.target.reset();
});
$("word-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  await act("forum-notice", "/api/word", { person: $("student").value, term: $("word-term").value, meaning: $("word-meaning").value }, "Thank you! Two other students will check it first.");
  if ($("forum-notice").textContent.startsWith("Thank")) event.target.reset();
});
async function loadReview() {
  const [{ profiles, gaps, tips, documents }, forum, words] = await Promise.all([api("/api/overview"), api("/api/forum"), api("/api/words")]);
  if (!$("student").options.length)
    for (const p of profiles.filter((x) => x.role === "contributor")) $("student").append(new Option(p.contributor_id.replace("STUDENT-", "Student "), p.contributor_id));
  const me = $("student").value;
  const open = gaps.filter((g) => ["New", "Under review"].includes(g.status));

  fill("open-questions", forum.questions.map((gap) => {
    const box = card([gap.question, "question"], [gap.replies.length ? asked(gap) : `${asked(gap)}. No answers yet.`, "small"]);
    box.append(...gap.replies.map((reply) => replyBox(reply, me)));
    if (!gap.replies.some((reply) => reply.contributor_id === me)) {
      const add = button(gap.replies.length ? "Add a different answer" : "Answer this", () => { const form = answerForm(gap); add.replaceWith(form); form.querySelector("textarea").focus(); });
      box.append(add);
    }
    return box;
  }), "No open questions. When the chat doesn't know something, the question shows up here.");

  fill("tips-to-check", tips.filter((t) => t.status === "pending").map((tip) => {
    const box = card([tip.question, "small"], [tip.content], walk(tip), [checks(tip), "small"]);
    if (tip.contributor_id === me) box.append(el("p", "This is your tip. Someone else must check it.", "small"));
    else {
      const vote = (decision, done) => () => act("forum-notice", "/api/vote", { tip_id: tip.contribution_id, person: me, decision }, done);
      box.append(actions(button("This is right", vote("confirm", "Thanks. Your check is saved."), true), button("This is wrong", vote("dispute", "Thanks. The tip is now disputed."))));
    }
    return box;
  }), "Nothing to check.");

  const wordCard = (w) => card([`“${w.term}” means “${w.meaning}”`], [w.disagrees ? "A student disagrees" : `Student checks: ${w.agrees} of 2`, "small"]);
  const newWords = words.filter((w) => w.status === "pending");
  fill("words-to-check", newWords.map((w) => {
    const box = wordCard(w);
    if (w.contributor_id === me) box.append(el("p", "This is your word. Someone else must check it.", "small"));
    else {
      const rate = (decision, done) => () => act("forum-notice", "/api/word/vote", { word_id: w.word_id, person: me, decision }, done);
      box.append(actions(button("This is right", rate("agree", "Thanks. Your check is saved."), true), button("This is wrong", rate("disagree", "Thanks. A moderator will look at it."))));
    }
    return box;
  }), "No new words to check.");
  const judgeWord = (w, decision, done) => () => act("review-notice", "/api/word/moderate", { word_id: w.word_id, person: MODERATOR, decision }, done);
  fill("words-waiting", words.map((w) => {
    if (w.status === "approved") {
      const box = card([`“${w.term}” means “${w.meaning}”`], ["The chat uses this word", "small"]);
      box.append(actions(button("Take it down", judgeWord(w, "withdraw", "Taken down. The chat won't use it."))));
      return box;
    }
    const box = wordCard(w), approve = button("Approve", judgeWord(w, "approve", "Approved. The chat understands it now."), true);
    approve.hidden = w.agrees < 2 || w.disagrees > 0;
    box.append(actions(approve, button("Reject", judgeWord(w, "reject", "Word rejected."))));
    return box;
  }), "No new words.");

  const reviewDoc = (d, decision, done) => () => act("review-notice", "/api/document", { document_id: d.document_id, person: MODERATOR, decision }, done);
  fill("documents-waiting", documents.filter((d) => ["pending", "approved"].includes(d.status)).map((d) => {
    const box = card([d.title], [DOC_STATUS[d.status], "small"]), more = el("details");
    more.append(el("summary", "Read it"), el("p", d.preview + (d.length > 3000 ? "…" : ""), "preview"));
    box.append(more, d.status === "pending"
      ? actions(button("Approve", reviewDoc(d, "approve", "Approved. The chat can use it now."), true), button("Reject", reviewDoc(d, "reject", "Document rejected.")))
      : actions(button("Take it down", reviewDoc(d, "withdraw", "Taken down. The chat won't use it."))));
    return box;
  }), "No documents to check.");

  const moderate = (tip, decision, done) => () => act("review-notice", "/api/moderate", { tip_id: tip.contribution_id, person: MODERATOR, decision }, done);
  fill("waiting", tips.filter((t) => ["pending", "disputed"].includes(t.status)).map((tip) => {
    const box = card([tip.question, "small"], [tip.content], walk(tip), tip.evidence && [`Link: ${tip.evidence}`, "small"], [checks(tip), "small"]);
    const approve = button("Approve", moderate(tip, "approve", "Approved. Students can see it now."), true);
    approve.hidden = tip.status === "disputed" || tip.confirms < 2;
    box.append(actions(approve, button("Reject", moderate(tip, "reject", "Tip rejected."))));
    return box;
  }), "Nothing is waiting.");

  const judge = (reply, decision, done) => () => act("review-notice", "/api/forum/moderate", { reply_id: reply.reply_id, person: MODERATOR, decision }, done);
  fill("forum-waiting", forum.questions.flatMap((gap) => gap.replies.map((reply) => {
    const box = card([gap.question, "small"], [reply.content], [people(1 + reply.agrees) + (reply.disagrees ? `, ${reply.disagrees} disagree` : ""), "small"]);
    const approve = button("Approve", judge(reply, "approve", "Approved. The chat now shows it as a checked student answer."), true);
    approve.hidden = !reply.suggested;
    box.append(actions(approve, button("Hide", judge(reply, "hide", "Hidden from students."))));
    return box;
  })), "No forum answers yet.");

  fill("approved", [...forum.approved, ...tips.filter((t) => t.status === "community_approved")].map((tip) => {
    const box = card([tip.question, "small"], [tip.content], walk(tip));
    box.append(actions(button("Take it down", () => act("review-notice", "/api/withdraw", { record_id: tip.record_id, person: MODERATOR }, "Taken down. The question is open again."))));
    return box;
  }), "Nothing approved yet.");

  fill("unanswered", open.map((gap) => {
    const box = card([gap.question], [asked(gap), "small"]);
    box.append(actions(button("Close question", () => act("review-notice", "/api/reject-question", { gap_id: gap.gap_task_id, person: MODERATOR }, "Question closed."))));
    return box;
  }), "No unanswered questions.");
}
const DOC_STATUS = { pending: "Waiting for a moderator", approved: "Approved. The chat can use it.", rejected: "Rejected", withdrawn: "Taken down" };
async function loadUpload() {
  const { documents } = await api("/api/overview");
  fill("documents", documents.map((d) => card([d.title], [DOC_STATUS[d.status], "small"])), "No documents yet.");
}
$("upload-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const file = $("doc-file").files[0];
  try {
    if (file.size > 3e6) throw new Error("This file is bigger than 3 MB.");
    const url = await new Promise((done, fail) => {
      const reader = new FileReader();
      reader.onload = () => done(reader.result);
      reader.onerror = () => fail(new Error("This file can't be read."));
      reader.readAsDataURL(file);
    });
    await api("/api/upload", { title: $("doc-title").value, filename: file.name, file: url.slice(url.indexOf(",") + 1) });
    event.target.reset();
    $("upload-notice").textContent = "Uploaded. A moderator needs to approve it on the Review page.";
    await loadUpload();
  } catch (error) { $("upload-notice").textContent = error.message; }
});
$("student").addEventListener("change", () => { $("forum-notice").textContent = ""; loadReview(); });

// Progress
const STATUS = { done: ["Done", "good"], todo: ["To build", "wait"], people: ["Needs people", "wait"] };
async function loadProgress() {
  const { next, groups } = await api("/api/progress");
  const all = groups.flatMap((g) => g.tasks), done = all.filter((t) => t.status === "done").length;
  $("summary").textContent = `${done} of ${all.length} tasks done`;
  $("bar").max = all.length; $("bar").value = done;
  $("bar").setAttribute("aria-label", "Tasks done");
  $("next").replaceChildren(el("strong", "Do this next: "), next);
  $("groups").replaceChildren(...groups.map((group) => {
    const box = el("details"), title = el("summary", group.name), list = el("ul");
    title.append(el("span", `${group.tasks.filter((t) => t.status === "done").length} of ${group.tasks.length}`));
    for (const task of group.tasks) {
      const item = el("li"), [label, colour] = STATUS[task.status];
      item.append(el("span", label, `tag ${colour}`), el("b", task.name), el("div", `${task.why} (${task.who})`, "small"));
      list.append(item);
    }
    box.append(title, list);
    return box;
  }));
}

// Pages
const LOAD = { chat: showHelpOthers, forum: loadReview, upload: loadUpload, review: loadReview, progress: loadProgress };
async function openPage(name) {
  if (!["chat", "forum", "upload", "review", "progress"].includes(name)) name = "chat";
  document.querySelectorAll("main > section").forEach((s) => { s.hidden = s.id !== name; });
  document.querySelectorAll("[data-page]").forEach((b) => b.dataset.page === name ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current"));
  document.querySelectorAll(".notice").forEach((n) => { n.textContent = ""; });
  if (!["chat", "forum"].includes(name)) $("team").open = true;
  $("language").hidden = name !== "chat";
  closeMenu();
  showHistory();
  if (LOAD[name]) await LOAD[name]().catch((error) => { const n = $(`${name}-notice`) || $("summary"); n.textContent = error.message; });
}
document.querySelectorAll("[data-page]").forEach((b) => b.addEventListener("click", () => { location.hash = b.dataset.page; }));
addEventListener("hashchange", () => openPage(location.hash.slice(1)));
openPage(location.hash.slice(1));
