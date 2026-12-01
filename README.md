# SmartConnect_DM_KM

API RESTful desarrollada con **Django**, **Django REST Framework** y **SimpleJWT** para el proyecto **SmartConnect** (Control de acceso a terrenos y viviendas — Unidad 3, Avances 1 y 2).

## Documentación del proyecto

- [Diagrama Entidad–Relación actualizado](docs/diagrama_er_v1.md)
- [Supuestos, permisos y decisiones de diseño](docs/supuestos_y_diseno.md)
- [Guía de pruebas en Apidog (JWT, 4 CRUD y operación de negocio)](docs/guia_apidog.md)
- [Colección importable para Apidog (Entrega 2 · JWT)](apidog/SmartConnect_Entrega2_JWT.postman_collection.json)

## Estructura de apps y rutas

- `config/`: configuración general (`JWTAuthentication`, `IsAuthenticated` por defecto) y rutas `POST /api/token/`, `POST /api/token/refresh/`.
- `people/`: maestro **Personas** (`Person` → `people_person`, vinculada `1:1` opcional a `User`) → `/api/personas/`.
- `properties/`: maestros **Terrenos** (`Terrain` → `properties_terrain`), **Viviendas** (`Dwelling` → `properties_dwelling`) y la operación de negocio **Participaciones** (`DwellingMembership` → `properties_dwellingmembership`) → `/api/terrenos/`, `/api/viviendas/`, `/api/participaciones/`.
- `access/`: maestro **Puntos de acceso** (`AccessPoint` → `access_accesspoint`) → `/api/puntos-acceso/`.
- `fixtures/datos_iniciales.json`: datos ficticios iniciales de personas, terrenos, viviendas, participaciones y puntos de acceso.

## Instalación, migraciones y datos de prueba

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py loaddata fixtures/datos_iniciales.json
python manage.py seed_demo
python manage.py runserver
```

Cuentas generadas por `seed_demo` (contraseña `SmartConnect2026!`):
- `superadmin` (staff/admin)
- `camila_admin` (Camila Rojas — administra `TER-001` y `TER-002`)
- `diego_prop` (Diego Morales — `propietario_administrador` en `Casa 12`, `arrendatario` en `Depto 402`)
- `valentina_arr` (Valentina Soto — `propietario_administrador` en `Depto 402`, `arrendatario` en `Casa 12`)
- `tomas_conv` (Tomás Herrera — `conviviente` en `Casa 12`)

## Pruebas automatizadas

```powershell
python manage.py test -v 2
```
