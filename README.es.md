<p align="center"><img src="assets/logo.jpg" width="480" alt="Veteran Audit: los anillos de un tronco bajo una lupa, con un punto marcado"></p>

<h1 align="center">Veteran Audit</h1>

<p align="center"><b>¿Puedo confiar en este código, y por dónde empiezo a arreglarlo?</b></p>

<p align="center"><a href="README.md">English</a> · <a href="README.pt-BR.md">Português</a> · Español</p>

Son 20 años construyendo software, en varios lenguajes y casi siempre con el plazo hablando más fuerte que la calidad. Me enseñaron que renunciar a la calidad también entrega. Pero así cualquiera entrega, y la cuenta queda para quien viene después.

También me enseñaron que la arquitectura de verdad no se hace solo con IA. La IA lee rápido y no se cansa. Saber qué importa, qué puede esperar y qué se va a romper viene de la carrera.

Veteran Audit une las dos cosas. Es un plugin de Claude Code que evalúa un proyecto entero, en cualquier lenguaje, con criterios aprendidos en la práctica. Escribe un informe corto: qué está mal, en qué línea, por qué importa y qué corregir primero.

Un árbol guarda en sus anillos cada año que vivió. El código antiguo también, y este plugin lee esos anillos.

## Instalación

Necesitas [Claude Code](https://code.claude.com) y Git, en Linux x86_64. El programa ya viene listo en el plugin, y no hay nada más que instalar.

```text
/plugin marketplace add CristianBernardes/veteran-audit-claude-plugin
/plugin install veteran-audit@cristian-bernardes
```

## Uso

```text
/veteran-audit:audit
/veteran-audit:audit ../otro-proyecto
/veteran-audit:audit https://github.com/pallets/itsdangerous quick
```

Muestra lo que encontró, pregunta la profundidad y solo entonces gasta tokens. El informe sale en el idioma de la conversación y se guarda en `.docs/SCRATCHPAD.md`, o en una carpeta de notas que ya tengas. Antes de escribir, comprueba que Git ignora el archivo.

| Profundidad | Qué hace |
|---|---|
| `quick` | Un auditor en los archivos principales |
| `standard` | Un auditor por grupo de pilares (recomendada) |
| `deep` | Más archivos y una visión de la arquitectura, por varias veces el costo |

## Qué evalúa

| Grupo | Pilares |
|---|---|
| Arquitectura | SOLID, patrones de diseño, YAGNI, separación de responsabilidades, dominio, consistencia |
| Código | Código limpio, DRY, KISS, legibilidad, tipos y contratos, formato |
| Robustez | Manejo de errores, rendimiento, dependencias, compatibilidad, logs |
| Confianza | Pruebas, protección contra regresiones, refactorización responsable, documentación, decisiones registradas |
| Seguridad | Inyección, autorización, secretos, criptografía, configuración, dependencias vulnerables |

Si están instalados, también ejecuta [Gitleaks](https://github.com/gitleaks/gitleaks), [Semgrep](https://github.com/semgrep/semgrep), [OSV-Scanner](https://github.com/google/osv-scanner) y [Trivy](https://github.com/aquasecurity/trivy), y une los resultados. No instala nada sin tu sí.

## Por qué se puede comprobar

- Cada hallazgo de un auditor cita la línea. Un programa busca ese texto en el archivo y rechaza el hallazgo si no está allí.
- Los hallazgos críticos y altos pasan a un segundo agente, que intenta refutarlos.
- Lo que no se examinó aparece como una laguna, nunca como un buen resultado.
- No hay nota de 0 a 100. Los modelos varían entre ejecuciones, y un número prometería una precisión que no existe.

## Resultados medidos

Una ejecución de cada uno, en Linux con Claude Code, profundidad `standard`, el 01/01/2027, ya con la versión en Rust. El costo es el que informó Claude Code.

| Proyecto | Resultado | Tiempo | Costo |
|---|---|---|---|
| [`flawed-shop`](samples/flawed-shop), 17 defectos plantados | 17 encontrados | 2min13s | US$ 0,75 |
| [`old-payroll`](samples/old-payroll), COBOL y JCL, 11 defectos plantados | 11 encontrados | 2min20s | US$ 0,76 |
| [`sound-ledger`](samples/sound-ledger), bien escrito | Ningún hallazgo crítico o alto, y un defecto real, aún por corregir | 1min24s | US$ 0,46 |

Una ejecución anterior en `flawed-shop`, con la versión en Python, encontró 16 de 17. Los ejemplos son pequeños, y quien plantó los defectos también escribió las listas: es una buena señal, no una medida de calidad. Un proyecto real cuesta más.

## Dónde funciona

| Entorno | Estado |
|---|---|
| Claude Code en Linux | Probado |
| Claude Code en macOS y Windows | Aún sin soporte: el programa solo está compilado para Linux x86_64 |
| Junto con `claude-security`, de Anthropic | Opcional, solo si lo pides. En nuestra prueba no terminó en ninguna de las dos cuentas: en una, consumió todo el límite de uso |
| Modelo local, con OpenCode y Ollama | Experimental |
| Otros agentes que leen Agent Skills | No probados. La carpeta `skills/audit` se diseñó para funcionar sola |

## Sin gastar tokens: modelo local

La auditoría también funciona con un modelo en tu computadora, con [OpenCode](https://opencode.ai) y [Ollama](https://ollama.com). Es **experimental**: sirve como primera mirada, nunca como última palabra.

- **Calidad:** en `flawed-shop`, Qwen3 Coder 30B encontró de 5 a 11 de los 17 defectos plantados. Claude Code encontró 17. Algunas ejecuciones terminaron sin informe.
- **Tus notas:** en dos ejecuciones, el modelo escribió directamente en `.docs/SCRATCHPAD.md`, fuera de nuestro programa. Si tienes notas ahí, guarda una copia.
- **Tarjeta gráfica:** con 32 GB, el modelo cabe entero. Una RTX 5090 escribió 264 tokens por segundo en una prueba corta.
- **Configuración:** temperatura 0,2, contexto de 64 mil tokens y permiso de lectura en `/tmp/veteran-audit-*`.

**¿No tienes una tarjeta potente?** Un cuaderno de [Kaggle](https://www.kaggle.com) es una opción. Ofrece dos tarjetas T4 durante 30 horas semanales, después de verificar el teléfono. **No** ejecutamos ninguna auditoría allí: Kaggle rechazó las tarjetas porque nuestra cuenta era demasiado nueva. El código evaluado también saldría de tu computadora.

## Nos evaluamos, y reprobamos

Antes de la primera versión, Veteran Audit examinó su propio código y lo reprobó en seguridad. Después, `claude-security`, de Anthropic, también lo examinó. Se quedó sin tokens antes del informe, así que recuperamos sus 78 sospechas y las revisamos una por una.

Dos eran graves, y reprodujimos ambas: un `.git/config` preparado en el proyecto evaluado podía ejecutar un programa en tu computadora, una vez por Git y otra por Semgrep. Las dos están corregidas, cada una con su prueba. [Qué se corrigió, qué no y por qué](docs/es/07-delivery-plan.md) es público.

## Privacidad y límites

- El código que leen los auditores va a Anthropic, como en cualquier uso de Claude Code. Los secretos se enmascaran en lo que imprime el plugin, y los archivos donde Gitleaks encuentra un secreto quedan fuera. **Sin Gitleaks, un auditor puede leer un archivo con un secreto.**
- OSV-Scanner envía nombres y versiones de paquetes. Semgrep y Trivy descargan reglas y bases de datos.
- Nunca ejecuta el proyecto evaluado, nunca cambia su código y nunca envía el informe a ningún lugar.
- En un proyecto local, Claude Code puede cargar un `CLAUDE.md` de una subcarpeta del código evaluado. Para código en el que no confías, usa la URL.
- El proyecto todavía puede ocultar problemas a las herramientas, con archivos de exclusión o comentarios. El informe lista los archivos de Gitleaks y Semgrep, pero no los comentarios que Trivy obedece.
- La ausencia de hallazgos no es prueba de seguridad.

Evalúa solo lo que es tuyo, lo que es código abierto o lo que tienes permiso para probar. Si encuentras una vulnerabilidad en el proyecto de otra persona, avisa a sus responsables en privado.

## Desarrollo

Necesita Rust, con el objetivo `x86_64-unknown-linux-musl`.

```text
make check
```

El diseño, las decisiones y todas las mediciones, incluidas las malas, están en [docs/es](docs/es/README.md).

## Autor y licencia

Hecho por [Cristian Bernardes](https://github.com/CristianBernardes), de Brasil, que trabaja en desarrollo de software. [Licencia MIT](LICENSE).

Este proyecto es independiente y no tiene relación con Anthropic.
