# Modelo Dimensional y Diccionario de Datos — CompraClara

## 1. Diagrama del Modelo Estrella

```mermaid
erDiagram
    fact_adjudicaciones }o--|| dim_procedimientos : "procedimiento_id"
    fact_adjudicaciones }o--o| dim_proveedores : "proveedor_id"
    fact_adjudicaciones }o--o| dim_entidades : "entidad_id"
    fact_adjudicaciones }o--|| dim_tiempo : "tiempo_id"
    fact_adjudicaciones }o--o| dim_ubicacion : "ubicacion_id"
    fact_contratos }o--|| dim_procedimientos : "procedimiento_id"

    fact_adjudicaciones {
        int adjudicacion_sk PK
        string adjudicacion_id UK "Clave natural OCDS"
        int procedimiento_id FK
        int proveedor_id FK
        int entidad_id FK
        int tiempo_id FK
        int ubicacion_id FK
        string ocid
        string objeto_contractual
        string moneda
        float monto_referencial
        float monto_adjudicado
        int cantidad_items
        int cantidad_postores
        date fecha_adjudicacion
        string run_id
    }

    dim_entidades {
        int entidad_id PK
        string entidad_key UK "PE-CONSUCODE-{id} o PE-RUC-{ruc}"
        string codconsucode
        string ruc
        string nombre
        string departamento
        string provincia
        string distrito
        string codigo_siaf
        string source_system
    }

    dim_proveedores {
        int proveedor_id PK
        string proveedor_key UK "PE-RUC-{ruc} o ID externo"
        string ruc
        string razon_social
        string tipo_proveedor
        string departamento
        string provincia
        string distrito
    }

    dim_tiempo {
        int tiempo_id PK "YYYYMMDD"
        date fecha UK
        int dia
        int mes
        int trimestre
        int anio
    }

    dim_ubicacion {
        int ubicacion_id PK
        string departamento
        string provincia
        string distrito
        string ubigeo
    }

    dim_procedimientos {
        int procedimiento_id PK
        string ocid UK
        string tender_id
        string titulo
        string tipo_procedimiento
        string modalidad
        string objeto_contractual
        string estado
        datetime fecha_publicacion
    }
```

## 2. Reglas de Resolución de Claves

- **Entidades (`dim_entidades`):** Se prioriza la jerarquía geográfica oficial (`departamento`, `provincia`, `distrito`) y `codigo_siaf` del maestro `entidades_contratantes.csv` (CONOSCE), enlazado mediante `codconsucode` (`PE-CONSUCODE-{CODCONSUCODE}`) y `ruc`.
- **Proveedores (`dim_proveedores`):** Se extrae el RUC de 11 dígitos desde `PE-RUC-{RUC}` en `com_awa_suppliers.csv`.
- **Adjudicaciones (`fact_adjudicaciones`):** La clave natural `adjudicacion_id` (`compiledRelease/awards/0/id`) garantiza idempotencia en cargas incrementales y reprocesamientos.
