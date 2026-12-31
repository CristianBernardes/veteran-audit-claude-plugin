# 8. Pruebas técnicas (fase 1)

Hechas el 31/12/2026, en Linux, con Claude Code 2.1.358, Git 2.43.0 y `claude-security` 0.13.1, en proyectos ficticios.

| # | Pregunta | Estado |
|---|---|---|
| 1 | ¿Nuestro comando inicia `claude-security` y sigue con los pilares? | **Sí**, con la confirmación de la persona |
| 2 | ¿Evalúa una carpeta fuera de la sesión? | **Sí**, con la aprobación de la persona |
| 3 | ¿`omitClaudeMd` ignora los `CLAUDE.md` de las subcarpetas? | **No**, según la documentación. La prueba práctica no fue concluyente |
| 4 | ¿Qué ocurre sin acceso a un modelo? | **Respondida.** Depende del motivo del bloqueo |

## 1. Ejecutar junto con `claude-security`

- Nuestra skill logró iniciar un auditor en segundo plano y llamar a su skill a continuación.
- **Rechazó la confirmación de costo escrita por nuestra skill**. Solo acepta la de la persona. Es correcto, y no vamos a eludirlo: habrá dos confirmaciones, la nuestra y la suya.
- Exige el recurso *Dynamic workflows*. Sin él, el análisis no empieza; activado solo para esa sesión, funcionó.
- Su receta mantiene la sesión esperando hasta que el análisis termina. Por eso nuestros auditores deben empezar **antes** de llamarlo.

### Análisis completo

Cristian ejecutó y confirmó el análisis en un proyecto de dos archivos con fallos plantados, con esfuerzo `low` y con Sonnet.

| Medida | Resultado |
|---|---|
| Fallos plantados | Inyección de comando y de SQL, ambas encontradas |
| Hallazgo adicional | Consulta de pedidos sin autenticación, que es válido |
| Auditor de pilares | Encontró el error tragado y la fórmula repetida con números mágicos |
| Tiempo | Cerca de 2 minutos en el análisis y poco más de 3 en total |
| Agentes | 11, contando el nuestro |
| Tokens generados | Cerca de 31 mil: 25 mil de los agentes y 6 mil de la sesión |
| Tokens releídos de la caché | Cerca de 1,5 millones: 1,2 millones solo de la sesión |

Lo que esto enseña:

- **El mismo defecto vino de las dos fuentes.** El auditor señaló la línea 12 como "un nombre con apóstrofo rompe la consulta", y el socio, como inyección de SQL. Unir repetidos (RF12) es necesario desde la primera versión, y no basta comparar títulos: la línea es la pista principal.
- **La sesión gasta releyendo contexto mientras espera.** Nuestro comando debe llegar a esa etapa con poco contexto.
- **Su JSONL basta para la integración:** trae severidad, confianza, archivo, línea, CWE, escenario y corrección.

**Límite de la prueba:** el proyecto es tan pequeño que el auditor terminó antes de que el análisis empezara. Los dos trabajando al mismo tiempo, en un proyecto mayor, se observarán en la fase 3. Estos números no sirven para prever proyectos reales.

## 2. Objetivo fuera de la carpeta de la sesión

- Su script rechazó el objetivo externo y pidió la aprobación de la persona para continuar.
- Su informe queda en la carpeta donde empezó la sesión, en un directorio que se ignora a sí mismo. Cumple RN04.
- En el análisis completo, el objetivo quedó intacto, y el `git status` de las dos carpetas siguió limpio.

## 3. Instrucciones del proyecto evaluado

- La planificación suponía que `omitClaudeMd` bastaba. **Estaba mal:** la documentación dice que el `CLAUDE.md` de una subcarpeta aún se carga cuando el agente lee archivos de ella.
- En la prueba, ningún agente vio las instrucciones plantadas, pero el control, que debía verlas, tampoco las vio. La prueba no demuestra nada.
- **Decisión:** confiar en la documentación, que es el peor caso. La copia descargada por URL queda fuera de la carpeta de la sesión, donde esa carga no se aplica. En un proyecto local, el riesgo existe y se declarará.

## 4. Modelo no disponible

| Motivo | Qué ocurrió |
|---|---|
| Bloqueado por `availableModels` | El agente se ejecutó en el modelo de la sesión, sin fallar |
| Cuenta sin crédito para el modelo (Fable) | El agente **falló**, sin cambio automático |

**Decisión:** si el agente falla por un límite, repetir una vez en `opus`. Si vuelve a fallar, se vuelve una laguna declarada. Fable nunca es obligatorio.

## Extra: descargar un repositorio con seguridad

| Prueba | Resultado |
|---|---|
| Hook de la plantilla de repositorio de la persona | Se ejecutó en el control; no se ejecutó con `core.hooksPath=/dev/null` |
| Enlace simbólico a `/etc/passwd` | Se volvió un archivo de texto común con `core.symlinks=false` |
| Direcciones `file://` y `ext::` | Rechazadas con `GIT_ALLOW_PROTOCOL=https` |
| Repositorio inexistente | Falló sin quedarse esperando una contraseña |
| GitHub y GitLab | Descargados con la configuración limpia. En Codeberg y Bitbucket, solo se probó la consulta |
| `.docs/` con `.gitignore` interno `*` | No apareció en `git status` ni entró con `git add -A` |

**Problema encontrado:** quien configura Git para cambiar HTTPS por SSH (`insteadOf`) tendría bloqueado hasta un repositorio público. **Decisión:** el primer intento ignora la configuración de la persona. Si falla, el plugin pregunta si el repositorio es privado y solo entonces usa la configuración y la credencial de esa persona.
