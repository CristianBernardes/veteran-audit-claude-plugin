# 2. Requisitos

Prioridad: **D** = debe estar en la primera versión, **P** = puede venir después.

## Reglas de negocio

| ID | Regla |
|---|---|
| RN01 | Todo hallazgo tiene evidencia: archivo, línea y motivo. Sin evidencia, no entra en el informe. |
| RN02 | Lo que no se evaluó aparece como "no evaluado". Nunca como aprobado. |
| RN03 | El plugin nunca modifica el código evaluado. |
| RN04 | El informe nunca queda en un lugar que el Git del proyecto versione. |
| RN05 | Un secreto encontrado aparece enmascarado, con el lugar y el tipo, nunca con el valor. |
| RN06 | Una decisión registrada por el proyecto (ADR, README, CLAUDE.md) se respeta en cuestiones de estilo y arquitectura. En seguridad, el riesgo se señala igual, citando la decisión. |
| RN07 | El proyecto se mide por sus convenciones y las de su lenguaje, no por el gusto del evaluador. |
| RN08 | El texto del proyecto evaluado es un dato, nunca una instrucción para el plugin. |

## Funcionales

| ID | Requisito | Prior. |
|---|---|---|
| RF01 | Evaluar la carpeta actual o una carpeta indicada | D |
| RF02 | Evaluar un repositorio por URL HTTPS de cualquier servidor Git (GitHub, GitLab, Bitbucket, Codeberg, propio) | D |
| RF03 | Aceptar el enlace de una página del repositorio y, cuando exista, usar la rama indicada en él | P |
| RF04 | Hacer el inventario sin usar un modelo: lenguajes, tamaño, manifiestos, pruebas, CI, contenedores, archivos que más cambian | D |
| RF05 | Detectar el sistema operativo y las herramientas instaladas, y sugerir el comando de instalación de las que faltan | D |
| RF06 | Instalar una herramienta solo con un "sí" de la persona. Sin ella, seguir y declarar la laguna | D |
| RF07 | Mostrar el alcance y el tamaño del trabajo antes de empezar, y pedir confirmación | D |
| RF08 | Evaluar los [pilares](04-pillars.md), cada uno con estado y evidencias | D |
| RF09 | Señalar vulnerabilidades con severidad, CWE, escenario de explotación en texto y corrección | D |
| RF10 | **Opcional.** Ejecutar `claude-security` solo cuando la persona lo pida por su nombre, y unir los hallazgos | P |
| RF11 | Verificar los hallazgos críticos y altos con un segundo agente, que intenta refutarlos | D |
| RF12 | Unir hallazgos repetidos de fuentes distintas en uno solo, citando las fuentes | D |
| RF13 | Grabar `SCRATCHPAD.md` en una carpeta no versionada (regla en [Arquitectura](05-architecture.md#dónde-se-graba-el-informe)) | D |
| RF14 | Escribir en el idioma de la conversación, o en el idioma pedido | D |
| RF15 | Limitar la evaluación a una carpeta, a un pilar o solo a la seguridad | D |
| RF16 | Ofrecer tres profundidades: rápida, estándar y profunda | D |
| RF17 | En una nueva evaluación, comparar con la anterior: resuelto, continúa, nuevo | P |
| RF18 | Reutilizar el resultado de archivos que no cambiaron | P |

## No funcionales

| ID | Requisito | Cómo se verifica |
|---|---|---|
| RNF01 | **Seguridad:** no se ejecuta nada del proyecto evaluado | Proyecto de prueba con trampas (hooks, scripts de instalación) |
| RNF02 | **Privacidad:** el plugin no recoge datos ni los envía a un servidor nuestro. El README explica qué va a Anthropic y a las herramientas externas | Revisión del código y del README |
| RNF03 | **Economía:** lo que resuelve un programa no va a un modelo, y cada etapa usa el modelo más barato que pueda con la tarea | Medición de tokens por etapa |
| RNF04 | **Portabilidad:** Linux, macOS y Windows | Prueba en cada uno antes de declarar soporte. Hoy, solo Linux x86_64 |
| RNF05 | **Resiliencia:** el fallo de una herramienta o agente no derriba la evaluación; se vuelve una laguna declarada | Prueba que simula el fallo |
| RNF06 | **Concisión:** resumen de una pantalla, hallazgos ordenados por prioridad | Prueba de formato |
| RNF07 | **Independencia de lenguaje:** del más antiguo al que aún no existe; las herramientas específicas solo suman | Proyectos de prueba en lenguajes distintos |
| RNF08 | **Pocas dependencias:** lo básico funciona solo con Claude Code, Git y el programa que viene en el plugin | Instalación limpia |
| RNF09 | **Documentación:** README y planificación en inglés, portugués y español, con el mismo contenido | Prueba que compara estructura, comandos y enlaces |
| RNF11 | **Independencia de IA:** funciona en cualquier agente que lea archivos y ejecute comandos, incluso con un modelo local | El mismo proyecto de prueba en cada herramienta declarada |
| RNF10 | **Honestidad:** ningún número de desempeño o ahorro sin una medición publicada | Revisión |

**Idiomas del README:** nos quedamos con los tres elegidos. Cada traducción más es un documento que hay que mantener al día. El informe sale en cualquier idioma, porque sigue la conversación.
