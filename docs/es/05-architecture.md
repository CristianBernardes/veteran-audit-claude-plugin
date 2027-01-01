# 5. Arquitectura

## Flujo

```text
 carpeta o URL
      |
 1. Preparar      programa valida el objetivo; si es URL, descarga en carpeta temporal
 2. Inventariar   programa lenguajes, tamaño, archivos centrales, herramientas
      |
 3. Confirmar     persona  ve alcance y profundidad, dice sí o no
      |
      +-- 4a. Herramientas       programa Gitleaks, Semgrep, OSV-Scanner, Trivy
      +-- 4b. Auditores A a D    agentes  pilares, en paralelo
      +-- 4c. Seguridad          auditor E, o claude-security si la persona lo pide
      |
 5. Consolidar    programa comprueba archivo y línea, une repetidos, enmascara secretos
 6. Verificar     agente   intenta refutar los hallazgos críticos y altos
 7. Escribir      sesión   SCRATCHPAD.md en el idioma de la conversación
 8. Proteger      programa confirma que Git ignora el archivo, lo graba y borra la copia temporal
```

Cuando la persona pide `claude-security`, los auditores A a D empiezan **antes** que él, porque ocupa la sesión hasta terminar. También hace su propia confirmación de costo, y nuestro plugin nunca responde por ella.

## Quién hace qué

El criterio es el costo del error: una tarea mecánica va a un programa, la lectura en volumen al modelo intermedio, el juicio difícil al más fuerte.

| Etapa | Ejecutor | Motivo |
|---|---|---|
| Inventario, consolidación, comprobación, protección | Programa | Respuesta exacta, sin gastar tokens |
| Resumir manifiestos, configuración y documentación | `haiku` | Volumen alto, poco juicio |
| Auditores A a E | `sonnet` | Lee bastante código con buen juicio |
| Refutar hallazgos críticos y altos | `opus` | Pocos elementos, error caro |
| Visión general de la arquitectura, solo en la profunda | `fable`; si falla, `opus` | Razonamiento largo sobre el todo |
| Conversación e informe | Modelo de la sesión | Ya tiene el contexto y el idioma |

- Usamos los alias (`haiku`, `sonnet`, `opus`, `fable`), no versiones fijas, para acompañar los lanzamientos.
- Fable queda fuera de la parte de seguridad: la documentación de `claude-security` avisa que sus protecciones pueden marcar ese tipo de pedido y pasarlo a Opus.
- `claude-security` elige sus propios modelos: la mayor parte se ejecuta en el modelo de la sesión.
- La distribución anterior es una hipótesis. La fase 4 la mide y ajusta.

## Ahorro de tokens

1. **Programa antes que modelo.** El auditor recibe la lista ya hecha, no busca qué leer.
2. **Prioridad de lectura.** Primero entradas externas, autenticación, dinero, datos y los archivos grandes que más cambian. Los generados, los minificados y las bibliotecas incluidas quedan fuera.
3. **Cada archivo va a pocos auditores.** Quien evalúa pruebas no relee la capa de base de datos.
4. **Respuesta corta y estructurada.** El auditor devuelve hallazgos, no redacción ni fragmentos largos.
5. **Verificación solo donde el error es caro:** críticos y altos.
6. **Sin trabajo doble:** con `claude-security`, el auditor E no se ejecuta.
7. **Contexto aislado.** Los auditores no heredan la conversación.

| Profundidad | Lectura | Agentes |
|---|---|---|
| Rápida | Herramientas y archivos centrales | Un auditor general y la verificación |
| Estándar | Archivos prioritarios de cada grupo | Auditores A a E y la verificación |
| Profunda | Lo máximo posible, en lotes | Los de la estándar, con más lotes, y la visión de arquitectura |

## Formato de un hallazgo

```json
{
  "pillar": "security",
  "severity": "high",
  "file": "src/pedidos.php",
  "line": 42,
  "title": "Consulta SQL armada con texto del usuario",
  "reason": "El parámetro 'busqueda' llega a la consulta sin tratamiento",
  "scenario": "Quien cambia el parámetro lee los pedidos de otros clientes",
  "fix": "Usar un parámetro vinculado",
  "cwe": "CWE-89"
}
```

El código y los nombres de los campos están en inglés, porque el proyecto es internacional. El texto sigue el idioma de la conversación. La fuente la agrega el programa.

El auditor también envía `quote`, la copia exacta de la línea. El programa busca el fragmento en el archivo: si no existe cerca de la línea indicada, el hallazgo se rechaza; si está en una línea próxima, se corrige el número. El texto de los hallazgos se escribe en inglés y se traduce solo en el informe.

### Cómo se unen los repetidos

| Situación | Qué hace el programa |
|---|---|
| Misma debilidad (CWE), fuentes distintas, hasta 3 líneas de distancia | Une y cita las fuentes |
| Misma línea y mismo título | Une |
| Varios avisos del mismo paquete | Se vuelven un hallazgo, porque una actualización los resuelve todos |
| Misma línea, defectos distintos | Mantiene los dos y marca el par para que el verificador lea el código |

La última regla existe porque una línea puede tener dos defectos de verdad: en la prueba técnica, la misma llamada tenía inyección de comando **y** falta de límite de tiempo.

Las herramientas externas se leen por el formato SARIF, que todas exportan. De `claude-security` leemos el JSONL, porque su SARIF no distingue crítico de alto.

## Informe

1. **Resumen:** qué es el proyecto, el veredicto en tres líneas y qué corregir primero
2. **Cuadro de pilares:** estado y cantidad de hallazgos
3. **Hallazgos:** por severidad, con lugar, motivo y corrección
4. **Puntos fuertes:** qué conservar, también con evidencia
5. **Cobertura:** leído, muestreado, no evaluado y herramientas ausentes
6. **Identificación:** fecha, commit, profundidad y versiones

## Dónde se graba el informe

1. **Proyecto con Git:** busca una carpeta de notas existente e ignorada, empezando por `.docs`. Las carpetas de dependencias, build y caché no sirven, porque se borran.
2. **No hay una carpeta así:** propone crear `.docs/` con un `.gitignore` interno que contiene `*`. La carpeta se ignora a sí misma, sin cambiar ningún archivo versionado del proyecto.
3. **`.docs` existe y está versionada:** no la usa. Propone otro nombre.
4. **URL:** la misma regla en la carpeta donde está la persona, en una subcarpeta con el nombre del repositorio.
5. **Carpeta sin Git:** crea `.docs/` de la misma forma, para que nazca protegida.

**Antes** de grabar, comprueba con Git que el archivo será ignorado. Si no, nada llega al disco.

**`SCRATCHPAD.md` ya existente:** la parte del plugin queda entre marcadores propios, y solo ella se actualiza.

## Núcleo y adaptadores

Veteran Audit sirve para cualquier IA que lea archivos y ejecute comandos. Lo común queda en el núcleo; lo que cambia de una herramienta a otra queda en el adaptador.

| Tema | Núcleo | `claude-code` | `any` |
|---|---|---|---|
| Modelo de cada auditor | Pide un nivel: ligero, medio, fuerte o el más fuerte | Haiku, Sonnet, Opus y Fable | La herramienta elige, si puede |
| Auditores | Un archivo de tarea con todo lo necesario | Agentes del plugin, en paralelo | Subagentes o la propia sesión, uno por vez |
| Entrega de la respuesta | Mismo JSON, misma comprobación | El hook la guarda solo | El agente graba el archivo y llama a `check` |
| Leer solo el proyecto | Pedido en las instrucciones | Impuesto por un hook | Solo pedido, y el informe lo avisa |
| `claude-security` | No lo conoce | Solo si la persona lo pide por su nombre | No existe |

La carpeta `skills/audit/` sigue el estándar abierto Agent Skills y funciona sola cuando se copia.

Para un modelo local o con poco contexto, `--small` divide la misma cantidad de código en tareas menores.

## Cualquier lenguaje

El inventario reconoce código por exclusión: todo texto que no es documento, dato, configuración o clave cuenta como código. Así entran los lenguajes antiguos, los nuevos y los que aún no existen. Los archivos sin extensión, comunes en mainframe, se reconocen por el contenido. Los proyectos con lenguajes antiguos reciben una lista extra (`checklists/legacy.md`).

Las herramientas externas no cubren todos los lenguajes. Donde no los cubren, la evaluación depende solo de la lectura.

## Estructura

```text
.claude-plugin/     manifiesto de Claude Code
agents/, hooks/     adaptador de Claude Code
skills/audit/       el núcleo, que funciona solo
  SKILL.md          el guion
  adapters/         cómo cada herramienta pregunta, inicia auditores y entrega respuestas
  instructions/     qué deben hacer el auditor y el verificador
  checklists/       qué buscar en cada grupo de pilares
  bin/              el programa listo para ejecutar, una carpeta para cada sistema
  settings/         configuración de las herramientas externas
src/                el programa, en Rust: steps.rs (etapas), hooks/, contracts.rs (formato de los datos) y un módulo por tema
samples/            proyectos con defectos plantados y uno bien hecho
tests/              pruebas del programa
```

Un solo comando, con argumentos, en vez de un comando por pilar.
