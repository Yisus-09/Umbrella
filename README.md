# UMBRELLA

Sistema web para gestionar obras de construcción: personal, avances, asistencia, inventario y presupuestos.

Hecho con Python, Django 3.2 y SQLite.

## Roles

- **Administrador:** puede hacer todo.
- **Arquitecto:** crea obras, revisa avances y registra asistencia.
- **Trabajador:** registra sus avances y ve solo su información.

## Cómo ejecutarlo

```powershell
$env:DJANGO_SECRET_KEY = & .\.venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

Genera la clave en la terminal y no la subas al repositorio. En un hosting, configura `DJANGO_SECRET_KEY` como variable de entorno.

Luego abre http://127.0.0.1:8000/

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
- [ ] Avances
- [ ] Pagos
- [ ] Inventario y presupuestos
