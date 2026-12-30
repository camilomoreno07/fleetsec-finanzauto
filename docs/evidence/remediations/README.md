# Evidencias de regresión de la API segura

**281 pruebas aprobadas** en el commit [`e754683`](https://github.com/camilomoreno07/fleetsec-finanzauto/commit/e7546831058b10e6bc234a0eff3e15d3b77c3b25). De ellas, 273 corresponden a los diez módulos de seguridad y 8 a la plataforma y el contrato OpenAPI.

Ejecuté las pruebas entre 2026-12-29T20:03:16Z y 2026-12-29T20:03:51Z sobre una copia del código versionado, con Docker Compose, PostgreSQL 17 aislado y datos ficticios. La segunda ejecución repite el subconjunto de seguridad para desglosar los resultados por módulo. Sus casos ya están incluidos en el total.

## Cobertura por control

Cada identificador enlaza a las pruebas que verifican el comportamiento descrito.

| Control | Comportamiento verificado | Casos aprobados |
|---|---|---:|
| [V-01](../../../app/tests/security/test_v01_sqli.py) | PostgreSQL recibe el término de búsqueda como parámetro y la consulta respeta la empresa del usuario. | 16 |
| [V-02](../../../app/tests/security/test_v02_jwt.py) | La autenticación de las rutas protegidas exige tokens firmados y la API obtiene el rol vigente de la base de datos. | 29 |
| [V-03](../../../app/tests/security/test_v03_ssrf.py) | Solo los gestores y administradores consultan proveedores autorizados. Se comprueban las IP y los límites de respuesta con DNS y transporte simulados. | 39 |
| [V-04](../../../app/tests/security/test_v04_xxe.py) | El importador rechaza declaraciones XML prohibidas y descarta el lote completo si un vehículo queda fuera del alcance del gestor. | 26 |
| [V-05](../../../app/tests/security/test_v05_mass_assignment.py) | El usuario solo modifica su nombre y teléfono. Los campos adicionales se rechazan sin alterar el perfil. | 21 |
| [V-06](../../../app/tests/security/test_v06_path_traversal.py) | La descarga exige autorización, un registro inequívoco y un archivo regular dentro del directorio permitido. | 25 |
| [V-07](../../../app/tests/security/test_v07_rate_limit.py) | El inicio de sesión limita los fallos por cuenta y por IP y permite que expiren. | 21 |
| [V-08](../../../app/tests/security/test_v08_pii_logging.py) | Los registros ocultan datos personales y credenciales y conservan un identificador para correlacionar errores. | 40 |
| [V-09](../../../app/tests/security/test_v09_idor.py) | Los permisos de lectura de fichas de conductores dependen de la identidad, el rol y la empresa. | 39 |
| [V-10](../../../app/tests/security/test_v10_credentials.py) | La exportación requiere una clave externa válida y permite rotarla sin exponerla en los registros. | 17 |
| **Total de seguridad** | | **273** |

## Salida de Pytest

Extractos de las dos ejecuciones. Se omiten los mensajes de construcción y limpieza de Docker.

### Suite completa con `make test`

```text
........................................................................ [ 25%]
........................................................................ [ 51%]
........................................................................ [ 76%]
.................................................................        [100%]
281 passed in 13.74s
```

### Desglose con `python -m pytest -p no:cacheprovider app/tests/security` en el contenedor de pruebas

```text
platform linux -- Python 3.13.18, pytest-9.2.0, pluggy-1.7.0
collected 273 items
app/tests/security/test_v01_sqli.py ................                     [  5%]
app/tests/security/test_v02_jwt.py .............................         [ 16%]
app/tests/security/test_v03_ssrf.py .................................... [ 29%]
...                                                                      [ 30%]
app/tests/security/test_v04_xxe.py ..........................            [ 40%]
app/tests/security/test_v05_mass_assignment.py .....................     [ 47%]
app/tests/security/test_v06_path_traversal.py .........................  [ 57%]
app/tests/security/test_v07_rate_limit.py .....................          [ 64%]
app/tests/security/test_v08_pii_logging.py ............................. [ 75%]
...........                                                              [ 79%]
app/tests/security/test_v09_idor.py .................................... [ 92%]
...                                                                      [ 93%]
app/tests/security/test_v10_credentials.py .................             [100%]
============================= 273 passed in 12.18s =============================
```

## Reproducción y alcance

Desde la raíz del repositorio, con Docker Compose y Make disponibles, ejecutar `make test`. El objetivo prepara el entorno local, construye la imagen de pruebas, inicia PostgreSQL en un proyecto temporal y elimina ese proyecto al finalizar. La comparación con estas cifras corresponde a la revisión indicada arriba.

Queda pendiente la verificación independiente del laboratorio. El Makefile de esta revisión no define `poc-secure`. Los diez módulos de regresión aprobados no acreditan el rechazo de diez pruebas de concepto.
