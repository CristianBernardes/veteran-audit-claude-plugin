# 3. Historias de usuario

## H1. Evaluar mi proyecto
**Como** dev que heredó un sistema, **quiero** ejecutar un comando en su carpeta, **para** saber los riesgos antes de tocarlo. *(RF01, RF04, RF07, RF08)*

- **Dado** que estoy en la carpeta del proyecto, **cuando** ejecuto el comando, **entonces** veo lenguajes, tamaño, herramientas disponibles y qué se evaluará, antes de cualquier gasto grande.
- **Cuando** confirmo, **entonces** recibo el resumen en la conversación y la ruta del informe.
- **Cuando** rechazo, **entonces** no se graba nada.
- **Dada** una carpeta vacía o sin código, **entonces** se me avisa y la evaluación no empieza.

## H2. Evaluar por la URL
**Como** quien va a adoptar una biblioteca, **quiero** indicar la URL, **para** evaluarla sin descargar nada a mano. *(RF02, RF03, RNF01)*

- **Dada** una URL HTTPS pública, **entonces** el proyecto se descarga en una carpeta temporal, sin submódulos y sin ejecutar nada suyo.
- **Dado** un repositorio privado, **entonces** el plugin pregunta antes de usar la configuración y la credencial que ya tengo en Git; nunca pide token ni contraseña.
- **Dada** una URL inválida, con credencial incluida o de otro protocolo, **entonces** se rechaza con el motivo.
- **Dado** el enlace de una página del repositorio (después de la primera versión), **entonces** se usa la rama indicada en él.
- **Al terminar**, la copia temporal se borra, incluso si hubo un fallo.

## H3. No filtrar el informe
**Como** dueño de un repositorio cerrado, **quiero** que el informe nunca vaya a Git, **para** no entregar mis puntos débiles. *(RF13, RN04, RN05)*

- **Dado** que existe una carpeta de notas ignorada, como `.docs`, **entonces** el informe va allí.
- **Dado** que no existe, **entonces** el plugin propone crear `.docs/` ya protegida y espera mi "sí".
- **Antes** de grabar, Git confirma que el archivo será ignorado. Si no, no se graba nada y se me avisa.
- **Dado** que ya hay un `SCRATCHPAD.md` mío allí, **entonces** el texto que escribí se conserva.

## H4. Funcionar con lo que tengo
**Como** usuario de Windows, macOS o Linux, **quiero** saber qué falta y cómo instalarlo, **para** tener un mejor resultado sin investigar. *(RF05, RF06, RNF05)*

- **Dado** que falta una herramienta, **entonces** veo para qué sirve y el comando de mi sistema.
- **Cuando** no quiero instalarla, **entonces** la evaluación sigue y el informe dice qué quedó sin cobertura.

## H5. Confiar en los hallazgos
**Como** líder técnico, **quiero** evidencia en cada hallazgo, **para** no gastar al equipo en falsas alarmas. *(RF09, RF11, RF12, RN01)*

- Todo hallazgo tiene archivo y línea existentes; un programa lo comprueba antes de grabar.
- Un hallazgo crítico o alto pasó por un segundo agente. Lo que este refutó no entra en la lista.
- El mismo defecto visto por dos fuentes aparece una vez, con ambas citadas.

## H6. Usar el socio de seguridad
**Como** usuario de `claude-security`, **quiero** que los dos trabajen juntos, **para** tener un solo informe y no pagar dos veces. *(RF10)*

- **Dado** que no lo pedí, **entonces** el plugin no lo ofrece ni sugiere instalarlo: la auditoría es completa sin él.
- **Dado** que está instalado y lo pedí, **entonces** se me avisa que puede consumir el límite de uso entero, se ejecuta en paralelo con los pilares y nuestro auditor de seguridad no repite la búsqueda.
- **Dado** que pide su propia confirmación de costo, **entonces** quien responde soy yo.
- **Dado** que falló o se detuvo antes del final, **entonces** el informe declara que la seguridad no fue examinada.

## H7. Controlar el gasto
**Como** quien paga los tokens, **quiero** elegir la profundidad, **para** decidir cuánto gastar. *(RF15, RF16, RNF03)*

- Puedo elegir rápida, estándar o profunda, y limitar a una carpeta o un pilar.
- El informe dice qué se leyó entero, qué se muestreó y qué quedó fuera.

## H8. Leer en mi idioma
**Como** hablante de portugués, español u otro idioma, **quiero** el resultado en el idioma de la conversación. *(RF14)*

- El informe sale en el idioma en que escribí. El código, las rutas y los identificadores (CWE) no se traducen.

## H9. Ver la evolución (después de la primera versión)
**Como** mantenedor, **quiero** comparar con la última evaluación, **para** ver qué mejoró. *(RF17, RF18)*
