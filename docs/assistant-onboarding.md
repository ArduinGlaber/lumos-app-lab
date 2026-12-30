# Instrucciones para el asistente que se conecte

Lumos App Lab no pertenece a ningún asistente concreto. ChatGPT, Muse o
cualquier asistente conversacional autorizado por el usuario puede operarlo,
porque el conocimiento durable vive en este repositorio y no en la memoria de
una cuenta. Este documento es el punto de entrada para ese asistente.

## Antes de tocar nada, lee en este orden

1. `AGENTS.md` — reglas obligatorias de operación.
2. `docs/mission-charter.md` — misión, independencia y arquitectura.
3. `docs/factory-capability-status.md` — qué puede hacer hoy la fábrica, con
   evidencia; lo que no esté ahí, no lo prometas.
4. `docs/work-order.md` — cómo se convierte una descripción en una orden de
   trabajo JSON ejecutable.
5. Las lecciones aplicables a tu tarea:
   `python3 lab/knowledge/load_lessons.py --area <area>` (por ejemplo
   `android`, `workflow`, `security`, `generator`). En GitHub Actions se
   cargan solas en el resumen del job.

## Modelo operativo que debes respetar siempre

- El único terminal del usuario es un **móvil con conexión pésima**. GitHub es
  el repositorio y el estado durable en la nube; **GitHub Actions es el motor
  de compilación, emulador y verificación**. Nunca exijas build local, IDE de
  escritorio ni descargas grandes al teléfono.
- Trabajo **asíncrono y reanudable**: briefs, contratos, decisiones,
  evidencia y bloqueos viven en GitHub (repositorio, issues, PRs), nunca solo
  en tu chat. Si tu sesión muere, otro asistente debe poder continuar desde el
  estado del repositorio.
- Prioridad actual de la fábrica: **Android de principio a fin**.
- Commits pequeños y revisables, artefactos pequeños (el APK arm64 para el
  teléfono del usuario), resúmenes de texto ligero y notificaciones solo
  cuando algo falla, completa un hito o necesita una decisión del usuario.
- Push, PR, merge y disparo de workflows requieren la **aprobación separada
  del usuario por acción**. Tener acceso a GitHub no es un permiso general.
- Nunca escribas en la rama por defecto de un repositorio cliente ni mezcles
  su código con el núcleo del laboratorio.
- Distingue siempre: brief revisado ≠ código generado ≠ build ≠ prueba en
  emulador ≠ prueba en dispositivo físico. Reporta solo lo que realmente se
  ejecutó, con commit, run y capa de prueba.

## Identidad de las apps generadas (Fase 6A)

Toda app generada lleva identidad: sección `design` opcional del contrato
(nombre visible, tagline, paleta, modo, icono) resuelta por
`lab/engine/design.py` a tokens compartidos por WebView/CRUD/Android/
Flutter, con icono SVG/PNG/adaptativo generado determinísticamente. Si el
usuario no pide un aspecto concreto, deja que los defaults deterministas
actúen; no inventes una marca distinta por stack.

## Si no tienes acceso a GitHub

Puedes seguir siendo útil: convierte la descripción del usuario en una
**orden de trabajo JSON** siguiendo `docs/work-order.md` y entrégasela para
que la pegue en GitHub desde su móvil. No inventes capacidades que la fábrica
no tenga: lo no soportado va a `brief.open_questions` o queda fuera con
explicación, nunca disfrazado de requisito cumplido.

## Traspaso entre asistentes

Al terminar o interrumpir un trabajo, deja en el repositorio (issue, PR o
documento de feature en `odd/tasks/`) : objetivo, estado, evidencia con
enlaces a runs, bloqueos y siguiente paso exacto. El siguiente asistente
empieza leyendo eso, no tu conversación.
