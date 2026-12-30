# Panel de la fábrica (Fase 6B)

Web estática ligera e instalable (PWA) para ver la fábrica desde el móvil:
proyectos de ejemplo con su identidad, adaptadores y bloqueos, fases ODD y
enlaces para actuar en GitHub (orden de trabajo, Actions, PRs).

- **Dónde se ve:** GitHub Pages del repo,
  `https://arduinglaber.github.io/lumos-app-lab/`, una vez aprobado el push
  y activado Pages (Settings → Pages → GitHub Actions). Añadible a la
  pantalla de inicio del teléfono.
- **Datos:** `panel.json` lo genera `lab/engine/generate_panel.py` solo
  desde estado público del repo (ejemplos, registro, `odd/tasks/`). El repo
  es público y Pages también: nada de tokens, secretos ni datos privados.
  Actuar enlaza a GitHub; el panel no guarda credenciales.
- **Conexión pésima:** ~56 KB en total, service worker con shell en caché
  y `panel.json` network-first con fallback a la última copia.
- **Regenerar en local:** `python3 lab/engine/generate_panel.py`.
  El workflow `.github/workflows/panel-pages.yml` lo regenera y despliega
  en cada push a `main` que toque el panel o sus fuentes.
