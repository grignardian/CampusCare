const $ = (selector) => document.querySelector(selector);
const esc = (value = "") => String(value).replace(/[&<>"']/g, (char) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]);
const categoryIcon = { IT: "⌘", Facilities: "⌂", Academics: "▧", Billing: "$", "Student life": "✿" };
let activeTicket = null;
let toastTimer;

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
  });
  const data = await response.json();
  if (!response.ok || data.ok === false) throw new Error(data.error || "Something went wrong. Please try again.");
  return data;
}

function prettyDate(value) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "Just now";
  const now = new Date();
  const sameDay = date.toDateString() === now.toDateString();
  if (sameDay) return `Today, ${date.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}`;
  return date.toLocaleDateString([], { month: "short", day: "numeric" });
}

function statusClass(status) {
  if (status === "Resolved") return "pill-resolved";
  if (status === "In progress") return "pill-progress";
  return "pill-open";
}

function categoryClass(category) {
  return `cat-${category.toLowerCase().replaceAll(" ", "-")}`;
}

function showToast(message) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 2800);
}

async function loadDashboard() {
  const [summary, result] = await Promise.all([
    api("/api/summary"),
    api(`/api/tickets?status=${encodeURIComponent($("#statusFilter").value)}&q=${encodeURIComponent($("#ticketSearch").value)}`),
  ]);
  $("#statOpen").textContent = summary.open;
  $("#statProgress").textContent = summary.in_progress;
  $("#statResolved").textContent = summary.resolved;
  $("#navOpenCount").textContent = summary.open;
  $("#ticketCount").textContent = `Showing ${result.tickets.length} request${result.tickets.length === 1 ? "" : "s"}`;
  const body = $("#ticketRows");
  body.innerHTML = result.tickets.map((ticket) => `
    <tr data-ticket="${esc(ticket.id)}" tabindex="0" aria-label="Open ${esc(ticket.subject)}">
      <td><div class="request-cell"><span class="category-icon ${categoryClass(ticket.category)}">${categoryIcon[ticket.category] || "✳"}</span><span class="request-copy"><strong>${esc(ticket.subject)}</strong><span>${esc(ticket.id)} &nbsp;·&nbsp; ${esc(ticket.student_name)}</span></span></div></td>
      <td><span class="category-name">${esc(ticket.category)}</span></td>
      <td><span class="status-pill ${statusClass(ticket.status)}">${esc(ticket.status)}</span></td>
      <td>${esc(prettyDate(ticket.updated_at))}</td><td class="row-arrow">›</td>
    </tr>`).join("");
  $("#emptyState").hidden = result.tickets.length > 0;
  $(".table-wrap").hidden = result.tickets.length === 0;
  $(".inbox-footer").hidden = result.tickets.length === 0;
  body.querySelectorAll("tr").forEach((row) => {
    row.addEventListener("click", () => openTicket(row.dataset.ticket));
    row.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); openTicket(row.dataset.ticket); }
    });
  });
}

function openNewTicket() {
  $("#formError").textContent = "";
  $("#ticketModal").hidden = false;
  document.body.style.overflow = "hidden";
  setTimeout(() => $("#ticketModal input[name=subject]").focus(), 60);
}

function closeNewTicket() {
  $("#ticketModal").hidden = true;
  document.body.style.overflow = "";
}

async function openTicket(id) {
  try {
    const { ticket } = await api(`/api/ticket?id=${encodeURIComponent(id)}`);
    activeTicket = ticket;
    renderTicket(ticket);
    $("#detailBackdrop").hidden = false;
    document.body.style.overflow = "hidden";
  } catch (error) { showToast(error.message); }
}

function renderTicket(ticket) {
  const replies = ticket.replies || [];
  $("#detailContent").innerHTML = `
    <h2 class="detail-title" id="detailTitle">${esc(ticket.subject)}</h2>
    <div class="detail-id">${esc(ticket.id)} &nbsp;·&nbsp; Opened ${esc(prettyDate(ticket.created_at))}</div>
    <div class="detail-meta"><span class="status-pill ${statusClass(ticket.status)}">${esc(ticket.status)}</span><span class="category-name">${esc(ticket.category)}</span></div>
    <div class="detail-section-title">Your request</div>
    <div class="detail-description">${esc(ticket.description)}</div>
    <div class="detail-section-title">Conversation <span style="color:#a0aaa6;font-weight:400">(${replies.length})</span></div>
    <div class="conversation">${replies.map((reply) => `<article class="reply-card"><div class="reply-heading"><strong>${esc(reply.author)}</strong><span>${esc(prettyDate(reply.created_at))}</span></div><p>${esc(reply.message)}</p></article>`).join("")}</div>
    <form class="reply-form" id="replyForm"><textarea name="message" required maxlength="4000" placeholder="Write a reply…"></textarea><div class="reply-form-row"><span style="font-size:9px;color:#9aa6a0">Replying as Jordan Davis</span><button class="primary-button" type="submit">Send reply →</button></div></form>
    <div class="detail-actions"><label>Update status <select id="detailStatus"><option${ticket.status === "Open" ? " selected" : ""}>Open</option><option${ticket.status === "In progress" ? " selected" : ""}>In progress</option><option${ticket.status === "Resolved" ? " selected" : ""}>Resolved</option></select></label><span style="font-size:9px;color:#9aa6a0">Submitted by ${esc(ticket.student_name)}</span></div>`;
  $("#replyForm").addEventListener("submit", submitReply);
  $("#detailStatus").addEventListener("change", updateStatus);
}

async function submitReply(event) {
  event.preventDefault();
  const message = new FormData(event.currentTarget).get("message");
  try {
    const result = await api("/api/reply", { method: "POST", body: JSON.stringify({ ticket_id: activeTicket.id, author: "Jordan Davis", message }) });
    activeTicket = result.ticket;
    renderTicket(activeTicket);
    await loadDashboard();
    showToast("Your reply was added.");
  } catch (error) { showToast(error.message); }
}

async function updateStatus(event) {
  try {
    const result = await api("/api/status", { method: "POST", body: JSON.stringify({ ticket_id: activeTicket.id, status: event.target.value }) });
    activeTicket = result.ticket;
    renderTicket(activeTicket);
    await loadDashboard();
    showToast("Ticket status updated.");
  } catch (error) { showToast(error.message); }
}

async function showKnowledge() {
  $("#inboxView").hidden = true;
  $("#knowledgeView").hidden = false;
  $("#breadcrumbCurrent").textContent = "Help center";
  document.querySelectorAll(".nav-item").forEach((item) => item.classList.toggle("active", item.dataset.view === "knowledge"));
  await loadArticles();
}

async function showInbox() {
  $("#knowledgeView").hidden = true;
  $("#inboxView").hidden = false;
  $("#breadcrumbCurrent").textContent = "Support inbox";
  document.querySelectorAll(".nav-item").forEach((item) => item.classList.toggle("active", item.dataset.view === "inbox"));
  await loadDashboard();
}

async function loadArticles() {
  try {
    const query = $("#articleSearch").value;
    const { articles } = await api(`/api/articles?q=${encodeURIComponent(query)}`);
    $("#articleGrid").innerHTML = articles.length ? articles.map((article) => `
      <article class="article-card"><div class="article-category">${esc(article.category)} &nbsp;·&nbsp; 2 MIN READ</div><h3>${esc(article.title)}</h3><p>${esc(article.summary)}</p><span class="article-link">Helpful guide <span>↗</span></span></article>`).join("") : `<div class="article-card"><h3>No guides found</h3><p>Try another search, or send us a support request.</p></div>`;
  } catch (error) { showToast(error.message); }
}

$("#newTicketButton").addEventListener("click", openNewTicket);
$("#emptyNewTicket").addEventListener("click", openNewTicket);
$("#knowledgeNewTicket").addEventListener("click", openNewTicket);
$("#closeModal").addEventListener("click", closeNewTicket);
$("#ticketModal").addEventListener("click", (event) => { if (event.target === event.currentTarget) closeNewTicket(); });
$("#closeDetail").addEventListener("click", () => { $("#detailBackdrop").hidden = true; document.body.style.overflow = ""; });
$("#detailBackdrop").addEventListener("click", (event) => { if (event.target === event.currentTarget) { event.currentTarget.hidden = true; document.body.style.overflow = ""; } });
$("#ticketSearch").addEventListener("input", () => { clearTimeout(window.searchDelay); window.searchDelay = setTimeout(() => loadDashboard().catch((error) => showToast(error.message)), 180); });
$("#statusFilter").addEventListener("change", () => loadDashboard().catch((error) => showToast(error.message)));
$("#articleSearch").addEventListener("input", () => { clearTimeout(window.articleDelay); window.articleDelay = setTimeout(loadArticles, 160); });
$("#sidebarSearch").addEventListener("click", showKnowledge);
$("#backToInbox").addEventListener("click", showInbox);
document.querySelectorAll(".nav-item").forEach((item) => item.addEventListener("click", item.dataset.view === "knowledge" ? showKnowledge : showInbox));
$("#ticketForm").addEventListener("submit", async (event) => {
  event.preventDefault();
  const values = Object.fromEntries(new FormData(event.currentTarget).entries());
  try {
    const result = await api("/api/tickets", { method: "POST", body: JSON.stringify(values) });
    closeNewTicket();
    event.currentTarget.reset();
    await loadDashboard();
    showToast(`Request ${result.ticket.id} is in your inbox.`);
    openTicket(result.ticket.id);
  } catch (error) { $("#formError").textContent = error.message; }
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    if (!$("#ticketModal").hidden) closeNewTicket();
    if (!$("#detailBackdrop").hidden) { $("#detailBackdrop").hidden = true; document.body.style.overflow = ""; }
  }
});

loadDashboard().catch((error) => showToast(error.message));
