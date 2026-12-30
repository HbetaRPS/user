GASPAR COMMON LANGUAGE UPDATE
==============================

CHANGES TO MAKE
---------------

1. Add:
   Gaspar\config-jsons\common-schema\gaspar-common-schema-v1.0.json

2. Replace/update the system JSONs so they use:
   gaspar.system_name
   gaspar.schema_version
   program.name
   program.type
   program.mode
   program.enabled

3. Keep system-specific configuration inside each program's own JSON.

4. config-gaspar-json-updater.json is the authorization boundary:
   only JSONs listed under reconciliation.managed_jsons may be modified.

5. A managed JSON can have explicit reconciliation rules.
   A JSON being present in system-jsons does NOT automatically authorize
   the JSON Updater to modify it.

6. config-master.json remains under:
   Gaspar\config-jsons\other system-jsons\

7. All operational system JSONs remain under:
   Gaspar\config-jsons\system-jsons\

8. The common schema is a LANGUAGE CONTRACT, not a controller and not
   a configuration file.

IMPORTANT
---------

The supplied config-gaspar-json-updater.json currently enables management
of config-gaspar-index-updater.json.

Ponchador is listed but disabled for automatic reconciliation until its
specific fields and ownership rules are deliberately defined.

This package does not replace the Python programs themselves. The programs
must also be updated to read the common fields and validate schema_version.
