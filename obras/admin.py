from django.contrib import admin

from .models import Asistencia, LineaApu, MetaObra, Obra, Perfil, Rubro

admin.site.register(Perfil)
admin.site.register(Rubro)
admin.site.register(LineaApu)
admin.site.register(Asistencia)
admin.site.register(Obra)
admin.site.register(MetaObra)
