# Sports RSS — Lector de Deportes

Aplicación ligera para leer y agregar noticias deportivas desde múltiples RSS con foco en medios hispanos. Incluye backend en FastAPI que agrega feeds y un frontend minimalista con tarjetas, imágenes y auto-actualización.

## Requisitos

- Python 3.10+

## Instalación

1. Crear y activar un entorno virtual (opcional pero recomendado)
   - Windows (PowerShell): `python -m venv .venv && .venv\\Scripts\\Activate.ps1`
   - Linux/macOS: `python -m venv .venv && source .venv/bin/activate`
2. Instalar dependencias: `pip install -r requirements.txt`

## Ejecutar

Opción rápida (Windows):

- Doble clic en `start_app.bat` para iniciar y abrir el navegador. El script buscará un puerto libre (empezando por 8000) y lo guardará en `.server_port`.
- Doble clic en `stop_app.bat` para detener el servidor. Leerá `.server_port` para cerrar el proceso correcto.

O bien manualmente:

`uvicorn app.main:app --port 8000`

Abre `http://localhost:8000/` en el navegador. El frontend se sirve desde el propio backend.

## Feeds

Los feeds están en `config/feeds.json`. Puedes añadir/editar entradas con el formato:

```
[
  { "name": "Marca (ES)", "country": "ES", "language": "es", "url": "https://e00-marca.uecdn.es/rss/portada.xml" }
]
```

La API los expone en `GET /api/feeds`. Las noticias agregadas están en `GET /api/articles`. Para descubrir nuevas fuentes vía API: `POST /api/discover` (también hay botón en la UI).

## Comportamiento

- Agregado concurrente de RSS (mejor esfuerzo ante errores).
- Normaliza título, enlace, resumen, fecha y posible imagen.
- Ordena por fecha descendente.
- Cache simple en memoria (120s) para evitar sobrecargar orígenes.
- Frontend con tarjetas, placeholder si no hay imagen, y auto-refresh (5 min por defecto).
- Marcado de leídas: al ver una tarjeta en pantalla se marca como leída y no vuelve a mostrarse en recargas/auto-actualizaciones (persistencia en `localStorage`).
  - Botón “Borrar leídas” para reiniciar.
  - Opción “Mostrar leídas” para verlas también (sin atenuar el aspecto para no molestar la lectura).
  - Botón “Descubrir fuentes”: lanza el descubrimiento y fusión de nuevos feeds en `config/feeds.json`.

## Personalización

- Frecuencia de auto-actualización: selector en la barra superior.
- Límite por feed (por defecto 20) se puede ajustar en `app/main.py` (`per_feed_limit`).
- Estilos en `frontend/styles.css`.
- Comportamiento de leídas: umbral del `IntersectionObserver` (0.6) en `frontend/app.js`; claves `localStorage`: `readArticlesV1` (IDs leídos) y `showReadV1` (preferencia de mostrar).
 - Descubrimiento: script `tools/discover_feeds.py` y endpoint `POST /api/discover` (lógica en `app/discovery.py`).

## Notas

- Algunos medios pueden cambiar rutas RSS o requerir User-Agent. El backend ya envía un UA genérico y sigue redirecciones.
- Si algún feed falla, simplemente se omite en el agregado de esa petición.

## Problemas comunes

- Error al iniciar: `winerror 10013` (permiso denegado al enlazar el socket).
  - Suele indicar que el puerto está bloqueado por otra app (con uso exclusivo) o por políticas de firewall.
  - Soluciones:
    - Vuelve a iniciar con `start_app.bat` (elige un puerto libre automáticamente).
    - Edita `start_app.bat` y cambia `HOST=127.0.0.1` a `HOST=0.0.0.0` para escuchar en todas las interfaces (puede requerir permitir en el firewall de Windows).
    - Ejecuta la terminal como Administrador si hay políticas restrictivas.

## Scripts de Windows

- `start_app.bat`: crea `.venv` si no existe, instala dependencias y lanza el servidor en una nueva ventana titulada "SportsRSS"; abre el navegador. Busca un puerto libre empezando por 8000 y lo guarda en `.server_port`.
- `stop_app.bat`: intenta cerrar la ventana "SportsRSS" y, si aún queda un proceso escuchando en el puerto que figura en `.server_port` (o 8000 por defecto), lo mata por PID.

Puedes fijar un puerto inicial editando `PORT` en `start_app.bat`. El script elegirá el siguiente puerto libre si ese está ocupado.
