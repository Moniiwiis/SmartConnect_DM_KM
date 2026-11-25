# Supuestos, Decisiones de Diseño y Reparto · SmartConnect

Este documento registra los supuestos declarados por el equipo (**DM** y **KM**), las cardinalidades de la **Entrega 1 (Clase 2)** y las reglas de **autenticación JWT, permisos y operación del negocio de la Entrega 2 (Clase 3)**.

## 1. Decisiones de diseño del modelo de datos

### ¿Una vivienda puede tener varios propietarios?
**Sí.** La relación entre `Person` (`people_person`) y `Dwelling` (`properties_dwelling`) es **muchos a muchos (`N:M`)**, resuelta mediante `DwellingMembership` (`properties_dwellingmembership`).
- Permite copropietarios (`propietario_administrador` y `propietario`), `arrendatario` y `conviviente` en una misma vivienda.
- Permite que una persona participe en varias viviendas de distintos terrenos con roles diferentes (por ejemplo, Diego Morales es `propietario_administrador` en `Casa 12` de `TER-001` y `arrendatario` en `Depto 402` de `TER-002`).

### ¿Cómo se diferencia administrar un terreno de administrar una vivienda?
- **Administrador del terreno (`Terrain.administrador`):** gestiona terrenos, viviendas y puntos de acceso del terreno (`TER-001`, `TER-002`).
- **Propietario administrador de vivienda (`DwellingMembership.rol = 'propietario_administrador'`):** tiene autoridad sobre las asignaciones de personas en **esa vivienda específica**. No puede asignar residentes en una vivienda donde solo es `arrendatario`, ni un administrador de terreno puede suplantar al `propietario_administrador` al incorporar residentes en una vivienda.

### ¿Cómo se modelan los puntos de acceso (Entrega 2)?
El cuarto maestro (`AccessPoint` en `access/models.py`, tabla `access_accesspoint`) pertenece obligatoriamente a un `Terrain` (`1:N`) y opcionalmente a una `Dwelling` (`0..1:N`):
- `vivienda = null` y `es_compartido = true`: acceso común del terreno (portón principal, barrera vehicular).
- `vivienda != null` y `es_compartido = false`: acceso privado de una vivienda específica (debe pertenecer al mismo terreno).
`AccessPointSerializer` rechaza (`400 Bad Request`) combinaciones incoherentes (por ejemplo, asignar vivienda con `es_compartido = true`, o elegir una vivienda de otro terreno).

## 2. Identidad JWT, permisos y operación de negocio (Entrega 2 / Clase 3)

### Autenticación JWT y vinculación `User` ↔ `Person`
- Configurada con `djangorestframework-simplejwt` en [config/settings.py](file:///c:/Users/dayna/Desktop/SmartConnect_DM_KM/config/settings.py) (`JWTAuthentication` e `IsAuthenticated` por defecto).
- Rutas públicas de login y renovación en [config/urls.py](file:///c:/Users/dayna/Desktop/SmartConnect_DM_KM/config/urls.py): `POST /api/token/` y `POST /api/token/refresh/`.
- Cada cuenta `User` de Django puede vincularse `1:1` a un `Person` mediante `Person.user` (`null=True, blank=True`), identificando a `request.user.persona` en cada petición.
- Toda petición sin token válido a cualquier maestro u operación responde **`401 Unauthorized`**.

### Alcance de permisos por recurso (`403 Forbidden` fuera de alcance)
- **Personas (`/api/personas/`):** `is_staff` opera sin restricciones; un usuario común solo consulta/edita su propio perfil o personas bajo su alcance de administración, y recibe `403` ante otros registros. Eliminar una persona que administra un terreno responde `400` (`ProtectedError` controlado).
- **Terrenos (`/api/terrenos/`):** solo `is_staff` crea terrenos; un administrador gestiona solo los suyos; residentes solo consultan los terrenos donde participan y reciben `403` si intentan modificar o consultar un terreno ajeno.
- **Viviendas (`/api/viviendas/`) y Puntos de acceso (`/api/puntos-acceso/`):** solo `is_staff` o el `administrador` del terreno crean, editan o eliminan; residentes solo ven en el listado las viviendas donde participan, los puntos compartidos de su terreno y los puntos privados de su vivienda (y reciben `403` si intentan acceder al punto privado de otra vivienda o modificar cualquier recurso).

### Operación del negocio: Asignar persona a una vivienda (`POST /api/participaciones/`)
1. **Regla de autoridad (`403 Forbidden`):** solo `is_staff` o un `propietario_administrador` activo de la `vivienda` destino puede crear/modificar/eliminar participaciones. Se registra automáticamente `incorporado_por = request.user.persona`.
2. **Regla de no duplicidad (`400 Bad Request`):** la restricción única `(persona, vivienda)` impide asignar dos veces a la misma persona en la misma vivienda, conservando intacto el estado de la BD.

## 3. Entidades previstas en ER para próximas entregas
- `TERRAIN_WORKER`: trabajadores del terreno sin vivienda asociada.
- `CREDENTIAL`: tarjetas o llaveros RFID con `uid` único y estado.
- `ACCESS_AUTHORIZATION` y `ACCESS_ATTEMPT`: reglas de autorización y trazabilidad de intentos de apertura (incluyendo credenciales desconocidas, proximidad app y confirmación del dispositivo).
