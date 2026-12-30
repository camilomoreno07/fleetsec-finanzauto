# Plan local de FleetSec

Desde la raíz del repositorio, con Bash, Terraform 1.7 o superior y Docker en ejecución, usa la imagen local `aws-emulator:latest`. Si falta, sigue la [guía oficial de AWS para Docker](https://docs.aws.amazon.com/emulator/latest/userguide/getting-started-docker.html) hasta construir la imagen. En Apple Silicon usa el paquete ARM64. Deja libre el puerto 9297. El script arranca su propio contenedor.

```bash
./infrastructure/environments/local/plan.sh
```

El script busca la versión de AWS fijada en `.terraform.lock.hcl` para la plataforma actual. Primero consulta `infrastructure/.terraform/providers/` y después `infrastructure/environments/local/.terraform/provider-cache/`. Si falta en ambas rutas, necesita Internet para descargarla y guardarla en la segunda. Git ignora ambas carpetas.

Al usar una copia local, Terraform puede mostrar `unauthenticated` porque no vuelve a consultar la firma del registro. El archivo de bloqueo permanece en modo de solo lectura. Si la suma de verificación no coincide, el plan se detiene. Revisa el origen de la copia antes de reemplazarla.

Las llamadas a EC2 y STS usan HTTPS en `127.0.0.1:9297` con el certificado y las credenciales temporales del emulador. No se requiere una cuenta AWS.

El plan activa la plataforma completa. Usa dos regiones de muestra, una VPC dedicada, identificadores ficticios de certificados, Lambda y lista de prefijos y dominios de ejemplo. No habilites esta configuración en una cuenta real. Para probar únicamente el grupo de la API se puede omitir el argumento platform en una copia del entorno.

Desde infrastructure, ejecuta `terraform init -lockfile=readonly` y `terraform test` para probar el módulo con un proveedor simulado. La prueba de la API usa apply simulado. El plan completo se ejecuta por separado con el script anterior.

El WAF conserva las acciones bloqueantes de SQLi, entradas conocidas y reglas comunes salvo SizeRestrictions_BODY. El 29 de diciembre de 2026, el responsable técnico del módulo, Camilo Moreno, queda como contacto de revisión de esta excepción propuesta. Se cuenta el exceso del umbral de 8 KiB para admitir telemetría XML de hasta 1 MiB. Se mantiene la validación de tamaño en la API. Revisar el alcance antes de producción.

El script ejecuta `init`, `validate` y `plan`. No ejecuta `apply`. Al salir detiene su contenedor y retira los archivos temporales. Ejecutar Terraform directamente fuera del script omite el aislamiento de variables de entorno.
