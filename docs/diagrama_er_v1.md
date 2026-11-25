# Diagrama Entidad–Relación v1 · SmartConnect (Actualizado Entrega 2 / Clase 3)

Este diagrama representa el modelo de datos completo previsto para **SmartConnect** (Control de acceso a terrenos y viviendas).
- **Entrega 1 (Clase 2):** módulos `people` (`people_person`) y `properties` (`properties_terrain`, `properties_dwelling`, `properties_dwellingmembership`).
- **Entrega 2 (Clase 3):** vinculación de identidad `AUTH_USER` ↔ `PERSON` (`people_person.user_id`) y módulo `access` (`access_accesspoint`), completando los **4 CRUD maestros** (`Personas`, `Terrenos`, `Viviendas`, `Puntos de acceso`) más la operación de negocio protegida por **JWT y permisos**.

## Diagrama ER (Mermaid)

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
    }

    CREDENTIAL {
        bigint id PK
        bigint persona_id FK
        varchar uid UK
        varchar tipo "tarjeta_rfid | llavero_rfid"
        varchar estado "activa | inactiva | extraviada | revocada"
        datetime emitida_en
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

    ACCESS_AUTHORIZATION {
        bigint id PK
        bigint persona_id FK
        bigint punto_acceso_id FK
        varchar origen "vivienda | trabajo | administracion"
        boolean permitido
        datetime vigente_desde
        datetime vigente_hasta "nullable"
        boolean activo
    }

    ACCESS_ATTEMPT {
        bigint id PK
        bigint punto_acceso_id FK
        bigint persona_id FK "nullable (si credencial desconocida)"
        bigint credencial_id FK "nullable (si app o desconocida)"
        varchar medio "rfid | app"
        varchar identificador_recibido
        boolean proximidad_validada "nullable"
        varchar resultado "permitido | denegado"
        varchar motivo_rechazo
        boolean dispositivo_confirmo_apertura
        datetime confirmado_en "nullable"
        datetime registrado_en
    }

    AUTH_USER |o--o| PERSON : "autentica (0..1:0..1)"
    PERSON ||--o{ TERRAIN : "administra (1:N)"
    TERRAIN ||--|{ DWELLING : "contiene (1:N)"
    PERSON ||--o{ DWELLING_MEMBERSHIP : "participa (1:N)"
    DWELLING ||--o{ DWELLING_MEMBERSHIP : "asocia (1:N)"
    PERSON o|--o{ DWELLING_MEMBERSHIP : "incorpora (0..1:N)"

    PERSON ||--o{ TERRAIN_WORKER : "trabaja (1:N)"
    TERRAIN ||--o{ TERRAIN_WORKER : "emplea (1:N)"

    PERSON ||--o{ CREDENTIAL : "posee (1:N)"

    TERRAIN ||--|{ ACCESS_POINT : "dispone (1:N)"
    DWELLING o|--o{ ACCESS_POINT : "exclusivo_de (0..1:N)"

    PERSON ||--o{ ACCESS_AUTHORIZATION : "tiene_regla (1:N)"
    ACCESS_POINT ||--o{ ACCESS_AUTHORIZATION : "regula (1:N)"

    ACCESS_POINT ||--o{ ACCESS_ATTEMPT : "registra (1:N)"
    PERSON o|--o{ ACCESS_ATTEMPT : "ejecuta (0..1:N)"
    CREDENTIAL o|--o{ ACCESS_ATTEMPT : "utilizada_en (0..1:N)"
```

## Cardinalidades y estado de implementación

| Relación | Cardinalidad | Opcionalidad | Resolución en modelo físico (tabla Django) | Estado |
| --- | --- | --- | --- | --- |
| `AUTH_USER` – `PERSON` | `1:1` (opcional) | Una cuenta de login se vincula a 1 persona del dominio; una persona puede existir sin cuenta de acceso. | `OneToOneField` `user_id` nullable en `PERSON` (`people_person`). | Implementada (Entrega 2) |
| `PERSON` – `TERRAIN` (administración) | `1:N` | Un terreno tiene 1 administrador; una persona puede administrar 0 o N terrenos. | FK `administrador_id` en `TERRAIN` (`properties_terrain`, `on_delete=PROTECT`). | Implementada (Entrega 1) |
| `TERRAIN` – `DWELLING` | `1:N` | Toda vivienda pertenece a 1 terreno; un terreno contiene 1 o N viviendas. | FK `terreno_id` en `DWELLING` (`properties_dwelling`) + restricción única `(terreno_id, codigo_unidad)`. | Implementada (Entrega 1) |
| `PERSON` – `DWELLING` | `N:M` | Una persona puede vincularse con 0 o N viviendas (en distintos terrenos y roles); una vivienda puede tener varias personas. | Tabla intermedia `DWELLING_MEMBERSHIP` (`properties_dwellingmembership`) con `rol`, `incorporado_por_id` y única `(persona_id, vivienda_id)`. | Implementada (Entrega 1 y reglas JWT en Entrega 2) |
| `TERRAIN` – `ACCESS_POINT` | `1:N` | Todo punto de acceso pertenece a 1 terreno. | FK `terreno_id` en `ACCESS_POINT` (`access_accesspoint`). | Implementada (Entrega 2) |
| `DWELLING` – `ACCESS_POINT` | `0..1:N` | Un punto de acceso pertenece a 1 vivienda (`es_compartido=false`) o a ninguna (`NULL`, `es_compartido=true`). | FK `vivienda_id` nullable en `ACCESS_POINT` (`access_accesspoint`) + validaciones de coherencia. | Implementada (Entrega 2) |
| `PERSON` – `TERRAIN` (trabajadores) | `N:M` | Un trabajador puede desempeñarse en 1 o N terrenos sin tener vivienda asociada. | Tabla intermedia `TERRAIN_WORKER` (`cargo`, vigencia, `activo`). | Prevista en ER |
| `PERSON` – `CREDENTIAL` | `1:N` | Una persona puede poseer 0 o N credenciales RFID; cada credencial pertenece a 1 único titular. | FK `persona_id` en `CREDENTIAL` con `uid` único. | Prevista en ER |
| `PERSON` – `ACCESS_POINT` (autorización) | `N:M` | Cada persona puede tener permisos específicos por acceso (permitido o denegado). | Tabla intermedia `ACCESS_AUTHORIZATION` (`origen`, `permitido`, vigencia). | Prevista en ER |
| `ACCESS_POINT` – `ACCESS_ATTEMPT` | `1:N` | Todo intento ocurre en 1 punto de acceso; `persona_id` y `credencial_id` son opcionales para conservar intentos con RFID desconocido o vía App. | FKs `punto_acceso_id` obligatoria, `persona_id` y `credencial_id` nullable + `identificador_recibido`. | Prevista en ER |
