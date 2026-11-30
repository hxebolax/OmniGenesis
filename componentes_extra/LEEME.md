# Componentes publicables

Cada subcarpeta define un componente descargable con un `componente.json`. El formato y el
proceso de publicación están en `docs/desarrollo/PUBLICAR.md`.

- `mod_ejemplo_leyes`: el mod de ejemplo de leyes.
- `mod_ejemplo_escenario`: el escenario de ejemplo, publicado en la sección Escenarios.

Para anunciar qué trae la próxima versión de un componente, deja a su lado un `novedades.json`:

```json
{"texto": "Dos leyes nuevas.", "textos": {"en": "Two new laws."}}
```
