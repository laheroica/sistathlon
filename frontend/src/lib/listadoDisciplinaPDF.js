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
  green: '#15a34a',
}

function mesLabel(mesKey) {
  const [y, m] = (mesKey || '').split('-').map(Number)
  return `${MESES_ES[m - 1]} ${y}`
}

// $ con puntos de miles (formato argentino). dash=true muestra '—' en 0.
function money(n, dash = false) {
  const v = Math.round(Number(n) || 0)
  if (v === 0 && dash) return '<span style="color:#cbd5e1">—</span>'
  const s = Math.abs(v).toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.')
  return (v < 0 ? '-$' : '$') + s
}

function esc(txt) {
  return String(txt ?? '').replace(/[&<>"]/g, c => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]
  ))
}

/**
 * Abre una ventana con el listado de alumnos de UNA disciplina (un "grupo"
 * del reporte personalizado) y lo manda a imprimir / guardar como PDF.
 *
 * @param {object} grupo  { label, tipo, cantidad, alumnos:[{nombre, sede, horario, monto_pagado}] }
 * @param {object} opts   { mesKey, branding:{logoUrl, nombre, ciudad}, sedeLabels:{cod:nombre} }
 */
export function abrirListadoDisciplinaPDF(grupo, { mesKey, branding = {}, sedeLabels = {} } = {}) {
  const label   = mesLabel(mesKey)
  const logoUrl = branding.logoUrl || `${window.location.origin}${logoNegroAsset}`
  const nombre  = branding.nombre || 'Athlon'
  const ciudad  = branding.ciudad || ''
  const hoy = new Date().toLocaleDateString('es-AR', { day: '2-digit', month: '2-digit', year: 'numeric' })

  const alumnos = grupo.alumnos || []
  const totalCobrado = alumnos.reduce((acc, a) => acc + (Number(a.monto_pagado) || 0), 0)
  const pagaron = alumnos.filter(a => (Number(a.monto_pagado) || 0) > 0).length

  const filas = alumnos.map((a, i) => {
    const pago = (Number(a.monto_pagado) || 0) > 0
    const sedeNom = sedeLabels[a.sede] || a.sede || ''
    return `
      <tr style="${i % 2 ? 'background:#fcfdfe;' : ''}">
        <td style="padding:7px 10px;color:${CO.muted};text-align:right;width:34px;">${i + 1}</td>
        <td style="padding:7px 10px;color:${CO.ink};font-weight:600;">${esc(a.nombre)}</td>
        <td style="padding:7px 10px;color:${CO.body};white-space:nowrap;">${esc(sedeNom)}</td>
        <td style="padding:7px 10px;color:${CO.body};white-space:nowrap;">${esc(a.horario || '')}</td>
        <td style="padding:7px 10px;text-align:right;font-weight:700;white-space:nowrap;color:${pago ? CO.green : '#cbd5e1'};">
          ${pago ? money(a.monto_pagado) : 'Sin pago'}
        </td>
      </tr>`
  }).join('')

  const th = `style="padding:8px 10px;text-align:left;font-size:9.5px;font-weight:700;letter-spacing:.5px;text-transform:uppercase;color:${CO.muted};border-bottom:1.5px solid ${CO.line};"`
  const thR = th.replace('text-align:left', 'text-align:right')

  const html = `<!DOCTYPE html>
<html lang="es"><head><meta charset="UTF-8"/>
<title>Listado ${esc(grupo.label)} ${label}</title>
<style>
  * { margin:0; padding:0; box-sizing:border-box; }
  body { font-family:-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif; color:${CO.body};
         font-size:12px; padding:14mm 13mm; -webkit-font-smoothing:antialiased; }
  .hdr { display:flex; align-items:center; justify-content:space-between; margin-bottom:6px; }
  .hdr img { height:38px; }
  .hdr .r { text-align:right; }
  .hdr .r .t { font-size:19px; font-weight:800; color:${CO.ink}; letter-spacing:-.2px; }
  .hdr .r .m { font-size:13px; font-weight:700; color:${CO.brand}; margin-top:1px; }
  .hdr .r .d { font-size:10px; color:${CO.muted}; margin-top:2px; }
  .rule { height:3px; background:linear-gradient(90deg,${CO.brand},${CO.brand}00); border-radius:3px; margin:8px 0 16px; }
  .kpis { display:flex; gap:12px; margin-bottom:18px; }
  .kpi { flex:1; background:${CO.soft}; border:1px solid ${CO.line}; border-radius:12px; padding:12px 16px; position:relative; overflow:hidden; }
  .kpi .bar { position:absolute; left:0; top:0; bottom:0; width:4px; }
  .kpi .k { font-size:10px; font-weight:700; letter-spacing:.7px; text-transform:uppercase; color:${CO.muted}; margin-bottom:5px; }
  .kpi .v { font-size:22px; font-weight:800; line-height:1; color:${CO.ink}; }
  .card { border:1px solid ${CO.line}; border-radius:14px; overflow:hidden; }
  .card .cap { display:flex; align-items:center; gap:8px; padding:10px 14px; background:${CO.soft}; border-bottom:1px solid ${CO.line}; }
  .card .cap .dot { width:9px; height:9px; border-radius:50%; background:${CO.brand}; }
  .card .cap .tt { font-size:11px; font-weight:800; letter-spacing:.5px; text-transform:uppercase; color:${CO.ink}; }
  table { width:100%; border-collapse:collapse; }
  tbody tr { break-inside:avoid; }
  .totrow td { border-top:2px solid ${CO.ink}; padding:9px 10px; font-weight:800; color:${CO.ink}; }
  .foot { margin-top:14px; text-align:center; font-size:9.5px; color:${CO.muted}; }
  @media print { body { -webkit-print-color-adjust:exact; print-color-adjust:exact; } .card,.kpi{ break-inside:avoid; } }
</style></head>
<body>
  <div class="hdr">
    <img src="${logoUrl}" alt="${esc(nombre)}"/>
    <div class="r">
      <div class="t">Listado de pagos</div>
      <div class="m">${esc(grupo.label)}${grupo.tipo === 'combo' ? ' (combo)' : ''} · ${label}</div>
      <div class="d">Generado ${hoy}</div>
    </div>
  </div>
  <div class="rule"></div>

  <div class="kpis">
    <div class="kpi"><div class="bar" style="background:${CO.brand}"></div>
      <div class="k">Alumnos</div><div class="v">${alumnos.length}</div></div>
    <div class="kpi"><div class="bar" style="background:${CO.green}"></div>
      <div class="k">Pagaron</div><div class="v">${pagaron}</div></div>
    <div class="kpi"><div class="bar" style="background:${CO.green}"></div>
      <div class="k">Total cobrado</div><div class="v" style="color:${CO.green}">${money(totalCobrado)}</div></div>
  </div>

  <div class="card">
    <div class="cap"><span class="dot"></span><span class="tt">${esc(grupo.label)} — ${label}</span></div>
    <table>
      <thead><tr>
        <th ${thR}>#</th>
        <th ${th}>Alumno</th>
        <th ${th}>Sede</th>
        <th ${th}>Horario</th>
        <th ${thR}>Pagó</th>
      </tr></thead>
      <tbody>
        ${filas || `<tr><td colspan="5" style="padding:10px;color:#cbd5e1;">Sin alumnos en este grupo.</td></tr>`}
        <tr class="totrow">
          <td></td>
          <td>Total (${alumnos.length} alumno${alumnos.length === 1 ? '' : 's'})</td>
          <td></td><td></td>
          <td style="text-align:right;color:${CO.green};">${money(totalCobrado)}</td>
        </tr>
      </tbody>
    </table>
  </div>

  <div class="foot">${esc(nombre)} · ${esc(grupo.label)} · ${label}${ciudad ? ' · ' + esc(ciudad) : ''}</div>

  <script>window.onload = () => window.print()<\/script>
</body></html>`

  const w = window.open('', '_blank')
  w.document.write(html)
  w.document.close()
}
