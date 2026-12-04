// OLD sidebar (replaced in Phase 3/4 by the study-area panel and the map's layer control):
// choose a locality, the radius for a clicked point, which facilities to show, report and clear.
// The sample-data warning and the server status are now in the top bar.
import { useEffect, useState } from 'react'
import type { Busy } from '../app/useConversation'
import { pick, TYPE_NAMES, useI18n } from '../i18n'
import type { AppState, FacilityType, Meta } from '../types'

interface Props {
  meta: Meta | null
  state: AppState | null
  busy: Busy
  shownTypes: FacilityType[]
  onShownTypes: (types: FacilityType[]) => void
  onLocality: (pcbsCode: string) => void
  onRadius: (radiusM: number) => void
  onReport: () => void
  onClear: () => void
}

export default function Sidebar({ meta, state, busy, shownTypes, onShownTypes, onLocality, onRadius, onReport,
                                  onClear }: Props) {
  const { t, lang } = useI18n()
  const savedRadius = state?.default_radius_m ?? 500
  const [radius, setRadius] = useState(savedRadius)
  const area = state?.study_area
  const chosenCode = area?.kind === 'locality' ? area.locality?.pcbs_code ?? '' : ''

  useEffect(() => {
    setRadius(savedRadius)
  }, [savedRadius])

  // Send the new radius when the slider has stopped moving for half a second
  useEffect(() => {
    if (radius === savedRadius) return
    const timer = setTimeout(() => onRadius(radius), 500)
    return () => clearTimeout(timer)
  }, [radius]) // only when the slider moves

  function toggleType(type: FacilityType) {
    onShownTypes(shownTypes.includes(type) ? shownTypes.filter((x) => x !== type) : [...shownTypes, type])
  }

  return (
    <aside className="sidebar">
      <label className="field">
        <span>{t('chooseLocality')}</span>
        <select value={chosenCode} disabled={busy !== null}
                onChange={(e) => e.target.value && onLocality(e.target.value)}>
          <option value="">—</option>
          {meta?.localities.map((loc) => (
            <option key={loc.pcbs_code} value={loc.pcbs_code}>{pick(lang, loc.name_ar, loc.name_en)}</option>
          ))}
        </select>
      </label>

      <label className="field">
        <span>{t('radius', { r: radius })}</span>
        <input type="range" min={100} max={3000} step={50} value={radius}
               onChange={(e) => setRadius(Number(e.target.value))} />
      </label>

      <fieldset className="field">
        <legend>{t('showOnMap')}</legend>
        {(meta?.facility_types ?? []).map((type) => (
          <label key={type} className="check">
            <input type="checkbox" checked={shownTypes.includes(type)} onChange={() => toggleType(type)} />
            <span className={`dot dot-${type}`} /> {TYPE_NAMES[lang][type]}
          </label>
        ))}
      </fieldset>

      <button className="primary wide" onClick={onReport} disabled={busy !== null}>
        {busy === 'report' ? t('buildingReport') : t('makeReport')}
      </button>
      <button className="wide" onClick={onClear} disabled={busy !== null}>{t('clearSession')}</button>

      <p className="muted small">{t('credits')}</p>
    </aside>
  )
}
