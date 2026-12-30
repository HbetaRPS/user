Importante antes de ejecutar el conjunto: al revisar las interfaces recuperadas del Core, detecté que la versión anterior de `RESA_EMAIL_LISTENER.py` utiliza nombres y operaciones internas que no corresponden a su API real. No la ejecutes todavía; hay que reemplazarla por una versión compatible con `register_provider_batch()` y el cursor del proveedor. No quiero que tengas que corregirla manualmente.


### 3. Siguiente implementación

El siguiente paso es actualizar:

1. `RESA_EMAIL_LISTENER.py` — recibir `store_id`, `store_name` y `folder_path`.
    
2. `RESA_OUTLOOK_PROVIDER.py` — conectarse al Store y carpeta seleccionados, no al Inbox predeterminado.
    
3. `RESA_SUPERVISOR.py` — no declarar el pipeline RUNNING cuando falle un componente obligatorio.
    
4. `RESA_GUI.py` — reflejar correctamente los estados DEGRADED y ERROR.