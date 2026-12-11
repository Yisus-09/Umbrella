from django.urls import path

from . import vistas

urlpatterns = [
    path('', vistas.inicio, name='inicio'),
    path('panel/administrador/', vistas.panel_administrador, name='panel_administrador'),
    path('panel/arquitecto/', vistas.panel_arquitecto, name='panel_arquitecto'),
    path('panel/trabajador/', vistas.panel_trabajador, name='panel_trabajador'),

    path('obras/', vistas.obras_lista, name='obras_lista'),
    path('obras/nueva/', vistas.obra_nueva, name='obra_nueva'),
    path('obras/<int:pk>/', vistas.obra_detalle, name='obra_detalle'),
    path('obras/<int:pk>/editar/', vistas.obra_editar, name='obra_editar'),
    path('obras/<int:obra_pk>/metas/nueva/', vistas.meta_nueva, name='meta_nueva'),
    path('metas/<int:pk>/eliminar/', vistas.meta_eliminar, name='meta_eliminar'),
    path('metas/<int:meta_pk>/avances/nuevo/', vistas.avance_meta_nuevo, name='avance_meta_nuevo'),

    path('maestros/', vistas.maestros_lista, name='maestros_lista'),
    path('maestros/nuevo/', vistas.maestro_nuevo, name='maestro_nuevo'),
    path('maestros/<int:pk>/editar/', vistas.maestro_editar, name='maestro_editar'),

    path('obras/<int:obra_pk>/rubros/nuevo/', vistas.rubro_nuevo, name='rubro_nuevo'),
    path('rubros/<int:pk>/', vistas.rubro_detalle, name='rubro_detalle'),
    path('rubros/<int:pk>/editar/', vistas.rubro_editar, name='rubro_editar'),
    path('rubros/<int:pk>/eliminar/', vistas.rubro_eliminar, name='rubro_eliminar'),
    path('lineas/<int:pk>/eliminar/', vistas.linea_eliminar, name='linea_eliminar'),

    path('asistencia/', vistas.asistencia_registro, name='asistencia_registro'),
    path('mi-asistencia/', vistas.mi_asistencia, name='mi_asistencia'),
]
