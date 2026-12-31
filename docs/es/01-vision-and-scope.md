# 1. Visión y alcance

## El problema

Quien recibe un proyecto (heredado, comprado, de un colega o propio) necesita responder: **¿puedo confiar en este código, y por dónde empiezo a arreglarlo?**

Hoy la respuesta está dispersa. Una herramienta busca contraseñas, otra dependencias vulnerables, otra revisa SOLID, otra revisa solo lo que cambió. Cada una tiene su formato, y ninguna dice qué hacer primero.

## La propuesta

Un comando evalúa el proyecto entero por los pilares de ingeniería y por la seguridad, y entrega **un** documento corto: qué está mal, dónde, por qué importa y qué corregir primero.

## Para quién

| Perfil | Qué quiere |
|---|---|
| Dev que heredó un sistema | Entender los riesgos antes de tocarlo |
| Líder técnico | Priorizar deuda técnica con evidencia |
| Dueño de un proyecto pequeño | Saber si hay algo grave, en lenguaje claro |
| Quien va a adoptar una biblioteca abierta | Evaluar el repositorio por la URL antes de depender de él |

## Lo que ya existe y cómo encajamos

No reinventamos la rueda: llamamos a lo que es bueno y unimos los resultados.

| Ya existe | Qué hace bien | Cómo lo usamos |
|---|---|---|
| `claude-security`, plugin oficial de Anthropic | Búsqueda profunda de vulnerabilidades, con verificación independiente | Socio opcional, solo cuando la persona lo pide |
| Gitleaks, Semgrep, OSV-Scanner, Trivy | Secretos, patrones inseguros, dependencias, contenedores | Se ejecutan si están instalados; si no, sugerimos instalarlos |
| Plugins de revisión (SOLID, DRY, arquitectura) | Cada uno cubre una parte de los pilares | Inspiración de ideas, sin copiar código ni texto |

**Nuestro diferencial:** calidad y seguridad en el mismo informe, proyecto local o por URL de cualquier servidor Git, en el idioma de la persona, con prioridad clara y gasto de tokens controlado.

La licencia de `claude-security` es propietaria. Podemos llamarlo y leer el resultado, pero **no** copiar, adaptar ni redistribuir ninguna parte. El README debe decir que no tenemos relación con Anthropic.

## Fuera del alcance

- Corregir el código. El plugin evalúa y recomienda; la decisión es del dueño.
- Ejecutar el proyecto evaluado, instalar sus dependencias o atacar un sistema en línea.
- Garantizar que un proyecto es seguro. La ausencia de hallazgos no es prueba de seguridad.
- Nota de 0 a 100. Los modelos varían entre ejecuciones, y un número exacto daría una precisión que no existe.
- Integración con CI, panel web y comentarios en pull request. Pueden venir después, si alguien los pide.

## Cómo sabremos que funcionó

1. Encuentra los defectos plantados en los proyectos de prueba, sin inventar otros.
2. Todo hallazgo apunta a un archivo y una línea que existen.
3. El informe nunca aparece en el `git status` del proyecto evaluado.
4. Alguien que nunca vio el plugin lo instala y recibe el primer informe solo con el README.
