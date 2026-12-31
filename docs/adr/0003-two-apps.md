# ADR 0003: OWASP Juice Shop para el VAPT, separada de FleetSec

- Estado: aceptada. Juice Shop aún no está incorporada al repositorio
- Fecha: 2026-12-30. Reemplaza la decisión del 2026-12-26, que preveía un laboratorio vulnerable propio

## Contexto

El pipeline bloquea hallazgos HIGH y CRITICAL, pero el VAPT necesita una aplicación que los tenga. Si ambas compartieran código, el pipeline nunca pasaría o habría que ocultar hallazgos reales.

El enunciado permite usar una aplicación vulnerable conocida, como OWASP Juice Shop, o construir una mínima propia. La primera decisión fue construirla. Se empezó un laboratorio, que quedó incompleto.

## Decisión

- **Juice Shop** es la aplicación que se ataca en el VAPT. Se ejecuta solo en local y nunca se despliega con FleetSec.
- **FleetSec**, en `app/`, es la aplicación propia que construye y analiza el pipeline. También sirve como referencia de desarrollo seguro, con sus diez controles probados.
- El laboratorio anterior y sus evidencias se conservan, identificados por su origen. No forman parte de `main`.

## Alternativas

- **Completar el laboratorio propio.** Permitiría repetir el mismo ataque contra la versión vulnerable y la corregida, pero falta construir la mayor parte.
- **Una sola aplicación con un modo inseguro.** Un valor de configuración equivocado activaría las fallas en producción.

## Consecuencias

- Los resultados no se mezclan: un hallazgo en Juice Shop no demuestra nada sobre FleetSec, ni al revés.
- Los controles de FleetSec son **equivalentes**, no parches de Juice Shop. Las dos aplicaciones usan tecnologías distintas, así que la relación se hace por tipo de falla (CWE).
- El pipeline no necesita excepciones para la API.
- Una [regla propia de Semgrep](../../security/semgrep/fleetsec.yml) bloquea el pipeline si `app/` importa código del laboratorio anterior.
