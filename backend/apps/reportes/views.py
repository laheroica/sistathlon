from datetime import date
from django.db.models import Sum, Count, ExpressionWrapper, DecimalField, F, Q
from django.db.models.functions import TruncMonth
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.alumnos.permissions import IsSadmin


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def dashboard(request):
    from apps.alumnos.models import Alumno
    from apps.pagos.models import Pago
    from apps.productos.models import Venta

    hoy        = date.today()
    mes_actual = date(hoy.year, hoy.month, 1)
    mes_ant    = date(hoy.year, hoy.month - 1, 1) if hoy.month > 1 else date(hoy.year - 1, 12, 1)

    # Cuotas (Pago) por mes
    cuotas_actual = Pago.objects.filter(mes=mes_actual).aggregate(t=Sum('monto'))['t'] or 0
    cuotas_ant    = Pago.objects.filter(mes=mes_ant).aggregate(t=Sum('monto'))['t'] or 0

    # Ventas de artículos (indumentaria, bebidas, etc.) por mes — la Venta usa
    # `fecha` real, así que filtramos por año/mes.
    def ventas_del_mes(d):
        return Venta.objects.filter(
            fecha__year=d.year, fecha__month=d.month
        ).aggregate(t=Sum('total'))['t'] or 0

    ventas_actual = ventas_del_mes(mes_actual)
    ventas_ant    = ventas_del_mes(mes_ant)

    # Recaudación TOTAL = cuotas + ventas de artículos
    rec_actual = float(cuotas_actual) + float(ventas_actual)
    rec_ant    = float(cuotas_ant)    + float(ventas_ant)
    pagos_hoy  = Pago.objects.filter(fecha_pago=hoy).count()

    # Alumnos distintos que pagaron la cuota del mes corriente
    pagaron_mes = Pago.objects.filter(mes=mes_actual).values('alumno').distinct().count()
    # Ticket promedio: siempre sobre CUOTAS / alumnos (no ensuciar con artículos)
    ticket_promedio = round(float(cuotas_actual) / pagaron_mes, 2) if pagaron_mes else 0

    estados = dict(
        Alumno.objects.filter(activo=True)
        .values_list('estado')
        .annotate(n=Count('id'))
    )

    meses_grafico = []
    for i in range(5, -1, -1):
        m = i
        anio = hoy.year
        mes_n = hoy.month - m
        while mes_n <= 0:
            mes_n += 12
            anio  -= 1
        d = date(anio, mes_n, 1)
        cuotas_m = Pago.objects.filter(mes=d).aggregate(t=Sum('monto'))['t'] or 0
        total = float(cuotas_m) + float(ventas_del_mes(d))
        meses_grafico.append({'mes': d.strftime('%b %Y'), 'total': total})

    disc_mes = list(
        Pago.objects.filter(mes=mes_actual)
        .values('alumno__disciplina')
        .annotate(total=Sum('monto'), cant=Count('id'))
        .order_by('-total')
    )

    por_sede = dict(
        Alumno.objects.filter(activo=True)
        .values_list('sede')
        .annotate(n=Count('id'))
    )

    from django.db.models import Max
    alumnos_qs = Alumno.objects.filter(activo=True).annotate(
        ultimo_pago_fecha=Max('pagos__fecha_pago')
    )
    sin_pago_30  = alumnos_qs.filter(
        __import__('django').db.models.Q(ultimo_pago_fecha__isnull=True) |
        __import__('django').db.models.Q(ultimo_pago_fecha__lt=date(hoy.year, hoy.month, 1) - __import__('datetime').timedelta(days=30))
    ).count()

    pagos_por_dia = list(
        Pago.objects.filter(mes=mes_actual)
        .values('fecha_pago')
        .annotate(cant=Count('id'), total=Sum('monto'))
        .order_by('fecha_pago')
    )

    return Response({
        'recaudacion': {
            'mes_actual':  rec_actual,          # TOTAL (cuotas + ventas)
            'mes_anterior': rec_ant,            # TOTAL (cuotas + ventas)
            'cuotas':      float(cuotas_actual),
            'ventas':      float(ventas_actual),
            'variacion_pct': round((rec_actual - rec_ant) / rec_ant * 100, 1) if rec_ant else 0,
            'pagos_hoy':   pagos_hoy,
            'pagaron_mes': pagaron_mes,
            'ticket_promedio': ticket_promedio,
        },
        'alumnos': {
            'total':    sum(estados.values()),
            'activo':   estados.get('activo', 0),
            'mora':     estados.get('mora', 0),
            'alejado':  estados.get('alejado', 0),
            'temporal': estados.get('temporal', 0),
            'baja':     estados.get('baja', 0),
        },
        'por_sede': {'107': por_sede.get('107', 0), '24':  por_sede.get('24', 0)},
        'grafico_meses':  meses_grafico,
        'disc_mes_actual': disc_mes,
        'pagos_por_dia':  [
            {'fecha': p['fecha_pago'].strftime('%d/%m'), 'cant': p['cant'], 'total': float(p['total'])}
            for p in pagos_por_dia
        ],
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def personalizado(request):
    from apps.alumnos.models import Alumno, DiscipConfig, ComboTipo, EstadoAlumno
    from apps.pagos.models import Pago

    disc_param = request.GET.get('disciplinas', '')
    codigos = [c for c in disc_param.split(',') if c]
    sede = request.GET.get('sede', '')
    mes_param = request.GET.get('mes')

    if mes_param:
        anio, mes_n = mes_param.split('-')
        mes = date(int(anio), int(mes_n), 1)
    else:
        hoy = date.today()
        mes = date(hoy.year, hoy.month, 1)

    if not codigos:
        return Response({'grupos': [], 'total_alumnos': 0, 'total_cobrado': 0, 'mes': mes.strftime('%Y-%m')})

    nombres = dict(DiscipConfig.objects.values_list('codigo', 'nombre'))
    codigos_set = set(codigos)

    base_qs = Alumno.objects.filter(estado=EstadoAlumno.ACTIVO)
    if sede:
        base_qs = base_qs.filter(sede=sede)

    pagadores_ids = set(
        Pago.objects.filter(mes=mes).values_list('alumno_id', flat=True)
    )

    grupos = []
    ids_totales = set()

    def serializar_alumnos(qs, pagos_por_alumno, campo_horario='horario', disc_cod=None):
        alumnos = list(qs.order_by('sede', 'apellido', 'nombre'))
        out = []
        for a in alumnos:
            sede = a.sede
            horario = getattr(a, campo_horario, '') or ''
            pago_total = float(pagos_por_alumno.get(a.id, 0))
            p2 = float(a.precio_2 or 0)
            p3 = float(a.precio_3 or 0)
            # Monto que corresponde a ESTE grupo (para repartir la recaudación por
            # disciplina). Si el alumno aparece acá por una actividad extra, cuenta
            # solo el precio de esa actividad; si aparece por su disciplina principal
            # (o por el combo), cuenta el resto (pago total − las actividades extra).
            if disc_cod and a.disciplina != disc_cod and a.disciplina_2 == disc_cod:
                sede = a.sede_2 or a.sede
                horario = a.horario_2 or ''
                monto = p2
            elif disc_cod and a.disciplina != disc_cod and a.disciplina_3 == disc_cod:
                sede = a.sede_3 or a.sede
                horario = a.horario_3 or ''
                monto = p3
            else:
                extras = (p2 if a.disciplina_2 else 0) + (p3 if a.disciplina_3 else 0)
                monto = max(pago_total - extras, 0)
            out.append({
                'id': a.id,
                'nombre': a.nombre_completo,
                'sede': sede,
                'horario': horario,
                'monto_pagado': monto,
            })
        # Ordenar por horario (HH:MM -> alfabetico = cronologico); los que no
        # tienen horario cargado van al final. Desempate por nombre.
        out.sort(key=lambda r: (r['horario'] == '', r['horario'], r['nombre'].lower()))
        return out

    # Combos: qué disciplinas agrupa cada uno (se usa acá y más abajo)
    combo_disciplinas = {
        ComboTipo.HYROX_CF: {'HX', 'CF'},
        ComboTipo.HYROX_HF: {'HX', 'HF'},
    }
    # Para cada disciplina, los combos que YA la incluyen: a esos alumnos no los
    # listamos en el grupo "puro" de esa disciplina (van en el grupo del combo).
    # Pero una actividad suelta que NO es parte del combo (ej. Calistenia de un
    # alumno con combo Hyrox+HF) sí debe aparecer en su grupo puro.
    combo_cubre = {}
    for combo_cod, discs in combo_disciplinas.items():
        for d in discs:
            combo_cubre.setdefault(d, []).append(combo_cod)

    # Grupos "puros": disciplina seleccionada (principal, 2da o 3ra actividad),
    # excluyendo solo a quienes la hacen dentro de un combo; solo quienes pagaron el mes
    for cod in codigos:
        qs = (base_qs
              .filter(Q(disciplina=cod) | Q(disciplina_2=cod) | Q(disciplina_3=cod))
              .filter(id__in=pagadores_ids)
              .exclude(combo__in=combo_cubre.get(cod, [])))
        ids = list(qs.values_list('id', flat=True))
        if ids:
            ids_totales.update(ids)
        pagos_por_alumno = dict(
            Pago.objects.filter(mes=mes, alumno_id__in=ids).values_list('alumno_id', 'monto')
        )
        grupos.append({
            'label': nombres.get(cod, cod),
            'tipo': 'puro',
            'cantidad': len(ids),
            'alumnos': serializar_alumnos(qs, pagos_por_alumno, 'horario', disc_cod=cod),
        })

    # Grupos "combo": se muestran si están tildadas todas las disciplinas del combo,
    # o si se tildó una sola disciplina que forma parte de ese combo
    for combo_codigo, disc_req in combo_disciplinas.items():
        combo_aplica = disc_req.issubset(codigos_set) or (
            len(codigos_set) == 1 and codigos_set.issubset(disc_req)
        )
        if combo_aplica:
            qs = base_qs.filter(combo=combo_codigo, id__in=pagadores_ids)
            ids = list(qs.values_list('id', flat=True))
            if ids:
                ids_totales.update(ids)
            pagos_por_alumno = dict(
                Pago.objects.filter(mes=mes, alumno_id__in=ids).values_list('alumno_id', 'monto')
            )
            label = ' + '.join(nombres.get(c, c) for c in sorted(disc_req))
            grupos.append({
                'label': f'Combo {label}',
                'tipo': 'combo',
                'cantidad': len(ids),
                'alumnos': serializar_alumnos(qs, pagos_por_alumno, 'horario_combo'),
            })

    # Total cobrado = suma de lo que se muestra en las columnas (recaudación ya
    # repartida por disciplina según precio_2/precio_3), para que cuadre con el
    # listado. NO es el crudo de Pago: un alumno con combo + actividad extra
    # aporta a cada disciplina solo su parte.
    total_cobrado = sum(al['monto_pagado'] for g in grupos for al in g['alumnos'])

    return Response({
        'grupos': grupos,
        'total_alumnos': len(ids_totales),
        'total_cobrado': float(total_cobrado),
        'mes': mes.strftime('%Y-%m'),
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def anual(request):
    from apps.alumnos.models import Alumno, Sede
    from apps.pagos.models import Pago
    from apps.liquidaciones.models import Liquidacion
    from apps.caja.models import GastoFijo, GastoExtra

    hoy = date.today()
    n_meses = min(int(request.GET.get('meses', 12)), 24)

    # Build list of first-day-of-month dates (oldest first)
    meses = []
    for i in range(n_meses - 1, -1, -1):
        mes_n = hoy.month - i
        anio = hoy.year
        while mes_n <= 0:
            mes_n += 12
            anio -= 1
        meses.append(date(anio, mes_n, 1))

    # ── Pagos bulk: grouped by (mes, sede) ───────────────────────────────────
    pagos_by_key = {}
    for row in (
        Pago.objects.filter(mes__in=meses)
        .values('mes', 'alumno__sede')
        .annotate(total=Sum('monto'), cant=Count('id'))
    ):
        pagos_by_key[(row['mes'], row['alumno__sede'])] = {
            'total': float(row['total']),
            'cant': row['cant'],
        }

    # ── Métodos de pago (últimos 3 meses) ────────────────────────────────────
    mes_3 = meses[-3] if len(meses) >= 3 else meses[0]
    metodos_pago = list(
        Pago.objects.filter(mes__gte=mes_3)
        .values('metodo')
        .annotate(cant=Count('id'), total=Sum('monto'))
    )

    # ── Sedes (todas, activas o no: una sede cerrada conserva su historial) ────
    codes = list(
        Sede.objects.order_by('orden', 'codigo')
        .values_list('codigo', flat=True)
    )
    all_buckets = codes + ['general']

    def dest_gasto(sede):
        """Sede destino de un gasto: su código si existe, o 'general'."""
        return sede if sede in codes else 'general'

    # Helper: acumula un monto en buckets[sede][mes]
    def _acum(buckets, mes, sede, monto):
        b = buckets.setdefault(sede, {})
        b[mes] = b.get(mes, 0) + monto

    # ── Liquidaciones profes (prorrateado por sede según clases del detalle) ───
    # Sin clases (ej. sueldo fijo): según la sede del profe. 'ambas' → reparte en
    # partes iguales, 'general' → bucket general, un código → esa sede.
    liq_by_mes = {}
    liq_sede   = {}   # {sede: {mes: monto}}
    for liq in Liquidacion.objects.filter(mes__in=meses, confirmada=True).select_related('profe'):
        monto = float(liq.monto_final)
        clases = liq.detalle or []
        liq_by_mes[liq.mes] = liq_by_mes.get(liq.mes, 0) + monto
        if clases:
            total = len(clases)
            for c in codes:
                n = sum(1 for cl in clases if cl.get('sede') == c)
                if n:
                    _acum(liq_sede, liq.mes, c, monto * n / total)
            n_otras = sum(1 for cl in clases if cl.get('sede') not in codes)
            if n_otras:
                _acum(liq_sede, liq.mes, 'general', monto * n_otras / total)
        else:
            sede_p = liq.profe.sede
            if sede_p in codes:
                _acum(liq_sede, liq.mes, sede_p, monto)
            elif sede_p == 'ambas' and codes:
                for c in codes:
                    _acum(liq_sede, liq.mes, c, monto / len(codes))
            else:  # 'general' o sede inexistente
                _acum(liq_sede, liq.mes, 'general', monto)

    # ── Gastos fijos (por sede; los compartidos ya vienen divididos) ──────────
    gfijo_by_mes = {}
    gfijo_sede   = {}
    for row in (
        GastoFijo.objects.filter(mes__in=meses)
        .values('mes', 'sede').annotate(total=Sum('importe'))
    ):
        t = float(row['total'])
        gfijo_by_mes[row['mes']] = gfijo_by_mes.get(row['mes'], 0) + t
        _acum(gfijo_sede, row['mes'], dest_gasto(row['sede']), t)

    # ── Gastos extras (precio_unitario * cantidad, por sede) ──────────────────
    gextra_by_mes = {}
    gextra_sede   = {}
    for row in (
        GastoExtra.objects.filter(mes__in=meses)
        .annotate(subtotal=ExpressionWrapper(
            F('precio_unitario') * F('cantidad'),
            output_field=DecimalField(max_digits=14, decimal_places=2)
        ))
        .values('mes', 'sede')
        .annotate(total=Sum('subtotal'))
    ):
        t = float(row['total'])
        gextra_by_mes[row['mes']] = gextra_by_mes.get(row['mes'], 0) + t
        _acum(gextra_sede, row['mes'], dest_gasto(row['sede']), t)

    # ── Nuevos alumnos por mes ────────────────────────────────────────────────
    nuevos_by_mes = {}
    for row in (
        Alumno.objects.filter(fecha_inicio__gte=meses[0])
        .annotate(mes_inicio=TruncMonth('fecha_inicio'))
        .values('mes_inicio')
        .annotate(cant=Count('id'))
    ):
        k = row['mes_inicio']
        if hasattr(k, 'date'):
            k = k.date()
        nuevos_by_mes[k] = row['cant']

    # ── Build series ──────────────────────────────────────────────────────────
    series = []
    for mes in meses:
        rec_por = {c: pagos_by_key.get((mes, c), {'total': 0, 'cant': 0}) for c in codes}
        rec = sum(v['total'] for v in rec_por.values())
        pag = sum(v['cant'] for v in rec_por.values())

        gp = liq_by_mes.get(mes, 0)
        gf = gfijo_by_mes.get(mes, 0)
        ge = gextra_by_mes.get(mes, 0)
        gt = gp + gf + ge

        row = {
            'mes':        mes.strftime('%b %y'),
            'mes_key':    mes.strftime('%Y-%m'),
            'recaudado':  round(rec),
            'pagadores':  pag,
            'ticket':     round(rec / pag) if pag else 0,
            'g_profes':   round(gp),
            'g_fijos':    round(gf),
            'g_extras':   round(ge),
            'gastos':     round(gt),
            'balance':    round(rec - gt),
            'nuevos':     nuevos_by_mes.get(mes, 0),
        }
        # Desglose por sede (código dinámico) + 'general'. Se emiten claves con
        # sufijo por código (rec_<code>, gastos_<code>, …) para cada bucket.
        for c in all_buckets:
            r   = rec_por.get(c, {'total': 0, 'cant': 0})
            gpc = liq_sede.get(c, {}).get(mes, 0)
            gfc = gfijo_sede.get(c, {}).get(mes, 0)
            gec = gextra_sede.get(c, {}).get(mes, 0)
            gtc = gpc + gfc + gec
            row[f'rec_{c}']      = round(r['total'])
            row[f'pag_{c}']      = r['cant']
            row[f'ticket_{c}']   = round(r['total'] / r['cant']) if r['cant'] else 0
            row[f'g_profes_{c}'] = round(gpc)
            row[f'g_fijos_{c}']  = round(gfc)
            row[f'g_extras_{c}'] = round(gec)
            row[f'gastos_{c}']   = round(gtc)
            row[f'balance_{c}']  = round(r['total'] - gtc)
        series.append(row)

    # Variación neta y estimación de abandonos
    for i, s in enumerate(series):
        variacion = s['pagadores'] - series[i - 1]['pagadores'] if i > 0 else 0
        s['variacion_neta'] = variacion
        # abandonaron = ingresaron - variacion_neta  (si entran 10 y sube 3, se fueron 7)
        abandonaron = max(0, s['nuevos'] - variacion)
        s['abandonaron']     = abandonaron
        s['abandonaron_neg'] = -abandonaron  # valor negativo para gráfico hacia abajo

    # ── Snapshot actual ───────────────────────────────────────────────────────
    # Usamos el último mes con pagos registrados como referencia
    from apps.pagos.models import Pago as PagoModel
    ultimo_mes_con_pagos = (
        PagoModel.objects.order_by('-mes').values_list('mes', flat=True).first()
    )
    mes_snapshot = ultimo_mes_con_pagos or mes_actual

    # IDs de alumnos que pagaron ese mes
    pagadores_ids = PagoModel.objects.filter(mes=mes_snapshot).values_list('alumno_id', flat=True)

    total_activos = len(set(pagadores_ids))

    # Conteos por disciplina/sede contando también la 2da actividad: un alumno
    # con dos disciplinas suma en ambas, y con dos sedes suma en ambas.
    from collections import Counter

    def contar(qs_values, *campos):
        c = Counter()
        for row in qs_values:
            for campo in campos:
                if row.get(campo):
                    c[row[campo]] += 1
        return c

    activos_vals = list(
        Alumno.objects.filter(id__in=pagadores_ids)
        .values('disciplina', 'disciplina_2', 'disciplina_3', 'sede', 'sede_2', 'sede_3')
    )
    disc_c = contar(activos_vals, 'disciplina', 'disciplina_2', 'disciplina_3')
    sede_c = contar(activos_vals, 'sede', 'sede_2', 'sede_3')
    por_disciplina = [{'disciplina': k, 'cant': v} for k, v in disc_c.most_common()]
    por_sede       = [{'sede': k, 'cant': v} for k, v in sede_c.most_common()]

    # Histórico: todos los alumnos que alguna vez pasaron por el gym
    hist_c = contar(
        Alumno.objects.values('disciplina', 'disciplina_2', 'disciplina_3'),
        'disciplina', 'disciplina_2', 'disciplina_3',
    )
    por_disciplina_historico = [{'disciplina': k, 'cant': v} for k, v in hist_c.most_common()]

    # Variaciones del último mes vs anterior
    ultimo   = series[-1]  if len(series) >= 1 else {}
    anterior = series[-2]  if len(series) >= 2 else {}
    rec_ult  = ultimo.get('recaudado', 0)
    rec_ant2 = anterior.get('recaudado', 0)
    pag_ult  = ultimo.get('pagadores', 0)
    pag_ant2 = anterior.get('pagadores', 0)

    var_facturacion = round((rec_ult - rec_ant2) / rec_ant2 * 100, 1) if rec_ant2 else 0
    var_alumnos     = round((pag_ult - pag_ant2) / pag_ant2 * 100, 1) if pag_ant2 else 0

    return Response({
        'series': series,
        'snapshot': {
            'por_disciplina':           por_disciplina,
            'por_disciplina_historico': por_disciplina_historico,
            'por_sede':                 por_sede,
            'metodos_pago': [
                {'metodo': m['metodo'], 'cant': m['cant'], 'total': float(m['total'])}
                for m in metodos_pago
            ],
            'total_activos':        total_activos,
            'mes_snapshot':         mes_snapshot.strftime('%B %Y'),
            'ticket_ultimo_mes':    ultimo.get('ticket', 0),
            'var_facturacion_pct':  var_facturacion,
            'var_alumnos_pct':      var_alumnos,
        },
    })


# ── Detalle mensual (P&L de un mes: ingresos, egresos al detalle, resultado) ──

@api_view(['GET'])
@permission_classes([IsSadmin])
def mes_detalle(request):
    """
    Detalle completo de un mes por sede (107 / 24 / general):
    ingresos, todos los egresos al detalle (profes, gastos fijos, extras) y
    el resultado. GET /reportes/mes-detalle/?mes=YYYY-MM
    """
    from apps.pagos.models import Pago
    from apps.liquidaciones.models import Liquidacion
    from apps.caja.models import GastoFijo, GastoExtra, CONCEPTOS_FIJOS

    mes_str = request.GET.get('mes', '')
    try:
        year, month = map(int, mes_str.split('-'))
        mes_date = date(year, month, 1)
    except Exception:
        return Response({'error': 'mes inválido. Usar YYYY-MM.'}, status=400)

    from apps.alumnos.models import Sede
    _codes = list(
        Sede.objects.order_by('orden', 'codigo')
        .values_list('codigo', flat=True)
    )

    def buckets():
        return {**{c: 0.0 for c in _codes}, 'general': 0.0}

    def con_total(b):
        return {k: round(v) for k, v in b.items()} | {'total': round(sum(b.values()))}

    # ── Ingresos: cuotas por sede ──
    cuotas = buckets()
    for row in Pago.objects.filter(mes=mes_date).values('alumno__sede').annotate(t=Sum('monto')):
        if row['alumno__sede'] in cuotas:
            cuotas[row['alumno__sede']] += float(row['t'] or 0)

    # ── Ingresos: productos por sede (ventas del mes) ──
    from apps.productos.models import Venta, VentaItem
    productos = buckets()
    for row in (Venta.objects.filter(fecha__year=year, fecha__month=month)
                .values('sede').annotate(t=Sum('total'))):
        if row['sede'] in productos:
            productos[row['sede']] += float(row['t'] or 0)

    ingresos_total = {k: cuotas[k] + productos[k] for k in buckets()}

    # ── Detalle de ventas de productos (una fila por item) ──
    ventas = []
    for it in (VentaItem.objects
               .filter(venta__fecha__year=year, venta__fecha__month=month)
               .select_related('venta', 'venta__alumno', 'producto')):
        v = it.venta
        cliente = v.alumno.nombre_completo if v.alumno else (v.comprador_nombre or 'Externo')
        ventas.append({
            'sede': v.sede,
            'fecha': v.fecha.strftime('%d/%m/%Y'),
            'fecha_iso': v.fecha.isoformat(),
            'cliente': cliente,
            'producto': it.producto.nombre,
            'cantidad': it.cantidad,
            'valor': round(float(it.precio_unitario) * it.cantidad),
            'estado': 'pendiente' if v.metodo_pago == 'cuenta_corriente' else 'pago',
        })
    # Orden: Sucursal, Fecha, Cliente, Producto
    ventas.sort(key=lambda x: (x['sede'], x['fecha_iso'], x['cliente'].lower(), x['producto'].lower()))
    ventas_resumen = {
        'items': len(ventas),
        'unidades': sum(v['cantidad'] for v in ventas),
        'total': sum(v['valor'] for v in ventas),
        'pendiente': sum(v['valor'] for v in ventas if v['estado'] == 'pendiente'),
    }

    # ── Alumnos por disciplina que pagaron el mes (cantidad + total cuotas) ──
    from apps.alumnos.models import DiscipConfig
    nombres_disc = dict(DiscipConfig.objects.values_list('codigo', 'nombre'))
    disciplinas = []
    for row in (Pago.objects.filter(mes=mes_date)
                .values('alumno__disciplina')
                .annotate(cant=Count('id'), total=Sum('monto'))
                .order_by('-total')):
        cod = row['alumno__disciplina']
        disciplinas.append({
            'codigo': cod,
            'nombre': nombres_disc.get(cod, cod),
            'cantidad': row['cant'],
            'total': round(float(row['total'] or 0)),
        })

    # ── Ticket promedio (excluye Kids y Teens) ──
    qs_ticket = Pago.objects.filter(mes=mes_date).exclude(alumno__disciplina__in=['KD', 'TN'])
    n_ticket = qs_ticket.count()
    sum_ticket = float(qs_ticket.aggregate(t=Sum('monto'))['t'] or 0)
    ticket = {
        'promedio': round(sum_ticket / n_ticket) if n_ticket else 0,
        'alumnos': n_ticket,
        'base': round(sum_ticket),
    }

    # ── Profes (liquidaciones confirmadas), prorrateado por sede ──
    profes = []
    for liq in Liquidacion.objects.filter(mes=mes_date, confirmada=True).select_related('profe'):
        monto = float(liq.monto_final)
        clases = liq.detalle or []
        b = buckets()
        if clases:
            n107 = sum(1 for c in clases if c.get('sede') == '107')
            n24  = sum(1 for c in clases if c.get('sede') == '24')
            tot = len(clases)
            b['107'] = monto * n107 / tot
            b['24']  = monto * n24 / tot
        else:
            sp = liq.profe.sede
            if sp == 'general':
                b['general'] = monto
            elif sp in ('107', '24'):
                b[sp] = monto
            else:
                b['107'] = b['24'] = monto / 2
        profes.append({'nombre': liq.profe.nombre, 'color': liq.profe.color, **con_total(b)})
    profes.sort(key=lambda x: -x['total'])

    # ── Gastos fijos por concepto y sede ──
    labels = dict(CONCEPTOS_FIJOS)
    fijos_map = {}
    for g in GastoFijo.objects.filter(mes=mes_date):
        b = fijos_map.setdefault(g.concepto, buckets())
        if g.sede in b:
            b[g.sede] += float(g.importe)
    fijos = [{'concepto': c, 'label': labels.get(c, c), **con_total(b)} for c, b in fijos_map.items()]
    fijos.sort(key=lambda x: -x['total'])

    # ── Gastos extras (individuales) ──
    extras = []
    extras_b = buckets()
    for g in GastoExtra.objects.filter(mes=mes_date).order_by('sede', 'fecha'):
        imp = float(g.precio_unitario) * float(g.cantidad)
        if g.sede in extras_b:
            extras_b[g.sede] += imp
        extras.append({'concepto': g.concepto, 'sede': g.sede, 'importe': round(imp)})

    # ── Totales y resultado ──
    def suma(items):
        b = buckets()
        for it in items:
            for k in b:
                b[k] += it[k]
        return b

    tot_profes = suma(profes)
    tot_fijos  = suma(fijos)
    egresos = {k: tot_profes[k] + tot_fijos[k] + extras_b[k] for k in buckets()}
    resultado = {k: ingresos_total[k] - egresos[k] for k in egresos}

    return Response({
        'mes': mes_str,
        'ingresos': {
            'cuotas':    con_total(cuotas),
            'productos': con_total(productos),
            'total':     con_total(ingresos_total),
        },
        'disciplinas': disciplinas,
        'ticket': ticket,
        'ventas': ventas,
        'ventas_resumen': ventas_resumen,
        'profes': profes,
        'fijos': fijos,
        'extras': extras,
        'totales': {
            'profes':  con_total(tot_profes),
            'fijos':   con_total(tot_fijos),
            'extras':  con_total(extras_b),
            'egresos': con_total(egresos),
        },
        'resultado': con_total(resultado),
    })
