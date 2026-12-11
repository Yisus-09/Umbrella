from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


def lunes_de_semana_actual():
    hoy = timezone.localdate()
    return hoy - timedelta(days=hoy.weekday())


class Perfil(models.Model):
    """Rol del usuario y, si es maestro (trabajador), su ficha personal."""

    TIPOS = [
        ('administrador', 'Administrador'),
        ('arquitecto', 'Arquitecto'),
        ('trabajador', 'Trabajador'),
    ]
    SANGRE = [(s, s) for s in ('O+', 'O-', 'A+', 'A-', 'B+', 'B-', 'AB+', 'AB-')]

    usuario = models.OneToOneField(User, on_delete=models.CASCADE)
    tipo = models.CharField(max_length=20, choices=TIPOS, default='trabajador')
    cargo = models.CharField(max_length=100, blank=True)
    salario = models.DecimalField('Salario por día', max_digits=8, decimal_places=2, default=0)
    ci = models.CharField('Número de CI', max_length=15, unique=True, null=True, blank=True)
    tipo_sangre = models.CharField('Tipo de sangre', max_length=3, choices=SANGRE, blank=True)
    contacto_emergencia = models.CharField('Contacto de emergencia', max_length=150, blank=True)

    def __str__(self):
        return f'{self.nombre} ({self.tipo})'

    @property
    def nombre(self):
        return self.usuario.get_full_name() or self.usuario.username


class Obra(models.Model):
    """Una obra de construcción con sus trabajadores asignados."""

    ESTADOS = [
        ('activa', 'Activa'),
        ('pausada', 'Pausada'),
        ('terminada', 'Terminada'),
    ]

    nombre = models.CharField('Nombre del proyecto', max_length=100)
    propietario = models.CharField(max_length=100, blank=True)
    ubicacion = models.CharField('Ubicación', max_length=200, blank=True)
    fecha_inicio = models.DateField('Fecha de inicio', null=True, blank=True)
    alcance = models.TextField(help_text='Qué se va a construir. Esto equivale al 100% de la obra.')
    estado = models.CharField(max_length=20, choices=ESTADOS, default='activa')
    documentacion = models.TextField(
        'Documentación', blank=True,
        help_text='Anota qué documentos hay o pega enlaces (Drive, planos, contratos...).',
    )
    trabajadores = models.ManyToManyField(
        Perfil, blank=True, related_name='obras', limit_choices_to={'tipo': 'trabajador'}
    )

    class Meta:
        ordering = ['nombre']

    def __str__(self):
        return self.nombre

    def total_pesos(self):
        """Suma de los pesos de sus metas (debe llegar a 100)."""
        return self.metas.aggregate(total=models.Sum('peso'))['total'] or 0

    def total_rubros(self):
        """Suma del valor total de todos sus rubros."""
        return sum((r.total() for r in self.rubros.all()), Decimal('0.00'))


class Rubro(models.Model):
    """Un rubro de la obra (por ejemplo, 'Excavación'), con su APU.

    APU = análisis de precio unitario: los costos de materiales, mano de obra,
    equipo y transporte necesarios para hacer UNA unidad del rubro.
    """

    UNIDADES = [
        ('m', 'm'), ('m2', 'm²'), ('m3', 'm³'), ('kg', 'kg'),
        ('u', 'unidad'), ('glb', 'global'), ('pto', 'punto'),
    ]

    obra = models.ForeignKey(Obra, on_delete=models.CASCADE, related_name='rubros')
    descripcion = models.CharField('Descripción', max_length=150)
    unidad = models.CharField(max_length=5, choices=UNIDADES, default='m2')
    cantidad = models.DecimalField(
        max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))],
        help_text='Cuántas unidades se harán en la obra.',
    )
    indirectos = models.DecimalField(
        'Indirectos (%)', max_digits=5, decimal_places=2, default=Decimal('15'),
        validators=[MinValueValidator(Decimal('0'))],
    )
    utilidad = models.DecimalField(
        'Utilidad (%)', max_digits=5, decimal_places=2, default=Decimal('10'),
        validators=[MinValueValidator(Decimal('0'))],
    )

    class Meta:
        ordering = ['id']

    def __str__(self):
        return self.descripcion

    def subtotal_tipo(self, tipo):
        return sum((l.subtotal() for l in self.lineas.all() if l.tipo == tipo), Decimal('0.00'))

    def costo_directo(self):
        """Materiales + mano de obra + equipo + transporte, por unidad."""
        return sum((l.subtotal() for l in self.lineas.all()), Decimal('0.00'))

    def monto_indirectos(self):
        return (self.costo_directo() * self.indirectos / 100).quantize(Decimal('0.01'))

    def monto_utilidad(self):
        return (self.costo_directo() * self.utilidad / 100).quantize(Decimal('0.01'))

    def precio_unitario(self):
        """Costo directo + indirectos + utilidad."""
        return self.costo_directo() + self.monto_indirectos() + self.monto_utilidad()

    def total(self):
        """Precio unitario por la cantidad del rubro."""
        return (self.precio_unitario() * self.cantidad).quantize(Decimal('0.01'))


class LineaApu(models.Model):
    """Una línea del APU: un material, mano de obra, equipo o transporte."""

    TIPOS = [
        ('material', 'Material'),
        ('mano_obra', 'Mano de obra'),
        ('equipo', 'Equipo'),
        ('transporte', 'Transporte'),
    ]

    rubro = models.ForeignKey(Rubro, on_delete=models.CASCADE, related_name='lineas')
    tipo = models.CharField(max_length=20, choices=TIPOS)
    descripcion = models.CharField('Descripción', max_length=150)
    unidad = models.CharField(max_length=20, blank=True)
    cantidad = models.DecimalField(
        max_digits=12, decimal_places=4, validators=[MinValueValidator(Decimal('0'))],
        help_text='Cantidad necesaria para UNA unidad del rubro.',
    )
    costo_unitario = models.DecimalField(
        'Costo unitario', max_digits=12, decimal_places=4,
        validators=[MinValueValidator(Decimal('0'))],
    )

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f'{self.get_tipo_display()}: {self.descripcion}'

    def subtotal(self):
        return (self.cantidad * self.costo_unitario).quantize(Decimal('0.01'))


class Asistencia(models.Model):
    """Un trabajador que fue a una obra en una fecha.

    La tarifa se copia al registrar (RN6): si el sueldo cambia después,
    el historial no se altera. Si el trabajador va a dos obras el mismo día,
    cobra un solo día repartido en fracciones (RN7).
    """

    perfil = models.ForeignKey(Perfil, on_delete=models.CASCADE, related_name='asistencias')
    obra = models.ForeignKey(Obra, on_delete=models.CASCADE, related_name='asistencias')
    fecha = models.DateField()
    tarifa_aplicada = models.DecimalField(max_digits=8, decimal_places=2)
    fraccion_dia = models.DecimalField(max_digits=5, decimal_places=4, default=1)

    class Meta:
        unique_together = ('perfil', 'obra', 'fecha')
        ordering = ['-fecha', 'obra__nombre']

    def __str__(self):
        return f'{self.perfil.usuario.username} - {self.obra} - {self.fecha}'

    @staticmethod
    def repartir_dia(fecha):
        """Reparte cada día entre las obras donde el trabajador estuvo ese día."""
        for perfil in Perfil.objects.filter(asistencias__fecha=fecha).distinct():
            registros = perfil.asistencias.filter(fecha=fecha)
            fraccion = (Decimal(1) / registros.count()).quantize(Decimal('0.0001'))
            registros.update(fraccion_dia=fraccion)


class MetaObra(models.Model):
    """Una parte de la obra. Los pesos de todas las metas deben sumar 100."""

    obra = models.ForeignKey(Obra, on_delete=models.CASCADE, related_name='metas')
    nombre = models.CharField(max_length=100)
    peso = models.DecimalField(
        max_digits=5, decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01')), MaxValueValidator(Decimal('100'))],
        help_text='Porcentaje que esta meta aporta a la obra (de 0.01 a 100).',
    )

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f'{self.nombre} ({self.peso}%)'


class AvanceMeta(models.Model):
    meta = models.ForeignKey(MetaObra, on_delete=models.CASCADE, related_name='avances')
    semana_inicio = models.DateField('Semana iniciada el', default=lunes_de_semana_actual)
    porcentaje = models.DecimalField(
        'Avance de la meta (%)',
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0')), MaxValueValidator(Decimal('100'))],
    )
    observacion = models.TextField('Observación', blank=True)
    registrado_por = models.ForeignKey(
        Perfil,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='avances_registrados',
    )

    class Meta:
        ordering = ['-semana_inicio', '-pk']
        constraints = [
            models.UniqueConstraint(
                fields=['meta', 'semana_inicio'],
                name='un_avance_por_meta_y_semana',
            ),
        ]

    def clean(self):
        super().clean()
        if self.semana_inicio and self.semana_inicio.weekday() != 0:
            raise ValidationError({
                'semana_inicio': 'La semana debe comenzar en lunes.',
            })

    def __str__(self):
        return f'{self.meta.nombre} - {self.semana_inicio}: {self.porcentaje}%'
