from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import LineaApu, Obra, Perfil, Rubro

DATOS_MAESTRO = {
    'username': 'juan', 'password': 'clave123', 'nombre': 'Juan Pérez', 'cargo': 'Albañil',
    'salario': '25.00', 'ci': '1712345678', 'tipo_sangre': 'O+',
    'contacto_emergencia': 'María Pérez 0991234567',
}


class MaestrosTests(TestCase):
    def setUp(self):
        self.arquitecto = User.objects.create_user('arq', password='clave')
        Perfil.objects.create(usuario=self.arquitecto, tipo='arquitecto')
        self.usuario_trab = User.objects.create_user('trab', password='clave')
        Perfil.objects.create(usuario=self.usuario_trab, tipo='trabajador')

    def test_arquitecto_crea_maestro_con_todos_sus_datos(self):
        self.client.force_login(self.arquitecto)
        respuesta = self.client.post(reverse('maestro_nuevo'), DATOS_MAESTRO)
        self.assertRedirects(respuesta, reverse('maestros_lista'))
        perfil = Perfil.objects.get(usuario__username='juan')
        self.assertEqual(perfil.tipo, 'trabajador')
        self.assertEqual(perfil.cargo, 'Albañil')
        self.assertEqual(perfil.salario, Decimal('25.00'))
        self.assertEqual(perfil.ci, '1712345678')
        self.assertEqual(perfil.tipo_sangre, 'O+')
        self.assertEqual(perfil.contacto_emergencia, 'María Pérez 0991234567')
        self.assertEqual(perfil.nombre, 'Juan Pérez')

    def test_el_maestro_creado_puede_iniciar_sesion(self):
        self.client.force_login(self.arquitecto)
        self.client.post(reverse('maestro_nuevo'), DATOS_MAESTRO)
        self.client.logout()
        respuesta = self.client.post(reverse('login'), {'username': 'juan', 'password': 'clave123'})
        self.assertRedirects(respuesta, reverse('inicio'), fetch_redirect_response=False)

    def test_no_se_repite_el_ci(self):
        self.client.force_login(self.arquitecto)
        self.client.post(reverse('maestro_nuevo'), DATOS_MAESTRO)
        respuesta = self.client.post(reverse('maestro_nuevo'), dict(DATOS_MAESTRO, username='otro'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(User.objects.filter(username='otro').exists())

    def test_contrasena_obligatoria_al_crear(self):
        self.client.force_login(self.arquitecto)
        respuesta = self.client.post(reverse('maestro_nuevo'), dict(DATOS_MAESTRO, password=''))
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(User.objects.filter(username='juan').exists())

    def test_editar_sin_contrasena_no_la_cambia(self):
        self.client.force_login(self.arquitecto)
        self.client.post(reverse('maestro_nuevo'), DATOS_MAESTRO)
        perfil = Perfil.objects.get(usuario__username='juan')
        self.client.post(reverse('maestro_editar', args=[perfil.pk]),
                         dict(DATOS_MAESTRO, password='', cargo='Maestro mayor', salario='30'))
        perfil.refresh_from_db()
        self.assertEqual(perfil.cargo, 'Maestro mayor')
        self.assertEqual(perfil.salario, Decimal('30.00'))
        self.assertTrue(perfil.usuario.check_password('clave123'))

    def test_trabajador_no_entra_a_maestros(self):
        self.client.force_login(self.usuario_trab)
        for nombre in ('maestros_lista', 'maestro_nuevo'):
            self.assertRedirects(self.client.get(reverse(nombre)), reverse('inicio'),
                                 fetch_redirect_response=False)


class ObraAmpliadaTests(TestCase):
    def setUp(self):
        self.arquitecto = User.objects.create_user('arq', password='clave')
        Perfil.objects.create(usuario=self.arquitecto, tipo='arquitecto')
        self.usuario_trab = User.objects.create_user('trab', password='clave')
        self.trab = Perfil.objects.create(usuario=self.usuario_trab, tipo='trabajador')

    def test_crear_obra_con_todos_los_datos(self):
        self.client.force_login(self.arquitecto)
        self.client.post(reverse('obra_nueva'), {
            'nombre': 'Casa Pérez', 'propietario': 'Ana Pérez', 'ubicacion': 'Quito, Cumbayá',
            'fecha_inicio': '2026-11-01', 'estado': 'activa', 'alcance': 'Casa de dos pisos',
            'documentacion': 'Planos: https://drive.google.com/ejemplo', 'trabajadores': [self.trab.pk],
        })
        obra = Obra.objects.get(nombre='Casa Pérez')
        self.assertEqual(obra.propietario, 'Ana Pérez')
        self.assertEqual(obra.ubicacion, 'Quito, Cumbayá')
        self.assertEqual(str(obra.fecha_inicio), '2026-11-01')
        self.assertIn('drive.google.com', obra.documentacion)

    def test_trabajador_no_ve_la_documentacion(self):
        obra = Obra.objects.create(nombre='Casa', alcance='x', documentacion='SECRETO-CONTRATO')
        obra.trabajadores.add(self.trab)
        self.client.force_login(self.usuario_trab)
        self.assertNotContains(self.client.get(reverse('obra_detalle', args=[obra.pk])), 'SECRETO-CONTRATO')
        self.client.force_login(self.arquitecto)
        self.assertContains(self.client.get(reverse('obra_detalle', args=[obra.pk])), 'SECRETO-CONTRATO')


class RubrosTests(TestCase):
    def setUp(self):
        self.arquitecto = User.objects.create_user('arq', password='clave')
        Perfil.objects.create(usuario=self.arquitecto, tipo='arquitecto')
        self.usuario_trab = User.objects.create_user('trab', password='clave')
        self.trab = Perfil.objects.create(usuario=self.usuario_trab, tipo='trabajador')
        self.obra = Obra.objects.create(nombre='Casa', alcance='x')
        self.obra.trabajadores.add(self.trab)
        # Rubro de 10 m3: materiales 80 + mano de obra 20 = costo directo 100
        self.rubro = Rubro.objects.create(obra=self.obra, descripcion='Hormigón', unidad='m3',
                                          cantidad=10, indirectos=15, utilidad=10)
        LineaApu.objects.create(rubro=self.rubro, tipo='material', descripcion='Cemento',
                                unidad='saco', cantidad=4, costo_unitario=20)
        LineaApu.objects.create(rubro=self.rubro, tipo='mano_obra', descripcion='Albañil',
                                unidad='hora', cantidad=2, costo_unitario=10)

    def test_calculo_del_apu(self):
        self.assertEqual(self.rubro.subtotal_tipo('material'), Decimal('80.00'))
        self.assertEqual(self.rubro.subtotal_tipo('mano_obra'), Decimal('20.00'))
        self.assertEqual(self.rubro.costo_directo(), Decimal('100.00'))
        self.assertEqual(self.rubro.monto_indirectos(), Decimal('15.00'))
        self.assertEqual(self.rubro.monto_utilidad(), Decimal('10.00'))
        self.assertEqual(self.rubro.precio_unitario(), Decimal('125.00'))
        self.assertEqual(self.rubro.total(), Decimal('1250.00'))

    def test_total_de_la_obra_suma_los_rubros(self):
        otro = Rubro.objects.create(obra=self.obra, descripcion='Excavación', unidad='m3', cantidad=5)
        LineaApu.objects.create(rubro=otro, tipo='equipo', descripcion='Retroexcavadora',
                                cantidad=1, costo_unitario=40)
        # Excavación: costo directo 40, con 15% y 10% da 50; por 5 unidades = 250
        self.assertEqual(self.obra.total_rubros(), Decimal('1500.00'))

    def test_arquitecto_crea_rubro_y_agrega_lineas(self):
        self.client.force_login(self.arquitecto)
        self.client.post(reverse('rubro_nuevo', args=[self.obra.pk]), {
            'descripcion': 'Mampostería', 'unidad': 'm2', 'cantidad': '50',
            'indirectos': '15', 'utilidad': '10',
        })
        rubro = Rubro.objects.get(descripcion='Mampostería')
        self.client.post(reverse('rubro_detalle', args=[rubro.pk]), {
            'tipo': 'material', 'descripcion': 'Bloque', 'unidad': 'u',
            'cantidad': '12', 'costo_unitario': '0.50',
        })
        self.assertEqual(rubro.lineas.count(), 1)
        self.assertEqual(rubro.costo_directo(), Decimal('6.00'))

    def test_quitar_linea_y_eliminar_rubro(self):
        self.client.force_login(self.arquitecto)
        linea = self.rubro.lineas.first()
        self.client.post(reverse('linea_eliminar', args=[linea.pk]))
        self.assertEqual(self.rubro.lineas.count(), 1)
        self.client.post(reverse('rubro_eliminar', args=[self.rubro.pk]))
        self.assertFalse(Rubro.objects.filter(pk=self.rubro.pk).exists())

    def test_trabajador_no_ve_ni_toca_rubros(self):
        self.client.force_login(self.usuario_trab)
        self.assertRedirects(self.client.get(reverse('rubro_detalle', args=[self.rubro.pk])),
                             reverse('inicio'), fetch_redirect_response=False)
        self.client.post(reverse('rubro_nuevo', args=[self.obra.pk]), {
            'descripcion': 'X', 'unidad': 'm2', 'cantidad': '1', 'indirectos': '0', 'utilidad': '0'})
        self.assertFalse(Rubro.objects.filter(descripcion='X').exists())
        pagina = self.client.get(reverse('obra_detalle', args=[self.obra.pk]))
        self.assertNotContains(pagina, 'Hormigón')
