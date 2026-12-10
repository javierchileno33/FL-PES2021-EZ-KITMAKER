/**
 * Kits → Templates: the kit templates in rows. First the default templates (Settings → Templates, one per kind of new
 * kit), then one row per brand (brand tags from the library's `Brands` folder) with its saved templates in a
 * horizontal gallery, and the templates without a brand last. Templates can be created, tagged, exported as .kitlab.
 */
import { useEffect, useMemo, useRef, useState } from 'react'
import { create } from 'zustand'
import { useApp, assetFromFile, previewAssetFromFile, type UserTemplate } from '../state'
import type { KitDefaults, PresetType } from '@shared/ipc'
import { defaultDesign, defaultLogos, migrateKit, uid, type KitDesign } from '../model/design'
import { generateSet } from '../model/templates'
import { brandKey, brandLabel, libraryBrands, type Brand } from '../model/brands'
import { brandIdOf, useKitlabUi, type KitlabSource } from '../kitlab'
import { kitPreview3d } from '../previews'
import { askConfirm, askPrompt } from './dialogs'
import { LocalImg, MenuList, Pop } from './common'
import { Icon } from './icons'

// row ids that are not brand keys (those never have '~')
export const PRESET_ROW = '~preset'
export const NO_BRAND = '~none'

/** The saved templates (KitCreatorData/templates), newest first. */
export const useTemplates = create<{ list: UserTemplate[]; loaded: boolean; load(): Promise<void> }>((set) => ({
  list: [], loaded: false,
  load: async () => {
    const l = await window.kc.listUserTemplates().catch(() => [] as string[])
    const list = l.map((j) => { try { return JSON.parse(j) as UserTemplate } catch { return null } }).filter((x): x is UserTemplate => !!x && !!x.kit)
    set({ list: list.sort((a, b) => String(b.date).localeCompare(String(a.date))), loaded: true })
  }
}))

/** The brand row of a template: its tag, else the brand logo it uses when that is a known brand, else none. */
export function templateBrand(t: UserTemplate, known: Set<string>): string {
  if (t.brand !== undefined && t.brand !== '') return t.brand
  const a = t.assets[brandIdOf(t.kit) ?? '']
  const k = a ? brandKey(a.name.replace(/\.[^.]+$/, '')) : ''
  return t.brand === undefined && known.has(k) ? k : NO_BRAND
}

/** Templates grouped by brand row (every brand of the library, even without templates). */
export function useTemplateRows(): { brands: Brand[]; byBrand: Map<string, UserTemplate[]> } {
  const library = useApp((s) => s.library)
  const list = useTemplates((s) => s.list)
  return useMemo(() => {
    const brands = libraryBrands(library)
    const known = new Set(brands.map((b) => b.key))
    const byBrand = new Map<string, UserTemplate[]>()
    for (const t of list) { const k = templateBrand(t, known); byBrand.set(k, [...(byBrand.get(k) ?? []), t]) }
    // tags of brands that are no longer in the folder still get a row
    for (const k of byBrand.keys()) if (k !== NO_BRAND && !known.has(k)) brands.push({ key: k, label: brandLabel(k), logo: '', files: [] })
    return { brands, byBrand }
  }, [library, list])
}

const leaveOk = async (): Promise<boolean> => {
  const s = useApp.getState()
  return !s.project || s.project === s.savedProject || askConfirm(`Há alterações por guardar em ${s.project.teamName}. Continuar sem guardar?`, { ok: 'Continuar sem guardar' })
}

/** 3D front of a kit, drawn when it scrolls into view. */
function Thumb3d({ kit, assets, k }: { kit: KitDesign; assets: UserTemplate['assets']; k: string }): JSX.Element {
  const [src, setSrc] = useState('')
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    let alive = true
    const io = new IntersectionObserver((e) => {
      if (!e[0].isIntersecting) return
      io.disconnect()
      kitPreview3d({ ...kit, slot: 'p1' }, assets, 'torso', k).then((u) => { if (alive) setSrc(u) }).catch(() => { if (alive) setSrc('-') })
    }, { rootMargin: '300px' })
    if (ref.current) io.observe(ref.current)
    return () => { alive = false; io.disconnect() }
  }, [k]) // eslint-disable-line react-hooks/exhaustive-deps
  return <div ref={ref} className="tpl-img">{src && src !== '-' ? <img src={src} alt="" /> : src ? <span className="muted small">—</span> : <span className="spinner" />}</div>
}

/** A new template (in the editor) for this brand: neutral colours, the brand's logo on the shirt. */
export async function newTemplate(brand: Brand | null, name: string): Promise<void> {
  if (!(await leaveOk())) return
  const st = useApp.getState()
  const T = st.settings?.defaults?.templates ?? {}
  const [kit] = generateSet({ c1: '#1f4fb4', c2: '#ffffff', c3: '#111111', slots: ['p1'], logos: defaultLogos(), templates: { home: T.home || 'classic', away: T.away || 'classic', third: T.third || 'modern', gk: T.gk || 'classic' } })
  const assets: UserTemplate['assets'] = {}
  kit.logos.crest = { ...kit.logos.crest, assetId: undefined, enabled: false }
  kit.logos.shortsCrest = { ...kit.logos.shortsCrest, assetId: undefined, enabled: false }
  if (brand?.logo) {
    try {
      const a = await assetFromFile(brand.logo)
      assets[a.id] = a
      kit.logos.brand = { ...kit.logos.brand, assetId: a.id, enabled: true }
      kit.logos.shortsBrand = { ...kit.logos.shortsBrand, assetId: a.id, enabled: true }
    } catch { /* the template is made without the logo */ }
  }
  const id = uid() + Date.now().toString(36)
  const t: UserTemplate = { id, name, date: new Date().toISOString(), kit, assets, brand: brand?.key ?? '' }
  await window.kc.saveUserTemplate(id, JSON.stringify(t))
  await useTemplates.getState().load()
  st.openUserTemplate(t)
}

/** Name and brand of a new template, then the editor. */
export function NewTemplateModal({ brand, onClose }: { brand?: string; onClose: () => void }): JSX.Element {
  const { brands } = useTemplateRows()
  const [key, setKey] = useState(brand ?? '')
  const [q, setQ] = useState('')
  const [name, setName] = useState('')
  const b = brands.find((x) => x.key === key) ?? null
  const shown = brands.filter((x) => !q || x.label.toLowerCase().includes(q.toLowerCase()) || x.key === key)
  const go = async (): Promise<void> => { onClose(); await newTemplate(b, name.trim() || `${b ? b.label + ' ' : ''}Template`) }
  return (
    <div className="modal-bg" onPointerDown={onClose}>
      <div className="modal" style={{ width: 440 }} onPointerDown={(e) => e.stopPropagation()}>
        <div className="modal-head"><b>Criar novo template</b><div className="grow" /><button className="btn ghost" onClick={onClose}>✕</button></div>
        <div className="kitlab-opts pad">
          <div className="set-grid">
            <label>Marca</label>
            <div className="kitlab-team">
              <input placeholder="Procurar marca" value={q} onChange={(e) => setQ(e.target.value)} />
              <select value={key} onChange={(e) => setKey(e.target.value)}>
                <option value="">Sem marca</option>
                {shown.map((x) => <option key={x.key} value={x.key}>{x.label}</option>)}
              </select>
            </div>
            <label>Nome</label>
            <input autoFocus value={name} placeholder={`${b ? b.label + ' ' : ''}Template`} onChange={(e) => setName(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') void go() }} />
          </div>
          <div className="muted small">Abre o editor com um kit novo (com o logo da marca). Desenha-o e carrega em Guardar.</div>
          <div className="set-row"><div className="grow" /><button className="btn" onClick={onClose}>Cancelar</button><button className="btn primary" onClick={go}>Criar</button></div>
        </div>
      </div>
    </div>
  )
}

/** Brand tag of a saved template. */
function BrandModal({ t, onClose }: { t: UserTemplate; onClose: () => void }): JSX.Element {
  const { brands } = useTemplateRows()
  const [key, setKey] = useState(t.brand ?? '')
  const [q, setQ] = useState('')
  const save = async (): Promise<void> => {
    await window.kc.saveUserTemplate(t.id, JSON.stringify({ ...t, brand: key }))
    await useTemplates.getState().load()
    onClose()
  }
  return (
    <div className="modal-bg" onPointerDown={onClose}>
      <div className="modal" style={{ width: 400 }} onPointerDown={(e) => e.stopPropagation()}>
        <div className="modal-head"><b>Marca do template</b><span className="muted small"> · {t.name}</span><div className="grow" /><button className="btn ghost" onClick={onClose}>✕</button></div>
        <div className="kitlab-opts pad">
          <div className="kitlab-team">
            <input placeholder="Procurar marca" value={q} onChange={(e) => setQ(e.target.value)} />
            <select value={key} onChange={(e) => setKey(e.target.value)}>
              <option value="">Sem marca</option>
              {brands.filter((x) => !q || x.label.toLowerCase().includes(q.toLowerCase()) || x.key === key).map((x) => <option key={x.key} value={x.key}>{x.label}</option>)}
            </select>
          </div>
          <div className="set-row"><div className="grow" /><button className="btn" onClick={onClose}>Cancelar</button><button className="btn primary" onClick={save}>Guardar</button></div>
        </div>
      </div>
    </div>
  )
}

const tplSource = (name: string, list: UserTemplate[], known: Set<string>): KitlabSource => ({
  kind: 'templates', name, team: name,
  items: list.map((t) => ({ key: t.id, label: t.name, kit: t.kit, brand: (() => { const b = templateBrand(t, known); return b === NO_BRAND ? '' : b })() })),
  assets: Object.assign({}, ...list.map((t) => t.assets))
})

const PRESETS: [PresetType, string, string][] = [['home', 'Principal', 'p1'], ['away', 'Alternativo', 'p2'], ['third', 'Terceiro', 'p3'], ['fourth', 'Quarto', 'p4'], ['gk', 'Guarda-redes', 'g1']]

/** The default templates of Settings → Templates (own design, or the automatic one). */
function PresetRow(): JSX.Element {
  const settings = useApp((s) => s.settings)
  const openPresetEditor = useApp((s) => s.openPresetEditor)
  const def = settings?.defaults ?? {}
  const setDef = async (patch: Partial<KitDefaults>): Promise<void> => { useApp.setState({ settings: await window.kc.saveSettings({ defaults: { ...def, ...patch } }) }) }
  const kits = useMemo(() => {
    const T = def.templates ?? {}
    return PRESETS.map(([type, , slot]) => {
      const [gen] = generateSet({ c1: '#1f4fb4', c2: '#ffffff', c3: '#111111', slots: [slot], logos: defaultLogos(), templates: { home: T.home || 'classic', away: T.away || 'classic', third: T.third || 'modern', gk: T.gk || 'classic' } }, () => 0.5)
      const own = def.presets?.[type] ?? (type === 'fourth' ? def.presets?.third : undefined) ?? def.preset
      let kit = gen
      if (own) { try { kit = migrateKit({ ...gen, ...(JSON.parse(own) as Partial<KitDesign>), slot } as KitDesign) } catch { /* the automatic one */ } }
      return { type, kit, own: !!def.presets?.[type], key: 'preset:' + type + ':' + (own ?? '').length + ':' + JSON.stringify(T) }
    })
  }, [settings]) // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="tpl-row" data-row={PRESET_ROW}>
      <div className="tpl-row-head">
        <div className="tpl-row-logo"><Icon name="image" size={22} /></div>
        <b>Templates Predefinidos</b><span className="muted small">O kit com que cada equipamento novo começa</span>
        <div className="grow" />
        <label className="small muted">Justa ao corpo</label>
        <select value={def.tight === undefined ? '' : def.tight ? '1' : '0'} onChange={(e) => void setDef({ tight: e.target.value === '' ? undefined : e.target.value === '1' })}><option value="">Do template</option><option value="1">Sim</option><option value="0">Não</option></select>
        <label className="small muted">Número no peito</label>
        <select value={def.chestNumber ?? 'auto'} onChange={(e) => void setDef({ chestNumber: e.target.value as KitDefaults['chestNumber'] })}><option value="auto">Só nas seleções</option><option value="always">Sempre</option><option value="never">Nunca</option></select>
      </div>
      <div className="tpl-strip">
        {kits.map(({ type, kit, own, key }) => (
          <div key={type} className="tpl-card">
            <Thumb3d kit={kit} assets={{}} k={key} />
            <b>{PRESETS.find((p) => p[0] === type)![1]}</b>
            <span className="muted small">{own ? 'Template próprio ✓' : 'Automático'}</span>
            <div className="btn-row"><button className="btn small" title="Abre o editor com este kit: desenha-o e carrega em Guardar" onClick={async () => { if (await leaveOk()) openPresetEditor(type) }}>{own ? 'Editar no editor' : 'Criar no editor'}</button></div>
          </div>
        ))}
      </div>
    </div>
  )
}

function TemplateCard({ t, onBrand }: { t: UserTemplate; onBrand: (t: UserTemplate) => void }): JSX.Element {
  const { openUserTemplate, notify } = useApp()
  const load = useTemplates((s) => s.load)
  const known = new Set(libraryBrands(useApp.getState().library).map((b) => b.key))
  return (
    <div className="tpl-card">
      <Thumb3d kit={t.kit} assets={t.assets} k={'libtpl:' + t.id + t.date} />
      <b title={t.name}>{t.name}</b>
      <span className="muted small">{new Date(t.date).toLocaleDateString()}</span>
      <div className="btn-row">
        <button className="btn small" title="Abre o template no editor" onClick={async () => { if (await leaveOk()) openUserTemplate(t) }}>Editar</button>
        <Pop iconOnly icon="dotsH" title="Mais ações" align="right">
          {(close) => (
            <MenuList close={close} items={[
              { label: 'Renomear…', icon: 'swap', onClick: async () => {
                const name = await askPrompt('Nome do template', t.name)
                if (!name || name === t.name) return
                await window.kc.saveUserTemplate(t.id, JSON.stringify({ ...t, name }))
                await load()
              } },
              { label: 'Marca…', icon: 'image', onClick: () => onBrand(t) },
              { label: 'Exportar .kitlab', icon: 'upload', onClick: () => useKitlabUi.setState({ exp: { source: tplSource(t.name, [t], known), keys: [t.id] } }) },
              'sep',
              { label: 'Apagar…', icon: 'trash', danger: true, onClick: async () => {
                if (!(await askConfirm(`Apagar o template "${t.name}"? Não pode ser desfeito.`, { ok: 'Apagar', danger: true }))) return
                try { await window.kc.deleteUserTemplate(t.id); await load() } catch (e) { notify('err', String(e)) }
              } }
            ]} />
          )}
        </Pop>
      </div>
    </div>
  )
}

/** 3D preview of a PNG kit texture. */
function ImgThumb({ path }: { path: string }): JSX.Element {
  const [src, setSrc] = useState('')
  useEffect(() => {
    let alive = true
    ;(async () => {
      const a = await previewAssetFromFile(path, 1024)
      const k = defaultDesign('p1')
      const u = await kitPreview3d({ ...k, layers: [], base: { kind: 'image', imageAssetId: a.id, recolor: [] }, logos: { ...k.logos, crest: { ...k.logos.crest, enabled: false }, brand: { ...k.logos.brand, enabled: false } } }, { [a.id]: a }, 'torso', 'libimg:' + path)
      if (alive) setSrc(u)
    })().catch(() => undefined)
    return () => { alive = false }
  }, [path])
  return <div className="tpl-img">{src ? <img src={src} alt="" /> : <span className="spinner" />}</div>
}

/** Full kit textures (PNG) in KitCreatorData/templates, one row per sub-folder. */
function PngRows({ q }: { q: string }): JSX.Element {
  const [imgs, setImgs] = useState<{ path: string; name: string; category: string }[]>([])
  const load = (): void => { window.kc.listTemplateImages().then(setImgs).catch(() => setImgs([])) }
  useEffect(load, [])
  const shown = imgs.filter((t) => !q || t.name.toLowerCase().includes(q.toLowerCase()))
  const cats = [...new Set(shown.map((t) => t.category))].sort((a, b) => a.localeCompare(b, 'pt'))
  const head = (cat: string, n: number): JSX.Element => (
    <div className="tpl-row-head">
      <div className="tpl-row-logo"><Icon name="image" size={22} /></div>
      <b>{cat ? 'Texturas PNG · ' + cat : 'Texturas PNG'}</b><span className="muted small">{n} textura(s)</span>
      <div className="grow" />
      <button className="btn small ghost" title="Põe aqui texturas PNG de 2048×2048 no layout do kit (sub-pastas = categorias)" onClick={async () => window.kc.openPath(await window.kc.templateDirPath())}><Icon name="folder" size={13} /> Abrir pasta</button>
      <button className="btn small ghost" title="Voltar a ler a pasta" aria-label="Atualizar" onClick={load}><Icon name="refresh" size={13} /></button>
    </div>
  )
  if (!cats.length) return q ? <></> : (
    <div className="tpl-row">{head('', 0)}<div className="muted small pad">Põe texturas PNG (2048×2048, layout do kit) na pasta KitCreatorData\templates. No editor usas uma em Geral → Origem → Copiar de outro kit da app → Templates.</div></div>
  )
  return (
    <>
      {cats.map((c) => {
        const list = shown.filter((t) => t.category === c)
        return (
          <div key={'png:' + c} className="tpl-row" data-row={'~png:' + c}>
            {head(c, list.length)}
            <div className="tpl-strip">
              {list.map((t) => (
                <div key={t.path} className="tpl-card">
                  <ImgThumb path={t.path} />
                  <b title={t.path}>{t.name}</b>
                  <span className="muted small">Textura PNG</span>
                </div>
              ))}
            </div>
          </div>
        )
      })}
    </>
  )
}

/** The Templates page (`row`: '' = every row, else only that one). */
export function TemplatesView({ row }: { row: string }): JSX.Element {
  const { loaded, load } = useTemplates()
  useEffect(() => { void load() }, [load])
  const { brands, byBrand } = useTemplateRows()
  const known = useMemo(() => new Set(brands.map((b) => b.key)), [brands])
  const [q, setQ] = useState('')
  const [empty, setEmpty] = useState(false) // brands without templates too
  const [creating, setCreating] = useState<string | null>(null)
  const [tagging, setTagging] = useState<UserTemplate | null>(null)
  const match = (t: UserTemplate): boolean => !q || t.name.toLowerCase().includes(q.toLowerCase())
  const rows = [...brands.map((b) => ({ b, list: (byBrand.get(b.key) ?? []).filter(match) })), { b: { key: NO_BRAND, label: 'Sem marca', logo: '', files: [] } as Brand, list: (byBrand.get(NO_BRAND) ?? []).filter(match) }]
    .filter(({ b, list }) => (row ? b.key === row : list.length > 0 || (empty && b.key !== NO_BRAND && !q) || (q && b.label.toLowerCase().includes(q.toLowerCase()))))
  const all = [...byBrand.values()].flat()
  const exportRow = (label: string, list: UserTemplate[]): void => useKitlabUi.setState({ exp: { source: tplSource(label, list, known), keys: [] } })
  return (
    <div className="tpl-page">
      <div className="toolbar">
        <input className="search" placeholder="Pesquisar template ou marca…" value={q} onChange={(e) => setQ(e.target.value)} />
        {!row && <label className="check small"><input type="checkbox" checked={empty} onChange={(e) => setEmpty(e.target.checked)} /> Mostrar marcas sem templates</label>}
        <div className="grow" />
        <button className="btn ghost" disabled={!all.length} title="Escolhe templates de todas as marcas e grava-os num só ficheiro .kitlab" onClick={() => exportRow('Templates', all)}><Icon name="upload" size={14} /> Exportar .kitlab…</button>
        <button className="btn primary" onClick={() => setCreating(row && row !== PRESET_ROW && row !== NO_BRAND ? row : '')}><Icon name="plus" size={14} /> Criar novo template</button>
        <button className="btn ghost" title="Recarregar templates" aria-label="Atualizar" onClick={() => void load()}><Icon name="refresh" size={15} /></button>
      </div>
      <div className="tpl-rows">
        {(!row || row === PRESET_ROW) && !q && <PresetRow />}
        {row !== PRESET_ROW && rows.map(({ b, list }) => (
          <div key={b.key} className="tpl-row" data-row={b.key}>
            <div className="tpl-row-head">
              <div className="tpl-row-logo">{b.logo ? <LocalImg path={b.logo} /> : <Icon name="image" size={22} />}</div>
              <b>{b.label}</b><span className="muted small">{list.length} template(s)</span>
              <div className="grow" />
              {list.length > 0 && <button className="btn small ghost" title="Escolhe templates desta marca e grava-os num só ficheiro .kitlab" onClick={() => exportRow(b.key === NO_BRAND ? 'Templates' : b.label, list)}><Icon name="upload" size={13} /> Exportar .kitlab…</button>}
              <button className="btn small" onClick={() => setCreating(b.key === NO_BRAND ? '' : b.key)}><Icon name="plus" size={13} /> Criar novo template</button>
            </div>
            <div className="tpl-strip">
              {list.map((t) => <TemplateCard key={t.id} t={t} onBrand={setTagging} />)}
              {!list.length && <div className="muted small pad">Ainda não há templates desta marca.</div>}
            </div>
          </div>
        ))}
        {!row && <PngRows q={q} />}
        {loaded && row !== PRESET_ROW && !rows.length && <div className="muted pad">{q ? `Nenhum resultado para "${q}".` : 'Ainda não há templates guardados. No editor: Origem → Templates → Guardar como template, ou cria um aqui.'}</div>}
      </div>
      {creating !== null && <NewTemplateModal brand={creating} onClose={() => setCreating(null)} />}
      {tagging && <BrandModal t={tagging} onClose={() => setTagging(null)} />}
    </div>
  )
}
