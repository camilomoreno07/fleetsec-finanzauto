# Detección de secretos

Gitleaks se ejecuta en dos puntos con las mismas reglas (`.gitleaks.toml`):

| Punto | Alcance | Se puede omitir |
|---|---|---|
| Pre-commit local | Cambios en staging | Sí, con `git commit --no-verify` |
| GitHub Actions | Historial de la rama evaluada | No desde el equipo del desarrollador |

El hook evita que el secreto entre al historial. CI cubre los casos en que el hook no está instalado o se omitió.

## Instalación

```bash
brew install pre-commit
pre-commit install --install-hooks
```

Cada persona debe hacerlo una vez por clon.

## Qué detecta

| Tipo | Regla |
|---|---|
| Clave de acceso AWS | `aws-access-token` (oficial) |
| Clave secreta AWS | `generic-api-key` (oficial) |
| Token JWT | `jwt` (oficial) |
| Contraseña en una URL de base de datos | `database-url-password` (propia) |
| Contraseña de base de datos entre comillas | `database-password-quoted` (propia) |
| Contraseña de base de datos en `.env`, YAML, Dockerfile y similares | `database-password-config` (propia) |

Las reglas propias existen porque las oficiales no detectan contraseñas dentro de `DATABASE_URL` ni contraseñas poco aleatorias. Permiten marcadores como `change-me` y referencias como `${POSTGRES_PASSWORD}`.

Las reglas sobre variables solo consideran contraseñas de 8 caracteres o más, y dependen de que el nombre indique una base de datos.

## Verificación

```bash
python3 scripts/verify_secret_detection.py
```

Intenta 12 commits en un repositorio temporal. Debe bloquear 8 con datos ficticios y permitir los otros 4. Las muestras son idénticas en cada ejecución para que los filtros de Gitleaks evalúen los mismos valores en local y en CI.

## Si se detecta un secreto

1. Si nunca salió del equipo, quitarlo del cambio y usar una variable de entorno.
2. Si llegó a GitHub, revocarlo o rotarlo primero. Borrarlo del código no basta.
3. Si es un falso positivo, ajustar `.gitleaks.toml` en un PR con la justificación.
