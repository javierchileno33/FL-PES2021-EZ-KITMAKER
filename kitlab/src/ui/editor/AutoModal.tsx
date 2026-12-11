import { useRef, useState } from 'react'
import { useApp, rawAssetFromFile } from '../../state'
import type { Asset, KitDesign, Logos } from '../../model/design'
import { uid, defaultDesign } from '../../model/design'
import { generateSet, teamColorsFromPalette } from '../../model/templates'
import { palette, loadAsset, trim, canvasToDataUrl } from '../../compositor/images'
import { preparePhoto, renderPhotoKit, DEFAULT_FIT, type Fit, type PhotoParts } from '../../auto'
import type { TabCtx } from './ctx'

const PHOTO_LAYER = 'auto-photo'

const SLIDERS: [keyof Fit, string, number, number][] = [['width', 'Largura', 60, 120], ['height', 'Altura', 70, 130], ['dy', 'Subir / descer', -200, 200], ['dx', 'Esquerda / direita', -150, 150]]

/** Auto kit maker: a kit from the crest colours, or the shirt from a photo. Name / number settings are kept.
 *  Every result goes straight onto the kit, so the 3D view shows it; "Cancel" puts the old one back. */
export function AutoModal({ ctx, onClose }: { ctx: TabCtx; onClose: () => void }): JSX.Element {
  const { project, assets, setProject, notify } = ctx
  const kit = useRef(ctx.kit).current // as it was when the window opened
  const [front, setFront] = useState<Asset>()
  const [back, setBack] = useState<Asset>()
  const [fit, setFit] = useState<Fit>(DEFAULT_FIT)
  const [parts, setParts] = useState<PhotoParts>()
  const [done, setDone] = useState(false)
  const [warn, setWarn] = useState<string>()
  const [busy, setBusy] = useState(false)
  const added = useRef<string>()
  const changed = useRef(false)

  const put = (k: KitDesign, asset: Asset | undefined, record: boolean): void => {
    const old = added.current
    added.current = asset?.id
    setProject((p) => {
      const all = { ...p.assets }
      if (old) delete all[old]
      if (asset) all[asset.id] = asset
      return { ...p, assets: all, kits: p.kits.map((x) => (x.slot === kit.slot ? k : x)) }
    }, record)
  }
  const show = (k: KitDesign, asset?: Asset): void => {
    put(k, asset, !changed.current) // one undo step for the whole session of the window
    changed.current = true
    setDone(true)
  }
  const cancel = (): void => {
    if (changed.current) put(kit, undefined, false)
    onClose()
  }
  const keep = (k: KitDesign): KitDesign => ({ ...k, slot: kit.slot, numbers: kit.numbers, config: kit.config, competition: kit.competition })
  const run = async (fn: () => Promise<void>): Promise<void> => {
    setBusy(true)
    try { await fn() } catch (e) { notify('err', String((e as Error).message ?? e)) } finally { setBusy(false) }
  }

  const fromCrest = (random: boolean): Promise<void> => run(async () => {
    const crest = project.crestAssetId ? assets[project.crestAssetId] : undefined
    const [c1, c2, c3] = crest ? teamColorsFromPalette(palette(trim(await loadAsset(crest)), 5)) : [kit.colors.shirt, kit.colors.shirt2, kit.colors.shirt3]
    const t = (id: string): string => (random ? 'random' : id)
    const logos: Logos = JSON.parse(JSON.stringify(kit.logos))
    const [made] = generateSet({ c1, c2, c3, slots: [kit.slot], templates: { home: t('classic'), away: t('classic'), third: t('modern'), gk: t('classic') }, logos })
    setParts(undefined); setWarn(undefined)
    show(keep(made))
  })

  const pick = (set: (a: Asset) => void): Promise<void> => run(async () => {
    const f = await window.kc.pickFiles([{ name: 'Imagens', extensions: ['png', 'jpg', 'jpeg', 'webp'] }])
    if (f[0]) set(await rawAssetFromFile(f[0]))
  })

  const paint = async (p: PhotoParts, f: Fit): Promise<void> => {
    const out = renderPhotoKit(p, f)
    const asset: Asset = { id: uid(), name: 'foto ' + kit.slot, dataUrl: await canvasToDataUrl(out.tex) }
    const base = defaultDesign(kit.slot, out.main, out.accent)
    // the photo already has the shirt's crest, brand and sponsors: those layers off, the shorts keep theirs
    const off = <T extends { enabled: boolean }>(l: T): T => ({ ...l, enabled: false })
    const logos: Logos = { ...kit.logos, crest: off(kit.logos.crest), brand: off(kit.logos.brand), sponsor: off(kit.logos.sponsor), backSponsor: off(kit.logos.backSponsor), sleeveBadge: off(kit.logos.sleeveBadge), sponsors: [], backSponsors: [], sleeveBadges: [] }
    // no painted cuffs: they would cover the ones in the photo
    show({ ...keep(base), cuffs: { ...base.cuffs!, style: 'none' }, logos, layers: [{ id: PHOTO_LAYER, name: 'Foto', kind: 'image', fit: 'uv', part: 'torso', assetId: asset.id, visible: true, opacity: 1, color: '#ffffff' }] }, asset)
    setWarn(out.sleeves ? undefined : 'Não encontrei as mangas na foto: ficam na cor da camisola')
  }
  const fromPhoto = (): Promise<void> => run(async () => {
    const p = preparePhoto(await loadAsset(front!), back ? await loadAsset(back) : undefined)
    setParts(p)
    await paint(p, fit)
  })
  const repaint = (f: Fit): void => { setFit(f); if (parts) void run(() => paint(parts, f)) }

  return (
    // the window sits to the left and lets the mouse through everywhere else: the 3D view can be turned while adjusting
    <div className="modal-bg" style={{ background: 'transparent', justifyContent: 'flex-start', paddingLeft: 12, pointerEvents: 'none' }}>
      <div className="modal kitlab-import origin-modal" style={{ pointerEvents: 'auto', width: 440, maxHeight: '92vh', overflowY: 'auto', display: 'block' }}>
        <div className="modal-head"><b>Criar kit automaticamente</b><div className="grow" /><button className="btn ghost" onClick={cancel}>✕</button></div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8, padding: '8px 14px 14px' }}>
        <div className="sub-title">Pelas cores do emblema</div>
        <div className="btn-row">
          <button className="btn small" disabled={busy} onClick={() => void fromCrest(false)}>Gerar</button>
          <button className="btn small" disabled={busy} onClick={() => void fromCrest(true)}>Outro desenho</button>
        </div>
        <div className="sub-title">A partir de uma foto</div>
        <div className="muted small">Foto da camisola de frente, com fundo liso. A foto de trás é opcional.</div>
        <div className="btn-row">
          <button className="btn small" disabled={busy} onClick={() => void pick(setFront)}>{front ? 'Frente ✓' : 'Foto da frente…'}</button>
          <button className="btn small" disabled={busy} onClick={() => void pick(setBack)}>{back ? 'Trás ✓' : 'Foto de trás…'}</button>
          <button className="btn small primary" disabled={busy || !front} onClick={() => void fromPhoto()}>Gerar da foto</button>
        </div>
        {parts && (
          <>
            <div className="sub-title">Ajustar a camisola</div>
            {SLIDERS.map(([key, label, min, max]) => (
              <label key={key} className="inline">
                <span style={{ width: 130 }}>{label}</span>
                {/* repainted when the slider is let go: painting on every step would lag */}
                <input type="range" min={min} max={max} value={fit[key]} style={{ flex: 1 }} onChange={(e) => setFit({ ...fit, [key]: Number(e.target.value) })} onPointerUp={(e) => repaint({ ...fit, [key]: Number(e.currentTarget.value) })} onKeyUp={(e) => repaint({ ...fit, [key]: Number(e.currentTarget.value) })} />
                <span className="muted small" data-notr style={{ width: 40, textAlign: 'right' }}>{fit[key]}</span>
              </label>
            ))}
            <button className="btn small" disabled={busy} onClick={() => repaint(DEFAULT_FIT)}>Repor</button>
          </>
        )}
        {busy && <div className="muted small"><span className="spinner" /></div>}
        {warn && <div className="warn-box">⚠ {warn}</div>}
        <div className="btn-row">
          <button className="btn primary" disabled={!done || busy} onClick={onClose}>Aceitar</button>
          <button className="btn ghost" disabled={busy} onClick={cancel}>Cancelar</button>
        </div>
        </div>
      </div>
    </div>
  )
}
