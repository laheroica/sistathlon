import logoBlancoAsset from '../assets/logo-blanco.png'

const DIAS = [
  ['lun', 'Lunes'], ['mar', 'Martes'], ['mie', 'Miércoles'],
  ['jue', 'Jueves'], ['vie', 'Viernes'], ['sab', 'Sábado'],
]

function esc(txt) {
  return String(txt ?? '').replace(/[&<>"]/g, c => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]
  ))
}

// Negro o blanco según el brillo del fondo, para que el nombre siempre se lea
function textoSobre(hex) {
  const h = (hex || '').replace('#', '')
  if (h.length !== 6) return '#111827'
  const r = parseInt(h.slice(0, 2), 16)
  const g = parseInt(h.slice(2, 4), 16)
  const b = parseInt(h.slice(4, 6), 16)
  const lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255
  return lum > 0.6 ? '#111827' : '#ffffff'
}

function horaNum(hhmm) {
  const [h, m] = (hhmm || '0:0').split(':').map(Number)
  return h * 60 + (m || 0)
}

/**
 * Arma la grilla semanal de una sede como tabla HTML.
 * Columnas = cada (hora, disciplina) que existe esa semana; filas = días.
 */
function bloqueSede({ nombre, horarios }, { discLabel, discColor, discOrder }) {
  // Columnas únicas: (hora, disciplina)
  const colMap = new Map()
  for (const h of horarios) {
    const key = `${h.hora_str}__${h.disciplina}`
    if (!colMap.has(key)) colMap.set(key, { hora: h.hora_str, disc: h.disciplina })
  }
  const cols = [...colMap.values()].sort((a, b) =>
    horaNum(a.hora) - horaNum(b.hora) ||
    ((discOrder[a.disc] ?? 99) - (discOrder[b.disc] ?? 99)) ||
    a.disc.localeCompare(b.disc)
  )

  // Qué días mostrar: lun-vie siempre; sábado solo si hay clases
  const haySabado = horarios.some(h => h.dia === 'sab')
  const dias = DIAS.filter(([v]) => v !== 'sab' || haySabado)

  // Índice rápido: dia|hora|disc -> horario
  const idx = new Map()
  for (const h of horarios) idx.set(`${h.dia}__${h.hora_str}__${h.disciplina}`, h)

  if (!cols.length) {
    return `<div class="sede">
      <div class="sede-tt">${esc(nombre)}</div>
      <p class="vacio">No hay clases cargadas para esta semana.</p>
    </div>`
  }

  // Encabezado: fila de disciplinas + fila de horas
  const thDisc = cols.map(c => {
    const col = discColor[c.disc] || '#64748b'
    return `<th class="cdisc" style="background:${col};color:${textoSobre(col)}">${esc(discLabel[c.disc] || c.disc)}</th>`
  }).join('')
  const thHora = cols.map(c => `<th class="chora">${esc(c.hora)}</th>`).join('')

  const filas = dias.map(([dv, dl]) => {
    // Día completo suspendido (ej. feriado): una sola franja en toda la fila
    const delDia = horarios.filter(h => h.dia === dv)
    if (delDia.length && delDia.every(h => h.suspendida)) {
      const motivo = delDia.find(h => h.motivo)?.motivo || ''
      return `<tr><th class="dia">${esc(dl)}</th><td class="diasusp" colspan="${cols.length}">SIN CLASES${motivo ? ` · ${esc(motivo)}` : ''}</td></tr>`
    }
    const celdas = cols.map(c => {
      const h = idx.get(`${dv}__${c.hora}__${c.disc}`)
      if (!h) return `<td class="vac"></td>`
      if (h.suspendida) return `<td class="susp" title="Suspendida${h.motivo ? ` · ${esc(h.motivo)}` : ''}">✕</td>`
      const bg = h.profe_color || '#e5e7eb'
      return `<td style="background:${bg};color:${textoSobre(bg)}">${esc(h.profe_nombre || '')}</td>`
    }).join('')
    return `<tr><th class="dia">${esc(dl)}</th>${celdas}</tr>`
  }).join('')

  return `<div class="sede">
    <div class="sede-tt">${esc(nombre)}</div>
    <table class="grid">
      <thead>
        <tr><th class="esq" rowspan="2"></th>${thDisc}</tr>
        <tr>${thHora}</tr>
      </thead>
      <tbody>${filas}</tbody>
    </table>
  </div>`
}

/**
 * Abre una ventana con la grilla semanal de horarios (todas las sedes) lista
 * para imprimir / guardar como PDF o capturar y mandar por WhatsApp.
 *
 * @param {object} args
 *   sedes:      [{ nombre, horarios:[{dia,hora_str,disciplina,profe_nombre,profe_color}] }]
 *   semanaLabel: 'NOVIEMBRE | 23/11 al 29/11'
 *   discLabel, discColor, discOrder, branding:{logoUrl, nombre}
 */
export function abrirHorariosSemanaPDF({
  sedes = [], semanaLabel = '', discLabel = {}, discColor = {}, discOrder = {}, branding = {},
} = {}) {
  const logoUrl = branding.logoUrl || `${window.location.origin}${logoBlancoAsset}`
  const nombre  = branding.nombre || 'Athlon'

  const bloques = sedes.map(s => bloqueSede(s, { discLabel, discColor, discOrder })).join('')

  const html = `<!DOCTYPE html>
<html lang="es"><head><meta charset="UTF-8"/>
<title>Horarios · ${esc(semanaLabel)}</title>
<style>
  @page { size: A4 landscape; margin: 10mm; }
  * { margin:0; padding:0; box-sizing:border-box; }
  body { font-family:-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;
         color:#0f172a; padding:10mm; -webkit-font-smoothing:antialiased; }
  .banner { display:flex; align-items:center; justify-content:space-between;
            background:linear-gradient(90deg,#0ea5e9,#2563eb); color:#fff;
            border-radius:10px; padding:10px 16px; margin-bottom:16px; }
  .banner .ti { font-size:16px; font-weight:800; letter-spacing:.5px; text-transform:uppercase; }
  .banner img { height:28px; }
  .sede { margin-bottom:20px; break-inside:avoid; }
  .sede-tt { font-size:15px; font-weight:800; letter-spacing:1px; text-transform:uppercase;
             background:#0f172a; color:#fff; padding:7px 12px; border-radius:7px 7px 0 0; }
  table.grid { width:100%; border-collapse:collapse; table-layout:fixed; }
  table.grid th, table.grid td { border:1px solid #e5e7eb; text-align:center;
            font-size:10.5px; padding:5px 3px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  table.grid .esq { background:#0f172a; border-color:#0f172a; width:52px; }
  table.grid .cdisc { font-weight:800; font-size:9.5px; letter-spacing:.3px; text-transform:uppercase; }
  table.grid .chora { background:#f1f5f9; color:#334155; font-weight:700; font-size:10px; }
  table.grid .dia { background:#f8fafc; color:#0f172a; font-weight:800; text-align:left;
            padding-left:9px; width:52px; }
  table.grid td { font-weight:700; }
  table.grid td.vac { background:#fff; }
  table.grid td.susp { background:#fee2e2; color:#b91c1c; font-size:12px; font-weight:800; }
  table.grid td.diasusp { background:repeating-linear-gradient(135deg,#fee2e2 0 8px,#fecaca 8px 16px);
            color:#991b1b; font-weight:800; font-size:11px; letter-spacing:1px; }
  .vacio { color:#94a3b8; font-size:12px; padding:14px; border:1px solid #e5e7eb; border-top:none; }
  .foot { margin-top:6px; text-align:center; font-size:9px; color:#94a3b8; }
  @media print { body { -webkit-print-color-adjust:exact; print-color-adjust:exact; } .sede{ break-inside:avoid; } }
</style></head>
<body>
  <div class="banner">
    <div class="ti">${esc(semanaLabel)}</div>
    <img src="${logoUrl}" alt="${esc(nombre)}" onerror="this.style.display='none'"/>
  </div>
  ${bloques || '<p class="vacio">No hay clases cargadas.</p>'}
  <div class="foot">${esc(nombre)} · Horarios de la semana${sedes.some(x => x.horarios.some(h => h.suspendida)) ? ' · <span style="color:#b91c1c;font-weight:800">✕</span> = clase suspendida' : ''}</div>
  <script>window.onload = () => setTimeout(() => window.print(), 300)<\/script>
</body></html>`

  const w = window.open('', '_blank')
  if (!w) return
  w.document.write(html)
  w.document.close()
}
