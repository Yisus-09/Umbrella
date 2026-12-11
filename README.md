# UMBRELLA

Sistema web para gestionar obras de construcción: personal, avances, asistencia, inventario y presupuestos.

Hecho con Python 3.12, Django 5.2 y SQLite en desarrollo. En producción usa PostgreSQL.

## Roles

- **Administrador:** puede hacer todo.
- **Arquitecto:** crea obras, registra avances semanales por meta y asistencia.
- **Trabajador:** consulta el avance general de sus obras y sus propios días trabajados.

El avance general se calcula con el último porcentaje de cada meta, ponderado por el peso planificado. Administradores y arquitectos pueden guardar un registro por meta y semana (la semana comienza en lunes); el historial detallado solo está disponible para ellos.

## Cómo ejecutarlo

```powershell
$env:DJANGO_SECRET_KEY = & .\.venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

Genera la clave en la terminal y no la subas al repositorio. En un hosting, configura `DJANGO_SECRET_KEY` como variable de entorno.

Luego abre http://127.0.0.1:8000/

## Despliegue en Vercel

Vercel detecta Django desde `manage.py` y usa Python 3.12. En el proyecto de Vercel:

1. Importa el repositorio y selecciona la rama `version-local-django`.
2. Conecta una base PostgreSQL y asegúrate de que su URL esté disponible como `DATABASE_URL`.
3. Configura `DJANGO_SECRET_KEY` con una clave aleatoria, `DJANGO_ALLOWED_HOSTS` con el dominio (sin `https://`) y `DJANGO_DEBUG=False`.
4. Después de configurar la base, aplica las migraciones con `python manage.py migrate`.

No subas la URL de PostgreSQL ni la clave al repositorio. Vercel sirve los archivos estáticos usando `STATIC_ROOT`.

## Estructura del proyecto

```text
Umbral/
├── configuracion/             # Ajustes globales y rutas principales de Django
├── obras/                     # Aplicación: lógica, modelos, formularios y URLs
│   ├── migrations/            # Cambios versionados del esquema de la base de datos
│   ├── static/obras/css/      # CSS propio de la aplicación
│   └── templates/             # HTML de la aplicación y plantilla de inicio de sesión
├── db.sqlite3                 # Base de datos local
├── manage.py                  # Comandos de administración de Django
└── requirements.txt           # Dependencias de Python
```

La aplicación se organiza por responsabilidad: `vistas.py` recibe las solicitudes y prepara datos; `models.py` define los datos; `forms.py` valida formularios; `urls.py` conecta direcciones con vistas; y `templates/` presenta las páginas. El CSS se sirve desde `static/`. A diferencia de Foodzy, que es HTML/CSS estático, Umbral usa Django para manejar usuarios, permisos y datos.

## Estado

- [x] Login y roles
- [x] Paneles por rol
- [x] Obras y metas
- [x] Maestros (ficha completa)
- [x] Rubros y APU
- [x] Asistencia
- [x] Avances semanales de obra
- [ ] Pagos
- [ ] Inventario y presupuestos
