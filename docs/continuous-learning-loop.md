# Ciclo de aprendizaje continuo

## Propósito

Lumos App Lab no sólo debe producir aplicaciones: debe mejorar con cada ciclo de creación, modificación, recuperación y prueba. Una aplicación de prueba es un instrumento para evaluar el laboratorio, no una razón para acoplar el laboratorio a esa aplicación.

Esta política se aplica a **todas las aplicaciones presentes y futuras**, independientemente de su plataforma o tecnología.

## Regla operativa

Ante cada error, fallo de prueba, comportamiento inesperado o limitación observada:

1. **Registrar el síntoma:** qué se esperaba, qué ocurrió, entorno, commit, comando/workflow y evidencia reproducible.
2. **Aislar el fallo:** reproducirlo y localizar el primer punto donde el comportamiento diverge.
3. **Determinar la causa raíz:** distinguir causa demostrada de hipótesis pendientes.
4. **Clasificar la capa responsable:** especificación/contrato, motor/generador, plantilla, adaptador, aplicación generada, harness/pruebas, workflow/infraestructura, documentación o entorno externo.
5. **Generalizar el aprendizaje:** formular qué principio o condición podría afectar a otras aplicaciones, plataformas o futuras iteraciones.
6. **Elegir la corrección en la capa adecuada:** corregir el componente común cuando exista una deficiencia reutilizable; corregir sólo el fixture o caso de prueba cuando el problema pertenezca exclusivamente a éste. No introducir abstracciones ni cambios generales sin evidencia.
7. **Añadir una regresión proporcional:** una prueba automatizada, validación de contrato, fixture, comprobación del workflow o procedimiento reproducible que detecte la recurrencia.
8. **Documentar el resultado:** registrar el aprendizaje, el componente modificado (o la razón para no modificar uno común), la prueba y sus resultados.
9. **Verificar y cerrar:** ejecutar las pruebas pertinentes y comprobar que la corrección no rompe contratos o flujos relacionados.

## Criterio de cierre

Una incidencia no está cerrada sólo porque el caso original vuelva a funcionar. Debe quedar explícito:

- causa raíz confirmada, o incertidumbre residual declarada;
- capa responsable;
- aprendizaje generalizable;
- cambio incorporado y ubicación, o justificación de por qué no corresponde un cambio común;
- prueba de regresión y evidencia de ejecución.

Si falta alguno de estos elementos, la incidencia permanece abierta o marcada como diagnóstico parcial.

## Registro mínimo por incidencia

Usar esta ficha en PR, issue o registro de aprendizaje:

| Campo | Contenido |
|---|---|
| Síntoma y resultado esperado | Descripción concreta |
| Evidencia | Logs, reporte, captura, commit, workflow y entorno |
| Causa raíz | Hecho demostrado; separar hipótesis |
| Capa responsable | Componente donde nace el fallo |
| Lección generalizable | Qué debemos hacer distinto en otros proyectos |
| Corrección | Cambio y archivos/componentes afectados |
| Regresión | Prueba que detecta la recurrencia |
| Verificación | Comandos, runs y resultados |
| Estado | Abierta, diagnóstico parcial o cerrada |

## Integración en ODD

- **Explore:** inspeccionar arquitectura, contratos, dependencias y antecedentes de fallos. Usar Graphify en cambios estructurales cuando esté disponible.
- **Resolver incertidumbres / Dimensionar:** determinar alcance, riesgo y si la lección es específica o reutilizable.
- **Implementar (RED/GREEN/REFACTOR):** escribir primero la regresión cuando sea viable; corregir la capa responsable y refactorizar sólo con justificación.
- **Verificar:** ejecutar la regresión y las pruebas relacionadas en el entorno adecuado.
- **Cerrar:** documentar la evidencia y actualizar este registro o la documentación del componente.

El aprendizaje obtenido al probar una aplicación debe retroalimentar el laboratorio y quedar disponible para las siguientes aplicaciones. No se debe asumir que una corrección es universal: su alcance debe estar respaldado por evidencia.

## Métricas cualitativas

En revisiones periódicas, comprobar:
- si los fallos recurrentes disminuyen;
- si las pruebas detectan antes los defectos;
- si los contratos y plantillas expresan mejor las expectativas;
- si los adaptadores aíslan correctamente diferencias de plataforma;
- si las aplicaciones nuevas heredan las mejoras sin copiar parches específicos.

La prioridad no es maximizar el número de cambios comunes, sino convertir evidencia real en mejoras reutilizables y verificables.
