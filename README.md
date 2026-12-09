# AlTiro

AlTiro es una aplicación web construida con Django para conectar clientes con
maestros y especialistas de servicios domiciliarios. El proyecto incluye
registro por roles, postulación y curaduría de maestros, solicitudes de
servicio, cotizaciones, órdenes, disponibilidad, comisiones y auditoría.

## Funcionalidades

### Clientes

- Crear una cuenta.
- Crear, editar, cancelar o eliminar solicitudes de servicio.
- Consultar las cotizaciones recibidas.
- Aceptar una cotización vigente.
- Revisar el estado de solicitudes y órdenes desde el panel.

### Maestros

- Postularse desde el formulario de oferta de servicios.
- Subir una foto de su carné.
- Esperar la aprobación o revisión de un moderador.
- Consultar solicitudes abiertas o cotizadas.
- Enviar cotizaciones con un bloque disponible y una vigencia configurable.
- Consultar cotizaciones y órdenes desde el panel.

### Moderadores y administradores

- Revisar postulaciones pendientes.
- Consultar la foto privada del carné mediante un enlace protegido.
- Aprobar, rechazar, suspender, reintegrar o eliminar perfiles.
- Exigir una licencia SEC vigente para especialidades de gas o electricidad.
- Administrar los datos mediante Django Admin.

## Arquitectura

El proyecto es una aplicación monolítica Django con renderizado de plantillas
en el servidor:

- `altiroWeb/`: configuración general, rutas principales y entradas WSGI/ASGI.
- `core/`: página de inicio y página 404 personalizada.
- `logIn/`: registro, inicio y cierre de sesión.
- `accounts/`: perfiles de usuario, paneles por rol y curaduría.
- `join/`: formulario de postulación de maestros.
- `masters/`: perfiles profesionales y licencias.
- `lookMasters/`: catálogo público de maestros.
- `catalog/`: servicios, comunas y datos de demostración.
- `requests/`: solicitudes, cotizaciones, órdenes y reclamos/evaluaciones.
- `scheduling/`: bloques de disponibilidad.
- `commissions/`: cálculo y registro de comisiones e IVA.
- `audit/`: registro de eventos relevantes.
- `about/`: información general del servicio.

Django ORM y SQLite se usan por defecto. También puede configurarse PostgreSQL
mediante variables de entorno.

## Modelos principales

- `Usuario`: agrega el rol del usuario: cliente, maestro, curador o administrador.
- `PerfilMaestro`: información profesional, estado de curaduría, actividad y
  foto del carné.
- `Licencia`: acreditaciones SEC u otras, vigencia y archivo asociado.
- `Servicio` y `Comuna`: catálogo disponible y cobertura geográfica.
- `Solicitud`: servicio requerido por un cliente, comuna, descripción, dirección
  y estado.
- `Cotizacion`: oferta de un maestro para una solicitud, monto, bloque y vigencia.
- `Orden`: contratación aceptada, solicitud, cotización, participantes y bloque
  reservado.
- `BloqueDisponibilidad`: agenda de un maestro y estado de reserva.
- `Comision`: monto base, comisión e IVA asociados a una orden.
- `EventoAuditoria`: actor, acción, entidad y datos contextuales.
- `ReclamoEvaluacion`: evaluación o reclamo asociado a una orden.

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
| `/curaduria/postulante/<id>/carnet/` | Documento privado del postulante. |
| `/solicitudes/` | Solicitudes del cliente autenticado. |
| `/solicitudes/nueva/` | Crear una solicitud. |
| `/solicitudes/<id>/` | Detalle y cotizaciones de una solicitud. |
| `/solicitudes/<id>/editar/` | Editar una solicitud disponible. |
| `/solicitudes/<id>/eliminar/` | Eliminar o cancelar una solicitud. |
| `/solicitudes/<id>/cotizar/` | Enviar una cotización como maestro. |
| `/solicitudes/pendientes-maestro/` | Solicitudes disponibles en formato JSON. |
| `/cotizaciones/<id>/aceptar/` | Endpoint JSON para aceptar una cotización. |
| `/admin/` | Administración de Django. |

## Flujo de solicitudes y cotizaciones

1. Un cliente crea una solicitud seleccionando servicio, comuna, dirección y,
   opcionalmente, un bloque horario.
2. El cliente puede editar la solicitud mientras no tenga una orden aceptada.
3. Un maestro habilitado consulta las solicitudes disponibles y publica una
   cotización con su monto y vigencia.
4. Una solicitud pasa de `abierta` a `cotizada` al recibir la primera cotización.
5. El cliente acepta una cotización vigente desde el detalle de la solicitud.
6. La operación crea una orden, reserva el bloque, rechaza las demás
   cotizaciones pendientes, cambia los estados y registra comisión y auditoría.
7. La operación se ejecuta dentro de una transacción para evitar reservas
   duplicadas y usos concurrentes del mismo bloque.

La aceptación calcula una comisión del 12 % sobre el monto y un IVA del 19 %
sobre esa comisión.

## Preparación en Windows

Se requiere Python con el lanzador `py`.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py -m pip install Pillow
py manage.py migrate
py manage.py seed
py manage.py runserver
```

La aplicación queda disponible en `http://127.0.0.1:8000/`.

También puede ejecutarse `preparar_windows.bat`, que aplica las migraciones,
carga los datos de demostración y levanta el servidor.

Pillow es necesario para validar la foto del carné con el formulario de
postulación. Actualmente no está incluido en `requirements.txt`, por lo que se
instala por separado.

## Datos de demostración

El comando `py manage.py seed` es idempotente y crea:

- Cinco comunas del Gran Concepción.
- El servicio “Electricidad domiciliaria”.
- Un maestro aprobado con licencia SEC y un bloque disponible.
- Un cliente de demostración.
- Un moderador habilitado para Django Admin.

| Rol | Usuario | Contraseña |
| --- | --- | --- |
| Maestro | `maestro.demo` | `AlTiro-demo-123!` |
| Cliente | `cliente.demo` | `AlTiro-cliente-123!` |
| Moderador | `moderador.demo` | `AlTiro-moderador-123!` |

## Base de datos

Sin variables adicionales se utiliza `db.sqlite3` en la raíz del proyecto.

Para usar PostgreSQL, define `POSTGRES_DB`. También se pueden configurar:

- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `POSTGRES_HOST`
- `POSTGRES_PORT`

Si `POSTGRES_DB` no está definido, la aplicación continúa usando SQLite.

La zona horaria predeterminada es `America/Santiago` y puede modificarse con
`TZ`.

## Dependencias

- Django `>=5.2,<6`
- `psycopg[binary] >=3.2,<4` para PostgreSQL
- Pillow para imágenes de postulación

## Pruebas

Las pruebas actuales cubren principalmente el flujo transaccional de solicitudes
y aceptación de cotizaciones:

```powershell
py manage.py test requests
```

Los casos verifican la creación de orden y comisión, la reserva del bloque, la
protección de propiedad de la solicitud, la expiración de cotizaciones y la
prevención de doble reserva.

## Notas actuales

- La búsqueda pública renderiza los perfiles aprobados y activos, pero varias
  opciones visuales de filtrado todavía no están conectadas a la vista.
- `pendientes-maestro/` y el endpoint de aceptación también están disponibles
  como respuestas JSON.
- Los modelos de reclamos y evaluaciones existen, aunque todavía no tienen un
  flujo completo de interfaz.
- La configuración actual es apta para desarrollo: usa `DEBUG=True`, permite
  todos los hosts y tiene una clave secreta de respaldo. Debe endurecerse antes
  de desplegar en producción.

## Estructura del proyecto

```text
altiroWeb/       Configuración y rutas principales
core/            Inicio y página 404
accounts/        Roles, paneles y curaduría
logIn/           Autenticación
join/            Postulación de maestros
masters/         Perfiles y licencias
lookMasters/     Catálogo público
catalog/         Servicios, comunas y seed
requests/        Solicitudes, cotizaciones y órdenes
scheduling/      Bloques de disponibilidad
commissions/     Comisiones e IVA
audit/           Eventos de auditoría
about/           Página informativa
manage.py        Comandos administrativos
requirements.txt Dependencias Python
```
