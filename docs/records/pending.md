# Pendiente

Lo que queda abierto; la bitácora solo apunta aquí. Se añade y se quita en este archivo.

## Pendiente

- DDD: licencia del modelo de efectos sin confirmar (D-4).
- Imagen de podman: el `Containerfile` parte de `archlinux:latest`, así que no se puede rehacer igual. Guardar un `podman save` o la lista de paquetes (GVMG-24).
- Las Tomas descartadas van a la misma carpeta de salida que las buenas (invariante 3 del DDD); separarlas antes de la Escucha (GVMG-5).
- Lista de nombres privados (`.claude/gw.local.json`, no se sube): faltan los nombres, los pone la persona.
- `prototipo/tomas.py`: con SIGTERM o al cerrar la terminal no se quita el contenedor; solo lo corta `--timeout` (1500 s).
