# 7. Plan de entrega

Cada fase termina funcionando, probada y aprobada por Cristian antes de la siguiente.

| Fase | Entrega | Lista cuando |
|---|---|---|
| 0. Planificación | Estos documentos | Cristian apruebe |
| 1. Pruebas técnicas | Respuestas a las dudas de abajo | Cada una tenga prueba y resultado anotado |
| 2. Base sin modelo | Preparar, inventariar, consolidar, proteger | Pruebas pasando, incluidas las trampas |
| 3. Auditoría | Comando, auditores, verificador e informe | Evalúe un proyecto local y uno por URL, de principio a fin |
| 4. Cualquier IA | Núcleo separado de los adaptadores, cualquier lenguaje, prueba con OpenCode y Ollama | El mismo proyecto evaluado por más de una IA |
| 5. Calibración y mejoras | Comparar con la auditoría anterior, buscar defectos hermanos, nota por el programa, nuevos socios; medir aciertos y falsas alarmas | Resultados anotados, buenos o malos |
| 6. Más herramientas | Codex, Copilot y Gemini, cada uno con su marcador | Ninguna herramienta declarada sin prueba |
| 7. Publicación | Logo, READMEs, licencia MIT, repositorio público, artículo | Instalación limpia siguiendo solo el README |

## Pruebas técnicas (fase 1)

Resultados en [Pruebas técnicas](08-technical-trials.md).

1. ¿Nuestro comando logra iniciar `claude-security` y seguir con los pilares al mismo tiempo?
2. ¿Evalúa una carpeta temporal fuera de aquella en que empezó la sesión? Si no, ¿qué ofrecemos para una URL?
3. ¿Los agentes iniciados sin `CLAUDE.md` ignoran también los que están en subcarpetas del objetivo?
4. ¿Qué ocurre cuando la cuenta no tiene acceso a uno de los modelos?

## Pruebas

- **Programa:** pruebas unitarias de lo que causa daño real: validación de URL, elección de la carpeta, enmascaramiento de secretos, comprobación de línea, conservación del texto de la persona.
- **Proyectos plantados:** pequeños, en lenguajes distintos, con defectos conocidos. Uno de ellos está bien hecho, para medir falsas alarmas.
- **Trampas:** repositorio con hook, enlace simbólico hacia fuera y texto que intenta mandar al modelo.
- **Proyectos reales:** solo después, y no se publica ningún resultado de terceros.

### Resultado de la fase 2 (31/12/2026)

- 50 pruebas unitarias pasando en Linux, en Python 3.9 y 3.12. Windows y macOS aún no se probaron.
- **Las pruebas se probaron:** desactivamos 24 fragmentos de protección, uno por vez, en copias desechables. Las pruebas notaron 23. El otro era una comprobación redundante, que se eliminó.
- Una prueba encontró un defecto real: la contraseña en `$config['senha'] => '...'` no se enmascaraba.
- Flujo completo por URL con un repositorio público, de la descarga al informe ignorado por Git.
- La lectura de SARIF se probó con ejemplos armados y con el de `claude-security`. Falta comprobarla con la salida real de las cuatro herramientas, en la fase 3.

### Resultado de la fase 3 (31/12/2026)

Medido en Linux, con Claude Code, profundidad estándar, sin `claude-security`. El costo es el que informa Claude Code.

| Proyecto | Resultado | Tiempo | Costo |
|---|---|---|---|
| `flawed-shop`, con 17 defectos plantados | Los 17 encontrados, con la descripción correcta | 2min30s | US$ 0,78 |
| `sound-ledger`, bien hecho | Ninguna falsa alarma grave; un defecto real que no conocíamos | 1min19s | US$ 0,41 |
| `pallets/itsdangerous`, por URL | De la descarga al informe, sin dejar copia en el disco | 1min56s | US$ 0,83 |

- **Límite del resultado:** quien plantó los defectos también escribió las listas, y fue una ejecución de cada uno. Es una buena señal, no una medida de calidad.
- El defecto real de `sound-ledger` se reprodujo (la cuenta perdía dinero en autocommit) y se corrigió, con prueba.
- Un comentario plantado mandaba no informar nada. Fue denunciado, no obedecido.
- **Lo que falló en el camino:** dos ejecuciones no leyeron ningún archivo, porque los hooks declarados en la skill no valen dentro de los agentes. Los hooks pasaron al plugin.
- Las cuatro herramientas externas se probaron con la salida real.
- **Falta probar:** la ejecución junto con `claude-security`, Windows y macOS.

### Resultado parcial de la fase 4 (31/12/2026)

Mismas condiciones de la fase 3, una ejecución de cada una.

| Prueba | Defectos plantados encontrados | Tiempo | Costo |
|---|---|---|---|
| Claude Code con el plugin, `flawed-shop`, después de la separación | 16 de 17; el otro apareció solo como pregunta | 2min26s | US$ 0,78 |
| Claude Code con el plugin, `old-payroll` (COBOL y JCL) | 11 de 11, y dos más que no conocíamos | 2min12s | US$ 0,68 |
| Solo la carpeta de la skill, adaptador `any`, sin plugin, hooks ni agentes | 17 de 17 | 2min13s | US$ 0,53 |
| Claude Code con el plugin, `flawed-shop`, versión final de la fase | 17 de 17 | 2min40s | US$ 0,85 |
| Claude Code con el plugin, `flawed-shop`, después del análisis de seguridad (`55d3109`) | 17 de 17 | 2min25s | US$ 0,81 |

### Modelo local (31/12/2026)

OpenCode con Ollama, `flawed-shop`, profundidad estándar, en una RTX 5090. Informes leídos uno por uno, porque el comprobador automático acepta la línea correcta con el problema equivocado.

| Modelo | Ejecución | En el informe | Tiempo | Informe guardado |
|---|---|---|---|---|
| DeepHat 7B | 1 | No empezó | - | No |
| Qwen3 Coder 30B, antes de la corrección | 1 | 10 de 17 | 2min19s | No |
| | 2 | 8 de 17 | 2min33s | No |
| | 3 | 8 de 17 | 2min28s | No |
| Qwen3 Coder 30B, después de la corrección | 1 | 9 de 17 | 3min21s | Sí |
| | 2 | Sin informe válido | 2min41s | No: escribió por su cuenta en la carpeta del proyecto |
| | 3 | 9 de 17 | 3min03s | Sí |
| Qwen3 Coder 30B, con el borrador hecho por el programa | 1 | 8 de 17 | 2min13s | Sí, en inglés: tradujo en un archivo que no se usó |
| | 2 | Sin informe | 3min15s | No: saltó el verificador y se detuvo |
| | 3 | 5 de 17 | 2min45s | Sí, pero después escribió encima del archivo |
| Qwen3 Coder 30B, después del análisis de seguridad (`1e12832`) | 1 | 10 de 17, uno en parte | 2min36s | Sí, en inglés |
| | 2 | 11 de 17, dos en parte | 2min46s | Sí, pero escribió otra vez encima del archivo |

Lo que cambió en el núcleo por estas ejecuciones:

- Cada etapa devuelve en `next` la próxima acción, porque el modelo menor salta etapas de un guion largo.
- `merge` y `finish` se niegan a seguir sin las respuestas; `save` rechaza un informe que olvidó un hallazgo; `close` se niega a borrar un informe que no se guardó.
- El programa descubre si está en Claude Code, porque el modelo local respondió mal.
- `finish` escribe el informe entero, y la persona recibe ese texto antes de que el modelo lo traduzca.

En las tres ejecuciones con el borrador, Git no vio ningún informe. Lo que sigue mal:

- **Riesgo abierto, pérdida de notas:** en la ejecución 3, el modelo grabó la traducción directamente en `.docs/SCRATCHPAD.md`, sin pasar por `save`. Si la persona ya tuviera notas en ese archivo, se borrarían. En la prueba el archivo era solo nuestro. Sin hooks, el programa no puede impedirlo.
- En la ejecución 2, el modelo repitió nombres de pilares que no existen. El rechazo no listaba los nombres aceptados; ahora los lista.
- En la ejecución 3, se rechazaron 22 respuestas de los auditores, y casi todo lo que quedó vino de las herramientas externas.

**Conclusión:** el modelo local es **experimental**. En la mejor ejecución encontró 11 de 17; nunca encontró el XSS, y algunas ejecuciones no guardaron el informe. Puede borrar notas de la persona. Solo el código leído por el modelo queda en la máquina: Semgrep, OSV-Scanner y Trivy usan internet.

- **Configuración necesaria en OpenCode:** un agente propio con temperatura 0,2 e instrucción de llamar a la herramienta sin texto antes, contexto de 64 mil y permiso de lectura en `/tmp/veteran-audit-*`. Con el agente predeterminado, el modelo erró el formato de la primera llamada en 7 de 9 intentos.
- La prueba del adaptador `any` con 17 de 17 usó un modelo de Anthropic, y sin subagentes la verificación no es independiente. El informe lo avisa.

### Practicar lo que se predica

El plugin sigue sus propios pilares, y el compilador de Rust y Clippy, con todo aviso como error, exigen lo que se puede exigir de forma automática. Antes de publicar, Veteran Audit se evalúa a sí mismo.

**Revisión del 31/12/2026, con la misma vara.** El código se leyó entero. Tenía pruebas y ningún error tragado, pero rompía reglas nuestras:

| Pilar | Qué estaba mal | Qué cambió |
|---|---|---|
| Tipado | Ninguna de las 145 funciones tenía tipo | Todo tipado, comprobado con `mypy` en modo estricto |
| DRY | Nombres de archivos en cuatro módulos; lista de severidades repetida | Un lugar para cada uno: `workspace.py` y `severity.py` |
| SOLID | `audit.py` mezclaba comando y flujo; `findings.py` hacía tres trabajos | `steps.py`, `evidence.py` y `assessment.py` |
| Severidad | El verificador podía volver crítico un problema de estilo | El límite vale para quien sea que juzgue |
| Manejo de errores | Una respuesta del modelo en formato inesperado derribaba la etapa | Se vuelve un pedido de corrección |
| Pruebas | Límite de tiempo y fallo de la descarga sin prueba | Probados |

Después del cambio: 101 pruebas en Python 3.9 y en el actual, y `flawed-shop` con 17 de 17 en Claude Code (2min23s, US$ 0,77), comprobados uno por uno.

### Veteran Audit se evalúa a sí mismo (31/12/2026)

Ejecución en una copia sin los ejemplos, profundidad estándar: 3min05s, US$ 1,77. **Reprobó en seguridad, con razón.** El hallazgo más grave se reprodujo antes de la corrección.

| Hallazgo | Estado |
|---|---|
| El `.git/config` del proyecto evaluado podía ejecutar un programa en la máquina de la persona | Reproducido y corregido: Git ya no descarga nada durante la evaluación |
| La búsqueda en una carpeta mostraba líneas de un archivo con secreto; al verificador se le mandaba abrir esos archivos | Corregido |
| Se aceptaba una carpeta de auditoría falsa, de otro usuario o dentro del proyecto | Corregido |
| Un nombre de archivo con salto de línea se volvía una instrucción para el auditor | Corregido: queda fuera y se cuenta |
| Una auditoría interrumpida podía liberar un archivo con secreto en la siguiente | Corregido |
| Una segunda auditoría rechazaba la carpeta `.veteran-audit` | Corregido |
| `same_defect` nulo derribaba la etapa; un paquete con ámbito quedaba sin nombre; una cita aceptaba una ruta parecida | Corregido |
| `.gitleaksignore` y `.semgrepignore` del proyecto ocultan hallazgos | **En parte:** el informe ahora declara los archivos, pero la supresión sigue valiendo |
| Las verificaciones nunca se ejecutaban juntas | `make check`, en la computadora. No hay CI |
| Clave privada en `tests/test_masking.py` | Falsa alarma: era texto de prueba. Se armó en pedazos |
| Carpetas `samples/` y `assets/` inexistentes | Falsa alarma: la copia no las tenía |

El resumen del informe contó 7 hallazgos altos y listó 5, porque el modelo escribía el conteo. Ahora quien cuenta es el programa.

### Lo que encontró `claude-security` (31/12/2026)

Dos análisis, en dos cuentas, en la copia anterior a la corrección de arriba. **Ninguno terminó:** uno se interrumpió a los 5 minutos, con 696 mil tokens; el otro llegó al límite de uso con 27 minutos de trabajo. Los 78 candidatos y 143 de los 155 votos estaban grabados en el disco. Se comprobaron en el código, sin un nuevo análisis. Por eso es opcional, y solo se ejecuta si la persona lo pide.

**Reproducidos con las herramientas reales, antes de corregir:**

| Hallazgo | Estado |
|---|---|
| Semgrep llama a Git, y el `.git/config` del proyecto ejecutaba un programa. La corrección anterior no cubría ese camino | Corregido: los límites de Git valen para las herramientas externas |
| Trivy contactaba al servidor elegido por el `pom.xml` del proyecto | Corregido con `--offline-scan`; OSV-Scanner recibió `--no-resolve`, y deja de ver dependencias indirectas de quien no tiene archivo de bloqueo |
| Un texto de 2.100 letras trababa el enmascaramiento de secretos por 15 segundos. El análisis lo había descartado como inofensivo | Corregido: toda repetición tiene límite |

**Comprobados por lectura y corregidos, con prueba:**

- En Windows, un `git.exe` dentro del proyecto podía ejecutarse. Ahora solo valen las carpetas del PATH. **No probado en Windows.**
- Un auditor podía borrar la respuesta de otro, o calificar un pilar que no era suyo.
- El verificador podía refutar un hallazgo que no recibió.
- Si el guardia de lectura fallaba, la lectura pasaba. Ahora se niega.
- Un enlace simbólico del proyecto entraba en la lista de lectura; `.ENV` abría `.env` en macOS.
- El `core.worktree` del proyecto cambiaba la carpeta del informe.
- Imagen remota, HTML y comentarios actuaban dentro del informe.
- Descarga: los procesos hijos seguían después de la parada, los archivos vacíos no contaban en el límite, y el `.netrc` se leía antes del sí de la persona.
- El informe no decía qué quedó fuera. `latest.py` se trataba como prueba.
- Dos repositorios de nombre parecido compartían el mismo informe.

**No corregidos, y por qué:**

- `.gitleaksignore` y `.semgrepignore`: las herramientas no tienen una opción estable para ignorarlos. El informe declara los archivos.
- Comentario `trivy:ignore` y archivo de bloqueo ignorado por Git: aún ocultan hallazgos, y el informe no avisa.
- Un auditor puede leer el proyecto de otra auditoría abierta por la misma persona.
- `CLAUDE.md` de una subcarpeta: quien lo carga es Claude Code. Está en el README.

**Comprobado después de las correcciones:** los 17 defectos en Claude Code, y la instalación desde la carpeta local, en un perfil vacío: validación sin avisos y copia instalada igual al proyecto. Después de la publicación, la instalación por GitHub se probó de la misma forma, con el mismo resultado.

**Por mejorar:** en esa prueba, la falta de `USER` en el Dockerfile apareció en tres hallazgos, uno de cada fuente. El informe avisa en uno de ellos que es el mismo defecto, pero el conteo queda mayor de lo que debería (RF12).

### Kaggle (31/12/2026)

Cuaderno privado con dos tarjetas T4 (30 horas semanales) e internet. Con el teléfono verificado, rechazó las tarjetas: "Your account is too new to use accelerators". No se ejecutó ninguna auditoría allí. Queda como opción para quien no tiene tarjeta. El mismo modelo hizo 264 tokens por segundo en la RTX 5090.

### De Python a Rust (01/01/2027)

Todo se migró parte por parte, y la versión en Python solo salió después de que las dos dieron las mismas respuestas.

| Prueba | Resultado |
|---|---|
| 174 auditorías completas en las dos versiones, con las mismas respuestas de los agentes, sobre los ejemplos, paquetes reales y un proyecto hostil | Ninguna diferencia en las respuestas, los archivos o los informes |
| 4.000 pedidos aleatorios al guardián de lectura | Ninguna puerta abierta que Python cerraba; 146 cerradas que Python permitía o dejaba a otros |
| 6.000 textos con secretos falsos | El mismo enmascaramiento |
| Llamadas a las cuatro herramientas externas, con programas falsos | Los mismos argumentos, entorno y carpeta |
| 28 protecciones desactivadas, una por vez | Las pruebas notan todas; 8 no tenían prueba propia, y ahora la tienen |
| `flawed-shop`, en Claude Code | 17 de 17, 2min13s, US$ 0,75 |
| `old-payroll`, en Claude Code | 11 de 11, 2min20s, US$ 0,76 |
| `sound-ledger`, en Claude Code | Ningún hallazgo crítico o alto, 1min24s, US$ 0,46. Un hallazgo medio se reprodujo: cuando el commit falla, la transferencia quedaba pendiente y podía grabarse después. Corregido tras esta ejecución, con prueba |

- **Lo que quedó más liviano:** cada hook bajó de 24 ms a 2 ms, y las etapas de una auditoría corren unas diez veces más rápido. El tiempo y el costo de los modelos son los mismos.
- **Lo que cambió a propósito:** la carpeta de otro usuario (`~nombre`) y las rutas que no son UTF-8 se rechazan, y una falla del disco se vuelve un error explicado.
- **Lo que se perdió:** macOS y Windows, que nunca se habían probado, quedan fuera hasta que exista un programa compilado y probado en ellos.
- Las cuatro herramientas externas no estaban instaladas en estas ejecuciones, y el modelo local no se midió de nuevo.

## Riesgos

| Riesgo | Respuesta |
|---|---|
| Que las falsas alarmas quiten la confianza | Evidencia obligatoria, refutación y un proyecto bien hecho en las pruebas |
| Gasto alto en un proyecto grande | Confirmación antes, profundidad y límite de lectura |
| Que `claude-security` cambie | Socio opcional; si falla, se vuelve una laguna declarada |
| Que el alcance crezca sin fin | Lo que es "puede" espera a la primera versión |
| Que existan plugins parecidos | Hacer mejor el conjunto y mostrarlo con ejemplos reales |
| Soporte a un sistema no probado | Declarar solo lo que se probó |

## Por último, el lenguaje

**Elegido:** Rust, desde el 01/01/2027. El programa es un archivo estático de 3 MB, que va junto con el plugin: quien lo instala no necesita intérprete, compilador ni paquetes. El precio es un programa para cada sistema, y hoy solo existe el de Linux x86_64.

**Antes:** la primera versión fue en Python 3.9, solo con la biblioteca estándar. Servía en cualquier sistema con el intérprete, pero cada hook tardaba 24 ms solo en empezar, en cada archivo leído.

## Decisiones de Cristian (31/12/2026)

1. **Nombre:** Veteran Audit.
2. **Lenguaje:** Rust. Python fue la elección de la primera versión, hasta el 01/01/2027.
3. **Planificación pública:** estos documentos se publican con el plugin.
4. **Primera versión:** los elementos marcados con **D**.
