# AlTiro

AlTiro es una aplicación web desarrollada con Django para conectar a clientes
con maestros y especialistas de servicios domiciliarios.

Incluye registro por roles, postulación y curaduría de profesionales,
solicitudes de servicio, cotizaciones, órdenes, disponibilidad, comisiones,
auditoría y evaluación de servicios.

## Funcionalidades

### Clientes

- Crear una cuenta y acceder a su panel.
- Crear, editar, cancelar o eliminar solicitudes.
- Consultar cotizaciones y aceptar una oferta vigente.
- Revisar solicitudes y órdenes asociadas a su cuenta.
- Buscar maestros aprobados.

### Maestros

- Postularse desde el formulario de oferta de servicios.
- Subir una foto de carné validada como JPG o PNG.
- Esperar la aprobación, suspensión o rechazo de su perfil.
- Consultar solicitudes disponibles y enviar cotizaciones.
- Administrar bloques de disponibilidad y revisar cotizaciones u órdenes.

### Curadores y administradores

- Revisar postulaciones pendientes.
- Consultar documentos privados de identificación mediante enlaces protegidos.
- Aprobar, rechazar, suspender, reintegrar o eliminar postulaciones.
- Exigir licencias SEC vigentes para especialidades eléctricas o de gas.
- Administrar usuarios, modelos y datos desde Django Admin.

## Tecnologías

- Python
- Django 5.2
- SQLite para desarrollo
- PostgreSQL como opción opcional
- Pillow para la validación de imágenes
- HTML, CSS y JavaScript

## Arquitectura

El proyecto utiliza una arquitectura monolítica Django con renderizado de
plantillas en el servidor:

```text
altiroWeb/       Configuración y rutas principales
core/            Página de inicio y página 404
logIn/           Registro, inicio y cierre de sesión
accounts/        Usuarios, roles, paneles y curaduría
join/            Postulación de maestros
masters/         Perfiles profesionales y licencias
lookMasters/     Catálogo público de maestros
catalog/         Servicios, comunas y datos de demostración
requests/        Solicitudes, cotizaciones, órdenes y evaluaciones
scheduling/      Bloques de disponibilidad
commissions/     Comisiones e IVA
audit/           Registro de eventos relevantes
about/           Página informativa
```

## Modelo de operación

1. El cliente crea una solicitud con servicio, comuna, dirección y descripción.
2. Un maestro habilitado publica una cotización para un bloque disponible.
3. La solicitud pasa de `abierta` a `cotizada`.
4. El cliente acepta una cotización vigente.
5. Se crea una orden y se reserva el bloque seleccionado.
6. Las demás cotizaciones pendientes quedan rechazadas.
7. Se registra la comisión, el IVA y el evento de auditoría.

La aceptación de una cotización se realiza dentro de una transacción para evitar
dobles reservas y aceptaciones concurrentes. La comisión configurada es del
12 % sobre el monto y el IVA es del 19 % sobre esa comisión.

## Preparación en Windows

Se requiere Python y el lanzador `py` de Windows.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed
python manage.py runserver
```

También puede ejecutarse el asistente incluido:

```powershell
.\preparar_windows.bat
```

El script aplica las migraciones, carga los datos de demostración y inicia el
servidor. Una vez iniciado, abre `http://127.0.0.1:8000/`.

## Datos de demostración

El comando `python manage.py seed` es idempotente y crea o actualiza:

- Cinco comunas del Gran Concepción.
- El servicio «Electricidad domiciliaria».
- Un maestro aprobado con licencia SEC y un bloque disponible.
- Un cliente de demostración.
- Un moderador habilitado para Django Admin.

| Rol | Usuario | Contraseña |
| --- | --- | --- |
| Maestro | `maestro.demo` | `AlTiro-demo-123!` |
| Cliente | `cliente.demo` | `AlTiro-cliente-123!` |
| Moderador | `moderador.demo` | `AlTiro-moderador-123!` |

## Base de datos

Sin variables de entorno adicionales, Django utiliza `db.sqlite3` ubicado en la
raíz del proyecto.

Para usar PostgreSQL, define `POSTGRES_DB` y, opcionalmente:

| Variable | Valor predeterminado |
| --- | --- |
| `POSTGRES_USER` | `postgres` |
| `POSTGRES_PASSWORD` | vacío |
| `POSTGRES_HOST` | `localhost` |
| `POSTGRES_PORT` | `5432` |

Si `POSTGRES_DB` no está definido, la aplicación continúa usando SQLite.

Ejemplo en PowerShell:

```powershell
$env:POSTGRES_DB="altiro"
$env:POSTGRES_USER="postgres"
$env:POSTGRES_PASSWORD="tu_clave"
$env:POSTGRES_HOST="localhost"
$env:POSTGRES_PORT="5432"
python manage.py migrate
python manage.py runserver
```

La zona horaria predeterminada es `America/Santiago`. Puede modificarse con la
variable de entorno `TZ`.

## Rutas principales

| Ruta | Descripción |
| --- | --- |
| `/` | Página de inicio. |
| `/about/` | Información del servicio. |
| `/buscarMaestros/` | Catálogo público de maestros aprobados. |
| `/register/` | Registro de usuarios. |
| `/login/` | Inicio de sesión. |
| `/logout/` | Cierre de sesión. |
| `/ofrecerServicios/` | Postulación para convertirse en maestro. |
| `/dashboard/` | Panel según el rol del usuario. |
| `/dashboard/buscar-maestros/` | Búsqueda de maestros desde el panel. |
| `/dashboard/curaduria/` | Curaduría de postulaciones. |
| `/curaduria/postulante/<id>/` | Detalle de una postulación. |
| `/curaduria/postulante/<id>/carnet/` | Documento privado protegido. |
| `/solicitudes/` | Solicitudes del usuario autenticado. |
| `/solicitudes/nueva/` | Crear una solicitud. |
| `/solicitudes/<id>/` | Detalle de una solicitud. |
| `/solicitudes/<id>/editar/` | Editar una solicitud disponible. |
| `/solicitudes/<id>/eliminar/` | Eliminar o cancelar una solicitud. |
| `/solicitudes/<id>/cotizar/` | Enviar una cotización como maestro. |
| `/solicitudes/pendientes-maestro/` | Solicitudes disponibles en formato JSON. |
| `/solicitudes/ordenes/` | Órdenes del usuario autenticado. |
| `/solicitudes/maestro/disponibilidad/` | Administración de bloques del maestro. |
| `/solicitudes/maestro/cotizaciones/` | Cotizaciones emitidas por el maestro. |
| `/cotizaciones/<id>/aceptar/` | Endpoint para aceptar una cotización. |
| `/admin/` | Administración de Django. |

## Dependencias

- Django `>=5.2,<6`
- `psycopg[binary] >=3.2,<4` para PostgreSQL
- Pillow `>=11,<13` para formularios e imágenes

## Pruebas

Ejecuta la suite actual con:

```powershell
python manage.py test
```

Para limitar la ejecución a las pruebas de solicitudes y cotizaciones:

```powershell
python manage.py test requests
```

Las pruebas cubren creación de órdenes y comisiones, reserva de bloques,
protección de propiedad, expiración de cotizaciones y prevención de reservas
duplicadas.

## Producción

La configuración actual está orientada a desarrollo:

- `DEBUG=True`
- `ALLOWED_HOSTS=['*']`
- Clave secreta de respaldo incluida en el código
- Backend de correo de consola

Antes de desplegar, define una clave secreta mediante `DJANGO_SECRET_KEY`,
restringe `ALLOWED_HOSTS`, desactiva `DEBUG` y configura HTTPS, archivos
estáticos y almacenamiento persistente de archivos privados.
