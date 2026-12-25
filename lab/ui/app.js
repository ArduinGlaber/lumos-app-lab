(() => {
"use strict";
const $ = (selector, root=document) => root.querySelector(selector);
const $$ = (selector, root=document) => [...root.querySelectorAll(selector)];
let activeProject = null;
const projects = Object.create(null);

function addText(parent, tag, text, className) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.textContent = text ?? "";
  parent.append(node);
  return node;
}
function notify(message) {
  const node = $("#toast");
  node.textContent = message;
  node.classList.add("visible");
  window.setTimeout(() => node.classList.remove("visible"), 3000);
}
function navigate(name) {
  if (!["projects", "activity"].includes(name)) return;
  $$("[data-screen]").forEach(section => {
    const selected = section.dataset.screen === name;
    section.hidden = !selected;
    section.classList.toggle("active", selected);
  });
  $$("[data-nav]").forEach(button => {
    const selected = button.dataset.nav === name;
    button.classList.toggle("selected", selected);
    if (selected) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  });
  history.replaceState(null, "", "#" + name);
}
function statusInfo(status) {
  const values = {
    planning: ["Planificación", "active"], active: ["En desarrollo", "active"],
    blocked: ["Bloqueado", "review"], paused: ["Pausado", "review"],
    completed: ["Terminado", "done"], archived: ["Archivado", "done"]
  };
  return values[status] || [status || "Sin estado", "review"];
}
function formatDate(value) {
  if (!value) return "Sin fecha";
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? "Sin fecha"
    : date.toLocaleDateString("es", {day:"numeric", month:"short", year:"numeric"});
}
function renderProjects(rows) {
  Object.keys(projects).forEach(key => delete projects[key]);
  const list = $("#project-list");
  list.replaceChildren();
  rows.forEach(item => {
    const id = item.project_id;
    const [label, state] = statusInfo(item.status);
    const current = item.current_task || "No hay una tarea actual registrada.";
    const next = item.next_action || "Definir el siguiente paso.";
    const decisions = [
      ...(item.approvals || []).map(value => "Aprobación: " + JSON.stringify(value)),
      ...(item.known_failures || []).map(value => "Incidencia conocida: " + JSON.stringify(value))
    ];
    projects[id] = {
      title: item.name,
      description: item.repository ? "Repositorio: " + item.repository : "Proyecto registrado en Lumos App Lab.",
      status: label, current, next, decisions,
      limits: "Registro persistente local · revisión " + item.revision
    };
    const card = addText(list, "article", "", "panel project-card");
    card.dataset.projectCard = "";
    card.dataset.state = state;
    card.dataset.search = [item.name, item.repository, item.adapter_id, current, next]
      .filter(Boolean).join(" ").toLocaleLowerCase("es");
    const top = addText(card, "div", "", "project-top");
    addText(top, "span", "▤", "app-icon");
    const badge = addText(top, "span", label, "status");
    badge.prepend(document.createElement("i"));
    addText(card, "p", (item.adapter_id || "PROYECTO").toUpperCase() + " · " + (item.branch || "SIN RAMA"), "eyebrow");
    addText(card, "h3", item.name);
    addText(card, "p", projects[id].description, "description");
    const currentBox = addText(card, "div", "", "current");
    addText(currentBox, "small", "PUNTO ACTUAL");
    addText(currentBox, "p", current);
    const nextLine = addText(card, "p", "", "next");
    addText(nextLine, "b", "↗ Siguiente:");
    nextLine.append(document.createTextNode(" " + next));
    const foot = addText(card, "div", "", "card-foot");
    addText(foot, "span", "Actualizado: " + formatDate(item.updated_at));
    const summary = addText(foot, "button", "Ver resumen →", "link-button");
    summary.dataset.action = "summary";
    summary.dataset.project = id;
    list.append(card);
  });
  filterProjects();
}
function renderActivity(items) {
  const list = $("#activity-list");
  list.replaceChildren();
  if (!items.length) {
    addText(list, "p", "Aún no hay actividad registrada en SQLite local.", "empty");
    $("#activity-note").textContent = "Sin actividad registrada.";
    return;
  }
  items.forEach(item => {
    const isEvidence = Object.prototype.hasOwnProperty.call(item, "evidence_id");
    const kind = isEvidence
      ? (["test", "device"].includes(item.kind) ? "test" : "change")
      : (/lesson|learning/i.test(item.event_type || "") ? "lesson" : /test|build/i.test(item.event_type || "") ? "test" : "change");
    const label = isEvidence ? item.kind + " · " + item.status : (item.event_type || "Actividad");
    const detail = isEvidence
      ? JSON.stringify({source_commit:item.source_commit, environment:item.environment, toolchain:item.toolchain, report_uri:item.report_uri, artifact_sha256:item.artifact_sha256, details:item.details}, null, 2)
      : JSON.stringify(item.payload || {}, null, 2);
    const card = addText(list, "article", "", "activity");
    card.dataset.activityItem = "";
    card.dataset.kind = kind;
    addText(card, "span", kind === "test" ? "✓" : kind === "lesson" ? "✦" : "↗",
      "marker " + (kind === "test" ? "success" : kind === "lesson" ? "cyan" : "violet"));
    const body = addText(card, "div", "", "activity-body");
    const meta = addText(body, "div", "", "activity-meta");
    addText(meta, "b", item.project_name || "Proyecto");
    addText(meta, "time", formatDate(item.occurred_at || item.created_at));
    addText(body, "h3", label);
    addText(body, "p", isEvidence
      ? "Evidencia registrada: " + item.status
      : ((item.payload || {}).finding || (item.payload || {}).summary || "Se registró un evento en el historial del proyecto."));
    const details = addText(body, "details");
    addText(details, "summary", "Ver detalles y evidencia");
    addText(details, "div", detail, "detail");
  });
  $("#activity-note").textContent = "Historial cargado desde el registro local.";
}
async function loadWorkspaceData() {
  try {
    const health = await fetch("/healthz", {headers:{Accept:"application/json"}});
    if (!health.ok) throw new Error("Health check failed");
    const [projectResponse, activityResponse] = await Promise.all([
      fetch("/api/projects", {headers:{Accept:"application/json"}}),
      fetch("/api/activity", {headers:{Accept:"application/json"}})
    ]);
    if (!projectResponse.ok || !activityResponse.ok) throw new Error("Workspace API unavailable");
    const projectRows = await projectResponse.json();
    const activityRows = await activityResponse.json();
    if (!Array.isArray(projectRows) || !Array.isArray(activityRows)) throw new Error("Invalid workspace response");
    $("#connection-label").textContent = "Registro local conectado";
    $(".connection i").style.background = "var(--green)";
    $("#notice-copy").textContent = "Proyectos y actividad cargados desde el registro persistente de Lumos App Lab.";
    renderProjects(projectRows);
    renderActivity(activityRows);
  } catch (_) {
    $("#connection-label").textContent = "Registro no disponible";
    $(".connection i").style.background = "#e8b95c";
    $("#notice-copy").textContent = "No se pudo acceder al registro local. No se muestran datos de ejemplo.";
    renderProjects([]);
    renderActivity([]);
  }
}
function summary(id) {
  const item = projects[id];
  if (!item) return;
  activeProject = id;
  $("#dialog-title").textContent = item.title;
  const root = $("#dialog-content");
  root.replaceChildren();
  const add = (tag, text) => addText(root, tag, text);
  add("p", item.description);
  add("p", "Estado: " + item.status);
  add("h3", "Punto actual");
  add("p", item.current);
  add("h3", "Siguiente paso");
  add("p", item.next);
  add("h3", "Decisiones e incidencias registradas");
  const list = add("ul", "");
  item.decisions.forEach(text => addText(list, "li", text));
  add("h3", "Alcance de esta vista");
  add("p", item.limits);
  $("#summary-dialog").showModal();
}
function filterProjects() {
  const filter = $("[data-project-filter].selected")?.dataset.projectFilter || "all";
  const query = $("#project-search").value.trim().toLocaleLowerCase("es");
  let count = 0;
  $("[data-project-card]").forEach(card => {
    const state = filter === "all" ||
      (filter === "active" && card.dataset.state === "active") ||
      (filter === "review" && card.dataset.state === "review") ||
      (filter === "done" && card.dataset.state === "done");
    const matches = ((card.dataset.search || "") + " " + card.textContent).toLocaleLowerCase("es").includes(query);
    card.hidden = !(state && matches);
    if (state && matches) count++;
  });
  $("#project-count").textContent = count + (count === 1 ? " proyecto" : " proyectos");
  $("#projects-empty").hidden = count !== 0;
}
function filterActivity(kind) {
  let count = 0;
  $$("[data-activity-item]").forEach(item => {
    const visible = kind === "all" || item.dataset.kind === kind;
    item.hidden = !visible;
    if (visible) count++;
  });
  if (!count) notify("No hay actividades para este filtro.");
}
$$("[data-nav]").forEach(button => button.addEventListener("click", () => navigate(button.dataset.nav)));
$("#project-search").addEventListener("input", filterProjects);
$$("[data-project-filter]").forEach(button => button.addEventListener("click", () => {
  $$("[data-project-filter]").forEach(other => {
    const selected = other === button;
    other.classList.toggle("selected", selected);
    other.setAttribute("aria-pressed", String(selected));
  });
  filterProjects();
}));
$$("[data-activity-filter]").forEach(button => button.addEventListener("click", () => {
  $$("[data-activity-filter]").forEach(other => {
    const selected = other === button;
    other.classList.toggle("selected", selected);
    other.setAttribute("aria-pressed", String(selected));
  });
  filterActivity(button.dataset.activityFilter);
}));
document.addEventListener("click", event => {
  const button = event.target.closest("[data-action]");
  if (button?.dataset.action === "summary") summary(button.dataset.project);
});
$("#close-dialog").addEventListener("click", () => $("#summary-dialog").close());
$("#summary-dialog").addEventListener("click", event => {
  if (event.target === $("#summary-dialog")) $("#summary-dialog").close();
});
const initial = location.hash.slice(1);
navigate(initial === "activity" ? "activity" : "projects");
void loadWorkspaceData();
})();