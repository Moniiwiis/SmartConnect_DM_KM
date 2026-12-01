# Guía de Pruebas en Apidog · SmartConnect (Entrega 2 / Clase 3)

## 1. Preparación local e inicialización

```powershell
.\.venv\Scripts\Activate.ps1
python manage.py migrate
python manage.py loaddata fixtures/datos_iniciales.json
python manage.py seed_demo
python manage.py runserver
```

### Cuentas de prueba creadas (`seed_demo`)
Todas usan la contraseña **`SmartConnect2026!`**:

| Usuario | Rol / Vínculo | Qué demuestra |
| --- | --- | --- |
| `superadmin` | Staff / Superuser | Acceso completo a los 4 CRUD maestros y Django Admin (`/admin/`). |
| `camila_admin` | Persona: Camila Rojas (`TER-001` y `TER-002` `administrador`, y `propietario_administrador` de `Depto 101`) | Gestiona terrenos, viviendas y puntos de acceso de `TER-001` y `TER-002`; recibe `403` si intenta asignar en `Casa 12` (donde no es propietaria administradora). |
| `diego_prop` | Persona: Diego Morales (`propietario_administrador` en `Casa 12`, `arrendatario` en `Depto 402`) | Puede asignar personas en `Casa 12` (`201`), recibe `403` al intentar asignar en `Depto 402` o modificar puntos de acceso, y `400` ante duplicados. |
| `valentina_arr` | Persona: Valentina Soto (`arrendatario` en `Casa 12`, `propietario_administrador` en `Depto 402`) | Puede asignar en `Depto 402` y recibe `403` en `Casa 12`. |
| `tomas_conv` | Persona: Tomás Herrera (`conviviente` en `Casa 12`) | Solo consulta sus propios datos, su vivienda y los accesos permitidos (`403` al intentar modificar). |

## 2. Importar colección en Apidog

1. Abrir **Apidog** -> **Importar** -> formato **Postman**.
2. Seleccionar [`apidog/SmartConnect_Entrega2_JWT.postman_collection.json`](../apidog/SmartConnect_Entrega2_JWT.postman_collection.json).
3. En las carpetas protegidas se usa el header `Authorization: Bearer {{access_token}}`.

## 3. Flujo de demostración para la revisión (30 pts)

### A. Login JWT, renovación y 401 sin token
1. `GET /api/viviendas/` **sin** header `Authorization` -> **`401 Unauthorized`**.
2. `POST /api/token/` con `{"username": "camila_admin", "password": "SmartConnect2026!"}` -> **`200 OK`** (`access` y `refresh`). Copiar `access` en `{{access_token}}` y `refresh` en `{{refresh_token}}`.
3. `POST /api/token/refresh/` con `{"refresh": "{{refresh_token}}"}` -> **`200 OK`** con nuevo `access`.

### B. Cuatro CRUD maestros integrados (con token `camila_admin` o `superadmin`)
- **Personas:** `/api/personas/` (`GET`, `POST`, `PUT`, `PATCH`, `DELETE` cuando no administra terrenos; intentar `DELETE /api/personas/1/` devuelve `400` porque administra terrenos).
- **Terrenos:** `/api/terrenos/` (`GET` lista/detalle, `POST` como `superadmin`, `PATCH`/`DELETE` según relaciones).
- **Viviendas:** `/api/viviendas/` (`GET` lista/detalle, `POST`, `PUT`, `PATCH`, `DELETE`).
- **Puntos de acceso:** `/api/puntos-acceso/` (`GET`, `POST`, `PUT`, `PATCH`, `DELETE`, probando también validación de `es_compartido` vs `vivienda`).

### C. Operación del negocio y pruebas de permisos (`403` y `400`)
1. Iniciar sesión como **`diego_prop`** (`POST /api/token/`).
2. **Caso válido (`201 Created`):** `POST /api/participaciones/` asignando a `persona: 1` (o una persona nueva creada por staff) en `vivienda: 1` (`Casa 12`, donde Diego es `propietario_administrador`). Verificar con `GET /api/viviendas/1/` que quedó persistido con `incorporado_por = Diego`.
3. **Caso rechazado por duplicado (`400 Bad Request`):** repetir el mismo `POST /api/participaciones/` -> rechaza por duplicado y mantiene intacta la BD.
4. **Caso rechazado por falta de autoridad (`403 Forbidden`):** con el token de `diego_prop`, enviar `POST /api/participaciones/` sobre `vivienda: 3` (`Depto 402`, donde Diego solo es `arrendatario`) -> **`403 Forbidden`** y BD intacta.
5. **Alcance por punto de acceso (`403 Forbidden`):** con el token de `diego_prop`, consultar `GET /api/puntos-acceso/` (ve `PA-TER1-PORTON`, `PA-TER1-C12`, `PA-TER2-BARRERA`, `PA-TER2-D402`) e intentar `POST /api/puntos-acceso/` -> **`403 Forbidden`**.
