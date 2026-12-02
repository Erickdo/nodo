# Historial de versiones

Cada versión publicada en `main` aparece en **Administración → Actualizaciones** dentro del portal
y se instala con un botón. Formato: `## [versión] - fecha` seguido de la lista de cambios.

## [1.3.1] - 2026-12-02
- El panel de administración (/admin) ya no aparece en robots.txt, así nadie puede descubrir dónde está.
- El panel solo se abre desde tu computadora o tu red local; desde internet responde como si no existiera (404). Si necesitas entrar desde fuera, añade tu IP en ADMIN_ALLOWED_IPS del archivo .env.
- El panel nunca aparece en buscadores ni se guarda en caché.

## [1.3.0] - 2026-12-02
- Seguridad reforzada: el portal envía en todas sus respuestas las cabeceras HSTS, Content-Security-Policy, X-Frame-Options, X-Content-Type-Options, Referrer-Policy y Permissions-Policy.
- Protección contra XSS: solo se ejecutan los scripts propios del portal, los enlaces e imágenes de las fuentes se validan y todo el texto que escribes (buscador, filtros, clave) se limpia y se comprueba también en el servidor.
- El panel de administración se bloquea 15 minutos tras 10 intentos fallidos de clave.

## [1.2.2] - 2026-12-01
- Corrección importante del botón Actualizar: la instalación se quedaba detenida justo después de la copia de seguridad.
- Si una actualización se interrumpe, el panel lo indica y permite volver a intentarlo.

## [1.2.1] - 2026-12-01
- Corrección en la configuración de servicios de la versión 1.2.0 (instala esta en su lugar).

## [1.2.0] - 2026-12-01
- Noticias en español sin pagar nada: un traductor gratuito que funciona dentro de tu computadora traduce automáticamente los titulares y extractos de los medios en inglés.
- Las noticias que ya estaban guardadas también se traducen solas.
- Si más adelante pones una clave de Anthropic, el portal pasa a usar la IA (titulares y resúmenes redactados) de forma automática.
- Las actualizaciones ahora instalan también los servicios nuevos que traiga cada versión.
- Nota: la primera vez, el traductor descarga los idiomas (unos minutos). Mientras tanto las noticias se ven en su idioma original y se van traduciendo solas.

## [1.1.1] - 2026-12-01
- Instrucciones más claras en el archivo de configuración (.env) para la contraseña de la base de datos y la clave del panel.

## [1.1.0] - 2026-12-01
- Actualizaciones desde el propio portal: comprobación automática de versiones en GitHub, registro de cambios e instalación con un botón.
- Copia de seguridad de la base de datos antes de cada actualización y vuelta atrás automática si algo falla.
- Panel de administración (/admin): actualizaciones, fuentes y actualización inmediata de noticias.
- Integración continua en GitHub: pruebas automáticas en cada cambio.

## [1.0.0] - 2026-12-01
- Primera versión: recopilación automática, deduplicación, resúmenes con IA, TOP 10 en vivo, radar tecnológico, buscador y SEO.
