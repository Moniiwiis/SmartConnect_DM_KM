# SmartConnect_DM_KM

API RESTful desarrollada con **Django**, **Django REST Framework** y **SimpleJWT** para el proyecto **SmartConnect** (Control de acceso a terrenos y viviendas por **UID**, **móvil** e **invitación QR**).

## URL base en AWS (Despliegue)
- **IP pública EC2:** `52.203.145.84`
- **URL HTTPS pública:** `[Completar tras configurar TLS, ej. https://52-203-145-84.sslip.io o dominio DuckDNS]`
- **Información pública del proyecto:** `GET /api/info/`

## Documentación e informes

- [Informe Técnico completo (Evaluación Sumativa IV)](docs/informe_tecnico_smartconnect.md)
- [Guía de despliegue en AWS (EC2 + Gunicorn + Nginx + HTTPS)](docs/guia_despliegue_aws.md)
- [Diagrama Entidad–Relación y Modelo Físico](docs/diagrama_er_v1.md)
- [Supuestos, permisos y reglas de acceso](docs/supuestos_y_diseno.md)
- [Guía de pruebas en Apidog](docs/guia_apidog.md)
- [Colección Apidog · Cierre / Evaluación Sumativa IV](apidog/SmartConnect_Entrega4_Cierre_AWS.postman_collection.json)

## Módulos y endpoints principales

- **Públicos:**
  - `GET /api/info/` (metadatos del proyecto sin paginación)
  - `POST /api/token/` y `POST /api/token/refresh/` (JWT)
  - `POST /api/accesos/invitacion/` y `GET /api/accesos/invitacion/?codigo_qr=...` (canje y pre-consulta QR con rate limit)
- **Lector simulado (`X-Reader-Code` + `X-Reader-Token`):**
  - `POST /api/accesos/uid/`
- **Protegidos por JWT (`Authorization: Bearer <access>`):**
  - `people/`: `/api/personas/`
  - `properties/`: `/api/terrenos/` (+ `PATCH /api/terrenos/{id}/duracion-invitacion/`), `/api/viviendas/`, `/api/participaciones/`, `/api/trabajadores/`
  - `access/`: `/api/puntos-acceso/`, `/api/credenciales/`, `/api/autorizaciones/`, `/api/accesos/movil/`, `/api/invitaciones/` (+ `GET .../qr/`, `PATCH .../duracion/`, `POST .../revocar/`), `/api/intentos-acceso/`

## Paginación, ordenamiento y filtros
- Todas las colecciones usan `PageNumberPagination` con `PAGE_SIZE = 10` (`?page=<n>`, `?page_size=<1..100>`).
- Todas las colecciones aceptan `?ordering=<campo>` / `?ordering=-<campo>` con desempate estable por `id`.
- `/api/intentos-acceso/` ordena por `(-fecha, -id)` y filtra por `?persona=`, `?acceso=`, `?resultado=`, `?medio=`, `?fecha_desde=` y `?fecha_hasta=`.

## Instalación, configuración y semillas (`seed_demo`)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

### Cuentas de prueba y lector local (configurables vía `.env`, valores por defecto locales)
- **Clave local de prueba (`SMARTCONNECT_DEMO_PASSWORD`):** `SmartConnect2026!`
  - `superadmin` (staff/admin)
  - `camila_admin` (administradora de `TER-001` y `TER-002`)
  - `diego_prop` (`propietario_administrador` en `Casa 12`, autorizado en `PA-TER1-PORTON` y `PA-TER1-C12`; `UID-DIEGO-001`)
  - `valentina_arr` (arrendataria en `Casa 12`, `UID-BLOQ-001` bloqueada)
  - `tomas_conv` (conviviente en `Casa 12`)
  - `trabajador_demo` (Roberto Díaz, trabajador sin vivienda en `TER-001`, `UID-TRAB-001`)
  - `usuario_sin_permiso` (Lucía Méndez, sin autorizaciones)
- **Lector simulado local (`READER-TER1-PORTON`):** header `X-Reader-Code: READER-TER1-PORTON` y `X-Reader-Token` = valor de `SMARTCONNECT_READER_SECRET` (por defecto `lector-demo-solo-desarrollo`).

## Pruebas automatizadas

```powershell
python manage.py test -v 2
```
