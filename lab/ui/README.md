# Lumos App Lab — Panel de seguimiento

Interfaz móvil de consulta para revisar los proyectos y la actividad persistidos por Lumos App Lab. La conversación, las instrucciones y las decisiones se realizan con el asistente conversacional autorizado; esta interfaz no implementa ni duplica un chat.

## Ejecución local

Requiere Python 3.10 o posterior. No necesita paquetes de terceros.

    python3 lab/ui/serve.py

Abre http://127.0.0.1:8766/ en un navegador. El puerto se puede cambiar con --port.

La base SQLite se crea por defecto en:
- `~/.local/share/lumos-app-lab/projects.sqlite3`
- Usa `LUMOS_PROJECT_DB` para indicar otra ruta.

## Incluye

- Panel de proyectos con búsqueda, filtros por estado y resumen de cada proyecto.
- Actividad con filtros y detalles expandibles de eventos y evidencias.
- Diseño adaptable oscuro navy con acentos violeta y azul.
- API local respaldada por el registro SQLite.
- Sin chat local, proveedor de IA, API key ni almacenamiento de borradores conversacionales.

## API del registro

- `GET /api/projects` — listar proyectos persistidos.
- `POST /api/projects/register` — validar un contrato, resolver el adaptador y registrar el proyecto.
- `POST /api/projects` — crear un registro de proyecto desde una integración autorizada.
- `GET /api/projects/{project_id}` — recuperar estado, eventos y evidencias.
- `PATCH /api/projects/{project_id}` — actualizar campos con revisión esperada.
- `POST /api/projects/{project_id}/events` — registrar un evento.
- `POST /api/projects/{project_id}/evidence` — registrar evidencia de pruebas, compilación, artefactos o dispositivo.
- `GET /api/activity` — agregar eventos y evidencias.
- `GET /healthz` — estado del servicio.

El servidor solo acepta binding loopback y encabezados Host loopback. La API no está autenticada para acceso remoto y no debe exponerse a una LAN ni a Internet. Los campos similares a credenciales se rechazan en el registro de proyectos.

## Límite de integración actual

Este panel consulta el registro SQLite local. No se publica automáticamente dentro del asistente, no se sincroniza directamente con GitHub y no está desplegado en una URL pública. La conversación con el asistente y la operación del repositorio siguen siendo el canal de trabajo; la publicación o sincronización de este panel requiere una integración separada y explícita.
