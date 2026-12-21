import logoNegroAsset from '../assets/logo-negro.jpg'

const MESES_ES = ['Enero','Febrero','Marzo','Abril','Mayo','Junio',
                  'Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre']

const CO = {
  ink:   '#0f172a',
  body:  '#334155',
  muted: '#64748b',
  line:  '#e5e9f0',
  soft:  '#f7f9fc',
  brand: '#17a6dd',
}

function esc(txt) {
  return String(txt ?? '').replace(/[&<>"]/g, c => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]
  ))
}

function mesLabel(mesKey) {
  const [y, m] = (mesKey || '').split('-').map(Number)
  return m ? `${MESES_ES[m - 1]} ${y}` : ''
}

// '3x' → '3 días' · 'libre' → 'Libre'
function diasLabel(frec) {
  if (!frec) return '—'
  if (frec === 'libre') return 'Libre'
  const m = /^(\d+)x$/.exec(frec)
  return m ? `${m[1]} días` : frec
}

/**
 * Abre el listado de alumnos de UN horario (tab "Por mes") listo para imprimir /
 * guardar como PDF. Solo nombre, disciplina y días: no lleva montos ni fechas de pago.
 *
 * @param {string} hora   '09:00' | 'Sin horario'
 * @param {Array}  pagos  pagos del grupo (alumno, alumno_nombre, alumno_disciplina, alumno_frecuencia)
 * @param {object} opts   { mesKey, sedeLabel, labelMap, branding }
 */
export function abrirListadoHorarioPDF(hora, pagos, { mesKey, sedeLabel = '', labelMap = {}, branding = {} } = {}) {
  const mes     = mesLabel(mesKey)
  const logoUrl = branding.logoUrl || `${window.location.origin}${logoNegroAsset}`
  const nombre  = branding.nombre || 'Athlon'
  const ciudad  = branding.ciudad || ''
  const titulo  = /^\d/.test(hora) ? `${hora} hs` : hora

  // Un alumno con más de un pago en el mes aparece una sola vez
  const alumnos = [...new Map(pagos.map(p => [p.alumno, p])).values()]
    .sort((a, b) => a.alumno_nombre.localeCompare(b.alumno_nombre, 'es'))

  const td = 'padding:8px 14px;'
  const filas = alumnos.map((a, i) => `
      <tr style="${i % 2 ? 'background:#fcfdfe;' : ''}">
        <td style="${td}color:${CO.ink};font-weight:600;">${esc(a.alumno_nombre)}</td>
        <td style="${td}white-space:nowrap;">${esc(labelMap[a.alumno_disciplina] || a.alumno_disciplina)}</td>
        <td style="${td}white-space:nowrap;">${esc(diasLabel(a.alumno_frecuencia))}</td>
      </tr>`).join('')

  const html = `<!DOCTYPE html>
<html lang="es"><head><meta charset="UTF-8"/>
<title>${esc(['Listado', hora.replace(':', '.'), sedeLabel, mes].filter(Boolean).join(' '))}</title>
<style>
  * { margin:0; padding:0; box-sizing:border-box; }
  body { font-family:-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif; color:${CO.body};
         font-size:13px; padding:14mm 13mm; }
  .hdr { display:flex; align-items:center; justify-content:space-between; }
  .hdr img { height:38px; }
  .hdr .r { text-align:right; }
  .hdr .t { font-size:20px; font-weight:800; color:${CO.ink}; }
  .hdr .m { font-size:13px; font-weight:700; color:${CO.brand}; margin-top:1px; }
  .hdr .d { font-size:11px; color:${CO.muted}; margin-top:2px; }
  .rule { height:3px; background:${CO.brand}; border-radius:3px; margin:10px 0 16px; }
  table { width:100%; border-collapse:collapse; border:1px solid ${CO.line}; }
  th { padding:9px 14px; text-align:left; font-size:10.5px; letter-spacing:.5px; text-transform:uppercase;
       color:${CO.muted}; background:${CO.soft}; border-bottom:1.5px solid ${CO.line}; }
  tr { break-inside:avoid; }
  .foot { margin-top:14px; text-align:center; font-size:10px; color:${CO.muted}; }
  @media print { body { -webkit-print-color-adjust:exact; print-color-adjust:exact; } }
</style></head>
<body>
  <div class="hdr">
    <img src="${logoUrl}" alt="${esc(nombre)}"/>
    <div class="r">
      <div class="t">${esc(titulo)}</div>
      <div class="m">${esc([sedeLabel, mes].filter(Boolean).join(' · '))}</div>
      <div class="d">${alumnos.length} alumno${alumnos.length === 1 ? '' : 's'}</div>
    </div>
  </div>
  <div class="rule"></div>
  <table>
    <thead><tr><th>Nombre</th><th>Disciplina</th><th>Días</th></tr></thead>
    <tbody>${filas}</tbody>
  </table>
  <div class="foot">${esc([nombre, ciudad].filter(Boolean).join(' · '))}</div>
  <script>window.onload = () => window.print()<\/script>
</body></html>`

  const w = window.open('', '_blank')
  if (!w) return false   // ventana emergente bloqueada
  w.document.write(html)
  w.document.close()
  return true
}
