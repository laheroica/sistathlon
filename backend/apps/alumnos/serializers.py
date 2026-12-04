from rest_framework import serializers
from .models import Alumno, DiscipConfig, NegocioConfig, Sede, Comercio


class ComercioSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Comercio
        fields = ['id', 'nombre', 'beneficio', 'logo', 'orden', 'activo']


# ── Sedes (sucursales) ──────────────────────────────────────────────────────────

class SedeSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Sede
        fields = ['id', 'codigo', 'nombre', 'orden', 'activa']


# ── Disciplinas ────────────────────────────────────────────────────────────────

class DiscipConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model  = DiscipConfig
        fields = ['id', 'codigo', 'nombre', 'frecuencias', 'color_badge', 'color_hex', 'orden', 'activo']


# ── Configuración del negocio ───────────────────────────────────────────────────

class NegocioConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model  = NegocioConfig
        fields = ['nombre', 'ciudad', 'logo_claro', 'logo_oscuro', 'nombre_sede1', 'nombre_sede2']


def qr_beneficios_url(token, request=None):
    """Link del QR de beneficios: página propia de Sistathlon /beneficios/<token>."""
    tok = (token or '').strip() if token else ''
    if not tok:
        return ''
    path = f"/beneficios/{tok}"
    return request.build_absolute_uri(path) if request else path


class AlumnoListSerializer(serializers.ModelSerializer):
    nombre_completo = serializers.ReadOnlyField()
    dias_hasta_vencimiento = serializers.SerializerMethodField()
    ultimo_pago = serializers.SerializerMethodField()
    dias_sin_pago = serializers.SerializerMethodField()
    beneficio_qr_url = serializers.SerializerMethodField()

    class Meta:
        model = Alumno
        fields = [
            'id', 'nombre', 'apellido', 'nombre_completo', 'celular', 'instagram',
            'sede', 'disciplina', 'frecuencia', 'combo', 'bonus_pack', 'horario', 'horario_combo',
            'disciplina_2', 'frecuencia_2', 'sede_2', 'horario_2', 'precio_2',
            'disciplina_3', 'frecuencia_3', 'sede_3', 'horario_3', 'precio_3',
            'tipo_precio', 'cuota_actual', 'estado', 'fecha_inicio',
            'pertenencia', 'porcentaje_athlon', 'precio_especial', 'motivo_precio_especial',
            'beneficio_token', 'beneficio_qr_url',
            'dias_hasta_vencimiento', 'ultimo_pago', 'dias_sin_pago',
        ]

    def get_beneficio_qr_url(self, obj):
        return qr_beneficios_url(obj.beneficio_token, self.context.get('request'))

    def get_dias_hasta_vencimiento(self, obj):
        return obj.dias_hasta_vencimiento()

    def get_dias_sin_pago(self, obj):
        from datetime import date
        pago = obj.pagos.order_by('-fecha_pago').first()
        if not pago:
            return 9999  # nunca pagó
        return (date.today() - pago.fecha_pago).days

    def get_ultimo_pago(self, obj):
        pago = obj.pagos.order_by('-fecha_pago').first()
        if not pago:
            return None
        return {
            'id': pago.id,
            'fecha': pago.fecha_pago.strftime('%d/%m/%Y'),
            'monto': float(pago.monto),
            'metodo': pago.metodo,
            'mes': pago.mes.strftime('%m/%Y'),
        }


class AlumnoDetailSerializer(serializers.ModelSerializer):
    nombre_completo = serializers.ReadOnlyField()
    dias_hasta_vencimiento = serializers.SerializerMethodField()

    class Meta:
        model = Alumno
        fields = '__all__'

    def get_dias_hasta_vencimiento(self, obj):
        return obj.dias_hasta_vencimiento()


def normalizar_horario(valor):
    """
    Convierte cualquier formato de horario a HH:MM.
    Ejemplos: '9' → '09:00', '10hs' → '10:00', '9:30' → '09:30', '' → ''
    """
    if not valor:
        return valor
    import re
    valor = valor.strip().lower().replace('hs', '').replace('h', '').replace('am', '').replace('pm', '').strip()
    # Extraer horas y minutos
    m = re.match(r'^(\d{1,2})(?:[:\-\.](\d{2}))?$', valor)
    if m:
        hora = int(m.group(1))
        mins = int(m.group(2)) if m.group(2) else 0
        if 0 <= hora <= 23 and 0 <= mins <= 59:
            return f"{hora:02d}:{mins:02d}"
    return valor  # si no reconoce el formato, lo deja como está


class AlumnoCreateSerializer(serializers.ModelSerializer):
    # Acepta cualquier código de disciplina (incluyendo los creados dinámicamente)
    disciplina = serializers.CharField(max_length=10)
    frecuencia = serializers.CharField(max_length=10)
    disciplina_2 = serializers.CharField(max_length=10, required=False, allow_blank=True, default='')
    frecuencia_2 = serializers.CharField(max_length=10, required=False, allow_blank=True, default='')
    disciplina_3 = serializers.CharField(max_length=10, required=False, allow_blank=True, default='')
    frecuencia_3 = serializers.CharField(max_length=10, required=False, allow_blank=True, default='')
    dni = serializers.CharField(max_length=20, required=False, allow_blank=True, default='')
    celular = serializers.CharField(max_length=30, required=False, allow_blank=True, default='')
    fecha_nacimiento = serializers.DateField(required=False, allow_null=True, default=None)

    class Meta:
        model = Alumno
        fields = [
            'nombre', 'apellido', 'dni', 'celular', 'email', 'instagram', 'fecha_nacimiento',
            'sede', 'fecha_inicio', 'disciplina', 'frecuencia', 'combo', 'bonus_pack',
            'horario', 'horario_combo', 'disciplina_2', 'frecuencia_2', 'sede_2', 'horario_2', 'precio_2',
            'disciplina_3', 'frecuencia_3', 'sede_3', 'horario_3', 'precio_3',
            'tipo_precio', 'cuota_actual', 'notas', 'beneficio_id',
            'pertenencia', 'porcentaje_athlon', 'precio_especial', 'motivo_precio_especial',
        ]

    def validate_dni(self, value):
        import uuid
        value = value.strip().replace('.', '').replace('-', '')
        if not value:
            return f'SIN-DNI-{uuid.uuid4().hex[:8].upper()}'
        qs = Alumno.objects.filter(dni=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Ya existe un alumno con ese DNI.")
        return value

    def validate_horario(self, value):
        return normalizar_horario(value)


class AlumnoPatchSerializer(serializers.ModelSerializer):
    """Serializer liviano para PATCH desde el panel de ficha."""
    # Acepta cualquier código de disciplina dinámico
    disciplina = serializers.CharField(max_length=10, required=False)
    frecuencia = serializers.CharField(max_length=10, required=False)
    disciplina_2 = serializers.CharField(max_length=10, required=False, allow_blank=True)
    frecuencia_2 = serializers.CharField(max_length=10, required=False, allow_blank=True)
    disciplina_3 = serializers.CharField(max_length=10, required=False, allow_blank=True)
    frecuencia_3 = serializers.CharField(max_length=10, required=False, allow_blank=True)
    dni = serializers.CharField(max_length=20, required=False, allow_blank=True)
    beneficio_token = serializers.CharField(read_only=True)
    beneficio_qr_url = serializers.SerializerMethodField()

    class Meta:
        model = Alumno
        fields = [
            'dni', 'disciplina', 'frecuencia', 'horario', 'horario_combo', 'estado',
            'cuota_actual', 'combo', 'bonus_pack', 'notas',
            'disciplina_2', 'frecuencia_2', 'sede_2', 'horario_2', 'precio_2',
            'disciplina_3', 'frecuencia_3', 'sede_3', 'horario_3', 'precio_3', 'beneficio_token', 'beneficio_qr_url',
            'pertenencia', 'porcentaje_athlon', 'precio_especial', 'motivo_precio_especial',
            'celular', 'email', 'instagram', 'nombre', 'apellido', 'sede',
        ]

    def validate_dni(self, value):
        import uuid
        value = (value or '').strip().replace('.', '').replace('-', '')
        if not value:
            return f'SIN-DNI-{uuid.uuid4().hex[:8].upper()}'
        qs = Alumno.objects.filter(dni=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Ya existe un alumno con ese DNI.")
        return value

    def validate_horario(self, value):
        return normalizar_horario(value)

    def validate_horario_combo(self, value):
        return normalizar_horario(value)

    def validate_horario_2(self, value):
        return normalizar_horario(value)

    def validate_horario_3(self, value):
        return normalizar_horario(value)

    def get_beneficio_qr_url(self, obj):
        return qr_beneficios_url(obj.beneficio_token, self.context.get('request'))
