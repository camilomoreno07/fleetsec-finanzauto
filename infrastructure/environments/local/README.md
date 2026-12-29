# Plan local de FleetSec

Desde la raíz del repositorio, con Bash, Terraform 1.7 o superior y Docker en ejecución, usa la imagen local `aws-emulator:latest`. Si falta, sigue la [guía oficial de AWS para Docker](https://docs.aws.amazon.com/emulator/latest/userguide/getting-started-docker.html) hasta construir la imagen. En Apple Silicon usa el paquete ARM64. Deja libre el puerto 9297. El script arranca su propio contenedor.

```bash
./infrastructure/environments/local/plan.sh
```

El script busca la versión de AWS fijada en `.terraform.lock.hcl` para la plataforma actual. Primero consulta `infrastructure/.terraform/providers/` y después `infrastructure/environments/local/.terraform/provider-cache/`. Si falta en ambas rutas, necesita Internet para descargarla y guardarla en la segunda. Git ignora ambas carpetas.

Al usar una copia local, Terraform puede mostrar `unauthenticated` porque no vuelve a consultar la firma del registro. El archivo de bloqueo permanece en modo de solo lectura. Si la suma de verificación no coincide, el plan se detiene. Revisa el origen de la copia antes de reemplazarla.

Las llamadas a EC2 y STS usan HTTPS en `127.0.0.1:9297` con el certificado y las credenciales temporales del emulador. No se requiere una cuenta AWS.

El plan propone cuatro altas en un entorno limpio. La VPC y el grupo que representa al balanceador aportan las entradas del módulo. El módulo aporta el grupo de la API y su regla TCP 8000 desde el grupo del balanceador.

El script ejecuta `init`, `validate` y `plan`. No ejecuta `apply`. Al salir detiene su contenedor y retira los archivos temporales. Ejecutar Terraform directamente fuera del script omite el aislamiento de variables de entorno.
