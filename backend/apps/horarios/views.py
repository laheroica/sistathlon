from datetime import date
from rest_framework import generics, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from .models import HorarioMaestro, HorarioReal, Feriado
from .serializers import HorarioMaestroSerializer, HorarioRealSerializer, FeriadoSerializer


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def horarios_disponibles(request):
    """Devuelve horas activas para una sede y una o más disciplinas.
    Sin params extra → lista plana ["06:00", "07:00", ...]
    ?grouped=true    → [{disciplina, horas}] agrupado por disciplina (útil para combos).
    """
    sede        = request.query_params.get('sede', '')
    disciplinas = request.query_params.getlist('disciplina')   # puede ser múltiple
    grouped     = request.query_params.get('grouped', 'false').lower() == 'true'

    qs = HorarioMaestro.objects.filter(activo=True)
    if sede:
        qs = qs.filter(sede=sede)
    if disciplinas:
        qs = qs.filter(disciplina__in=disciplinas)

    if grouped:
        from collections import defaultdict
        grupos = defaultdict(set)
        for h in qs:
            grupos[h.disciplina].add(str(h.hora)[:5])
        return Response([
            {'disciplina': d, 'horas': sorted(horas)}
            for d, horas in sorted(grupos.items())
        ])

    horas = sorted(set(qs.values_list('hora', flat=True)))
    return Response([str(h)[:5] for h in horas])   # ["06:00", "07:00", ...]


class HorarioMaestroListCreateView(generics.ListCreateAPIView):
    serializer_class   = HorarioMaestroSerializer
    permission_classes = [IsAuthenticated]
    pagination_class   = None

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        # Quitar validador unique_together para hacer upsert manual
        serializer.validators = [
            v for v in serializer.validators
            if type(v).__name__ != 'UniqueTogetherValidator'
        ]
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        lookup = {k: data[k] for k in ('sede', 'dia', 'hora', 'disciplina', 'fecha_desde')}
        defaults = {k: v for k, v in data.items() if k not in lookup}
        obj, created = HorarioMaestro.objects.update_or_create(**lookup, defaults=defaults)
        out = HorarioMaestroSerializer(obj, context=self.get_serializer_context()).data
        return Response(out, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    def get_queryset(self):
        # Si se pasa ?fecha=YYYY-MM-DD, devuelve el maestro vigente en esa fecha
        # (útil para mostrar semanas pasadas con el profe correcto de ese momento)
        fecha_param = self.request.query_params.get('fecha')
        try:
            fecha_ref = date.fromisoformat(fecha_param) if fecha_param else date.today()
        except ValueError:
            fecha_ref = date.today()

        qs = HorarioMaestro.objects.select_related('profe').filter(fecha_desde__lte=fecha_ref)
        sede = self.request.query_params.get('sede')
        if sede:
            qs = qs.filter(sede=sede)

        # Primero resolver la versión vigente por slot (la de mayor fecha_desde),
        # incluyendo las inactivas, para que una baja versionada "tape" a la
        # versión activa anterior (si no, la clase apagada seguiría apareciendo).
        todos = list(qs.order_by('fecha_desde'))
        vigentes = {}
        for m in todos:
            key = (m.sede, m.dia, m.hora, m.disciplina)
            vigentes[key] = m   # el último (más reciente) sobrescribe
        result = list(vigentes.values())

        # Recién ahora filtrar por activo: si la versión vigente está apagada,
        # no se muestra en la grilla.
        if self.request.query_params.get('activo') == 'true':
            result = [m for m in result if m.activo]
        return result


class HorarioMaestroDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class   = HorarioMaestroSerializer
    permission_classes = [IsAuthenticated]
    queryset           = HorarioMaestro.objects.select_related('profe').all()


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def apagar_maestro(request, pk):
    """Da de baja una clase de la grilla SIN borrar el historial.

    Crea (o actualiza) una versión INACTIVA desde el 1° del mes indicado
    (body: {"desde": "YYYY-MM-DD"}; por defecto, el mes que viene). Los meses
    anteriores la siguen contando para las liquidaciones; desde ese mes queda
    apagada. Es la alternativa segura al DELETE, que borra toda la historia.
    """
    try:
        base = HorarioMaestro.objects.get(pk=pk)
    except HorarioMaestro.DoesNotExist:
        return Response({'error': 'La clase no existe.'}, status=status.HTTP_404_NOT_FOUND)

    desde_str = request.data.get('desde')
    if desde_str:
        try:
            desde = date.fromisoformat(desde_str)
        except ValueError:
            return Response({'error': 'Fecha inválida.'}, status=status.HTTP_400_BAD_REQUEST)
    else:
        hoy = date.today()
        desde = date(hoy.year + (1 if hoy.month == 12 else 0),
                     1 if hoy.month == 12 else hoy.month + 1, 1)
    desde = desde.replace(day=1)  # siempre el primer día del mes

    obj, created = HorarioMaestro.objects.update_or_create(
        sede=base.sede, dia=base.dia, hora=base.hora,
        disciplina=base.disciplina, fecha_desde=desde,
        defaults={'profe': base.profe, 'capacidad_max': base.capacidad_max, 'activo': False},
    )
    return Response({'ok': True, 'desde': str(desde), 'created': created})


class HorarioRealListCreateView(generics.ListCreateAPIView):
    serializer_class   = HorarioRealSerializer
    permission_classes = [IsAuthenticated]
    pagination_class   = None

    def get_queryset(self):
        qs     = HorarioReal.objects.select_related('profe_planificado', 'profe_real').all()
        semana = self.request.query_params.get('semana')  # 'YYYY-MM-DD'
        sede   = self.request.query_params.get('sede')
        if semana:
            qs = qs.filter(semana_inicio=semana)
        if sede:
            qs = qs.filter(sede=sede)
        return qs

    def perform_create(self, serializer):
        serializer.save(registrado_por=self.request.user)


class HorarioRealDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class   = HorarioRealSerializer
    permission_classes = [IsAuthenticated]
    queryset           = HorarioReal.objects.all()


class FeriadoListCreateView(generics.ListCreateAPIView):
    serializer_class   = FeriadoSerializer
    permission_classes = [IsAuthenticated]
    pagination_class   = None

    def get_queryset(self):
        return Feriado.objects.all()


class FeriadoDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class   = FeriadoSerializer
    permission_classes = [IsAuthenticated]
    queryset           = Feriado.objects.all()
