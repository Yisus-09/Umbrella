from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from decimal import Decimal

from .models import Asistencia, AvanceMeta, MetaObra, Obra, Perfil


class PanelesTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('admin', password='clave')
        self.arquitecto = User.objects.create_user('arq', password='clave')
        Perfil.objects.create(usuario=self.arquitecto, tipo='arquitecto')
        self.trabajador = User.objects.create_user('trab', password='clave')
        Perfil.objects.create(usuario=self.trabajador, tipo='trabajador')

    def test_sin_login_va_al_login(self):
        for nombre in ('inicio', 'panel_administrador', 'panel_arquitecto', 'panel_trabajador'):
            respuesta = self.client.get(reverse(nombre))
            self.assertEqual(respuesta.status_code, 302)
            self.assertIn(reverse('login'), respuesta.url)

    def test_login_correcto(self):
        respuesta = self.client.post(reverse('login'), {'username': 'arq', 'password': 'clave'})
        self.assertRedirects(respuesta, reverse('inicio'), fetch_redirect_response=False)

    def test_cada_rol_llega_a_su_panel(self):
        casos = [
            (self.admin, 'panel_administrador'),
            (self.arquitecto, 'panel_arquitecto'),
            (self.trabajador, 'panel_trabajador'),
        ]
        for usuario, panel in casos:
            self.client.force_login(usuario)
            respuesta = self.client.get(reverse('inicio'))
            self.assertRedirects(respuesta, reverse(panel))

    def test_no_puede_entrar_al_panel_de_otro_rol(self):
        self.client.force_login(self.trabajador)
        respuesta = self.client.get(reverse('panel_administrador'))
        self.assertRedirects(respuesta, reverse('inicio'), fetch_redirect_response=False)
        respuesta = self.client.get(reverse('panel_arquitecto'))
        self.assertRedirects(respuesta, reverse('inicio'), fetch_redirect_response=False)

    def test_salir_cierra_la_sesion(self):
        self.client.force_login(self.trabajador)
        self.client.post(reverse('logout'))
        respuesta = self.client.get(reverse('panel_trabajador'))
        self.assertEqual(respuesta.status_code, 302)

    def test_usuario_nuevo_es_trabajador(self):
        nuevo = User.objects.create_user('nuevo', password='clave')
        self.client.force_login(nuevo)
        self.client.get(reverse('inicio'))
        self.assertEqual(nuevo.perfil.tipo, 'trabajador')


class ObrasTests(TestCase):
    def setUp(self):
        self.arquitecto = User.objects.create_user('arq', password='clave')
        Perfil.objects.create(usuario=self.arquitecto, tipo='arquitecto')
        self.trabajador = User.objects.create_user('trab', password='clave')
        self.perfil_trab = Perfil.objects.create(usuario=self.trabajador, tipo='trabajador')
        self.otro = User.objects.create_user('otro', password='clave')
        Perfil.objects.create(usuario=self.otro, tipo='trabajador')

        self.casa = Obra.objects.create(nombre='Casa Pérez', alcance='Casa de dos pisos')
        self.casa.trabajadores.add(self.perfil_trab)
        self.bodega = Obra.objects.create(nombre='Bodega Norte', alcance='Bodega')

    def test_arquitecto_crea_obra_y_asigna_trabajador(self):
        self.client.force_login(self.arquitecto)
        respuesta = self.client.post(reverse('obra_nueva'), {
            'nombre': 'Edificio Sur', 'alcance': 'Edificio', 'estado': 'activa',
            'trabajadores': [self.perfil_trab.pk],
        })
        obra = Obra.objects.get(nombre='Edificio Sur')
        self.assertRedirects(respuesta, reverse('obra_detalle', args=[obra.pk]))
        self.assertIn(self.perfil_trab, obra.trabajadores.all())

    def test_trabajador_no_puede_crear_obras(self):
        self.client.force_login(self.trabajador)
        respuesta = self.client.post(reverse('obra_nueva'), {'nombre': 'X', 'alcance': 'X', 'estado': 'activa'})
        self.assertRedirects(respuesta, reverse('inicio'), fetch_redirect_response=False)
        self.assertFalse(Obra.objects.filter(nombre='X').exists())

    def test_trabajador_solo_ve_sus_obras(self):
        self.client.force_login(self.trabajador)
        lista = self.client.get(reverse('obras_lista'))
        self.assertContains(lista, 'Casa Pérez')
        self.assertNotContains(lista, 'Bodega Norte')
        self.assertEqual(self.client.get(reverse('obra_detalle', args=[self.bodega.pk])).status_code, 404)

    def test_trabajador_no_ve_metas_ni_pesos(self):
        MetaObra.objects.create(obra=self.casa, nombre='Cimentación', peso=30)
        self.client.force_login(self.trabajador)
        pagina = self.client.get(reverse('obra_detalle', args=[self.casa.pk]))
        self.assertNotContains(pagina, 'Cimentación')
        self.assertNotContains(pagina, 'Suma de pesos')

    def test_arquitecto_ve_las_metas(self):
        MetaObra.objects.create(obra=self.casa, nombre='Cimentación', peso=30)
        self.client.force_login(self.arquitecto)
        pagina = self.client.get(reverse('obra_detalle', args=[self.casa.pk]))
        self.assertContains(pagina, 'Cimentación')
        self.assertContains(pagina, 'Faltan 70')

    def test_avance_ponderado_visible_al_trabajador_sin_revelar_metas(self):
        cimentacion = MetaObra.objects.create(obra=self.casa, nombre='Cimentación', peso=60)
        estructura = MetaObra.objects.create(obra=self.casa, nombre='Estructura', peso=40)
        AvanceMeta.objects.create(
            meta=cimentacion, semana_inicio='2026-11-23', porcentaje=20
        )
        AvanceMeta.objects.create(
            meta=cimentacion, semana_inicio='2026-11-30', porcentaje=50
        )
        AvanceMeta.objects.create(
            meta=estructura, semana_inicio='2026-11-30', porcentaje=25
        )
        self.client.force_login(self.trabajador)

        pagina = self.client.get(reverse('obra_detalle', args=[self.casa.pk]))

        self.assertContains(pagina, '40,00%')
        self.assertContains(pagina, 'aria-valuenow="40.00"')
        self.assertNotContains(pagina, 'Cimentación')
        self.assertNotContains(pagina, 'Estructura')
        self.assertNotContains(pagina, '60%')

    def test_arquitecto_registra_avance_semanal(self):
        meta = MetaObra.objects.create(obra=self.casa, nombre='Cimentación', peso=100)
        self.client.force_login(self.arquitecto)

        respuesta = self.client.post(reverse('avance_meta_nuevo', args=[meta.pk]), {
            'semana_inicio': '2026-12-07',
            'porcentaje': '37.50',
            'observacion': 'Cimientos terminados.',
        })

        self.assertRedirects(respuesta, reverse('obra_detalle', args=[self.casa.pk]))
        avance = AvanceMeta.objects.get(meta=meta)
        self.assertEqual(avance.porcentaje, Decimal('37.50'))
        self.assertEqual(avance.registrado_por, self.arquitecto.perfil)
        detalle = self.client.get(reverse('obra_detalle', args=[self.casa.pk]))
        self.assertContains(detalle, '07/12/2026')
        self.assertContains(detalle, 'Cimientos terminados.')

    def test_no_se_repite_avance_de_meta_en_la_misma_semana(self):
        meta = MetaObra.objects.create(obra=self.casa, nombre='Cimentación', peso=100)
        AvanceMeta.objects.create(
            meta=meta, semana_inicio='2026-11-30', porcentaje=20
        )
        self.client.force_login(self.arquitecto)

        respuesta = self.client.post(reverse('avance_meta_nuevo', args=[meta.pk]), {
            'semana_inicio': '2026-11-30',
            'porcentaje': '30',
            'observacion': '',
        })

        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.context['form'].has_error('semana_inicio'))
        self.assertEqual(AvanceMeta.objects.filter(meta=meta).count(), 1)

    def test_avance_semanal_solo_acepta_lunes(self):
        meta = MetaObra.objects.create(obra=self.casa, nombre='Cimentación', peso=100)
        self.client.force_login(self.arquitecto)

        respuesta = self.client.post(reverse('avance_meta_nuevo', args=[meta.pk]), {
            'semana_inicio': '2026-12-08',
            'porcentaje': '50',
        })

        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.context['form'].has_error('semana_inicio'))
        self.assertFalse(AvanceMeta.objects.filter(meta=meta).exists())

    def test_trabajador_no_puede_registrar_avance(self):
        meta = MetaObra.objects.create(obra=self.casa, nombre='Cimentación', peso=100)
        self.client.force_login(self.trabajador)

        respuesta = self.client.post(reverse('avance_meta_nuevo', args=[meta.pk]), {
            'semana_inicio': '2026-12-07',
            'porcentaje': '50',
        })

        self.assertRedirects(respuesta, reverse('inicio'), fetch_redirect_response=False)
        self.assertFalse(AvanceMeta.objects.filter(meta=meta).exists())

    def test_detalle_muestra_los_dias_trabajados_segun_el_rol(self):
        Asistencia.objects.create(
            perfil=self.perfil_trab,
            obra=self.casa,
            fecha='2026-11-23',
            tarifa_aplicada=25,
            fraccion_dia=Decimal('0.5000'),
        )

        self.client.force_login(self.trabajador)
        pagina_trabajador = self.client.get(reverse('obra_detalle', args=[self.casa.pk]))
        self.assertContains(pagina_trabajador, 'Tus días trabajados en esta obra:')
        self.assertContains(pagina_trabajador, '0,50')

        self.client.force_login(self.arquitecto)
        pagina_arquitecto = self.client.get(reverse('obra_detalle', args=[self.casa.pk]))
        self.assertContains(pagina_arquitecto, '0,50 días trabajados')

    def test_los_pesos_no_pueden_pasar_de_100(self):
        MetaObra.objects.create(obra=self.casa, nombre='Cimentación', peso=60)
        self.client.force_login(self.arquitecto)
        respuesta = self.client.post(reverse('meta_nueva', args=[self.casa.pk]), {'nombre': 'Muros', 'peso': '50'})
        self.assertEqual(respuesta.status_code, 200)  # se queda en el formulario con error
        self.assertEqual(self.casa.metas.count(), 1)

    def test_los_pesos_pueden_sumar_100(self):
        MetaObra.objects.create(obra=self.casa, nombre='Cimentación', peso=60)
        self.client.force_login(self.arquitecto)
        self.client.post(reverse('meta_nueva', args=[self.casa.pk]), {'nombre': 'Muros', 'peso': '40'})
        self.assertEqual(self.casa.total_pesos(), 100)

    def test_eliminar_meta(self):
        meta = MetaObra.objects.create(obra=self.casa, nombre='Cimentación', peso=30)
        self.client.force_login(self.arquitecto)
        self.client.post(reverse('meta_eliminar', args=[meta.pk]))
        self.assertFalse(MetaObra.objects.filter(pk=meta.pk).exists())

    def test_trabajador_no_puede_agregar_metas(self):
        self.client.force_login(self.trabajador)
        self.client.post(reverse('meta_nueva', args=[self.casa.pk]), {'nombre': 'Muros', 'peso': '10'})
        self.assertEqual(self.casa.metas.count(), 0)


class AsistenciaTests(TestCase):
    def setUp(self):
        self.arquitecto = User.objects.create_user('arq', password='clave')
        Perfil.objects.create(usuario=self.arquitecto, tipo='arquitecto')
        self.usuario_trab = User.objects.create_user('trab', password='clave')
        self.trab = Perfil.objects.create(usuario=self.usuario_trab, tipo='trabajador', salario=25)
        otro_usuario = User.objects.create_user('otro', password='clave')
        self.otro = Perfil.objects.create(usuario=otro_usuario, tipo='trabajador', salario=30)

        self.casa = Obra.objects.create(nombre='Casa', alcance='Casa')
        self.casa.trabajadores.add(self.trab, self.otro)
        self.bodega = Obra.objects.create(nombre='Bodega', alcance='Bodega')
        self.bodega.trabajadores.add(self.trab)
        self.url = reverse('asistencia_registro')

    def registrar(self, fecha, **marcados):
        datos = {'fecha': fecha}
        for obra, perfiles in marcados.items():
            datos['obra_' + str(getattr(self, obra).pk)] = [p.pk for p in perfiles]
        return self.client.post(self.url, datos)

    def test_arquitecto_registra_asistencia(self):
        self.client.force_login(self.arquitecto)
        self.registrar('2026-11-24', casa=[self.trab, self.otro])
        self.assertEqual(Asistencia.objects.filter(fecha='2026-11-24').count(), 2)

    def test_la_tarifa_se_copia_al_registrar(self):
        self.client.force_login(self.arquitecto)
        self.registrar('2026-11-24', casa=[self.trab])
        self.trab.salario = 40
        self.trab.save()
        self.registrar('2026-11-24', casa=[self.trab, self.otro])  # se vuelve a guardar el mismo día
        antiguo = Asistencia.objects.get(perfil=self.trab, fecha='2026-11-24')
        self.assertEqual(antiguo.tarifa_aplicada, Decimal('25.00'))  # RN6: no cambia
        nuevo = Asistencia.objects.get(perfil=self.otro, fecha='2026-11-24')
        self.assertEqual(nuevo.tarifa_aplicada, Decimal('30.00'))

    def test_dos_obras_el_mismo_dia_reparten_un_solo_dia(self):
        self.client.force_login(self.arquitecto)
        self.registrar('2026-11-24', casa=[self.trab], bodega=[self.trab])
        fracciones = Asistencia.objects.filter(perfil=self.trab).values_list('fraccion_dia', flat=True)
        self.assertEqual(sum(fracciones), Decimal('1.0000'))  # RN7
        self.assertEqual(len(fracciones), 2)

    def test_una_obra_en_el_dia_vale_un_dia_completo(self):
        self.client.force_login(self.arquitecto)
        self.registrar('2026-11-24', casa=[self.trab])
        self.assertEqual(Asistencia.objects.get(perfil=self.trab).fraccion_dia, Decimal('1.0000'))

    def test_desmarcar_quita_la_asistencia(self):
        self.client.force_login(self.arquitecto)
        self.registrar('2026-11-24', casa=[self.trab, self.otro])
        self.registrar('2026-11-24', casa=[self.trab])
        self.assertFalse(Asistencia.objects.filter(perfil=self.otro).exists())

    def test_trabajador_no_registra_asistencia(self):
        self.client.force_login(self.usuario_trab)
        respuesta = self.client.post(self.url, {'fecha': '2026-11-24', f'obra_{self.casa.pk}': [self.trab.pk]})
        self.assertRedirects(respuesta, reverse('inicio'), fetch_redirect_response=False)
        self.assertEqual(Asistencia.objects.count(), 0)

    def test_trabajador_ve_solo_sus_dias(self):
        Asistencia.objects.create(perfil=self.trab, obra=self.casa, fecha='2026-11-24', tarifa_aplicada=25)
        Asistencia.objects.create(perfil=self.otro, obra=self.casa, fecha='2026-11-24', tarifa_aplicada=30)
        self.client.force_login(self.usuario_trab)
        pagina = self.client.get(reverse('mi_asistencia'))
        self.assertEqual(pagina.status_code, 200)
        self.assertEqual(len(pagina.context['registros']), 1)

    def test_arquitecto_no_entra_a_mis_dias(self):
        self.client.force_login(self.arquitecto)
        self.assertEqual(self.client.get(reverse('mi_asistencia')).status_code, 302)
