const notesGrid = document.getElementById("notesGrid");
const emptyState = document.getElementById("emptyState");
const searchInput = document.getElementById("searchInput");
const categoryFilter = document.getElementById("categoryFilter");
const newNoteBtn = document.getElementById("newNoteBtn");
const editorCard = document.getElementById("noteEditorCard");
const editorTitle = document.getElementById("editorTitle");
const noteForm = document.getElementById("noteForm");
const noteIdInput = document.getElementById("noteId");
const noteTitleInput = document.getElementById("noteTitle");
const noteCategoryInput = document.getElementById("noteCategory");
const noteContentInput = document.getElementById("noteContent");
const notePinnedInput = document.getElementById("notePinned");
const cancelEditBtn = document.getElementById("cancelEditBtn");
const toastEl = document.getElementById("toast");

let notesCache = [];

function showToast(msg) {
  toastEl.textContent = msg;
  toastEl.hidden = false;
  setTimeout(() => {
    toastEl.hidden = true;
  }, 2600);
}

async function apiFetch(url, options = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

function openEditor(note = null) {
  editorCard.hidden = false;
  if (note) {
    editorTitle.textContent = "Edit Note";
    noteIdInput.value = note.id;
    noteTitleInput.value = note.title;
    noteCategoryInput.value = note.category;
    noteContentInput.value = note.content;
    notePinnedInput.checked = Boolean(note.is_pinned);
  } else {
    editorTitle.textContent = "New Note";
    noteForm.reset();
    noteIdInput.value = "";
  }
  noteTitleInput.focus();
}

function closeEditor() {
  editorCard.hidden = true;
  noteForm.reset();
  noteIdInput.value = "";
}

function renderNotes(notes) {
  notesGrid.innerHTML = "";
  emptyState.hidden = notes.length > 0;
  for (const note of notes) {
    const card = document.createElement("article");
    card.className = `note-card${note.is_pinned ? " pinned" : ""}`;

    const header = document.createElement("div");
    header.className = "note-card-header";
    const title = document.createElement("h3");
    title.className = "note-title";
    title.textContent = (note.is_pinned ? "[Pinned] " : "") + note.title;

    const cat = document.createElement("span");
    cat.className = "category-pill";
    cat.textContent = note.category;

    header.append(title, cat);

    const body = document.createElement("p");
    body.className = "note-body";
    body.textContent = note.content;

    const meta = document.createElement("div");
    meta.className = "note-meta";

    const timeEl = document.createElement("span");
    timeEl.textContent = new Date(note.updated_at).toLocaleString();

    const actions = document.createElement("div");
    actions.className = "btn-group";

    const editBtn = document.createElement("button");
    editBtn.type = "button";
    editBtn.className = "btn btn-ghost btn-sm";
    editBtn.textContent = "Edit";
    editBtn.addEventListener("click", () => openEditor(note));

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "btn btn-danger btn-sm";
    delBtn.textContent = "Delete";
    delBtn.addEventListener("click", () => deleteNote(note.id));

    actions.append(editBtn, delBtn);
    meta.append(timeEl, actions);
    card.append(header, body, meta);
    notesGrid.append(card);
  }
}

async function loadNotes() {
  const params = new URLSearchParams();
  if (searchInput.value.trim()) params.set("q", searchInput.value.trim());
  if (categoryFilter.value !== "All") params.set("category", categoryFilter.value);

  try {
    const data = await apiFetch(`/api/notes?${params.toString()}`);
    notesCache = data.notes || [];
    renderNotes(notesCache);
  } catch (err) {
    showToast(err.message);
  }
}

async function deleteNote(id) {
  try {
    await apiFetch(`/api/notes/${id}`, { method: "DELETE" });
    showToast("Note deleted.");
    await loadNotes();
  } catch (err) {
    showToast(err.message);
  }
}

noteForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const id = noteIdInput.value;
  const payload = {
    title: noteTitleInput.value,
    content: noteContentInput.value,
    category: noteCategoryInput.value,
    is_pinned: notePinnedInput.checked,
  };
  try {
    if (id) {
      await apiFetch(`/api/notes/${id}`, { method: "PUT", body: JSON.stringify(payload) });
      showToast("Note updated.");
    } else {
      await apiFetch("/api/notes", { method: "POST", body: JSON.stringify(payload) });
      showToast("Note created.");
    }
    closeEditor();
    await loadNotes();
  } catch (err) {
    showToast(err.message);
  }
});

newNoteBtn.addEventListener("click", () => openEditor());
cancelEditBtn.addEventListener("click", closeEditor);
searchInput.addEventListener("input", loadNotes);
categoryFilter.addEventListener("change", loadNotes);

loadNotes();
