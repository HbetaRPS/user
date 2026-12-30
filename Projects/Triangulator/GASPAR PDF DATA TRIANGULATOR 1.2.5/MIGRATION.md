# Migración SQLite

La versión 1.2.2 agrega la migración 4 con definiciones versionadas de reglas y registros de revisión de candidatos. Conserva las reglas anteriores como variables y mantiene intactas las versiones publicadas. Antes de migrar se crea un respaldo SQLite verificado. Las listas nuevas requieren revisión explícita.

La versión 1.2.0 conserva las tablas originales y la migración 1. Antes de aplicar la migración 2 crea un respaldo SQLite mediante la API de copia de seguridad y comprueba su integridad.

La migración 2 agrega configuración de formatos, versiones congeladas, validadores de campo, sugerencias de aprendizaje, coordenadas de palabras, manifiestos de lotes, índices, decisiones de revisión y registros de triangulación. No transforma los ejemplos heredados sin procedencia en evidencia confirmada.

Después se ejecutan `PRAGMA integrity_check` y `PRAGMA foreign_key_check`. La copia entregada conserva un perfil y tres campos. Se compararon todas las tablas de la base 1.1.0, salvo el registro de migraciones, mediante conexiones de solo lectura.

## Recuperación

1. Cierra todas las instancias de la aplicación.
2. Conserva una copia de la base actual y sus archivos asociados.
3. Copia el respaldo deseado de `settings/backups/` a un directorio separado.
4. Para volver a la versión anterior, utiliza ese respaldo en una copia de la instalación correspondiente. Evita abrir una base nueva con una versión antigua sin verificar compatibilidad.

El respaldo contiene datos de usuario. Protégelo igual que la base principal.

Para comparar una base original y una copia migrada

~~~powershell
& $python tests/verify_migration.py "ruta-original.sqlite3" "ruta-migrada.sqlite3"
~~~
