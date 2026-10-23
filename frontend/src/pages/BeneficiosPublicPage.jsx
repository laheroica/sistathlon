import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import api from '../lib/api'

function Centro({ children }) {
  return (
    <div className="min-h-screen bg-dark-bg text-dark-text flex items-center justify-center px-6 text-center">
      <p className="text-dark-muted text-sm">{children}</p>
    </div>
  )
}

export default function BeneficiosPublicPage() {
  const { token } = useParams()
  const [data, setData] = useState(null)
  const [error, setError] = useState(false)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    let vivo = true
    api.get(`/beneficios/${token}/`)
      .then(r => { if (vivo) setData(r.data) })
      .catch(() => { if (vivo) setError(true) })
      .finally(() => { if (vivo) setLoading(false) })
    return () => { vivo = false }
  }, [token])

  if (loading) return <Centro>Cargando…</Centro>
  if (error || !data) return <Centro>Este QR no es válido.</Centro>

  const { alumno, vigente, negocio = {}, comercios = [] } = data

  return (
    <div className="min-h-screen bg-dark-bg text-dark-text px-4 py-8 flex justify-center">
      <div className="w-full max-w-md space-y-5">
        {/* Marca del negocio */}
        <div className="text-center space-y-1.5">
          {negocio.logo
            ? <img src={negocio.logo} alt={negocio.nombre} className="h-14 mx-auto object-contain" />
            : <h1 className="text-2xl font-bold">{negocio.nombre || 'Beneficios'}</h1>}
          <p className="text-xs text-dark-muted uppercase tracking-wider">Programa de beneficios</p>
        </div>

        {/* Alumno + vigencia */}
        <div className="card text-center space-y-2">
          <p className="text-lg font-semibold text-dark-text">{alumno}</p>
          {vigente ? (
            <span className="inline-block px-3 py-1 rounded-full bg-green-900/40 text-green-300 text-sm font-semibold">✓ Beneficios vigentes</span>
          ) : (
            <>
              <span className="inline-block px-3 py-1 rounded-full bg-red-900/40 text-red-300 text-sm font-semibold">Beneficios suspendidos</span>
              <p className="text-xs text-dark-muted">Ponete al día con tu cuota para reactivarlos.</p>
            </>
          )}
        </div>

        {/* Comercios adheridos */}
        {vigente && (
          <div className="space-y-3">
            <p className="text-xs font-semibold text-dark-muted uppercase tracking-wider">Comercios adheridos</p>
            {comercios.length === 0 ? (
              <p className="text-sm text-dark-muted">Pronto vas a ver los comercios adheridos acá.</p>
            ) : comercios.map(c => (
              <div key={c.id} className="card flex items-center gap-3">
                {c.logo
                  ? <img src={c.logo} alt={c.nombre} className="w-14 h-14 rounded-lg object-contain bg-white p-1 shrink-0" />
                  : <div className="w-14 h-14 rounded-lg bg-dark-border shrink-0 flex items-center justify-center text-dark-muted text-xs">{(c.nombre || '?').slice(0, 2).toUpperCase()}</div>}
                <div className="min-w-0 flex-1">
                  <p className="font-semibold text-dark-text">{c.nombre}</p>
                  <p className="text-sm text-dark-muted">{c.beneficio}</p>
                </div>
              </div>
            ))}
          </div>
        )}

        <p className="text-center text-[11px] text-dark-muted/70 pt-2">
          Mostrá este beneficio desde tu cuenta en {negocio.nombre || 'el gimnasio'}.
        </p>
      </div>
    </div>
  )
}
