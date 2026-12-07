# AlTiro

AlTiro es una aplicación web desarrollada con Django que busca conectar a
personas que necesitan trabajos para el hogar con maestros y especialistas.
El proyecto prioriza la revisión de identidad y la curaduría de perfiles,
especialmente para profesionales que requieren acreditar licencias.

La interfaz presenta un catálogo de servicios y maestros, paneles distintos
para clientes, maestros y moderadores, y una base de dominio para solicitudes,
cotizaciones, disponibilidad, órdenes, comisiones y auditoría.

> **Estado del proyecto:** algunas piezas del flujo existen como modelos y
> lógica de negocio, pero todavía no tienen pantallas o endpoints para todo el
> ciclo. En particular, la aceptación de una cotización está implementada, pero
> no hay vistas para crear solicitudes ni para que los maestros publiquen
> cotizaciones desde la aplicación.

## Propósito y usuarios

- **Cliente:** crea una cuenta, consulta maestros aprobados y puede revisar sus
  solicitudes y órdenes en su panel.
- **Maestro:** postula con sus datos y una foto de su carné. Su perfil queda
  pendiente de revisión antes de operar.
- **Curador o administrador:** revisa postulaciones y cambia el estado de los
  perfiles. También puede administrar registros mediante Django Admin.

La aplicación está orientada inicialmente a servicios domésticos y el comando
de datos de demostración utiliza comunas del Gran Concepción.

## Arquitectura

Es una aplicación monolítica Django, renderizada en el servidor:

1. `altiroWeb/` contiene la configuración general, el enrutamiento raíz y las
   aplicaciones WSGI y ASGI.
2. Las aplicaciones Django separan las áreas del producto y sus modelos.
3. Las vistas reciben solicitudes HTTP, consultan los modelos y renderizan
   plantillas HTML; el endpoint para aceptar cotizaciones responde JSON.
4. Las plantillas se encuentran dentro de cada aplicación y usan el sistema de
   herencia de Django. Los estilos e imágenes se sirven como archivos estáticos.
5. Django ORM persiste los datos en SQLite por defecto o en PostgreSQL cuando
   se configura la conexión por variables de entorno.

### Aplicaciones

| Aplicación | Responsabilidad |
| --- | --- |
| `core` | Página de inicio y página 404 personalizada. |
| `logIn` | Formularios y vistas de registro, inicio y cierre de sesión. El usuario nuevo obtiene el rol de cliente. |
| `accounts` | Perfil de rol asociado a la cuenta, paneles por rol, búsqueda desde el panel y gestión de curaduría. |
| `join` | Formulario de postulación de maestros, validación de datos y carga de foto del carné. |
| `masters` | Perfil profesional del maestro, estado de curaduría y licencias/acreditaciones. |
| `lookMasters` | Vista pública que lista perfiles activos y aprobados. |
| `catalog` | Servicios y comunas, y la relación de cobertura entre ambos. Incluye el comando `seed`. |
| `requests` | Solicitudes, cotizaciones, órdenes y evaluaciones/reclamos; contiene el servicio transaccional de aceptación. |
| `scheduling` | Bloques de disponibilidad de los maestros y control de reserva. |
| `commissions` | Registro de comisión e IVA asociados a una orden. |
| `audit` | Eventos de auditoría con actor, acción, entidad y datos adicionales. |
| `about` | Página informativa sobre cómo funciona el servicio. |

Las aplicaciones `accounts`, `masters`, `catalog`, `requests`, `scheduling`,
`commissions` y `audit` exponen sus modelos en Django Admin.

### Modelos principales y relaciones

- `auth.User` es la cuenta de autenticación de Django. `accounts.Usuario` la
  complementa con rol, teléfono, comuna y estado de actividad.
- `masters.PerfilMaestro` se asocia uno a uno con una cuenta. Tiene
  especialidad, descripción, tarifa base, imagen del carné, estado de
  curaduría y estado activo. `masters.Licencia` guarda acreditaciones del
  perfil y su vigencia.
- `catalog.Servicio` puede cubrir varias `catalog.Comuna`; cada comuna puede
  estar asociada a varios servicios.
- `requests.Solicitud` enlaza al cliente, servicio y comuna. Una solicitud
  puede tener cotizaciones; cada `requests.Cotizacion` vincula un maestro, un
  bloque horario, un monto y una fecha límite.
- `requests.Orden` registra la contratación aceptada y enlaza la solicitud, la
  cotización, el cliente, el maestro y el bloque reservado.
- `requests.ReclamoEvaluacion` almacena una evaluación asociada a una orden,
  con puntaje, comentario y un indicador de reclamo.
- `scheduling.BloqueDisponibilidad` registra el horario del maestro y si está
  reservado.
- `commissions.Comision` registra los importes de comisión e IVA de una orden.
- `audit.EventoAuditoria` conserva quién realizó una acción, sobre qué entidad
  y datos contextuales en formato JSON.

### Flujos implementados

1. **Registro y acceso:** el registro valida correo, nombre, apellido y
   contraseñas; crea la cuenta y su perfil inicial de cliente. El inicio de
   sesión acepta correo o nombre de usuario.
2. **Postulación de maestro:** requiere iniciar sesión. El formulario valida
   los datos y acepta imágenes JPG o PNG de hasta 15 MB. La postulación queda
   inactiva y pendiente de revisión.
3. **Curaduría:** usuarios con rol de moderación pueden revisar perfiles,
   consultar el carné y aprobar, rechazar, suspender, reintegrar o eliminar una
   postulación, según su estado.
4. **Búsqueda:** el listado consulta perfiles activos y aprobados. La
   habilitación del perfil profesional también considera que tenga una
   licencia vigente.
5. **Aceptar cotización:** un cliente autenticado puede enviar un `POST` al
   endpoint correspondiente. La operación se ejecuta en una transacción,
   valida propiedad y vigencia, evita reservar dos veces, crea la orden,
   reserva el bloque, actualiza los estados, genera una comisión y registra un
   evento de auditoría.

## Rutas principales

| Ruta | Uso |
| --- | --- |
| `/` | Inicio. |
| `/about/` | Información del servicio. |
| `/buscarMaestros/` | Listado público de maestros activos y aprobados. |
| `/register/`, `/login/`, `/logout/` | Registro y autenticación. |
| `/ofrecerServicios/` | Formulario autenticado para postular como maestro. |
| `/dashboard/` | Panel según el rol del usuario. |
| `/dashboard/buscar-maestros/` | Búsqueda desde el panel del usuario autenticado. |
| `/dashboard/curaduria/` y `/curaduria/` | Gestión de postulaciones para moderación. |
| `/curaduria/postulante/<id>/` | Detalle de una postulación. |
| `/curaduria/postulante/<id>/carnet/` | Acceso moderado a la foto del carné. |
| `/cotizaciones/<id>/aceptar/` | Acepta una cotización mediante `POST` y devuelve JSON. |
| `/admin/` | Administración de Django. |

## Tecnologías y dependencias

- Python y Django (`Django>=5.2,<6`).
- SQLite como base de datos local predeterminada.
- PostgreSQL opcional, con `psycopg[binary]`.
- Django Templates, HTML y CSS para la interfaz.
- Pillow para validar las imágenes del formulario de postulación. **Pillow se
  usa en el código, pero actualmente no está declarado en `requirements.txt`**;
  debe instalarse por separado para ejecutar ese formulario.

## Preparar y ejecutar en Windows

Se requiere Python instalado y disponible mediante el lanzador `py`.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py -m pip install Pillow
py manage.py migrate
py manage.py seed
py manage.py runserver
```

La aplicación queda disponible en `http://127.0.0.1:8000/`. También se incluye
`preparar_windows.bat`, que ejecuta las migraciones, carga los datos de
demostración y levanta el servidor. El comando `seed` es idempotente y crea o
actualiza cuentas de prueba, un servicio, cobertura por comunas, un perfil
aprobado con licencia y un bloque de disponibilidad. El script de Windows
muestra en consola las credenciales de demostración que utiliza.

### Base de datos

Sin configuración adicional se utiliza `db.sqlite3` en la raíz del proyecto.
Para seleccionar PostgreSQL, define `POSTGRES_DB`; la configuración lee además:

- `POSTGRES_USER`
- `POSTGRES_PASSWORD`
- `POSTGRES_HOST`
- `POSTGRES_PORT`

Si `POSTGRES_DB` no está definido, las otras variables no cambian la selección
de SQLite. La zona horaria se configura con `TZ` y, por defecto, es
`America/Santiago`.

## Pruebas y administración

Las pruebas enfocadas en el flujo de solicitudes y aceptación de cotizaciones
se ejecutan con:

```powershell
py manage.py test requests
```

Cubren la creación de la orden, comisión y reserva, la protección de acceso a
la solicitud, la expiración de cotizaciones y la prevención de una segunda
reserva.

El panel `/admin/` permite gestionar los modelos registrados. Para acceder
deben existir un usuario con permisos de staff y las migraciones aplicadas.

## Alcance actual y notas de implementación

- Los formularios de filtros de búsqueda están presentes en las plantillas,
  pero las vistas de búsqueda no aplican esos filtros ni el orden solicitado.
- El panel muestra resúmenes de solicitudes, cotizaciones, órdenes y
  disponibilidad, pero no hay vistas para crear solicitudes, crear
  cotizaciones ni gestionar bloques horarios desde esos paneles.
- Los modelos de evaluación/reclamo y sus estados existen, pero no se encontró
  un flujo de interfaz para crearlos.
- La aceptación calcula una comisión del 12 % sobre el monto base y un IVA del
  19 % sobre esa comisión. El listado público contiene un texto que promete
  “sin comisiones”; conviene resolver esa diferencia de producto antes de
  presentar esa política como comportamiento definitivo.
- La configuración incluida es de desarrollo (`DEBUG=True`, hosts abiertos y
  clave secreta de respaldo). Debe revisarse antes de desplegar en producción.

## Estructura resumida

```text
altiroWeb/       Configuración, rutas y entradas WSGI/ASGI
core/            Inicio, 404, plantillas y estáticos globales
accounts/        Roles, paneles y curaduría
logIn/           Registro y autenticación
join/            Postulación de maestros
masters/         Perfiles profesionales y licencias
lookMasters/     Listado de maestros
catalog/         Servicios, comunas y datos de demostración
requests/        Solicitudes, cotizaciones, órdenes y aceptación
scheduling/      Disponibilidad
commissions/     Comisiones
audit/           Eventos de auditoría
about/           Página informativa
manage.py        Comandos de administración Django
requirements.txt Dependencias Python declaradas
```

> **Nota del repositorio:** toda actualización o commit debe notificarse con
> anticipación para que pueda evaluarse.
