"use strict";

// --------------------------------------------------------------------------- //
// Small API client
// --------------------------------------------------------------------------- //
const api = {
  async request(method, url, body) {
    const opts = { method, headers: {} };
    if (body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    const res = await fetch(url, opts);
    if (res.status === 204) return null;
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const err = new Error(data.error || "Request failed.");
      err.fields = data.fields || {};
      err.status = res.status;
      throw err;
    }
    return data;
  },
  getCategories: () => api.request("GET", "/api/categories"),
  listExpenses: (qs) => api.request("GET", `/api/expenses${qs ? "?" + qs : ""}`),
  createExpense: (body) => api.request("POST", "/api/expenses", body),
  updateExpense: (id, body) => api.request("PUT", `/api/expenses/${id}`, body),
  deleteExpense: (id) => api.request("DELETE", `/api/expenses/${id}`),
  getSummary: () => api.request("GET", "/api/summary"),
};

// --------------------------------------------------------------------------- //
// Helpers
// --------------------------------------------------------------------------- //
const $ = (sel) => document.querySelector(sel);

// Distinct color per category for the breakdown dots.
const CATEGORY_COLORS = {
  food: "#ff8c42",
  transport: "#4f8cff",
  shopping: "#c46bff",
  billing: "#ffd24f",
  groceries: "#38c172",
  entertainment: "#ff5d9e",
  health: "#36d6c3",
  other: "#9aa0ad",
};

const currency = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
});

function fmtMoney(n) {
  return currency.format(Number(n) || 0);
}

function fmtDate(iso) {
  // iso is YYYY-MM-DD; render in a stable, readable form.
  const [y, m, d] = iso.split("-");
  const dt = new Date(Number(y), Number(m) - 1, Number(d));
  return dt.toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

function escapeHtml(str) {
  if (str == null) return "";
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function clearFieldErrors() {
  document.querySelectorAll(".field-error").forEach((el) => (el.textContent = ""));
}

function showFieldErrors(fields) {
  clearFieldErrors();
  Object.entries(fields || {}).forEach(([name, msg]) => {
    const el = document.querySelector(`.field-error[data-error-for="${name}"]`);
    if (el) el.textContent = msg;
  });
}

function setFormMessage(text, type) {
  const el = $("#form-message");
  el.textContent = text || "";
  el.className = "form-message" + (type ? " " + type : "");
}

// --------------------------------------------------------------------------- //
// State
// --------------------------------------------------------------------------- //
let editingId = null;
let categories = [];

// --------------------------------------------------------------------------- //
// Rendering
// --------------------------------------------------------------------------- //
function renderCategoryOptions() {
  const formSelect = $("#category");
  const filterSelect = $("#f-category");
  formSelect.innerHTML = categories
    .map((c) => `<option value="${c}">${c}</option>`)
    .join("");
  filterSelect.innerHTML =
    `<option value="">All</option>` +
    categories.map((c) => `<option value="${c}">${c}</option>`).join("");
}

function renderList(expenses, isFiltered) {
  const tbody = $("#expense-tbody");
  const empty = $("#empty-state");
  const count = $("#list-count");

  count.textContent = `${expenses.length} expense${expenses.length === 1 ? "" : "s"}`;

  if (expenses.length === 0) {
    tbody.innerHTML = "";
    empty.classList.remove("hidden");
    empty.innerHTML = isFiltered
      ? "No expenses match these filters. Try clearing them."
      : "No expenses yet. Add your first one on the left.";
    return;
  }

  empty.classList.add("hidden");
  tbody.innerHTML = expenses
    .map((e) => {
      const color = CATEGORY_COLORS[e.category] || "#9aa0ad";
      return `
      <tr data-id="${e.id}">
        <td>${fmtDate(e.date)}</td>
        <td>${escapeHtml(e.title)}</td>
        <td><span class="pill"><span class="dot" style="background:${color}"></span> ${escapeHtml(e.category)}</span></td>
        <td class="num">${fmtMoney(e.amount)}</td>
        <td class="note-cell">${escapeHtml(e.note) || "<span class='muted'>—</span>"}</td>
        <td class="actions">
          <button class="btn-link btn-edit" data-action="edit" data-id="${e.id}">Edit</button>
          <button class="btn-link btn-delete" data-action="delete" data-id="${e.id}">Delete</button>
        </td>
      </tr>`;
    })
    .join("");
}

function renderSummary(summary) {
  $("#summary-total-amount").textContent = fmtMoney(summary.total);
  $("#summary-meta").textContent =
    `${summary.month} · ${summary.count} expense${summary.count === 1 ? "" : "s"}`;

  const ul = $("#summary-breakdown");
  if (!summary.breakdown.length) {
    ul.innerHTML = `<li class="muted">No spending recorded this month.</li>`;
    return;
  }
  ul.innerHTML = summary.breakdown
    .map((b) => {
      const color = CATEGORY_COLORS[b.category] || "#9aa0ad";
      return `<li>
        <span class="cat"><span class="dot" style="background:${color}"></span>${escapeHtml(b.category)}</span>
        <span>${fmtMoney(b.total)}</span>
      </li>`;
    })
    .join("");
}

// --------------------------------------------------------------------------- //
// Data loading
// --------------------------------------------------------------------------- //
function currentFilterQuery() {
  const params = new URLSearchParams();
  const title = $("#f-title").value.trim();
  const category = $("#f-category").value;
  const from = $("#f-from").value;
  const to = $("#f-to").value;
  if (title) params.set("title", title);
  if (category) params.set("category", category);
  if (from) params.set("date_from", from);
  if (to) params.set("date_to", to);
  return params.toString();
}

function filtersActive() {
  return !!($("#f-title").value.trim() || $("#f-category").value || $("#f-from").value || $("#f-to").value);
}

async function loadList() {
  $("#filter-error").textContent = "";
  try {
    const qs = currentFilterQuery();
    const expenses = await api.listExpenses(qs);
    renderList(expenses, filtersActive());
  } catch (err) {
    $("#filter-error").textContent = err.message;
    $("#filter-error").className = "form-message error";
  }
}

async function loadSummary() {
  try {
    const summary = await api.getSummary();
    renderSummary(summary);
  } catch (err) {
    $("#summary-meta").textContent = "Could not load summary.";
  }
}

async function refreshAll() {
  await Promise.all([loadList(), loadSummary()]);
}

// --------------------------------------------------------------------------- //
// Form handling (add / edit)
// --------------------------------------------------------------------------- //
function readForm() {
  return {
    title: $("#title").value,
    amount: $("#amount").value,
    category: $("#category").value,
    date: $("#date").value,
    note: $("#note").value,
  };
}

function resetForm() {
  editingId = null;
  $("#expense-form").reset();
  $("#expense-id").value = "";
  $("#category").value = categories[0] || "";
  $("#date").value = new Date().toISOString().slice(0, 10);
  $("#form-title").textContent = "Add expense";
  $("#submit-btn").textContent = "Add expense";
  $("#cancel-edit").classList.add("hidden");
  clearFieldErrors();
  setFormMessage("");
}

function startEdit(expense) {
  editingId = expense.id;
  $("#expense-id").value = expense.id;
  $("#title").value = expense.title;
  $("#amount").value = expense.amount;
  $("#category").value = expense.category;
  $("#date").value = expense.date;
  $("#note").value = expense.note || "";
  $("#form-title").textContent = `Edit expense #${expense.id}`;
  $("#submit-btn").textContent = "Save changes";
  $("#cancel-edit").classList.remove("hidden");
  clearFieldErrors();
  setFormMessage("");
  $("#title").focus();
  $("#title").scrollIntoView({ behavior: "smooth", block: "center" });
}

// Lightweight client-side validation that mirrors the server (UX only).
function clientValidate(payload) {
  const fields = {};
  if (!payload.title.trim()) fields.title = "Title is required.";
  const amt = Number(payload.amount);
  if (payload.amount === "" || Number.isNaN(amt)) fields.amount = "Amount must be a number.";
  else if (amt <= 0) fields.amount = "Amount must be greater than 0.";
  if (!payload.category) fields.category = "Category is required.";
  if (!payload.date) fields.date = "Date is required.";
  return fields;
}

async function onSubmit(event) {
  event.preventDefault();
  const payload = readForm();

  const clientErrors = clientValidate(payload);
  if (Object.keys(clientErrors).length) {
    showFieldErrors(clientErrors);
    setFormMessage("Please fix the highlighted fields.", "error");
    return;
  }

  $("#submit-btn").disabled = true;
  try {
    if (editingId) {
      await api.updateExpense(editingId, payload);
      setFormMessage("Expense updated.", "success");
    } else {
      await api.createExpense(payload);
      setFormMessage("Expense added.", "success");
    }
    resetForm();
    await refreshAll();
  } catch (err) {
    showFieldErrors(err.fields);
    setFormMessage(err.message, "error");
  } finally {
    $("#submit-btn").disabled = false;
  }
}

// --------------------------------------------------------------------------- //
// List actions (event delegation)
// --------------------------------------------------------------------------- //
async function onTableClick(event) {
  const btn = event.target.closest("button[data-action]");
  if (!btn) return;
  const id = Number(btn.dataset.id);
  const action = btn.dataset.action;

  if (action === "delete") {
    if (!confirm("Delete this expense? This cannot be undone.")) return;
    try {
      await api.deleteExpense(id);
      if (editingId === id) resetForm();
      await refreshAll();
    } catch (err) {
      alert(err.message);
    }
  } else if (action === "edit") {
    const row = btn.closest("tr");
    // Pull fresh data from the API to avoid stale edits.
    try {
      const expense = await api.request("GET", `/api/expenses/${id}`);
      startEdit(expense);
    } catch (err) {
      alert(err.message);
      await refreshAll();
    }
  }
}

// --------------------------------------------------------------------------- //
// Filters
// --------------------------------------------------------------------------- //
function onFilterSubmit(event) {
  event.preventDefault();
  loadList();
}

function onClearFilters() {
  $("#filter-form").reset();
  $("#f-category").value = "";
  loadList();
}

// --------------------------------------------------------------------------- //
// Init
// --------------------------------------------------------------------------- //
async function init() {
  try {
    categories = await api.getCategories();
  } catch {
    categories = ["other"];
  }
  renderCategoryOptions();
  resetForm();

  $("#expense-form").addEventListener("submit", onSubmit);
  $("#cancel-edit").addEventListener("click", resetForm);
  $("#expense-tbody").addEventListener("click", onTableClick);
  $("#filter-form").addEventListener("submit", onFilterSubmit);
  $("#clear-filters").addEventListener("click", onClearFilters);

  await refreshAll();
}

document.addEventListener("DOMContentLoaded", init);
