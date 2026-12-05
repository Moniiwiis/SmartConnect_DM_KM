# Diagrama Entidad–Relación y Modelo Físico · SmartConnect (Cierre)

Este documento presenta el **Diagrama Entidad–Relación** y el **Modelo Físico** completos e íntegramente implementados en Django (`people`, `properties` y `access`).

## 1. Diagrama ER (Mermaid)

```mermaid
erDiagram
    AUTH_USER {
        bigint id PK
        varchar username UK
        varchar password
        varchar email
        boolean is_staff
        boolean is_active
    }

    PERSON {
        bigint id PK
        bigint user_id FK "nullable UK"
        varchar rut UK
        varchar nombre_completo
        varchar correo UK
        varchar telefono
        boolean activo
        datetime creado_en
    }

    TERRAIN {
        bigint id PK
        varchar codigo UK
        varchar nombre
        varchar direccion
        bigint administrador_id FK
        int duracion_invitacion_minutos "default 30"
        boolean activo
        datetime creado_en
    }

    DWELLING {
        bigint id PK
        bigint terreno_id FK
        varchar codigo_unidad
        varchar tipo "casa | departamento"
        varchar direccion_interna
        boolean activa
        datetime creado_en
    }

    DWELLING_MEMBERSHIP {
        bigint id PK
        bigint persona_id FK
        bigint vivienda_id FK
        varchar rol "propietario_administrador | propietario | arrendatario | conviviente"
        bigint incorporado_por_id FK "nullable"
        date fecha_inicio
        boolean activo
        datetime creado_en
    }

    TERRAIN_WORKER {
        bigint id PK
        bigint persona_id FK
        bigint terreno_id FK
        varchar cargo
        date fecha_inicio
        date fecha_fin "nullable"
        boolean activo
        datetime creado_en
    }

    ACCESS_POINT {
        bigint id PK
        bigint terreno_id FK
        bigint vivienda_id FK "nullable (NULL = compartido)"
        varchar codigo UK
        varchar nombre
        varchar tipo "puerta | porton | barrera"
        boolean es_compartido
        boolean activo
        datetime creado_en
    }

    ACCESS_READER {
        bigint id PK
        bigint punto_acceso_id FK "UK"
        varchar codigo UK
        varchar nombre
        varchar clave_hash
        boolean activo
        datetime creado_en
    }

    CREDENTIAL {
        bigint id PK
        bigint persona_id FK
        varchar uid UK
        varchar tipo "tarjeta_rfid | llavero_rfid"
        varchar estado "activa | bloqueada | inactiva | revocada"
        datetime emitida_en
    }

    ACCESS_AUTHORIZATION {
        bigint id PK
        bigint persona_id FK
        bigint punto_acceso_id FK
        varchar origen "vivienda | trabajo | administracion"
        boolean permitido
        datetime vigente_desde
        datetime vigente_hasta "nullable"
        boolean activo
        datetime creado_en
    }

    INVITATION {
        bigint id PK
        bigint solicitante_id FK
        bigint punto_acceso_id FK
        varchar nombre_invitado
        varchar codigo_qr UK
        int duracion_minutos
        datetime emitida_en
        datetime vence_en
        varchar estado "vigente | utilizada | revocada | vencida"
        datetime utilizada_en "nullable"
        datetime revocada_en "nullable"
    }

    INVITATION_DURATION_AUDIT {
        bigint id PK
        varchar tipo "terreno_predeterminado | invitacion_vigente"
        bigint terreno_id FK
        bigint invitacion_id FK "nullable"
        bigint modificado_por_id FK "nullable"
        varchar modificado_por_username
        int valor_anterior
        int valor_nuevo
        datetime modificado_en
    }

    ACCESS_ATTEMPT {
        bigint id PK
        bigint punto_acceso_id FK
        bigint persona_id FK "nullable"
        bigint credencial_id FK "nullable"
        bigint invitacion_id FK "nullable"
        bigint solicitante_id FK "nullable"
        varchar invitado_nombre
        varchar medio "uid | movil | qr"
        varchar resultado "permitido | denegado"
        varchar motivo
        boolean apertura_simulada
        datetime fecha
    }

    AUTH_USER |o--o| PERSON : "autentica (0..1:0..1)"
    PERSON ||--o{ TERRAIN : "administra (1:N)"
    TERRAIN ||--|{ DWELLING : "contiene (1:N)"
    PERSON ||--o{ DWELLING_MEMBERSHIP : "participa (1:N)"
    DWELLING ||--o{ DWELLING_MEMBERSHIP : "asocia (1:N)"
    PERSON o|--o{ DWELLING_MEMBERSHIP : "incorpora (0..1:N)"

    PERSON ||--o{ TERRAIN_WORKER : "trabaja (1:N)"
    TERRAIN ||--o{ TERRAIN_WORKER : "emplea (1:N)"

    TERRAIN ||--|{ ACCESS_POINT : "dispone (1:N)"
    DWELLING o|--o{ ACCESS_POINT : "exclusivo_de (0..1:N)"
    ACCESS_POINT ||--o| ACCESS_READER : "autentica_lector (1:0..1)"

    PERSON ||--o{ CREDENTIAL : "posee (1:N)"
    PERSON ||--o{ ACCESS_AUTHORIZATION : "tiene_regla (1:N)"
    ACCESS_POINT ||--o{ ACCESS_AUTHORIZATION : "regula (1:N)"

    PERSON ||--o{ INVITATION : "solicita (1:N)"
    ACCESS_POINT ||--o{ INVITATION : "habilita (1:N)"
    TERRAIN ||--o{ INVITATION_DURATION_AUDIT : "audita (1:N)"
    INVITATION o|--o{ INVITATION_DURATION_AUDIT : "registra_ajuste (0..1:N)"

    ACCESS_POINT ||--o{ ACCESS_ATTEMPT : "registra (1:N)"
    PERSON o|--o{ ACCESS_ATTEMPT : "ejecuta (0..1:N)"
    CREDENTIAL o|--o{ ACCESS_ATTEMPT : "utilizada_en (0..1:N)"
    INVITATION o|--o{ ACCESS_ATTEMPT : "canjeada_en (0..1:N)"
    PERSON o|--o{ ACCESS_ATTEMPT : "autor_invitacion (0..1:N)"
```

## 2. Modelo físico y restricciones en base de datos

| Tabla física (SQLite) | Modelo Django | Claves primarias, foráneas y restricciones únicas |
| --- | --- | --- |
| `auth_user` | `django.contrib.auth.User` | `id` PK, `username` UNIQUE. |
| `people_person` | `people.Person` | `id` PK, `user_id` FK UNIQUE nullable (`SET_NULL`), `rut` UNIQUE, `correo` UNIQUE. |
| `properties_terrain` | `properties.Terrain` | `id` PK, `codigo` UNIQUE, `administrador_id` FK (`PROTECT`), `duracion_invitacion_minutos` (`default=30`). |
| `properties_dwelling` | `properties.Dwelling` | `id` PK, `terreno_id` FK (`CASCADE`), UNIQUE `(terreno_id, codigo_unidad)`. |
| `properties_dwellingmembership` | `properties.DwellingMembership` | `id` PK, `persona_id` FK, `vivienda_id` FK, `incorporado_por_id` FK nullable, UNIQUE `(persona_id, vivienda_id)`. |
| `properties_terrainworker` | `properties.TerrainWorker` | `id` PK, `persona_id` FK, `terreno_id` FK, UNIQUE `(persona_id, terreno_id)`. |
| `access_accesspoint` | `access.AccessPoint` | `id` PK, `terreno_id` FK, `vivienda_id` FK nullable, `codigo` UNIQUE. |
| `access_accessreader` | `access.AccessReader` | `id` PK, `punto_acceso_id` FK UNIQUE, `codigo` UNIQUE, `clave_hash` (hash PBKDF2). |
| `access_credential` | `access.Credential` | `id` PK, `persona_id` FK, `uid` UNIQUE. |
| `access_accessauthorization` | `access.AccessAuthorization` | `id` PK, `persona_id` FK, `punto_acceso_id` FK, UNIQUE `(persona_id, punto_acceso_id)`. |
| `access_invitation` | `access.Invitation` | `id` PK, `solicitante_id` FK, `punto_acceso_id` FK, `codigo_qr` UNIQUE. |
| `access_invitationdurationaudit` | `access.InvitationDurationAudit` | `id` PK, `terreno_id` FK, `invitacion_id` FK nullable, `modificado_por_id` FK nullable. |
| `access_accessattempt` | `access.AccessAttempt` | `id` PK, `punto_acceso_id` FK (`PROTECT`), `persona_id` FK nullable (`PROTECT`), `credencial_id` FK nullable, `invitacion_id` FK nullable, `solicitante_id` FK nullable. |
