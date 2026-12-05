# Informe Técnico · SmartConnect

> [!NOTE]
> Antes de exportar este documento a PDF (`docs/Informe_SmartConnect.pdf`), reemplaza los campos entre corchetes `[...]` con los nombres reales de ambos integrantes, sección, URL HTTPS de AWS, capturas de pruebas remotas y el hash del commit final.

---

## 1. Portada e identificación
- **Proyecto:** SmartConnect — API RESTful de Control de Acceso Residencial
- **Asignatura:** Programación Back End (`TI3041`)
- **Sección:** P2-C1
- **Docente:** Javier Ahumada
- **Integrantes:** Dayna Muñoz (DM), Krishna Marambio (KM)
- **Fecha de entrega:** 15/12/2026

---

## 2. Contexto, problema y objetivo del sistema
**SmartConnect** centraliza la administración del acceso residencial para múltiples terrenos o condominios que contienen casas o departamentos y distintos puntos de ingreso (portones vehiculares, puertas peatonales y barreras).

El sistema resuelve la necesidad de:
1. Representar relaciones entre personas, terrenos, viviendas (propietario administrador, propietario, arrendatario y conviviente) y trabajadores sin vivienda asociada.
2. Controlar la identidad y permisos de acceso mediante **tres medios**: credencial **RFID (UID)** desde un lector simulado, solicitud **móvil** autenticada con JWT e **invitación temporal con código QR** de un solo uso.
3. Registrar un historial confiable e inmutable de todos los intentos (permitidos y denegados), diferenciando la autorización lógica del servidor de la apertura física (**el lector, la cercanía móvil y la apertura de puertas son simulados**; un resultado `permitido` no confirma apertura física del dispositivo).

---

## 3. Arquitectura y organización del proyecto

El proyecto sigue una arquitectura modular en Django + Django REST Framework:
- **`config/`**: configuración global (`settings.py` con variables `.env`), paginación y ordenamiento estable (`pagination.py`), endpoint `/api/info/` y manejadores JSON `handler404`/`handler500` (`views.py`), y enrutamiento central (`urls.py`).
- **`people/`**: gestión de `Person` (`models.py`), vínculo opcional `1:1` con `User`, permisos (`permissions.py`), validaciones (`serializers.py`), CRUD (`/api/personas/`) y comando idempotente `seed_demo`.
- **`properties/`**: gestión de `Terrain` (incluyendo `duracion_invitacion_minutos`), `Dwelling`, `DwellingMembership` (asignación con validación de autoridad y no duplicidad) y `TerrainWorker`.
- **`access/`**: gestión de `AccessPoint`, `AccessReader`, `Credential` (UID), `AccessAuthorization`, `Invitation`, `InvitationDurationAudit` y `AccessAttempt`, junto con los flujos de ingreso `/api/accesos/uid/`, `/api/accesos/movil/`, `/api/accesos/invitacion/` y `/api/intentos-acceso/`.

### Recorrido de una solicitud de acceso

```mermaid
flowchart LR
    C["Cliente (Apidog / Lector / Invitado QR)"] --> R["Router URLs (config/urls.py)"]
    R --> A["Autenticación (JWT / ReaderDeviceAuthentication / AllowAny)"]
    A --> P["Permisos de dominio (permissions.py)"]
    P --> S["Serializer (validación de entrada)"]
    S --> L["Lógica de negocio (evaluar_intento_acceso / transacción atómica QR)"]
    L --> M["ORM y BD SQLite (AccessAttempt / Invitation)"]
    M --> RES["Respuesta HTTP (201, 400, 401, 403, 404) + JSON"]
```

---

## 4. Modelo de base de datos
El diagrama Entidad–Relación actualizado y la especificación del modelo físico se encuentran en [diagrama_er_v1.md](diagrama_er_v1.md) (e imagen visual `docs/MER.png`).

Resumen de relaciones clave:
- `AUTH_USER` ↔ `PERSON` (`0..1:0..1`): separa identidad de login de los datos del dominio.
- `PERSON` → `TERRAIN` (`1:N`): cada terreno tiene un administrador responsable (`on_delete=PROTECT`).
- `PERSON` ↔ `DWELLING` (`N:M` vía `DWELLING_MEMBERSHIP`): distingue roles contextuales por vivienda (`propietario_administrador`, `propietario`, `arrendatario`, `conviviente`).
- `PERSON` ↔ `TERRAIN` (`N:M` vía `TERRAIN_WORKER`): habilita trabajadores sin vivienda.
- `ACCESS_POINT`: pertenece a un terreno (`1:N`) y opcionalmente a una vivienda (`0..1:N`, `NULL` para accesos compartidos); vinculado `1:0..1` con `ACCESS_READER`.
- `CREDENTIAL` (`1:N` desde `PERSON`): `uid` único y estado (`activa`, `bloqueada`, `inactiva`, `revocada`).
- `INVITATION` e `INVITATION_DURATION_AUDIT`: controlan código aleatorio único, duración heredada del terreno, recálculo sobre `emitida_en` y trazabilidad de cambios.
- `ACCESS_ATTEMPT`: registra fecha del servidor, punto de acceso, medio (`uid`, `movil`, `qr`), persona o invitado/solicitante, resultado y motivo, sin almacenar tokens ni códigos QR completos.

---

## 5. Endpoints de la API

| Recurso / Operación | Método y Ruta | Autenticación / Roles | Códigos HTTP |
| --- | --- | --- | --- |
| Información del proyecto | `GET /api/info/` | Pública (`AllowAny`) | `200` |
| Login y renovación JWT | `POST /api/token/`, `POST /api/token/refresh/` | Pública (`AllowAny`) | `200`, `401` |
| Maestro Personas | `GET/POST/PUT/PATCH/DELETE /api/personas/` | JWT (staff o alcance propio/admin) | `200`, `201`, `204`, `400`, `401`, `403`, `404` |
| Maestro Terrenos | `GET/POST/PUT/PATCH/DELETE /api/terrenos/` | JWT (staff crea; admin terreno edita) | `200`, `201`, `204`, `400`, `401`, `403`, `404` |
| Duración QR de Terreno | `PATCH /api/terrenos/{id}/duracion-invitacion/` | JWT (`is_staff` o `Terrain.administrador`) | `200`, `400`, `401`, `403`, `404` |
| Maestro Viviendas | `GET/POST/PUT/PATCH/DELETE /api/viviendas/` | JWT (admin terreno gestiona; residente lee su vivienda) | `200`, `201`, `204`, `400`, `401`, `403`, `404` |
| Maestro Puntos de Acceso | `GET/POST/PUT/PATCH/DELETE /api/puntos-acceso/` | JWT (admin terreno gestiona; residente ve permitidos) | `200`, `201`, `204`, `400`, `401`, `403`, `404` |
| Asignar persona a vivienda | `GET/POST/PATCH/DELETE /api/participaciones/` | JWT (`propietario_administrador` de esa vivienda) | `200`, `201`, `204`, `400`, `401`, `403`, `404` |
| Trabajadores y Credenciales | `/api/trabajadores/`, `/api/credenciales/` | JWT (admin terreno / staff gestiona) | `200`, `201`, `204`, `400`, `401`, `403`, `404` |
| Acceso por UID (lector) | `POST /api/accesos/uid/` | Lector (`X-Reader-Code` + `X-Reader-Token`) | `201`, `400`, `401`, `403` |
| Acceso móvil | `POST /api/accesos/movil/` | JWT (usuario con `Person` vinculada) | `201`, `400`, `401`, `403`, `404` |
| Invitaciones temporales | `GET/POST /api/invitaciones/`, `GET .../qr/`, `PATCH .../duracion/`, `POST .../revocar/` | JWT (`propietario_administrador` autorizado / admin terreno) | `200`, `201`, `400`, `401`, `403`, `404` |
| Canje / consulta QR | `POST/GET /api/accesos/invitacion/` | Pública (`AllowAny` + throttling) | `200`, `201`, `400`, `404`, `429` |
| Historial de intentos | `GET /api/intentos-acceso/` | JWT (residente/trabajador ve lo suyo; admin sus terrenos) | `200`, `400`, `401`, `403`, `404` |

---

## 6. Autenticación, roles y permisos
- El login emite `access` y `refresh` vía `SimpleJWT`; las rutas protegidas exigen `Authorization: Bearer <access>`.
- `GET /api/info/`, `POST /api/token/`, `POST /api/token/refresh/` y `/api/accesos/invitacion/` son rutas públicas controladas; `POST /api/accesos/uid/` exige credenciales de lector (`ReaderDeviceAuthentication`) e impide que un JWT de residente suplante identidades RFID.
- **Límites contextuales:** administrar un terreno habilita gestión de viviendas, accesos, credenciales, duración QR e historial de ese terreno; ser `propietario_administrador` solo habilita asignar participantes en esa vivienda e invitar a accesos que tenga autorizados, sin ver el historial de vecinos.

---

## 7. Reglas de negocio e invitaciones temporales
- **UID:** valida lector autenticado, existencia de la credencial, estado `activa` y autorización vigente del titular.
- **Móvil:** identifica a `request.user.persona` y evalúa autorización vigente (residencia, trabajo o administración); la cercanía se asume simulada en el cliente móvil.
- **QR:**
  - Solo `propietario_administrador` autorizado (o admin de terreno) crea invitaciones enviando `nombre_invitado` y `acceso`. El servidor genera `codigo_qr` aleatorio, `link_qr` PNG y calcula `vence_en` usando `Terrain.duracion_invitacion_minutos` (predeterminado `30` min; el cliente no puede imponer duración).
  - Solo el administrador del terreno cambia la duración predeterminada del terreno o ajusta una invitación vigente (validando `1..1440` min, manteniendo `emitida_en` y guardando auditoría en `InvitationDurationAudit`).
  - La revocación la realiza el solicitante o administrador; no se reactivan invitaciones utilizadas, revocadas ni vencidas.
  - El canje público (`POST /api/accesos/invitacion/`) valida puerta, estado y vencimiento dentro de `transaction.atomic()` con `select_for_update()` y actualización condicional (`estado='vigente'`), garantizando **uso único** incluso ante solicitudes simultáneas. En rechazos no revela datos personales y ante puerta incorrecta no consume la invitación.

---

## 8. Paginación, ordenamiento y filtros
- Todas las colecciones usan `SmartConnectPagination` (`PAGE_SIZE = 10` por defecto, configurable con `?page_size=` hasta `100` y `?page=<n>`).
- Todas las colecciones soportan `?ordering=<campo>` y `?ordering=-<campo>` mediante `StableOrderingFilter`, agregando `id` (o `-id`) como desempate estable.
- Orden predeterminado: `id` ascendente en maestros y `(-fecha, -id)` en `/api/intentos-acceso/`.
- Filtros en `/api/intentos-acceso/` (aplicados después del filtro de permisos): `?persona=`, `?acceso=`, `?resultado=`, `?medio=`, `?fecha_desde=YYYY-MM-DD`, `?fecha_hasta=YYYY-MM-DD`.

---

## 9. Validaciones y manejo de errores
- Validaciones implementadas: nombres de mínimo 3 caracteres (`Person`, `Terrain`, `AccessPoint`, `nombre_invitado`), UID único y mínimo 3 caracteres, estados permitidos por `choices`, asociaciones existentes y coherencia de punto de acceso (`vivienda` del mismo `terreno` con `es_compartido=false`), y duraciones positivas (`1..1440`).
- **Errores JSON:** `400` (cuerpos o reglas inválidas), `401` (falta token JWT o credenciales de lector), `403` (acción fuera del alcance o intento de alterar historial) y `404` (objeto inexistente o ruta desconocida con `handler404` JSON bajo `DEBUG=False`).
- **Diferencia clave:** un intento de acceso válido cuyo resultado es **`denegado`** devuelve **`201 Created`** porque el intento se evaluó y quedó registrado correctamente en la BD; en cambio, un JSON malformado o sin autenticación devuelve error `400`/`401`.

---

## 10. Pruebas de funcionamiento desde AWS
*(Completar con las capturas tomadas desde Apidog consumiendo la URL HTTPS en AWS, ocultando tokens, contraseñas y códigos activos):*

1. **UID Permitido:** `[Insertar captura y resultado]`
2. **UID Denegado (credencial bloqueada / desconocida):** `[Insertar captura y resultado]`
3. **Móvil Permitido (incluyendo trabajador sin vivienda):** `[Insertar captura y resultado]`
4. **Móvil Denegado:** `[Insertar captura y resultado]`
5. **QR Permitido (creación, descarga QR y primer canje):** `[Insertar captura y resultado]`
6. **QR Denegado (segundo canje, puerta incorrecta, vencida y revocada):** `[Insertar captura y resultado]`
7. **Ajuste autorizado de duración, concurrencia, validaciones (`400`/`401`/`403`/`404`) y paginación/ordenamiento:** `[Insertar capturas]`

---

## 11. Despliegue y configuración en AWS
- **URL HTTPS pública:** `http://52.203.145.84/`
- **IP pública EC2:** `52.203.145.84`
- **Arquitectura:** Nginx (terminación TLS HTTPS con Let's Encrypt) → socket Unix → Gunicorn → Django (`DEBUG=False`, secretos en `.env` fuera del repositorio). Ver detalles en [guia_despliegue_aws.md](guia_despliegue_aws.md).
- **Evidencias remotas (`/api/info/`, JWT y `handler404` JSON):** `[Insertar capturas]`

---

## 12. Repositorio y aportes de los integrantes
- **URL del repositorio:** `https://github.com/Moniiwiis/SmartConnect_DM_KM`
- **Hash del commit entregado:** `[Insertar hash final]`
- **Flujo Git:** ramas por entrega/tarea (`feature/entrega2-jwt-smartconnect`, `feature/entrega3-accesos-historial`, `feature/evaluacion-sumativa-iv`) con Pull Requests revisados hacia `main`.
- **Aportes:**
  - **Dayna Muñoz (DM):** `[Detallar módulos, pruebas y secciones desarrolladas]`
  - **Krishna Marambio (KM):** `[Detallar módulos, pruebas y secciones desarrolladas]`

---

## 13. Limitaciones y correcciones realizadas
- **Simulación de hardware:** la lectura RFID (`AccessReader`), cercanía móvil y apertura física de puertas (`apertura_simulada`) son simuladas; no se integra hardware físico ni aplicación móvil nativa.
- **Base de datos SQLite:** adecuada para proyecto académico/EC2 inicial; ante concurrencia productiva alta se recomienda migrar a PostgreSQL (AWS RDS) conservando la lógica atómica implementada.
- **Correcciones aplicadas durante el desarrollo:** reemplazo de archivos de Clase 1 incompatibles, ajuste de `ReaderDeviceAuthentication` para responder `401` (en lugar de `403`) ante lectores no autenticados, adición de desempate estable por `id` en ordenamiento dinámico (`StableOrderingFilter`) y `handler404` JSON para `DEBUG=False`.
