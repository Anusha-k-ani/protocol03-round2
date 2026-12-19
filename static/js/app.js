const view = document.getElementById("view");
const titleEl = document.getElementById("page-title");
const toastEl = document.getElementById("toast");

const titles = {
  dashboard: "Dashboard",
  upload: "Upload notice",
  notice: "Notice intelligence",
  deadlines: "Deadline management",
  calendar: "Academic calendar",
  compare: "Notice comparison",
};

function toast(msg) {
  toastEl.hidden = false;
  toastEl.textContent = msg;
  setTimeout(() => { toastEl.hidden = true; }, 2800);
}

async function api(path, options) {
  const res = await fetch(path, options);
  const type = res.headers.get("content-type") || "";
  if (type.includes("application/json")) {
    const data = await res.json();
    if (!res.ok || data.ok === false) throw new Error(data.error || "Request failed");
    return data;
  }
  if (!res.ok) throw new Error("Request failed");
  return res;
}

function route() {
  const hash = location.hash.replace(/^#\/?/, "") || "dashboard";
  const [name, id, mode] = hash.split("/");
  document.querySelectorAll("[data-route]").forEach((a) => a.classList.toggle("active", a.dataset.route === name));
  titleEl.textContent = name === "notice" && mode === "edit" ? "Edit notice" : (titles[name] || "NoticeWise");
  view.classList.remove("view-enter");
  void view.offsetWidth;
  view.classList.add("view-enter");
  const pages = { dashboard, upload, notice, deadlines, calendar, compare };
  Promise.resolve((pages[name] || dashboard)(id, mode)).catch((err) => {
    view.innerHTML = `<article class="card"><p class="error">${esc(err.message)}</p></article>`;
  });
}

function pill(text, cls = "") {
  return `<span class="pill ${cls}">${text}</span>`;
}

function fmt(d) {
  if (!d) return "";
  return new Date(d + "T00:00:00").toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

function daysUntil(iso) {
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  return Math.round((new Date(iso + "T00:00:00") - today) / 86400000);
}

function countdownText(iso) {
  const days = daysUntil(iso);
  if (days < 0) return `${Math.abs(days)} day${Math.abs(days) === 1 ? "" : "s"} overdue`;
  if (days === 0) return "Due today";
  if (days === 1) return "Due tomorrow";
  return `${days} days left`;
}

function clashGroups(dates) {
  const groups = {};
  dates.filter((d) => !d.completed).forEach((d) => {
    (groups[d.date] ||= []).push(d);
  });
  return Object.entries(groups).filter(([, items]) => items.length > 1).sort((a, b) => a[0].localeCompare(b[0]));
}

function noticeBrief(n) {
  const s = n.summary || {};
  const dates = (n.dates || []).filter((d) => d.category !== "reference")
    .map((d) => `• ${d.label}: ${d.end_date ? `${fmt(d.date)} – ${fmt(d.end_date)}` : fmt(d.date)}${d.needs_verification && !d.user_verified ? " (verify)" : ""}`)
    .join("\n");
  const tasks = (n.tasks || []).map((t) => `• ${t.completed ? "Done" : "To do"}: ${t.text}`).join("\n");
  return [
    `NoticeWise brief: ${n.title}`,
    s.plain_english || "",
    dates ? `Dates:\n${dates}` : "",
    tasks ? `Checklist:\n${tasks}` : "",
    "Please verify dates against the original notice.",
  ].filter(Boolean).join("\n\n");
}

async function shareText(text) {
  if (navigator.share) {
    try {
      await navigator.share({ title: "NoticeWise brief", text });
      return;
    } catch (err) {
      if (err && err.name === "AbortError") return;
    }
  }
  try {
    await navigator.clipboard.writeText(text);
    toast("Brief copied. Paste it into WhatsApp or email.");
    return;
  } catch {
    showBrief(text);
  }
}

function showBrief(text) {
  let box = document.getElementById("brief-box");
  if (!box) {
    box = document.createElement("div");
    box.id = "brief-box";
    box.className = "brief-box";
    document.body.appendChild(box);
  }
  box.innerHTML = `<article class="card"><h3>Student brief</h3><textarea class="field" rows="10" readonly>${esc(text)}</textarea><div class="actions"><button class="btn primary small" id="copy-brief">Copy</button><button class="btn ghost small" id="close-brief">Close</button></div></article>`;
  box.hidden = false;
  document.getElementById("close-brief").onclick = () => { box.hidden = true; };
  document.getElementById("copy-brief").onclick = async () => {
    const area = box.querySelector("textarea");
    area.select();
    try {
      await navigator.clipboard.writeText(area.value);
      toast("Brief copied. Paste it into WhatsApp or email.");
    } catch {
      document.execCommand("copy");
      toast("Brief selected. Copy it and paste into WhatsApp.");
    }
  };
}

function speak(text) {
  if (!window.speechSynthesis) {
    toast("This browser cannot read the summary aloud.");
    return;
  }
  speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = "en-IN";
  speechSynthesis.speak(utter);
}

function sourceHtml(text, evidence) {
  const safe = esc(text);
  if (!evidence) return safe;
  const needle = esc(evidence);
  const at = safe.toLowerCase().indexOf(needle.toLowerCase());
  if (at < 0) return safe;
  return `${safe.slice(0, at)}<mark id="hit">${safe.slice(at, at + needle.length)}</mark>${safe.slice(at + needle.length)}`;
}

async function dashboard() {
  view.innerHTML = `<div class="card">Loading dashboard…</div>`;
  const [data, listed, cal] = await Promise.all([api("/api/dashboard"), api("/api/notices"), api("/api/calendar")]);
  const c = data.counts;
  const next = data.upcoming[0];
  const clashes = clashGroups(cal.events || []);
  view.innerHTML = `
    ${next ? `<article class="card hero-move">
      <p class="eyebrow">Next move</p>
      <div class="hero-count">${esc(countdownText(next.date))}</div>
      <h2>${esc(next.label)}</h2>
      <p class="muted">${esc(next.notice_title || "")} · ${fmt(next.date)}</p>
      <div class="actions">
        <a class="btn ghost small" href="#/notice/${next.notice_id}">Open notice</a>
        <a class="btn ghost small" href="#/deadlines">See all deadlines</a>
      </div>
    </article>` : `<article class="card hero-move"><p class="eyebrow">Next move</p><h2>Upload a notice to get your next deadline.</h2><a class="btn ghost small" href="#/upload">Upload notice</a></article>`}
    ${clashes.length ? `<article class="card"><h2>Same-day clashes</h2><p class="muted">These dates have more than one action. Plan them together.</p><div class="clash-list">${clashes.map(([day, items]) => `
      <div class="clash"><strong>${fmt(day)}</strong><div class="muted">${items.map(i => `${esc(i.label)}${i.notice_title ? ` · ${esc(i.notice_title)}` : ""}`).join(" · ")}</div></div>
    `).join("")}</div></article>` : ""}
    <div class="grid stats">
      <article class="card stat"><span class="muted">Notices processed</span><b>${c.notices}</b></article>
      <article class="card stat"><span class="muted">Pending tasks</span><b>${c.pending_tasks}</b></article>
      <article class="card stat"><span class="muted">Completed tasks</span><b>${c.completed_tasks}</b></article>
      <article class="card stat"><span class="muted">Dates to verify</span><b>${c.needs_verification}</b></article>
    </div>
    ${data.reminders.length ? `<article class="card"><h2>Reminders</h2><div class="list">${data.reminders.map(deadlineRow).join("")}</div></article>` : ""}
    <div class="grid two">
      <article class="card">
        <h2>Upcoming deadlines</h2>
        <div class="list">${data.upcoming.length ? data.upcoming.map(deadlineRow).join("") : empty("No upcoming dates yet. Upload a notice to begin.")}</div>
      </article>
      <article class="card">
        <h2>Pending tasks</h2>
        <div class="checklist">${data.pending_tasks.length ? data.pending_tasks.map(taskRow).join("") : empty("No pending tasks.")}</div>
      </article>
    </div>
    <article class="card">
      <h2>Uploaded notices</h2>
      <div class="list">${listed.notices.length ? listed.notices.map(noticeManageRow).join("") : empty("Nothing processed yet.")}</div>
    </article>
    ${data.overdue.length ? `<article class="card"><h2>Overdue</h2><div class="list">${data.overdue.map(deadlineRow).join("")}</div></article>` : ""}
  `;
  bindChecks();
  bindNoticeActions();
}

function noticeManageRow(n) {
  return `<div class="item">
    <div>
      <a href="#/notice/${n.id}"><strong>${esc(n.title)}</strong></a>
      <div class="muted">${esc(n.category)} · ${esc(n.extraction_method)} extraction · ${esc(n.original_filename || "")}</div>
    </div>
    <div class="actions">
      <a class="btn ghost small" href="#/notice/${n.id}/edit">Edit</a>
      <button class="btn danger small" data-delete-notice="${n.id}" data-title="${esc(n.title)}">Delete</button>
    </div>
  </div>`;
}

function bindNoticeActions(afterDelete) {
  view.querySelectorAll("[data-delete-notice]").forEach((btn) => {
    btn.onclick = async () => {
      const title = btn.dataset.title || "this notice";
      if (!confirm(`Delete “${title}”? This also removes its dates and tasks.`)) return;
      await api(`/api/notices/${btn.dataset.deleteNotice}`, { method: "DELETE" });
      toast("Notice deleted");
      if (afterDelete) afterDelete();
      else route();
    };
  });
}

function empty(text) { return `<p class="muted">${text}</p>`; }
function esc(s) { return String(s ?? "").replace(/[&<>"']/g, m => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[m])); }

function deadlineRow(d) {
  const when = d.end_date ? `${fmt(d.date)} – ${fmt(d.end_date)}` : fmt(d.date);
  return `<div class="item">
    <div>
      <strong>${esc(d.label)}</strong>
      <div class="muted">${esc(d.notice_title || "")} · ${when}</div>
    </div>
    <div>${pill(d.priority, d.priority)} ${d.needs_verification && !d.user_verified ? pill("verify", "verify") : ""}</div>
  </div>`;
}

function taskRow(t) {
  return `<label class="check ${t.completed ? "done" : ""}">
    <input type="checkbox" data-task="${t.id}" ${t.completed ? "checked" : ""} />
    <span>${esc(t.text)}${t.deadline ? ` <em class="muted">· ${fmt(t.deadline)}</em>` : ""}</span>
  </label>`;
}

function bindChecks() {
  view.querySelectorAll("[data-task]").forEach((box) => {
    box.addEventListener("change", async () => {
      await api(`/api/tasks/${box.dataset.task}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ completed: box.checked }),
      });
      toast(box.checked ? "Task marked complete" : "Task reopened");
      route();
    });
  });
}

async function upload() {
  const samples = await api("/api/samples");
  view.innerHTML = `
    <article class="card drop" id="drop">
      <h2>Drop a notice here</h2>
      <p class="muted">PDF, scanned PDF, JPG, JPEG or PNG. Digital PDFs use direct text extraction. Scans and photos use Tesseract OCR.</p>
      <input id="file" type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/png,image/jpeg" hidden />
      <button class="btn primary" id="pick">Choose file</button>
      <div id="preview"></div>
    </article>
    <article class="card">
      <h3>Try an original sample notice</h3>
      <p class="muted">These files are processed live. Results are not hardcoded.</p>
      <div class="sample-row">${samples.samples.map(s => `<button class="btn ghost small" data-sample="${esc(s.filename)}">${esc(s.label)}</button>`).join("")}</div>
    </article>
    <article class="card" id="status" hidden>
      <h3>Processing notice</h3>
      <div class="progress"><span id="bar"></span></div>
      <p id="status-text" class="muted">Uploading…</p>
      <p id="error" class="error"></p>
    </article>
  `;
  const drop = document.getElementById("drop");
  const fileInput = document.getElementById("file");
  document.getElementById("pick").onclick = () => fileInput.click();
  fileInput.onchange = () => fileInput.files[0] && handleFile(fileInput.files[0]);
  ["dragenter", "dragover"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add("drag"); }));
  ["dragleave", "drop"].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove("drag"); }));
  drop.addEventListener("drop", e => e.dataTransfer.files[0] && handleFile(e.dataTransfer.files[0]));
  view.querySelectorAll("[data-sample]").forEach(btn => btn.onclick = () => processSample(btn.dataset.sample));
}

function showPreview(file) {
  const preview = document.getElementById("preview");
  if (file.type.startsWith("image/")) {
    preview.innerHTML = `<p class="muted">${esc(file.name)}</p><img class="preview" alt="Notice preview" src="${URL.createObjectURL(file)}" />`;
  } else {
    preview.innerHTML = `<p class="muted">${esc(file.name)} · PDF ready to process</p>`;
  }
}

function setProgress(pct, text) {
  document.getElementById("status").hidden = false;
  document.getElementById("bar").style.width = pct + "%";
  document.getElementById("status-text").textContent = text;
}

async function handleFile(file) {
  showPreview(file);
  const ok = [".pdf", ".jpg", ".jpeg", ".png"].some(ext => file.name.toLowerCase().endsWith(ext));
  if (!ok) {
    document.getElementById("status").hidden = false;
    document.getElementById("error").textContent = "Unsupported file type. Upload a PDF, JPG, JPEG or PNG notice.";
    return;
  }
  setProgress(20, "Uploading notice…");
  const body = new FormData();
  body.append("file", file);
  try {
    setProgress(45, "Extracting text and detecting dates…");
    const data = await api("/api/notices", { method: "POST", body });
    setProgress(100, "Done");
    if (data.duplicate) toast("This notice was already processed. Opening the saved result.");
    location.hash = `#/notice/${data.notice.id}`;
  } catch (err) {
    document.getElementById("error").textContent = err.message;
    setProgress(100, "Could not process this file");
  }
}

async function processSample(filename) {
  setProgress(30, "Processing sample notice…");
  try {
    const data = await api(`/api/notices/sample/${filename}`, { method: "POST" });
    if (data.duplicate) toast("This notice was already processed. Opening the saved result.");
    location.hash = `#/notice/${data.notice.id}`;
  } catch (err) {
    document.getElementById("status").hidden = false;
    document.getElementById("error").textContent = err.message;
  }
}

async function notice(id, mode) {
  if (!id) return dashboard();
  const editing = mode === "edit";
  view.innerHTML = `<div class="card">Loading notice…</div>`;
  const { notice: n } = await api(`/api/notices/${id}`);
  const s = n.summary || {};
  view.innerHTML = `
    <article class="card notice-hero">
      <div>${pill(n.category)} ${pill(n.extraction_method + " extraction")} ${pill(n.original_filename)}</div>
      ${editing
        ? `<label class="muted">Title<input class="field" id="edit-title" value="${esc(n.title)}" /></label>`
        : `<h2>${esc(n.title)}</h2>`}
      <p>${esc(s.plain_english || "")}</p>
      <div class="tabs">
        ${editing ? "" : `<button class="active" data-lang="en">English summary</button>
        <button data-lang="ta">தமிழ் சுருக்கம்</button>`}
        <a class="btn ghost small" href="${n.file_url}" target="_blank">Open original</a>
        <a class="btn ghost small" href="/api/calendar/export.ics">Export all .ics</a>
        ${editing ? "" : `<button class="btn ghost small" id="share-brief">Share brief</button>
        <button class="btn ghost small" id="listen-summary">Listen</button>`}
        ${editing
          ? `<button class="btn primary small" id="save-notice">Save changes</button>
             <a class="btn ghost small" href="#/notice/${n.id}">Cancel</a>`
          : `<a class="btn ghost small" href="#/notice/${n.id}/edit">Edit</a>
             <button class="btn danger small" data-delete-notice="${n.id}" data-title="${esc(n.title)}">Delete</button>`}
      </div>
      <div id="summary-box">${(s.bullets || []).map(b => `<p>• ${esc(b)}</p>`).join("")}</div>
      ${(s.verify_notes || []).map(v => `<p class="pill verify">${esc(v)}</p>`).join("")}
    </article>
    <div class="grid two">
      <article class="card">
        <h3>Important dates</h3>
        <div class="list">${n.dates.map(d => editing ? dateEditCard(d) : dateCard(d)).join("") || empty("No dates detected.")}</div>
      </article>
      <article class="card">
        <h3>Action checklist</h3>
        <div class="checklist">${n.tasks.map(t => editing ? taskEditRow(t) : taskRow(t)).join("") || empty("No explicit student actions were found.")}</div>
      </article>
    </div>
    <div class="grid two">
      <article class="card">
        <h3>Key announcements</h3>
        ${(s.key_points || []).map(x => `<p>• ${esc(x)}</p>`).join("") || empty("No key points extracted.")}
        <h3>Required documents</h3>
        ${(s.documents || []).map(x => `<p>• ${esc(x)}</p>`).join("") || empty("No document list was stated.")}
        <h3>Instructions and consequences</h3>
        ${(s.instructions || []).concat(s.consequences || []).map(x => `<p>• ${esc(x)}</p>`).join("") || empty("None stated.")}
      </article>
      <article class="card">
        <h3>Extracted source text</h3>
        <div class="source" id="source-text">${esc(n.extracted_text)}</div>
      </article>
    </div>
  `;
  if (!editing) bindChecks();
  bindNoticeActions(() => { location.hash = "#/dashboard"; });
  view.querySelectorAll("[data-lang]").forEach(btn => btn.onclick = () => {
    view.querySelectorAll("[data-lang]").forEach(b => b.classList.toggle("active", b === btn));
    const box = document.getElementById("summary-box");
    const bullets = btn.dataset.lang === "ta" ? (s.tamil?.bullets || []) : (s.bullets || []);
    box.innerHTML = bullets.map(b => `<p>• ${esc(b)}</p>`).join("");
  });
  view.querySelectorAll("[data-verify]").forEach(btn => btn.onclick = async () => {
    await api(`/api/dates/${btn.dataset.verify}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ user_verified: true }) });
    toast("Date marked as verified");
    notice(id);
  });
  view.querySelectorAll("[data-source]").forEach((btn) => btn.onclick = () => {
    const box = document.getElementById("source-text");
    box.innerHTML = sourceHtml(n.extracted_text, btn.dataset.source);
    document.getElementById("hit")?.scrollIntoView({ behavior: "smooth", block: "center" });
    toast("Highlighted in the extracted notice text");
  });
  const shareBtn = document.getElementById("share-brief");
  if (shareBtn) shareBtn.onclick = () => shareText(noticeBrief(n));
  const listenBtn = document.getElementById("listen-summary");
  if (listenBtn) listenBtn.onclick = () => speak(s.plain_english || n.title);
  const saveBtn = document.getElementById("save-notice");
  if (saveBtn) saveBtn.onclick = () => saveNoticeEdits(id);
}

function dateEditCard(d) {
  return `<div class="item edit-item">
    <div class="edit-grid">
      <label class="muted">Label<input class="field" data-date-label="${d.id}" value="${esc(d.label)}" /></label>
      <label class="muted">Date<input class="field" type="date" data-date-value="${d.id}" value="${esc(d.date)}" /></label>
      <label class="muted">End date<input class="field" type="date" data-date-end="${d.id}" value="${esc(d.end_date || "")}" /></label>
      <div class="muted">Page ${d.page} · “${esc(d.evidence)}”</div>
    </div>
  </div>`;
}

function taskEditRow(t) {
  return `<label class="check">
    <input type="checkbox" disabled ${t.completed ? "checked" : ""} />
    <input class="field" data-task-text="${t.id}" value="${esc(t.text)}" />
  </label>`;
}

async function saveNoticeEdits(id) {
  const dates = [...view.querySelectorAll("[data-date-value]")].map((input) => ({
    id: input.dataset.dateValue,
    date: input.value,
    end_date: view.querySelector(`[data-date-end="${input.dataset.dateValue}"]`).value,
    label: view.querySelector(`[data-date-label="${input.dataset.dateValue}"]`).value,
  }));
  const tasks = [...view.querySelectorAll("[data-task-text]")].map((input) => ({
    id: input.dataset.taskText,
    text: input.value,
  }));
  try {
    await api(`/api/notices/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: document.getElementById("edit-title").value, dates, tasks }),
    });
    toast("Notice updated");
    location.hash = `#/notice/${id}`;
  } catch (err) {
    toast(err.message);
  }
}

function dateCard(d) {
  const when = d.end_date ? `${fmt(d.date)} – ${fmt(d.end_date)}` : fmt(d.date);
  return `<div class="item">
    <div>
      <strong>${esc(d.label)}</strong>
      <div>${when} ${pill(d.category, d.category === "examination" ? "exam" : "")} ${pill(d.confidence)}</div>
      <div class="muted">Page ${d.page} · “${esc(d.evidence)}”</div>
      <div class="muted">${esc(d.description)}</div>
      <div class="muted">${esc(countdownText(d.date))}</div>
      ${d.needs_verification && !d.user_verified ? `<div class="pill verify">Verify against the original notice</div>` : ""}
      ${(d.verification_reasons || []).map(r => `<div class="muted">${esc(r)}</div>`).join("")}
    </div>
    <div class="actions">
      <button class="btn ghost small" data-source="${esc(d.evidence)}">Show in notice</button>
      ${d.needs_verification && !d.user_verified ? `<button class="btn ghost small" data-verify="${d.id}">Mark verified</button>` : ""}
      <a class="btn ghost small" href="/api/dates/${d.id}/export.ics">.ics</a>
      <a class="btn ghost small" href="${d.google_url}" target="_blank">Google</a>
    </div>
  </div>`;
}

async function deadlines() {
  view.innerHTML = `<div class="card">Loading deadlines…</div>`;
  const data = await api("/api/deadlines");
  const groups = { upcoming: [], overdue: [], completed: [] };
  data.deadlines.forEach(d => groups[d.status].push(d));
  view.innerHTML = `
    <div class="grid two">
      <article class="card"><h2>Upcoming</h2><div class="list">${groups.upcoming.map(d => deadlineManage(d)).join("") || empty("None")}</div></article>
      <article class="card"><h2>Overdue</h2><div class="list">${groups.overdue.map(d => deadlineManage(d)).join("") || empty("None")}</div></article>
    </div>
    <article class="card"><h2>Completed dates</h2><div class="list">${groups.completed.map(d => deadlineManage(d)).join("") || empty("None")}</div></article>
    <article class="card">
      <h2>Task tracking</h2>
      <div class="checklist">${data.tasks.map(taskRow).join("") || empty("No tasks yet.")}</div>
    </article>
  `;
  bindChecks();
  view.querySelectorAll("[data-complete-date]").forEach(btn => btn.onclick = async () => {
    await api(`/api/dates/${btn.dataset.completeDate}`, { method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ completed: btn.dataset.done !== "1" }) });
    deadlines();
  });
}

function deadlineManage(d) {
  return `<div class="item">
    <div>
      <strong>${esc(d.label)}</strong>
      <div class="muted">${esc(d.notice_title)} · ${fmt(d.date)}</div>
      ${d.needs_verification && !d.user_verified ? pill("verify against original", "verify") : ""}
    </div>
    <button class="btn ghost small" data-complete-date="${d.id}" data-done="${d.completed ? "1" : "0"}">${d.completed ? "Reopen" : "Mark done"}</button>
  </div>`;
}

async function calendar() {
  const data = await api("/api/calendar");
  const now = new Date();
  let year = now.getFullYear();
  let month = now.getMonth();
  const todayIso = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
  let selected = todayIso;
  const nextEvent = data.events.filter(e => (e.end_date || e.date) >= todayIso).sort((a, b) => a.date.localeCompare(b.date))[0];
  if (nextEvent) {
    const focus = new Date(nextEvent.date + "T00:00:00");
    year = focus.getFullYear();
    month = focus.getMonth();
    selected = nextEvent.date;
  }
  const render = () => {
    const first = new Date(year, month, 1);
    const start = first.getDay();
    const days = new Date(year, month + 1, 0).getDate();
    const cells = [];
    for (let i = 0; i < start; i++) cells.push(`<div class="cal-cell muted"></div>`);
    for (let day = 1; day <= days; day++) {
      const iso = `${year}-${String(month + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
      const events = data.events.filter(e => e.date === iso || (e.end_date && e.date <= iso && e.end_date >= iso));
      const cls = [iso === todayIso ? "today" : "", iso === selected ? "selected" : ""].filter(Boolean).join(" ");
      cells.push(`<div class="cal-cell ${cls}" data-day="${iso}"><strong>${day}</strong><span class="cal-dots">${events.slice(0, 4).map(e => `<i class="${e.kind}"></i>`).join("")}</span>${events.map(e => `<span class="dot ${e.kind}">${esc(e.label)}</span>`).join("")}</div>`);
    }
    const dayEvents = selected ? data.events.filter(e => e.date === selected || (e.end_date && e.date <= selected && e.end_date >= selected)) : [];
    view.innerHTML = `
      <article class="card">
        <div class="topbar">
          <h2>${first.toLocaleString("en-IN", { month: "long", year: "numeric" })}</h2>
          <div class="actions">
            <button class="btn ghost small" id="prev">Prev</button>
            <button class="btn ghost small" id="next">Next</button>
            <a class="btn primary small" href="/api/calendar/export.ics">Download all .ics</a>
          </div>
        </div>
        <div class="cal-head muted"><span>Sun</span><span>Mon</span><span>Tue</span><span>Wed</span><span>Thu</span><span>Fri</span><span>Sat</span></div>
        <div class="cal-grid">${cells.join("")}</div>
        <p class="muted">Amber labels are deadlines. Green labels are examination or event dates. Tap a day for the agenda.</p>
        <div class="agenda">
          <h3>${selected ? fmt(selected) : "Select a day"}</h3>
          ${dayEvents.map(e => `<div class="item"><div><strong>${esc(e.label)}</strong><div class="muted">${esc(e.notice_title)} · ${esc(countdownText(e.date))}</div></div><div class="actions"><a class="btn ghost small" href="/api/dates/${e.id}/export.ics">.ics</a></div></div>`).join("") || empty("No events on this day.")}
        </div>
      </article>
      <article class="card">
        <h3>Events from notices</h3>
        <div class="list">${data.events.map(e => `
          <div class="item">
            <div><strong>${esc(e.label)}</strong><div class="muted">${esc(e.notice_title)} · ${fmt(e.date)} · ${esc(e.kind)}</div></div>
            <div>
              <a class="btn ghost small" href="/api/dates/${e.id}/export.ics">.ics</a>
              <a class="btn ghost small" target="_blank" href="${e.google_url}">Google</a>
            </div>
          </div>`).join("") || empty("No events yet.")}</div>
      </article>
    `;
    document.getElementById("prev").onclick = () => { month--; if (month < 0) { month = 11; year--; } render(); };
    document.getElementById("next").onclick = () => { month++; if (month > 11) { month = 0; year++; } render(); };
    view.querySelectorAll("[data-day]").forEach((cell) => {
      cell.onclick = () => { selected = cell.dataset.day; render(); };
    });
  };
  render();
}

async function compare() {
  const { notices } = await api("/api/notices");
  view.innerHTML = `
    <article class="card">
      <h2>Compare two versions of a notice</h2>
      <p class="muted">Useful when a college reissues a circular with changed dates or instructions.</p>
      <div class="grid two">
        <select id="a">${notices.map(n => `<option value="${n.id}">${esc(n.title)} · ${esc(n.created_at)}</option>`).join("")}</select>
        <select id="b">${notices.map(n => `<option value="${n.id}">${esc(n.title)} · ${esc(n.created_at)}</option>`).join("")}</select>
      </div>
      <p><button class="btn primary" id="go">Compare</button></p>
      <div id="cmp"></div>
    </article>
  `;
  document.getElementById("go").onclick = async () => {
    const a = document.getElementById("a").value;
    const b = document.getElementById("b").value;
    const data = await api(`/api/compare?a=${a}&b=${b}`);
    const c = data.comparison;
    document.getElementById("cmp").innerHTML = `
      <p>Text similarity: <strong>${Math.round(c.similarity * 100)}%</strong></p>
      <h3>Changed dates</h3>
      ${c.changed_dates.map(x => `<p>${esc(x.before.label)}: ${esc(x.before.date)} → ${esc(x.after.date)}</p>`).join("") || empty("No matched date changes.")}
      <h3>Added dates</h3>
      ${c.added_dates.map(x => `<p>${esc(x.label)} · ${esc(x.date)}</p>`).join("") || empty("None")}
      <h3>Removed dates</h3>
      ${c.removed_dates.map(x => `<p>${esc(x.label)} · ${esc(x.date)}</p>`).join("") || empty("None")}
      <h3>Checklist changes</h3>
      ${(c.task_diff || []).map(x => `<p>${esc(x)}</p>`).join("") || empty("No checklist differences.")}
    `;
  };
}

window.addEventListener("hashchange", route);
window.addEventListener("DOMContentLoaded", route);
