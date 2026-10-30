from django.db.models import Q
from rest_framework import generics, filters
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny, SAFE_METHODS, BasePermission
from rest_framework.response import Response
from .models import Alumno, EstadoAlumno, DiscipConfig, NegocioConfig, Sede, Comercio
from .serializers import (
    AlumnoListSerializer, AlumnoDetailSerializer,
    AlumnoCreateSerializer, AlumnoPatchSerializer,
    DiscipConfigSerializer, NegocioConfigSerializer, SedeSerializer,
    ComercioSerializer,
)
from .auth_views import get_rol


class SadminOrReadOnly(BasePermission):
    """Lectura pública (para mostrar marca en el login); escritura solo sadmin."""
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_authenticated
                    and get_rol(request.user) == 'sadmin')


# ── Configuración del negocio (singleton) ──────────────────────────────────────

class NegocioConfigView(generics.RetrieveUpdateAPIView):
    serializer_class   = NegocioConfigSerializer
    permission_classes = [SadminOrReadOnly]

    def get_object(self):
        return NegocioConfig.get()


# ── Sedes / sucursales (ABM dinámico) ──────────────────────────────────────────

# ── Beneficios: comercios adheridos (ABM) + página pública ──────────────────────

class ComercioListCreateView(generics.ListCreateAPIView):
    serializer_class   = ComercioSerializer
    permission_classes = [SadminOrReadOnly]
    pagination_class   = None
    queryset           = Comercio.objects.all()


class ComercioDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class   = ComercioSerializer
    permission_classes = [SadminOrReadOnly]
    queryset           = Comercio.objects.all()


@api_view(['GET'])
@permission_classes([AllowAny])
def beneficios_publico(request, token):
    """Página pública de beneficios del alumno (la que abre el QR). Sin login."""
    alumno = Alumno.objects.filter(beneficio_token=token).first()
    if not alumno:
        return Response({'error': 'QR no válido o inexistente.'}, status=404)
    cfg = NegocioConfig.get()
    vigente = alumno.estado == EstadoAlumno.ACTIVO
    comercios = Comercio.objects.filter(activo=True)
    return Response({
        'alumno':   alumno.nombre_completo,
        'vigente':  vigente,
        'estado':   alumno.estado,
        'negocio':  {'nombre': cfg.nombre, 'ciudad': cfg.ciudad, 'logo': cfg.logo_claro},
        'comercios': ComercioSerializer(comercios, many=True).data,
    })


class SedeListCreateView(generics.ListCreateAPIView):
    serializer_class   = SedeSerializer
    permission_classes = [SadminOrReadOnly]   # lectura pública (filtros), escritura sadmin
    pagination_class   = None
    queryset           = Sede.objects.all()


class SedeDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class   = SedeSerializer
    permission_classes = [SadminOrReadOnly]
    queryset           = Sede.objects.all()

    def destroy(self, request, *args, **kwargs):
        """Solo se puede eliminar una sede sin datos. Si tiene registros
        asociados, se bloquea y se sugiere desactivarla (para no perder su
        historial en los reportes)."""
        sede = self.get_object()
        cod = sede.codigo

        from apps.profes.models import Profe
        from apps.caja.models import GastoFijo, GastoExtra, ArqueoCaja
        from apps.productos.models import Venta
        from apps.temporales.models import AlumnoTemporal
        from apps.horarios.models import HorarioMaestro, HorarioReal

        usos = (
            Alumno.objects.filter(sede=cod).count()
            + Profe.objects.filter(sede=cod).count()
            + GastoFijo.objects.filter(sede=cod).count()
            + GastoExtra.objects.filter(sede=cod).count()
            + ArqueoCaja.objects.filter(sede=cod).count()
            + Venta.objects.filter(sede=cod).count()
            + AlumnoTemporal.objects.filter(sede=cod).count()
            + HorarioMaestro.objects.filter(sede=cod).count()
            + HorarioReal.objects.filter(sede=cod).count()
        )
        if usos:
            return Response(
                {'detail': f'No se puede eliminar: la sede tiene {usos} registro(s) '
                           f'asociado(s). Desactivala para conservar su historial.'},
                status=409,
            )
        return super().destroy(request, *args, **kwargs)


# ── Disciplinas (ABM dinámico) ─────────────────────────────────────────────────

class DiscipConfigListCreateView(generics.ListCreateAPIView):
    serializer_class   = DiscipConfigSerializer
    permission_classes = [IsAuthenticated]
    pagination_class   = None
    queryset           = DiscipConfig.objects.all()


class DiscipConfigDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class   = DiscipConfigSerializer
    permission_classes = [IsAuthenticated]
    queryset           = DiscipConfig.objects.all()


class AlumnoListView(generics.ListAPIView):
    serializer_class = AlumnoListSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['nombre', 'apellido', 'dni', 'celular']
    ordering_fields = ['apellido', 'horario', 'estado', 'cuota_actual']
    pagination_class = None  # Sin paginación — el frontend maneja todo

    def get_queryset(self):
        from django.db.models import Prefetch
        from apps.pagos.models import Pago
        qs = Alumno.objects.filter(activo=True).prefetch_related(
            Prefetch('pagos', queryset=Pago.objects.order_by('-fecha_pago'))
        )
        sede = self.request.query_params.get('sede')
        disciplina = self.request.query_params.get('disciplina')
        estado = self.request.query_params.get('estado')
        horario = self.request.query_params.get('horario')

        if sede:
            # Incluye la segunda actividad: un alumno puede estar en dos sedes
            qs = qs.filter(Q(sede=sede) | Q(sede_2=sede) | Q(sede_3=sede))
        if disciplina:
            # Incluye la segunda disciplina (ej. Funcional + Hyrox)
            qs = qs.filter(Q(disciplina=disciplina) | Q(disciplina_2=disciplina) | Q(disciplina_3=disciplina))
        if estado:
            qs = qs.filter(estado=estado)
        if horario:
            qs = qs.filter(horario=horario)

        return qs.order_by('horario', 'apellido', 'nombre')


class AlumnoCreateView(generics.CreateAPIView):
    serializer_class = AlumnoCreateSerializer
    queryset = Alumno.objects.all()


class AlumnoDetailView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Alumno.objects.all()

    def get_serializer_class(self):
        if self.request.method == 'PATCH':
            return AlumnoPatchSerializer
        if self.request.method == 'PUT':
            return AlumnoCreateSerializer
        return AlumnoDetailSerializer


@api_view(['GET'])
def calcular_cuota(request):
    """
    Calcula la cuota según parámetros.
    Params: disciplina, frecuencia, tipo_precio, fecha_inicio (opcional, para proporcional)
    """
    from apps.precios.models import PrecioMes
    from datetime import date
    import calendar, math

    disciplina = request.query_params.get('disciplina')
    frecuencia = request.query_params.get('frecuencia')
    tipo_precio = request.query_params.get('tipo_precio', 'regular')
    fecha_inicio_str = request.query_params.get('fecha_inicio')
    bonus_pack = request.query_params.get('bonus_pack', 'false').lower() == 'true'

    hoy = date.today()
    mes = hoy.replace(day=1)

    # Buscar precio en el mes actual; si no existe, usar el mes más reciente disponible
    precio_obj = PrecioMes.objects.filter(
        mes=mes, disciplina=disciplina, frecuencia=frecuencia, tipo=tipo_precio
    ).first()

    if not precio_obj:
        # Fallback al mes más reciente con ese plan cargado
        precio_obj = PrecioMes.objects.filter(
            disciplina=disciplina, frecuencia=frecuencia, tipo=tipo_precio
        ).order_by('-mes').first()

    if not precio_obj:
        return Response({'error': f'No hay precio configurado para {disciplina} {frecuencia} ({tipo_precio}).'}, status=404)

    precio_base = float(precio_obj.precio)
    mes_usado = precio_obj.mes

    cuota = precio_base
    proporcional = None

    if fecha_inicio_str:
        try:
            from datetime import datetime
            fecha_inicio = datetime.strptime(fecha_inicio_str, '%Y-%m-%d').date()
            if fecha_inicio.month == hoy.month and fecha_inicio.year == hoy.year and fecha_inicio.day > 1:
                dias_mes = calendar.monthrange(hoy.year, hoy.month)[1]
                dias_restantes = dias_mes - fecha_inicio.day + 1
                cuota_prop = (precio_base / dias_mes) * dias_restantes * 1.20
                cuota = math.ceil(cuota_prop / 1000) * 1000
                proporcional = {
                    'dias_mes': dias_mes,
                    'dias_restantes': dias_restantes,
                    'formula': f"(${precio_base:,.0f} ÷ {dias_mes}) × {dias_restantes} × 1.20"
                }
        except ValueError:
            pass

    if bonus_pack:
        cuota += 15000

    return Response({
        'precio_base':       precio_base,
        'cuota':             cuota,
        'proporcional':      proporcional,
        'bonus_pack_incluido': bonus_pack,
        'mes_precios':       mes_usado.strftime('%B %Y'),
        'precios_del_mes':   mes_usado == mes,
    })
