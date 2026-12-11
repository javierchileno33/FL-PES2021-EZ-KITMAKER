import { useState } from 'react'
import { useApp, rawAssetFromFile } from '../../state'
import type { Asset, KitDesign, Logos } from '../../model/design'
import { uid, defaultDesign } from '../../model/design'
import { generateSet, teamColorsFromPalette } from '../../model/templates'
import { composeKit, frontThumb } from '../../compositor/compose'
import { palette, loadAsset, trim, canvasToDataUrl } from '../../compositor/images'
import { photoKit } from '../../auto'
import type { TabCtx } from './ctx'

const PHOTO_LAYER = 'auto-photo'

interface Result { kit: KitDesign; asset?: Asset; thumb: string; warn?: string }

/** Auto kit maker: a kit from the crest colours, or the shirt from a photo. Name / number settings are kept. */
export function AutoModal({ ctx, onClose }: { ctx: TabCtx; onClose: () => void }): JSX.Element {
  const { kit, project, assets, up, addAsset, notify } = ctx
  const [front, setFront] = useState<Asset>()
  const [back, setBack] = useState<Asset>()
  const [res, setRes] = useState<Result>()
  const [busy, setBusy] = useState(false)

  const keep = (k: KitDesign): KitDesign => ({ ...k, slot: kit.slot, numbers: kit.numbers, config: kit.config, competition: kit.competition })
  const show = async (k: KitDesign, asset?: Asset, warn?: string): Promise<void> => {
    const all = asset ? { ...assets, [asset.id]: asset } : assets
    setRes({ kit: k, asset, warn, thumb: await canvasToDataUrl(frontThumb(await composeKit(k, all, { scale: 0.5 }), 320)) })
  }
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
    await show(keep(made))
  })

  const pick = (set: (a: Asset) => void): Promise<void> => run(async () => {
    const f = await window.kc.pickFiles([{ name: 'Imagens', extensions: ['png', 'jpg', 'jpeg', 'webp'] }])
    if (f[0]) set(await rawAssetFromFile(f[0]))
  })

  const fromPhoto = (): Promise<void> => run(async () => {
    const out = photoKit(await loadAsset(front!), back ? await loadAsset(back) : undefined)
    const asset: Asset = { id: uid(), name: 'foto ' + kit.slot, dataUrl: await canvasToDataUrl(out.tex) }
    const base = defaultDesign(kit.slot, out.main, out.accent)
    // the photo already has the shirt's crest, brand and sponsors: those layers off, the shorts keep theirs
    const off = <T extends { enabled: boolean }>(l: T): T => ({ ...l, enabled: false })
    const logos: Logos = { ...kit.logos, crest: off(kit.logos.crest), brand: off(kit.logos.brand), sponsor: off(kit.logos.sponsor), backSponsor: off(kit.logos.backSponsor), sleeveBadge: off(kit.logos.sleeveBadge), sponsors: [], backSponsors: [], sleeveBadges: [] }
    // no painted cuffs: they would cover the ones in the photo
    const made: KitDesign = { ...keep(base), cuffs: { ...base.cuffs!, style: 'none' }, logos, layers: [{ id: PHOTO_LAYER, name: 'Foto', kind: 'image', fit: 'uv', part: 'torso', assetId: asset.id, visible: true, opacity: 1, color: '#ffffff' }] }
    await show(made, asset, out.sleeves ? undefined : 'Não encontrei as mangas na foto: ficam na cor da camisola')
  })

  const apply = (): void => {
    if (!res) return
    if (res.asset) addAsset(res.asset)
    up(() => res.kit)
    onClose()
  }

  return (
    <div className="modal-bg" onPointerDown={onClose}>
      <div className="modal kitlab-import origin-modal" onPointerDown={(e) => e.stopPropagation()}>
        <div className="modal-head"><b>Criar kit automaticamente</b><div className="grow" /><button className="btn ghost" onClick={onClose}>✕</button></div>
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
        {busy && <div className="muted small"><span className="spinner" /></div>}
        {res?.warn && <div className="warn-box">⚠ {res.warn}</div>}
        {res && <img src={res.thumb} alt="" style={{ width: 240, alignSelf: 'center' }} />}
        <div className="btn-row">
          <button className="btn primary" disabled={!res || busy} onClick={apply}>Usar neste kit</button>
          <button className="btn ghost" onClick={onClose}>Cancelar</button>
        </div>
      </div>
    </div>
  )
}
