from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import LineaApuForm, MaestroForm, MetaForm, ObraForm, RubroForm
from .models import Asistencia, LineaApu, MetaObra, Obra, Perfil, Rubro


def obtener_perfil(usuario):
    """Devuelve el perfil del usuario; si no existe, lo crea."""
    tipo = 'administrador' if usuario.is_superuser else 'trabajador'
    perfil, _ = Perfil.objects.get_or_create(usuario=usuario, defaults={'tipo': tipo})
    return perfil


# ---------- Paneles ----------

@login_required
def inicio(request):
    """Envía a cada usuario a su propio panel según su rol."""
    perfil = obtener_perfil(request.user)
    return redirect('panel_' + perfil.tipo)


@login_required
def panel_administrador(request):
    if obtener_perfil(request.user).tipo != 'administrador':
        return redirect('inicio')
    contexto = {
        'usuarios': User.objects.select_related('perfil').order_by('username'),
        'total_arquitectos': Perfil.objects.filter(tipo='arquitecto').count(),
        'total_trabajadores': Perfil.objects.filter(tipo='trabajador').count(),
        'total_obras': Obra.objects.count(),
    }
    return render(request, 'obras/panel_administrador.html', contexto)


@login_required
def panel_arquitecto(request):
    if obtener_perfil(request.user).tipo != 'arquitecto':
        return redirect('inicio')
    contexto = {
        'total_trabajadores': Perfil.objects.filter(tipo='trabajador').count(),
        'total_obras': Obra.objects.count(),
    }
    return render(request, 'obras/panel_arquitecto.html', contexto)


@login_required
def panel_trabajador(request):
    perfil = obtener_perfil(request.user)
    if perfil.tipo != 'trabajador':
        return redirect('inicio')
    return render(request, 'obras/panel_trabajador.html', {'total_obras': perfil.obras.count()})


# ---------- Obras ----------

@login_required
def obras_lista(request):
    perfil = obtener_perfil(request.user)
    if perfil.tipo == 'trabajador':
        obras = perfil.obras.all()  # solo las obras donde fue asignado
    else:
        obras = Obra.objects.all()
    return render(request, 'obras/obras_lista.html', {'obras': obras, 'es_gestor': perfil.tipo != 'trabajador'})


@login_required
def obra_detalle(request, pk):
    perfil = obtener_perfil(request.user)
    if perfil.tipo == 'trabajador':
        obra = get_object_or_404(perfil.obras, pk=pk)
    else:
        obra = get_object_or_404(Obra, pk=pk)
    contexto = {
        'obra': obra,
        'es_gestor': perfil.tipo != 'trabajador',
        'total_pesos': obra.total_pesos(),
        'faltante': 100 - obra.total_pesos(),
    }
    return render(request, 'obras/obra_detalle.html', contexto)


@login_required
def obra_nueva(request):
    if obtener_perfil(request.user).tipo == 'trabajador':
        return redirect('inicio')
    form = ObraForm(request.POST or None)
    if form.is_valid():
        obra = form.save()
        messages.success(request, 'Obra creada. Ahora agrega sus metas.')
        return redirect('obra_detalle', pk=obra.pk)
    return render(request, 'obras/obra_form.html', {'form': form, 'titulo': 'Nueva obra'})


@login_required
def obra_editar(request, pk):
    if obtener_perfil(request.user).tipo == 'trabajador':
        return redirect('inicio')
    obra = get_object_or_404(Obra, pk=pk)
    form = ObraForm(request.POST or None, instance=obra)
    if form.is_valid():
        form.save()
        messages.success(request, 'Obra actualizada.')
        return redirect('obra_detalle', pk=obra.pk)
    return render(request, 'obras/obra_form.html', {'form': form, 'titulo': 'Editar obra'})


# ---------- Metas ----------

@login_required
def meta_nueva(request, obra_pk):
    if obtener_perfil(request.user).tipo == 'trabajador':
        return redirect('inicio')
    obra = get_object_or_404(Obra, pk=obra_pk)
    form = MetaForm(request.POST or None, obra=obra)
    if form.is_valid():
        meta = form.save(commit=False)
        meta.obra = obra
        meta.save()
        messages.success(request, 'Meta agregada.')
        return redirect('obra_detalle', pk=obra.pk)
    contexto = {'form': form, 'titulo': 'Nueva meta', 'obra': obra, 'disponible': 100 - obra.total_pesos()}
    return render(request, 'obras/meta_form.html', contexto)


@login_required
def meta_eliminar(request, pk):
    if obtener_perfil(request.user).tipo == 'trabajador':
        return redirect('inicio')
    meta = get_object_or_404(MetaObra, pk=pk)
    obra_pk = meta.obra_id
    if request.method == 'POST':
        meta.delete()
        messages.success(request, 'Meta eliminada.')
    return redirect('obra_detalle', pk=obra_pk)


# ---------- Asistencia ----------

def leer_fecha(texto):
    """Convierte '2026-11-24' en fecha; si no es válida, usa hoy."""
    try:
        return date.fromisoformat(texto)
    except (TypeError, ValueError):
        return timezone.localdate()


@login_required
def asistencia_registro(request):
    """El arquitecto marca qué trabajadores fueron a cada obra en una fecha."""
    if obtener_perfil(request.user).tipo == 'trabajador':
        return redirect('inicio')

    fecha = leer_fecha(request.POST.get('fecha') or request.GET.get('fecha'))
    obras = Obra.objects.filter(estado='activa').prefetch_related('trabajadores__usuario')

    if request.method == 'POST':
        for obra in obras:
            marcados = set(map(int, request.POST.getlist(f'obra_{obra.pk}')))
            existentes = {a.perfil_id: a for a in obra.asistencias.filter(fecha=fecha)}
            # Quita a los que se desmarcaron
            for perfil_id, registro in existentes.items():
                if perfil_id not in marcados:
                    registro.delete()
            # Agrega a los nuevos (la tarifa se copia en este momento)
            for perfil in obra.trabajadores.filter(pk__in=marcados):
                if perfil.pk not in existentes:
                    Asistencia.objects.create(
                        perfil=perfil, obra=obra, fecha=fecha, tarifa_aplicada=perfil.salario
                    )
        Asistencia.repartir_dia(fecha)
        messages.success(request, f'Asistencia del {fecha:%d/%m/%Y} guardada.')
        return redirect(f"{request.path}?fecha={fecha.isoformat()}")

    registrados = set(Asistencia.objects.filter(fecha=fecha).values_list('obra_id', 'perfil_id'))
    bloques = []
    for obra in obras:
        trabajadores = [
            {'perfil': p, 'marcado': (obra.pk, p.pk) in registrados}
            for p in obra.trabajadores.all()
        ]
        bloques.append({'obra': obra, 'trabajadores': trabajadores})
    return render(request, 'obras/asistencia_registro.html', {'fecha': fecha, 'bloques': bloques})


@login_required
def mi_asistencia(request):
    """El trabajador ve solo sus propios días trabajados."""
    perfil = obtener_perfil(request.user)
    if perfil.tipo != 'trabajador':
        return redirect('inicio')
    registros = perfil.asistencias.select_related('obra')
    dias = registros.aggregate(total=Sum('fraccion_dia'))['total'] or 0
    return render(request, 'obras/mi_asistencia.html', {'registros': registros, 'dias': dias})


# ---------- Maestros (trabajadores) ----------

@login_required
def maestros_lista(request):
    if obtener_perfil(request.user).tipo == 'trabajador':
        return redirect('inicio')
    maestros = Perfil.objects.filter(tipo='trabajador').select_related('usuario').order_by('usuario__first_name')
    return render(request, 'obras/maestros_lista.html', {'maestros': maestros})


@login_required
def maestro_nuevo(request):
    if obtener_perfil(request.user).tipo == 'trabajador':
        return redirect('inicio')
    form = MaestroForm(request.POST or None)
    if form.is_valid():
        form.save()
        messages.success(request, 'Maestro creado. Ya puede iniciar sesión.')
        return redirect('maestros_lista')
    return render(request, 'obras/maestro_form.html', {'form': form, 'titulo': 'Nuevo maestro'})


@login_required
def maestro_editar(request, pk):
    if obtener_perfil(request.user).tipo == 'trabajador':
        return redirect('inicio')
    perfil = get_object_or_404(Perfil, pk=pk, tipo='trabajador')
    form = MaestroForm(request.POST or None, perfil=perfil)
    if form.is_valid():
        form.save()
        messages.success(request, 'Datos del maestro actualizados.')
        return redirect('maestros_lista')
    return render(request, 'obras/maestro_form.html', {'form': form, 'titulo': 'Editar maestro'})


# ---------- Rubros y APU ----------

@login_required
def rubro_nuevo(request, obra_pk):
    if obtener_perfil(request.user).tipo == 'trabajador':
        return redirect('inicio')
    obra = get_object_or_404(Obra, pk=obra_pk)
    form = RubroForm(request.POST or None)
    if form.is_valid():
        rubro = form.save(commit=False)
        rubro.obra = obra
        rubro.save()
        messages.success(request, 'Rubro creado. Ahora arma su APU.')
        return redirect('rubro_detalle', pk=rubro.pk)
    return render(request, 'obras/rubro_form.html', {'form': form, 'titulo': 'Nuevo rubro', 'obra': obra})


@login_required
def rubro_editar(request, pk):
    if obtener_perfil(request.user).tipo == 'trabajador':
        return redirect('inicio')
    rubro = get_object_or_404(Rubro, pk=pk)
    form = RubroForm(request.POST or None, instance=rubro)
    if form.is_valid():
        form.save()
        messages.success(request, 'Rubro actualizado.')
        return redirect('rubro_detalle', pk=rubro.pk)
    return render(request, 'obras/rubro_form.html', {'form': form, 'titulo': 'Editar rubro', 'obra': rubro.obra})


@login_required
def rubro_detalle(request, pk):
    """Muestra el APU del rubro y permite agregar líneas."""
    if obtener_perfil(request.user).tipo == 'trabajador':
        return redirect('inicio')
    rubro = get_object_or_404(Rubro, pk=pk)
    form = LineaApuForm(request.POST or None)
    if form.is_valid():
        linea = form.save(commit=False)
        linea.rubro = rubro
        linea.save()
        messages.success(request, 'Línea agregada al APU.')
        return redirect('rubro_detalle', pk=rubro.pk)
    grupos = [
        {'nombre': nombre, 'lineas': [l for l in rubro.lineas.all() if l.tipo == tipo],
         'subtotal': rubro.subtotal_tipo(tipo)}
        for tipo, nombre in LineaApu.TIPOS
    ]
    return render(request, 'obras/rubro_detalle.html', {'rubro': rubro, 'grupos': grupos, 'form': form})


@login_required
def rubro_eliminar(request, pk):
    if obtener_perfil(request.user).tipo == 'trabajador':
        return redirect('inicio')
    rubro = get_object_or_404(Rubro, pk=pk)
    obra_pk = rubro.obra_id
    if request.method == 'POST':
        rubro.delete()
        messages.success(request, 'Rubro eliminado.')
    return redirect('obra_detalle', pk=obra_pk)


@login_required
def linea_eliminar(request, pk):
    if obtener_perfil(request.user).tipo == 'trabajador':
        return redirect('inicio')
    linea = get_object_or_404(LineaApu, pk=pk)
    rubro_pk = linea.rubro_id
    if request.method == 'POST':
        linea.delete()
        messages.success(request, 'Línea eliminada.')
    return redirect('rubro_detalle', pk=rubro_pk)
