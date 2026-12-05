# Guía de Pruebas en Apidog · SmartConnect (Clase 4)

## 1. Preparación local (desde cero o reiniciando la BD)

```powershell
.\.venv\Scripts\Activate.ps1
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

*(En Git Bash: `rm -f db.sqlite3 && .venv/Scripts/python.exe manage.py migrate && .venv/Scripts/python.exe manage.py seed_demo`)*

## 2. Importar colección en Apidog

1. Abrir **Apidog** → **Importar** → formato **Postman**.
2. Seleccionar [`apidog/SmartConnect_Entrega3_Accesos.postman_collection.json`](../apidog/SmartConnect_Entrega3_Accesos.postman_collection.json).
3. En las variables de Apidog, asigna tu clave local a `demo_password` (ver [README.md](../README.md)) y configura en los logins los postprocesadores de `access_token` (`$.access`) y `refresh_token` (`$.refresh`).

## 3. Las 5 pruebas obligatorias (Diapositiva 17 y Rúbrica)

1. **Residente autorizado:**
   - Login con `diego_prop` → `POST /api/intentos-acceso/` con `{"acceso": 1}` (`PA-TER1-PORTON`).
   - Esperado: **`201 Created`**, `resultado: "permitido"`, `apertura_simulada: true`, visible luego en `GET /api/intentos-acceso/`.
2. **Residente sin permiso para ese acceso:**
   - Con `diego_prop` → `POST /api/intentos-acceso/` con `{"acceso": 5}` (`PA-TER1-C14`, restringido).
   - Esperado: **`201 Created`**, `resultado: "denegado"`, `apertura_simulada: false`, visible en historial.
3. **Trabajador autorizado sin vivienda asociada:**
   - Login con `trabajador_demo` (`Roberto Díaz`, conserje sin viviendas) → `POST /api/intentos-acceso/` con `{"acceso": 1}`.
   - Esperado: **`201 Created`**, `resultado: "permitido"`, `motivo: "Autorización vigente como trabajador del terreno."`.
4. **Sin token (`401`) y usuario común limitado a sus propios datos (`403` / alcance):**
   - `GET /api/intentos-acceso/` sin `Authorization` → **`401 Unauthorized`**.
   - Con `diego_prop`: `GET /api/intentos-acceso/` muestra solo los intentos de Diego; `GET /api/intentos-acceso/<id_de_roberto>/` o `DELETE /api/intentos-acceso/1/` → **`403 Forbidden`**.
5. **Administrador (`camila_admin`): historial limitado a sus terrenos, filtros y al menos dos páginas:**
   - Login con `camila_admin` → `GET /api/intentos-acceso/` (**página 1**, 10 resultados, `count >= 24`) y `GET /api/intentos-acceso/?page=2` (**página 2**).
   - Probar filtros combinados: `GET /api/intentos-acceso/?persona=2&acceso=1&resultado=permitido&fecha_desde=2026-11-01&fecha_hasta=2026-12-31`.
   - Probar `POST /api/intentos-acceso/` con `{"acceso": 99999}` → **`404 Not Found`**, y `{}` → **`400 Bad Request`**.
