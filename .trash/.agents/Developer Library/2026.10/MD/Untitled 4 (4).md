Lo mejor es empezar por definir y estabilizar el contrato central de RESA, y después implementar de abajo hacia arriba. No empezaría por la GUI ni por los Workers.

La razón es sencilla: todos los componentes dependen de cómo SQLite registra, ordena, reclama y completa los trabajos. Si modificamos primero los Workers, después tendremos que volver a modificarlos cuando cambie el Core.

## Orden recomendado de implementación

1. 1. `RESA_PIPELINE_CORE.py`
    
    Primero
    
    - Migraciones SQLite aditivas.
        
    - Backfill histórico persistente.
        
    - Orden cronológico por `ReceivedTime`.
        
    - Identidad única por StoreID + EntryID.
        
    - Cursor seguro y recuperación de leases.
        
    - API pública para los demás componentes.
        
    
2. 2. `RESA_OUTLOOK_PROVIDER.py`
    
    - Descubrimiento inicial de todos los correos.
        
    - Lectura por lotes desde los más antiguos.
        
    - Continuación del backfill después de reiniciar.
        
    - Descubrimiento incremental de correos nuevos.
        
    - Protección contra timestamps idénticos.
        
    
3. 3. `RESA_EMAIL_LISTENER.py`
    
    - Integración con el Provider y Core.
        
    - Registro transaccional.
        
    - Batch limit configurable.
        
    - Sincronización segura del cursor.
        
    
4. 4. `RESA_HTML_WORKER.py`
    
    - Carpetas según `ReceivedTime`.
        
    - Validación estricta de fechas.
        
    - Exportación MHTML recuperable.
        
    - Verificación de archivos existentes.
        
    
5. 5. Rosetta y Document Worker
    
    - Mantener Excel secuencial.
        
    - Preservar idempotencia.
        
    - Mejorar recuperación de staging.
        
    - Mantener exactamente la ventana automática de 30 segundos y manual de 60 segundos.
        
    
6. 6. Config y Supervisor
    
    - Integrar todas las configuraciones.
        
    - Control de workers.
        
    - Recuperación y métricas.
        
    - Eliminar inconsistencias en reinicios.
        
    
7. 7. GUI
    
    - Configuración persistente.
        
    - Progreso del backfill.
        
    - Correos pendientes, procesados y fallidos.
        
    - Estado individual de cada componente.
        
    
8. 8. Pruebas integrales
    
    - Simulación de 15,000 correos.
        
    - Reinicios durante cada etapa.
        
    - Duplicados y fechas iguales.
        
    - Errores MHTML.
        
    - Recuperación de descargas.
        
    - Integridad de Excel y SQLite.
        
    

## Una decisión que considero fundamental

No debemos confundir el orden de descubrimiento con el orden de procesamiento.

- Provider: descubre y entrega correos cronológicamente.
    
- Core: registra y determina qué trabajo corresponde reclamar.
    
- Workers: procesan exclusivamente los trabajos que les entrega Core.
    
- Supervisor: coordina los componentes, sin administrar directamente los datos.
    

Así evitamos que cada componente implemente su propia lógica de ordenamiento.

## Cómo trabajaría la implementación

Cada pieza debe entregarse completa, integrada y lista para la siguiente. No te entregaré código para que después tengas que reemplazar métodos manualmente.

También establecería tres controles:

1. Compatibilidad: no destruir ni reinicializar tu SQLite actual.
    
2. Continuidad: los trabajos pendientes y los archivos existentes deben conservarse.
    
3. Validación: cada componente debe superar sus pruebas antes de avanzar al siguiente.
    

Mi recomendación es comenzar con `RESA_PIPELINE_CORE.py` v1.2.0 como primera entrega, incluyendo su migración compatible, API pública y pruebas de integridad. Después construimos Provider y Listener sobre ese contrato estable.

Ese orden nos da la mayor consistencia y evita tener que rehacer piezas por cambios posteriores.