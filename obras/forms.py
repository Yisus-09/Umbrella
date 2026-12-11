from decimal import Decimal

from django import forms
from django.contrib.auth.models import User

from .models import AvanceMeta, LineaApu, MetaObra, Obra, Perfil, Rubro


class ObraForm(forms.ModelForm):
    class Meta:
        model = Obra
        fields = [
            'nombre', 'propietario', 'ubicacion', 'fecha_inicio',
            'estado', 'alcance', 'documentacion', 'trabajadores',
        ]
        widgets = {
            'fecha_inicio': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'trabajadores': forms.CheckboxSelectMultiple,
            'alcance': forms.Textarea(attrs={'rows': 3}),
            'documentacion': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Muestra el nombre del maestro en la lista de trabajadores.
        self.fields['trabajadores'].label_from_instance = lambda perfil: perfil.nombre


class MetaForm(forms.ModelForm):
    class Meta:
        model = MetaObra
        fields = ['nombre', 'peso']

    def __init__(self, *args, obra, **kwargs):
        super().__init__(*args, **kwargs)
        self.obra = obra

    def clean_peso(self):
        peso = self.cleaned_data['peso']
        usado = self.obra.total_pesos()
        if usado + peso > 100:
            raise forms.ValidationError(f'Los pesos no pueden pasar de 100%. Solo quedan {100 - usado}%.')
        return peso


class AvanceMetaForm(forms.ModelForm):
    class Meta:
        model = AvanceMeta
        fields = ['semana_inicio', 'porcentaje', 'observacion']
        widgets = {
            'semana_inicio': forms.DateInput(attrs={'type': 'date'}),
            'porcentaje': forms.NumberInput(attrs={'min': '0', 'max': '100', 'step': '0.01'}),
            'observacion': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, meta, **kwargs):
        super().__init__(*args, **kwargs)
        self.meta = meta

    def clean_semana_inicio(self):
        semana_inicio = self.cleaned_data['semana_inicio']
        if semana_inicio.weekday() != 0:
            raise forms.ValidationError('Elige el lunes de la semana que estás reportando.')
        if self.meta.avances.filter(semana_inicio=semana_inicio).exists():
            raise forms.ValidationError('Ya existe un avance para esta meta y semana.')
        return semana_inicio


class MaestroForm(forms.Form):
    """Ficha de un maestro: crea o edita su usuario y su perfil a la vez."""

    username = forms.CharField(label='Usuario (para iniciar sesión)', max_length=150)
    password = forms.CharField(label='Contraseña', widget=forms.PasswordInput(render_value=False), required=False)
    nombre = forms.CharField(label='Nombre', max_length=150)
    cargo = forms.CharField(max_length=100)
    salario = forms.DecimalField(label='Salario por día', max_digits=8, decimal_places=2, min_value=Decimal('0'))
    ci = forms.CharField(label='Número de CI', max_length=15)
    tipo_sangre = forms.ChoiceField(label='Tipo de sangre', choices=[('', '---------')] + Perfil.SANGRE)
    contacto_emergencia = forms.CharField(label='Contacto de emergencia', max_length=150,
                                          help_text='Nombre y teléfono.')

    def __init__(self, *args, perfil=None, **kwargs):
        self.perfil = perfil
        if perfil is not None:
            kwargs.setdefault('initial', {
                'username': perfil.usuario.username,
                'nombre': perfil.usuario.first_name,
                'cargo': perfil.cargo,
                'salario': perfil.salario,
                'ci': perfil.ci,
                'tipo_sangre': perfil.tipo_sangre,
                'contacto_emergencia': perfil.contacto_emergencia,
            })
        super().__init__(*args, **kwargs)
        if perfil is not None:
            self.fields['password'].help_text = 'Déjala vacía para no cambiarla.'

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        repetidos = User.objects.filter(username=username)
        if self.perfil is not None:
            repetidos = repetidos.exclude(pk=self.perfil.usuario_id)
        if repetidos.exists():
            raise forms.ValidationError('Ya existe un usuario con ese nombre.')
        return username

    def clean_ci(self):
        ci = self.cleaned_data['ci'].strip()
        repetidos = Perfil.objects.filter(ci=ci)
        if self.perfil is not None:
            repetidos = repetidos.exclude(pk=self.perfil.pk)
        if repetidos.exists():
            raise forms.ValidationError('Ya hay un maestro con ese número de CI.')
        return ci

    def clean_password(self):
        password = self.cleaned_data['password']
        if self.perfil is None and not password:
            raise forms.ValidationError('Escribe una contraseña para el nuevo maestro.')
        return password

    def save(self):
        datos = self.cleaned_data
        if self.perfil is None:
            usuario = User.objects.create_user(datos['username'], password=datos['password'])
            perfil = Perfil(usuario=usuario, tipo='trabajador')
        else:
            perfil = self.perfil
            usuario = perfil.usuario
            usuario.username = datos['username']
            if datos['password']:
                usuario.set_password(datos['password'])
        usuario.first_name = datos['nombre']
        usuario.save()
        perfil.cargo = datos['cargo']
        perfil.salario = datos['salario']
        perfil.ci = datos['ci']
        perfil.tipo_sangre = datos['tipo_sangre']
        perfil.contacto_emergencia = datos['contacto_emergencia']
        perfil.save()
        return perfil


class RubroForm(forms.ModelForm):
    class Meta:
        model = Rubro
        fields = ['descripcion', 'unidad', 'cantidad', 'indirectos', 'utilidad']


class LineaApuForm(forms.ModelForm):
    class Meta:
        model = LineaApu
        fields = ['tipo', 'descripcion', 'unidad', 'cantidad', 'costo_unitario']
