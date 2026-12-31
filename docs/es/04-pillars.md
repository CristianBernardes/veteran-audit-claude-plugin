# 4. Pilares

Origen: los estándares de calidad que Cristian exige en sus propios sistemas, reescritos para valer en cualquier proyecto. Las reglas internas de aquellos sistemas quedaron fuera.

## Estado de cada pilar

| Estado | Cuándo |
|---|---|
| Cumple | Se examinó y no hay ningún hallazgo relevante |
| Cumple en parte | Hay hallazgos localizados |
| No cumple | El problema se repite o alcanza el centro del sistema |
| No evaluado | Faltó lectura, herramienta o contexto; se informa el motivo |

## Qué se busca

| Grupo | Pilar | Señal concreta |
|---|---|---|
| **A. Arquitectura** | SOLID | Clase con motivos de cambio distintos; regla atada a un detalle de infraestructura |
| | Patrones de diseño | Patrón sin problema que lo justifique, o problema clásico resuelto improvisando |
| | YAGNI | Abstracción con un solo uso, opción que nadie usa |
| | Separación de responsabilidades | Consulta a la base de datos en la pantalla, regla de negocio en el controller |
| | Dominio | La misma regla de negocio repartida en varios lugares |
| | Consistencia | Dos formas de hacer lo mismo sin motivo |
| **B. Código** | Código limpio | Nombre que engaña, función que hace varias cosas |
| | DRY | Regla duplicada que ya divergió o va a divergir |
| | KISS | Camino complicado donde existe uno simple |
| | Legibilidad | Función gigante, condición anidada, número mágico |
| | Tipado y contratos | `any` indiscriminado, coerción implícita, contrato no respetado |
| | Formato | Falta de formateador o de verificación automática |
| **C. Robustez** | Manejo de errores | Error tragado, fallo de integración sin tratar |
| | Rendimiento | N+1, consulta sin límite, trabajo repetido |
| | Dependencias | Abandonada, duplicada o sin uso |
| | Compatibilidad | Versión sin soporte, ruptura de un contrato público |
| | Logs y observabilidad | Fallo sin rastro, dato sensible en el log |
| **D. Confianza** | Pruebas | Regla crítica sin prueba, prueba que no verifica nada |
| | Protección contra regresión | Prueba desactivada, verificación ignorada en el pipeline |
| | Refactorización responsable | Código muerto, migración a medias |
| | Documentación | Instrucción de instalación que no coincide con el código |
| | Decisiones registradas | Código que contradice la decisión escrita |
| **E. Seguridad** | Seguridad | Inyección, fallo de autorización, secreto expuesto, criptografía débil, configuración insegura, dependencia vulnerable |

## Severidad

| Nivel | Significado |
|---|---|
| Crítica | Explotable ahora, o pérdida y corrupción de datos |
| Alta | Fallo probable en uso real, o explotable en una condición común |
| Media | Dificulta el mantenimiento o falla en un caso específico |
| Baja | Mejora localizada |

Un pilar de estilo no pasa de **media**. Si el problema de estilo causa un defecto comprobado, el hallazgo va al pilar del defecto. Así el nombre de una variable no disputa espacio con una inyección de SQL.
