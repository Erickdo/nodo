# NODO — instrucciones del repositorio

Portal de noticias tecnológicas. Marca del portal: **NODO**. NexTech 360 es el desarrollador y solo aparece como firma discreta "Developed by NexTech 360".

## Publicar cada cambio (obligatorio)
Cada mejora debe subirse a `main`, porque el portal se actualiza desde **/admin → Actualizaciones** leyendo `VERSION` y `CHANGELOG.md` de esta rama:

1. Sube el número en `VERSION` (semver: corrección → parche, función nueva → menor).
2. Añade arriba en `CHANGELOG.md` una sección `## [X.Y.Z] - AAAA-MM-DD` con los cambios en español, en lenguaje para el dueño del portal (no técnico).
3. Ejecuta las pruebas: `cd backend && pytest` y `cd frontend && npm run typecheck && npm run build`.
4. `git commit` y `git push origin main`. GitHub Actions vuelve a ejecutar las pruebas.

## Reglas
- Las migraciones deben ser compatibles con la versión anterior (se aplican antes de reiniciar la API).
- No mostrar nunca noticias inventadas; sin datos, estado de configuración.
- Textos de la interfaz en español.
