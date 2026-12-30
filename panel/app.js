(() => {
  "use strict";
  const root = document.getElementById("app");
  const el = (tag, cls, text) => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text;
    return node;
  };
  const chip = (text) => el("span", "chip", text);

  function render(data) {
    root.replaceChildren();
    const actions = el("section");
    actions.append(el("h2", null, "Actuar desde el móvil"));
    const links = [
      ["Nueva orden de trabajo", data.links.work_order],
      ["Ver Actions", data.links.actions],
      ["Pull requests", data.links.pull_requests],
      ["Repositorio", data.links.repository],
    ];
    for (const [label, href] of links) {
      const a = el("a", "btn", label);
      a.href = href;
      actions.append(a);
    }
    root.append(actions);

    const projects = el("section");
    projects.append(el("h2", null, "Aplicaciones de ejemplo"));
    if (!data.projects.length) {
      projects.append(el("p", "empty-state", "Sin proyectos todavía."));
    }
    for (const p of data.projects) {
      const card = el("article", "card");
      const avatar = el("span", "avatar", p.initials);
      avatar.style.background = p.icon;
      card.append(avatar, el("h3", null, p.display_name));
      if (p.tagline) card.append(el("p", "muted", p.tagline));
      card.append(chip(p.platform), chip(p.stack));
      if (p.entities.length) card.append(chip("entidades: " + p.entities.join(", ")));
      const a = el("a", null, "Contrato");
      a.href = data.links.repository + "/blob/main/" + p.contract_path;
      card.append(el("p", null), a);
      projects.append(card);
    }
    root.append(projects);

    const adapters = el("section");
    adapters.append(el("h2", null, "Adaptadores"));
    for (const a of data.adapters) {
      const card = el("article", "card");
      card.append(el("h3", null, a.id));
      card.append(chip(a.status), chip(a.platforms.join(" + ")));
      if (a.blockers.length) {
        card.append(el("p", "muted", "Pendiente: " + a.blockers.join("; ")));
      }
      adapters.append(card);
    }
    root.append(adapters);

    const phases = el("section");
    phases.append(el("h2", null, "Fases (ODD)"));
    for (const f of data.phases) {
      const card = el("article", "card");
      card.append(el("h3", null, f.name));
      card.append(chip(f.tasks_done + " hechas"), chip(f.tasks_pending + " pendientes"));
      phases.append(card);
    }
    root.append(phases);
  }

  fetch("panel.json")
    .then((r) => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
    .then(render)
    .catch((error) => {
      root.replaceChildren(el("p", "empty-state error",
        "No se pudo cargar panel.json (" + error.message + "). Reintenta con conexión."));
    });

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("sw.js").catch(() => {});
  }
})();
