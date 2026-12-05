# Supuestos, Decisiones de Diseño y Reglas · SmartConnect

Este documento resume las decisiones de diseño acumulativas del proyecto (**Clases 2, 3 y 4**) para el equipo **DM** y **KM**.

## 1. Modelo relacional y roles del dominio

- **Personas (`Person`):** vinculadas `0..1:1` con `User` de Django para autenticar solicitudes vía JWT.
- **Terrenos y Viviendas (`Terrain`, `Dwelling`, `DwellingMembership`):** relación `N:M` entre personas y viviendas con rol (`propietario_administrador`, `propietario`, `arrendatario`, `conviviente`).
- **Trabajadores (`TerrainWorker`):** relación `N:M` entre persona y terreno con `cargo`, vigencia y estado `activo`, permitiendo autorizar accesos sin requerir una vivienda asociada.
- **Puntos de acceso (`AccessPoint`):** pertenecen a un `Terrain` (`1:N`) y opcionalmente a una `Dwelling` (`es_compartido=false` si es puerta privada, `es_compartido=true` con `vivienda=null` si es portón o barrera común).

## 2. Semillas idempotentes (`seed_demo`)

El comando `python manage.py seed_demo` ejecuta toda la carga dentro de una transacción atómica usando `get_or_create` sobre claves estables (`rut`, `codigo`, `(terreno, codigo_unidad)`, etc.):
- Carga **100 registros** en `Person`, `Terrain`, `Dwelling` y `AccessPoint`, además de **24 intentos históricos** en `TER-001` y `TER-002` para demostrar orden y paginación de 3 páginas (`PAGE_SIZE=10`).
- Incluye escenarios específicos: residente autorizado (`diego_prop`), trabajador sin vivienda (`trabajador_demo`), usuario sin autorización (`usuario_sin_permiso`) y administradora de terreno (`camila_admin`).
- Al ejecutarse dos o más veces consecutivas, **no duplica ningún registro**.

## 3. Operación de control de acceso (`POST /api/intentos-acceso/`)

1. **Identidad desde el servidor:** el endpoint solo recibe `{"acceso": <id>}`. `persona`, `fecha`, `resultado`, `motivo` y `apertura_simulada` se calculan en el servidor (nunca se aceptan desde el cliente).
2. **Validaciones previas:**
   - Sin token → `401 Unauthorized`.
   - Cuenta sin `Person` vinculada → `403 Forbidden`.
   - Falta o formato inválido de `acceso` → `400 Bad Request`.
   - `AccessPoint` inexistente → `404 Not Found`.
3. **Evaluación (`evaluar_intento_acceso`):**
   - Verifica que el punto de acceso y el terreno estén activos, que exista una `AccessAuthorization` vigente (`permitido=True`) y que el respaldo del origen (`DwellingMembership`, `TerrainWorker` o `Terrain.administrador`) siga activo.
   - Guarda siempre el intento en `AccessAttempt` y responde **`201 Created`** tanto si es `permitido` como `denegado`.
   - `apertura_simulada` refleja autorización lógica del servidor, diferenciándose de una futura confirmación física del dispositivo.
4. **Inmutabilidad:** los usuarios comunes reciben **`403 Forbidden`** ante `PUT`/`PATCH`/`DELETE` sobre `/api/intentos-acceso/`.

## 4. Historial con permisos, filtros, orden y paginación (`GET /api/intentos-acceso/`)

- **Alcance de lectura:**
  - `is_staff`: ve todo el historial.
  - Administrador de terreno (`camila_admin`): ve sus intentos y todos los ocurridos en los terrenos que administra.
  - Residente o trabajador (incluso `propietario_administrador` de vivienda): solo ve **sus propios** intentos (`403` si intenta consultar un `id` ajeno).
- **Filtros (aplicados después del filtro de permisos):** `?persona=<id>`, `?acceso=<id>`, `?resultado=permitido|denegado`, `?fecha_desde=YYYY-MM-DD`, `?fecha_hasta=YYYY-MM-DD`.
- **Orden y paginación:** `order_by("-fecha", "-id")` con `PageNumberPagination` (`PAGE_SIZE = 10`).
