# Rush Execution System Access — Contrato propuesto del backend

**Versión:** 0.1 · **Estado:** propuesta para revisión, no implementación existente  
**Base observada en el HTML adjunto:** navegación `Inicio`, `Mis casos`, `Notificaciones`, `Deudores`, `Cuentas`, `Configuración`; perfil del deudor con resumen, intereses, plan de pago, pagos, gastos, validación, notas, eventos, contactos, documentos, relación de caso, litigios, tareas y expediente. El HTML original presenta datos de muestra; no define autenticación, permisos, reglas de negocio ni fuente de datos. Todo lo no explicitado abajo se marca como propuesta.

## 1. Principios

- API REST JSON bajo `/api/v1`.
- Fechas en ISO 8601 (`YYYY-MM-DD` o timestamp con zona horaria); dinero como decimal string (`"12824.67"`) para evitar errores de punto flotante.
- Identificadores opacos y estables; no depender del nombre del deudor como clave.
- Paginación por cursor o `page`/`page_size`; filtro y orden explícitos.
- El frontend no es fuente de verdad para balances, permisos, estados o auditoría.
- Los datos sensibles de deudores, teléfonos, documentos y expedientes requieren control de acceso por rol y registro de auditoría.
- En producción, retirar los datos demo del HTML y obtenerlos solo del API.

## 2. Convenciones de la respuesta

Éxito:
```json
{
  "data": {},
  "meta": { "request_id": "req_01...", "timestamp": "2026-10-26T14:35:00Z" }
}
```

Lista:
```json
{
  "data": [],
  "meta": {
    "request_id": "req_01...",
    "page": 1,
    "page_size": 25,
    "total": 120
  }
}
```

Error:
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "La solicitud contiene campos inválidos.",
    "details": [{ "field": "civil_case_number", "issue": "Formato inválido." }],
    "request_id": "req_01..."
  }
}
```

Códigos HTTP recomendados: `200` lectura/actualización, `201` creación, `202` tarea asíncrona, `204` borrado lógico sin cuerpo, `400` solicitud mal formada, `401` no autenticado, `403` sin permiso, `404` inexistente o no visible, `409` conflicto/versión, `422` validación de negocio, `429` límite de peticiones, `500` error inesperado.

## 3. Recursos principales

### Usuario y sesión

`GET /api/v1/me` — perfil del usuario autenticado, roles y permisos efectivos.  
`GET /api/v1/navigation` — módulos habilitados para ese usuario (opcional si los permisos se entregan en `/me`).

Ejemplo:
```json
{
  "data": {
    "id": "usr_123",
    "display_name": "Hamilton R Betancourt Hernandez",
    "roles": ["case_manager"],
    "permissions": ["cases:read", "debtors:read", "notifications:write"]
  }
}
```

**Autenticación propuesta:** OIDC/OAuth 2.1 con proveedor corporativo, Authorization Code + PKCE para navegador. Cookies de sesión `HttpOnly`, `Secure`, `SameSite` son una alternativa si frontend y API comparten dominio. No guardar bearer tokens en `localStorage`. Aplicar CSRF si se usan cookies.

### Inicio / dashboard

`GET /api/v1/dashboard/summary`

Respuesta sugerida:
```json
{
  "data": {
    "active_payment_plans": 24,
    "unread_notifications": 2,
    "next_due_date": "2026-11-02",
    "recent_cases": [
      {
        "case_id": "case_313208547",
        "debtor_id": "deb_456",
        "debtor_name": "EDWARD RODRIGUEZ CENTENO",
        "civil_case_number": "ADCI2015-00177",
        "court": "SAN SEBASTIAN",
        "status": "active_payment_plan",
        "balance": "12824.67",
        "currency": "USD"
      }
    ],
    "upcoming_events": []
  }
}
```

`active_payment_plans` y `unread_notifications` deben calcularse en servidor según permisos del usuario. Definir si los contadores reflejan toda la cartera o solo los registros asignados.

### Casos

- `GET /api/v1/cases?query=&status=&court=&page=1&page_size=25&sort=-updated_at`
- `POST /api/v1/cases`
- `GET /api/v1/cases/{case_id}`
- `PATCH /api/v1/cases/{case_id}`
- `GET /api/v1/cases/{case_id}/statement`
- `GET /api/v1/cases/{case_id}/events`
- `GET /api/v1/cases/{case_id}/documents`
- `POST /api/v1/cases/{case_id}/documents`

Objeto `Case` sugerido:
```json
{
  "id": "case_313208547",
  "external_case_id": "313208547",
  "rps_number": "MCM0034637",
  "debtor_id": "deb_456",
  "civil_case_number": "ADCI2015-00177",
  "court": { "name": "SAN SEBASTIAN", "room": "0001" },
  "case_type": "Cobro de Dinero",
  "legal_status": "judgment_in_favor",
  "litigation_status": "none",
  "account_status": "active_payment_plan",
  "balance": "12824.67",
  "currency": "USD",
  "opened_on": "2015-04-28",
  "updated_at": "2026-10-26T14:35:00Z",
  "version": 1
}
```

Estados internos recomendados (ajustar a vocabulario del sistema fuente): `open`, `active_payment_plan`, `in_litigation`, `archived`, `deleted`. No mezclar `legal_status`, `litigation_status` y `account_status` en un único campo.

### Deudores

- `GET /api/v1/debtors?query=&page=1&page_size=25`
- `POST /api/v1/debtors`
- `GET /api/v1/debtors/{debtor_id}`
- `PATCH /api/v1/debtors/{debtor_id}`
- `GET /api/v1/debtors/{debtor_id}/cases`
- `GET /api/v1/debtors/{debtor_id}/contacts`

Objeto `Debtor` sugerido:
```json
{
  "id": "deb_456",
  "full_name": "EDWARD RODRIGUEZ CENTENO",
  "phones": [],
  "addresses": [],
  "created_at": "2026-10-26T14:35:00Z",
  "updated_at": "2026-10-26T14:35:00Z",
  "version": 1
}
```

Minimizar la exposición de PII en listas; entregar teléfonos/direcciones solo cuando el permiso lo autorice. Evitar búsquedas abiertas sin límite.

### Perfil del caso y pestañas

El perfil en el HTML contiene estas áreas. Cada pestaña debe cargar su recurso por separado para reducir carga y controlar permisos:

| Pestaña UI | Endpoint propuesto | Modelo base |
|---|---|---|
| Resumen | `GET /cases/{id}` + `GET /debtors/{id}` | Caso, deudor, acreedores, abogados, clasificación |
| Intereses | `GET /cases/{id}/interest` | saldo principal, tasa, cálculo, periodos |
| Plan Pago | `GET /cases/{id}/payment-plan` | frecuencia, cuota, vigencia, estado |
| Pagos | `GET /cases/{id}/payments` | fecha, importe, estado, referencia |
| Gastos | `GET /cases/{id}/expenses` | tipo, fecha, importe, aprobación |
| Validación | `GET /cases/{id}/validations` | regla, estado, resultado, fecha |
| Notas | `GET /cases/{id}/notes?query=` | tipo, categoría, código, asunto, comentarios |
| Eventos | `GET /cases/{id}/events` | tipo, fecha, descripción, actor |
| Contactos | `GET /debtors/{id}/contacts` | teléfono/email, tipo, preferencia, verificación |
| Documentos | `GET /cases/{id}/documents` | nombre, tipo, tamaño, estado, URL temporal |
| Relación Caso | `GET /cases/{id}/relationships` | relación, caso relacionado |
| Litigios | `GET /cases/{id}/litigations` | estado, tribunal, abogado, fechas |
| Tareas | `GET /cases/{id}/tasks` | título, asignado, vencimiento, estado |
| Expediente | `GET /cases/{id}/docket` | entradas cronológicas y referencias documentales |

Rutas de escritura relacionadas:
- `POST /cases/{id}/notes`, `PATCH /cases/{id}/notes/{note_id}`
- `POST /cases/{id}/tasks`, `PATCH /cases/{id}/tasks/{task_id}`
- `POST /cases/{id}/documents` para carga; `DELETE /cases/{id}/documents/{document_id}` debe ser borrado lógico y auditado.
- Pagos, intereses y balances deben modificarse mediante servicios de negocio específicos, no por un `PATCH` genérico del perfil.

### Notificaciones

- `GET /api/v1/notifications?unread=true&page=1&page_size=25`
- `PATCH /api/v1/notifications/{notification_id}` con `{ "read_at": "2026-10-26T14:35:00Z" }`
- `POST /api/v1/notifications/mark-read` con `{ "notification_ids": ["ntf_1","ntf_2"] }`

La operación masiva debe verificar que cada notificación pertenece al usuario. Idempotente: marcar como leída dos veces debe ser seguro.

### Cuentas y estados de cuenta

- `GET /api/v1/accounts/summary`
- `GET /api/v1/accounts?query=&status=&page=1&page_size=25`
- `GET /api/v1/cases/{case_id}/statement`
- `GET /api/v1/cases/{case_id}/payments`
- `GET /api/v1/cases/{case_id}/expenses`

Balance devuelto por servidor con `currency`, `as_of` y definición del cálculo. No recalcular el balance en el navegador. El estado de cuenta puede responder con JSON o con URL temporal de PDF; acordar formato con el frontend.

### Configuración

- `GET /api/v1/me/preferences`
- `PATCH /api/v1/me/preferences`

Ejemplo de body:
```json
{ "display_name": "Nombre visible", "locale": "es-PR", "compact_mode": false }
```

Preferencias de UI no deben cambiar permisos ni identidad legal del usuario.

## 4. Reglas de validación y consistencia

- Validar longitud, tipo, enumeraciones y referencias en servidor.
- `balance` y `amount`: decimal positivo o negativo solo donde el dominio lo permita; moneda ISO 4217.
- `civil_case_number` no tiene por qué ser globalmente único; confirmar reglas de unicidad con la fuente oficial.
- `court` debería ser una entidad normalizada más un texto original para preservar datos importados.
- `PATCH` acepta solo campos modificables por ese rol; ignorar campos desconocidos no es recomendable: devolver `422`.
- Usar `version` o `ETag`/`If-Match` para evitar sobrescribir cambios concurrentes; responder `409` ante conflicto.
- Las cargas deben limitar tipo y tamaño, analizar malware, almacenar fuera del webroot y entregar enlaces de descarga con expiración.
- Registrar quién consultó/modificó PII, notas, documentos, litigios y expedientes. No incluir cuerpos de documentos ni PII innecesaria en logs.

## 5. Seguridad y permisos mínimos sugeridos

Permisos granulares de ejemplo:
- `dashboard:read`
- `cases:read`, `cases:create`, `cases:update`, `cases:archive`
- `debtors:read`, `debtors:update`
- `payments:read`, `payments:manage`
- `notes:read`, `notes:create`, `notes:update`
- `documents:read`, `documents:upload`, `documents:delete`
- `notifications:read`, `notifications:write`
- `accounts:read`
- `settings:read`, `settings:update`
- `audit:read`

Aplicar autorización por objeto además del rol: un usuario con `cases:read` no debe poder consultar cualquier `case_id` si no está autorizado para ese expediente. Registrar eventos de auditoría para exportaciones CSV, descargas, cambios de estado y modificaciones.

## 6. Contrato de búsqueda, paginación y exportación

Búsqueda:
`GET /api/v1/debtors?query=edward&page=1&page_size=25`

- Normalizar espacios y acentos con una estrategia documentada.
- Límite recomendado inicial: `page_size <= 100`.
- Devolver `total` o cursores y filtros aplicados.
- Aplicar rate limiting y registrar exportaciones.
- Para exportación pequeña, `GET /api/v1/debtors/export?format=csv&query=...` puede devolver CSV; para grandes volúmenes, `POST /api/v1/exports` → `202` con `job_id`, luego `GET /api/v1/exports/{job_id}` y descarga autorizada con URL temporal.

## 7. Secuencia de carga recomendada para el frontend

1. Autenticar sesión y pedir `GET /me`.
2. Pedir `GET /dashboard/summary` para Inicio.
3. Al entrar a Mis casos o Deudores, consultar la lista paginada con filtros.
4. Al abrir un perfil, pedir el caso y el deudor; cargar cada pestaña bajo demanda.
5. Al marcar notificaciones leídas, enviar `PATCH` o la operación masiva y actualizar la UI solo tras respuesta exitosa.
6. Mostrar estados `loading`, `empty`, `error` y botón de reintento por pestaña.
7. Nunca presentar como guardado un cambio local si la API no confirmó éxito.

## 8. Preguntas que deben resolverse antes de implementar

1. ¿Cuál es la fuente de verdad: base de datos propia, CRM/servicio existente o importación de otro sistema?
2. ¿Cómo se autentican los usuarios y qué roles existen?
3. ¿`Caso ID`, `RPS` y `Caso civil` corresponden a claves distintas? ¿Cuál es la clave primaria real?
4. ¿Cómo se calculan balances, intereses, gastos y pagos, y qué sistema puede modificarlos?
5. ¿Cuáles son los estados oficiales y qué significa exactamente “Borrados” frente a “Archivados”?
6. ¿Dónde residen documentos y expediente; qué formatos y límites se permiten?
7. ¿Qué operaciones requieren aprobación, doble control o auditoría reforzada?
8. ¿Debe la API devolver datos en español, inglés o ambos?
9. ¿Qué alcance de datos tiene cada usuario: todos los casos, casos asignados o por equipo?
10. ¿Qué retención, cifrado, auditoría y políticas de privacidad aplican a la información de deudores?

## 9. Alcance del HTML entregado

El HTML funcional es un prototipo autónomo: navegación principal, pestañas del perfil, búsqueda y filtros, vista de casos, directorio de deudores, notificaciones marcables como leídas, cuentas, preferencias locales y exportación CSV de datos demo. No llama a una API ni persiste datos. Los botones que requieren backend muestran un aviso de integración pendiente; no simulan una operación de servidor exitosa.
