import { Pop, MenuList, type MenuItem } from './common'
import { Icon } from './icons'
import { askConfirm } from './dialogs'
import { useEffect, useMemo, useRef, useState } from 'react'
import type { TeamInfo } from '@shared/types'
import { useApp } from '../state'
import { rgbaToCanvas, canvasToDataUrl } from '../compositor/images'
import { frontThumb } from '../compositor/compose'
import { Snapshots } from './Snapshots'
import { exportKitserverTeams } from '../state'
import { SLOT_LABEL, migrateProject, type TeamProject } from '../model/design'
import { Recent } from './Recent'
import { Flag } from './Flag'
import { pickKitlab, teamSource, useKitlabUi } from '../kitlab'
import { NewTemplateModal, TemplatesView, useTemplateRows, useTemplates } from './Templates'

const thumbCache = new Map<string, string>()
const emblemCache = new Map<number | string, string | null>()

function useVisible(ref: React.RefObject<HTMLElement>): boolean {
  const [v, setV] = useState(false)
  useEffect(() => {
    if (!ref.current) return
    const io = new IntersectionObserver((e) => { if (e[0].isIntersecting) { setV(true); io.disconnect() } }, { rootMargin: '200px' })
    io.observe(ref.current)
    return () => io.disconnect()
  }, [ref])
  return v
}

/** Kit order on the cards: players first (p1, p2, …), then goalkeepers. */
export const slotRank = (s: string): number => { const m = s.match(/^([a-z]+)(\d+)/i); if (!m) return 999; return (m[1].toLowerCase() === 'p' ? 0 : 100) + Number(m[2]) }

/** Mouse wheel over a kit row scrolls it sideways (only when it overflows, otherwise the page scrolls). */
const wheelX = (el: HTMLDivElement | null): void => {
  if (!el || (el as HTMLElement & { _wx?: boolean })._wx) return
  ;(el as HTMLElement & { _wx?: boolean })._wx = true
  el.addEventListener('wheel', (e) => {
    if (el.scrollWidth <= el.clientWidth + 1 || Math.abs(e.deltaY) < Math.abs(e.deltaX)) return
    const max = el.scrollWidth - el.clientWidth
    if ((e.deltaY < 0 && el.scrollLeft <= 0) || (e.deltaY > 0 && el.scrollLeft >= max - 1)) return
    el.scrollLeft += e.deltaY
    e.preventDefault()
  }, { passive: false })
}

function KitThumb({ team, slot }: { team: TeamInfo; slot: string }): JSX.Element {
  const key = `${team.id}:${slot}`
  const [src, setSrc] = useState(thumbCache.get(key) ?? '')
  const ref = useRef<HTMLDivElement>(null)
  const vis = useVisible(ref)
  useEffect(() => {
    if (!vis || src) return
    let alive = true
    window.kc.readKitTexture(team.id, slot, 'kit', 3).then(async (img) => {
      if (!img || !alive) return
      const b = await frontThumb(rgbaToCanvas(img), 96).convertToBlob()
      const u = URL.createObjectURL(b)
      thumbCache.set(key, u)
      if (alive) setSrc(u)
    }).catch(() => undefined)
    return () => { alive = false }
  }, [vis, src, team.id, slot, key])
  return <div ref={ref} className="kit-thumb" title={slot}>{src ? <img src={src} alt={slot} /> : <span className="muted">{slot}</span>}</div>
}

/** Drops the cached crest of a team (after the Competitions tab changed it). */
export function forgetEmblem(id: number): void { emblemCache.delete(id) }

/** Crest of a team; a referee set shows the badge of its competition instead (`badge` = competition code), or nothing when the game has none. */
export function Emblem({ id, size = 40, badge }: { id: number; size?: number; badge?: string }): JSX.Element | null {
  const key = badge ? 'b:' + badge : id
  const [src, setSrc] = useState(emblemCache.get(key) ?? '')
  const ref = useRef<HTMLDivElement>(null)
  const vis = useVisible(ref)
  useEffect(() => {
    if (!vis || emblemCache.has(key)) return
    const load = badge
      ? window.kc.readCompBadge(badge).then(async (img) => (img ? await canvasToDataUrl(rgbaToCanvas(img)) : null))
      : window.kc.readEmblem(id).then((b) => (b ? URL.createObjectURL(new Blob([b], { type: 'image/png' })) : null))
    load.then((u) => { emblemCache.set(key, u); setSrc(u ?? '') }).catch(() => undefined)
  }, [vis, key])
  if (badge && emblemCache.get(key) === null) return null
  return <div ref={ref} className="emblem" style={{ width: size, height: size }}>{src && <img src={src} alt="" />}</div>
}

/** Referee kit sets (ids from 990001) are listed apart, at the end of the sidebar. */
const REFEREES = 'Árbitros'
const isPlayable = (t: TeamInfo): boolean => t.country !== REFEREES
const CONTINENTS = ['Europa', 'África', 'América do Norte e Central', 'América do Sul', 'Ásia e Oceânia', 'Outros']
const contRank = (l: string): number => { const i = CONTINENTS.indexOf(l); return i < 0 ? 99 : i }

export function Teams(): JSX.Element {
  const { teams, openTeam, openDraft, drafts, exportTeams, refreshDrafts, bulkSelection, toggleBulk, setBulk, setView, notify, refreshTeams, progress, closedDrafts, setDraftClosed } = useApp()
  const closed = new Map(drafts.filter((d) => closedDrafts[d.teamId] === d.savedAt).map((d) => [d.teamId, d]))
  const openOnes = drafts.filter((d) => !closed.has(d.teamId))
  const draftOf = new Map(openOnes.map((d) => [d.teamId, d]))
  const pendingIds = openOnes.filter((d) => !d.exportedAt || d.savedAt > d.exportedAt).map((d) => d.teamId)
  const isPending = (id: number): boolean => pendingIds.includes(id)
  // changes of the Competitions tab still only in the app; they can go into the game with the teams
  const [compPending, setCompPending] = useState(false)
  const [withComps, setWithComps] = useState(true)
  const comps = compPending && withComps
  useEffect(() => { window.kc.compPending().then(setCompPending).catch(() => undefined) }, [])
  const importAll = async (): Promise<void> => {
    const what = [pendingIds.length ? `${pendingIds.length} equipa(s) com alterações` : '', comps ? 'as competições' : ''].filter(Boolean).join(' e ')
    if (!await askConfirm(`Importar ${what} para o jogo? Os originais podem ser repostos em "Versões".`, { ok: 'Importar' })) return
    try {
      if (comps) { await window.kc.compApply(); setCompPending(false); await refreshTeams(); if (!pendingIds.length) notify('ok', 'Competições importadas para o jogo') }
      if (pendingIds.length) await exportTeams(pendingIds)
    } catch (e) { notify('err', String((e as Error)?.message ?? e)) }
  }
  // filters live in the app store so they survive switching to the editor and back
  const f = useApp((st) => st.teamsFilter)
  // any other choice in the sidebar closes the Templates page
  const setF = (patch: Partial<typeof f>): void => useApp.setState((st) => ({ teamsFilter: { ...st.teamsFilter, tpl: 'tpl' in patch ? patch.tpl : patch.recent !== undefined || patch.league !== undefined || patch.country !== undefined ? null : st.teamsFilter.tpl, ...patch } }))
  const tpl = f.tpl ?? null
  const tplRows = useTemplateRows()
  const loadTpls = useTemplates((s) => s.load)
  useEffect(() => { void loadTpls() }, [loadTpls])
  const [newTpl, setNewTpl] = useState(false)
  const { league, country, q } = f
  const kitsF = f.kits ?? 'all'
  const open_ = f.open
  const showRecent = (f.recent ?? true) && tpl === null // home page: Kits Recentes (fixed at the top of the sidebar)
  const setLeague = (league: string): void => setF({ league, recent: false })
  const setCountry = (country: string): void => setF({ country, recent: false })
  const setOpen = (open: Record<string, boolean>): void => setF({ open })
  const setQ = (q: string): void => setF({ q })
  const [gridW, setGridW] = useState(() => { try { return Number(localStorage.getItem('kc.teamGrid')) || 330 } catch { return 330 } })
  const [snapTeam, setSnapTeam] = useState<TeamInfo | null>(null)
  /** countries (A→Z, "Internacional" and "Outras equipas" last; the referee sets have their own section) → leagues ordered by division (1ª first), the continents of the last two in a fixed order */
  const countries = useMemo(() => {
    const m = new Map<string, Map<string, { n: number; tier: number }>>()
    for (const t of teams.filter(isPlayable)) {
      const c = m.get(t.country) ?? new Map<string, { n: number; tier: number }>()
      const l = c.get(t.league) ?? { n: 0, tier: t.tier ?? 99 }
      l.n++
      c.set(t.league, l)
      m.set(t.country, c)
    }
    const last = (c: string): number => (c === 'Internacional' ? 1 : c === 'Outras equipas' ? 2 : 0)
    return [...m]
      .sort((a, b) => last(a[0]) - last(b[0]) || a[0].localeCompare(b[0], 'pt'))
      .map(([c, ls]) => ({
        country: c,
        total: [...ls.values()].reduce((s, x) => s + x.n, 0),
        leagues: [...ls].sort((a, b) => a[1].tier - b[1].tier || contRank(a[0]) - contRank(b[0]) || a[0].localeCompare(b[0], 'pt')).map(([l, x]) => ({ league: l, n: x.n, tier: x.tier }))
      }))
  }, [teams])
  const filtered = useMemo(() => teams.filter((t) =>
    (t.country === REFEREES) === (country === REFEREES) && (!country || t.country === country) && (!league || t.league === league) && (kitsF === 'all' || (kitsF === 'with' ? t.slots.length > 0 : t.slots.length === 0)) &&
    (!q || t.name.toLowerCase().includes(q.toLowerCase()) || String(t.id) === q)
  ).sort((a, b) => (a.tier ?? 99) - (b.tier ?? 99) || a.league.localeCompare(b.league, 'pt') || a.name.localeCompare(b.name, 'pt')), [teams, country, league, q, kitsF])
  const list = useMemo(() => filtered.slice(0, 400), [filtered])
  const refCount = teams.filter((t) => !isPlayable(t)).length
  const sel = new Set(bulkSelection)

  const leaveOk = async (): Promise<boolean> => {
    const s = useApp.getState()
    return !s.project || s.project === s.savedProject || askConfirm(`Há alterações por guardar em ${s.project.teamName}. Continuar sem guardar?`, { ok: 'Continuar sem guardar' })
  }
  /** .kitlab of the team's saved kits (the work in progress of the team): the dialog picks which */
  const exportKitlabOf = async (t: TeamInfo): Promise<void> => {
    try {
      const j = await window.kc.loadDraft(t.id)
      if (j) useKitlabUi.setState({ exp: { source: teamSource(migrateProject(JSON.parse(j) as TeamProject)), keys: [] } })
    } catch (e) { notify('err', String((e as Error).message ?? e)) }
  }
  const open = async (t: TeamInfo, fromGame: boolean): Promise<void> => {
    if (!(await leaveOk())) return
    try { await openTeam(t, { fromGame }) } catch (e) { notify('err', String((e as Error).message ?? e)) }
  }

  const renderCard = (t: TeamInfo, i: number): JSX.Element => (
            <div key={t.id} className={'team-card' + (sel.has(t.id) ? ' selected' : '') + (i < 12 ? ' pv-in' : '')} style={i < 12 ? { animationDelay: i * 30 + 'ms' } : undefined}>
              <div className="team-top">
                <input type="checkbox" checked={sel.has(t.id)} onChange={() => toggleBulk(t.id)} />
                <Emblem id={t.id} badge={t.country === REFEREES ? t.abbr : undefined} />
                <div className="team-name">
                  <b>{t.name}</b>
                  <span className="muted">#{t.id} · {t.league}{t.managedByUs ? ' · ✓ no jogo (KitCreator)' : ''}</span>
                  {isPending(t.id) && <span className="pending">● alterações por importar</span>}
                </div>
              </div>
              <div className="kits-row" ref={wheelX}>
                {draftOf.has(t.id)
                  ? Object.entries(draftOf.get(t.id)!.thumbs).sort((a, b) => slotRank(a[0]) - slotRank(b[0])).map(([slot, src]) => <div key={slot} className="kit-thumb draft" title={slot + ' (editado)'}><img src={src} alt={slot} /></div>)
                  : [...t.slots].sort((a, b) => slotRank(a.slot) - slotRank(b.slot)).map((s) => <KitThumb key={s.slot} team={t} slot={s.slot} />)}
                {!draftOf.has(t.id) && !t.slots.length && <span className="muted small">Sem kits no jogo</span>}
              </div>
              <div className="team-actions">
                {draftOf.has(t.id) ? (
                  <>
                    <button className="btn small primary" onClick={async () => { if (await leaveOk()) openDraft(t.id) }}>Continuar edição</button>
                    <button className="btn small danger-fill" title="Fecha este projeto sem apagar os kits" onClick={() => setDraftClosed(draftOf.get(t.id)!, true)}>Não continuar edição</button>
                    {isPending(t.id) && <button className="btn small" title="Escreve esta equipa no jogo" disabled={!!progress} onClick={() => exportTeams([t.id])}>Importar para o jogo</button>}
                  </>
                ) : (
                  <>
                    {closed.has(t.id) && <button className="btn small ghost" title="Volta a mostrar o projeto fechado, tal como ficou" onClick={() => setDraftClosed(closed.get(t.id)!, false)}>Reabrir projeto</button>}
                    {t.managedByUs && <button className="btn small primary" title="Reabre o projeto editável da versão que está no jogo" onClick={async () => {
                      if (!(await leaveOk())) return
                      const snap = (await window.kc.listSnapshots(t.id)).find((x) => x.active && !x.fixed)
                      const j = snap && await window.kc.loadSnapshotProject(t.id, snap.id)
                      if (!j) return notify('err', 'Esta versão não tem projeto editável')
                      { const pj = JSON.parse(j); useApp.getState().loadProject(pj, pj) }
                      setView('editor')
                    }}>Editar versão do jogo</button>}
                    {/* EZ KITMAKER: a team with kits in the game opens its real kit (sponsors, logos, design) by default;
                        "Criar kits" makes a new plain set in its colours and, once saved, replaces the real one in the game */}
                    <button className={'btn small' + (!t.managedByUs && t.slots.length ? ' primary' : '')} disabled={!t.slots.length} onClick={() => open(t, true)}>Editar kit do jogo</button>
                    <button className={'btn small' + (t.managedByUs || t.slots.length ? '' : ' primary')} title="Kits novos e lisos nas cores da equipa (ao guardar, substituem os do jogo)" onClick={() => open(t, false)}>Criar kits</button>
                  </>
                )}
                <div className="grow" />
                <Pop iconOnly icon="dotsH" title="Mais ações" align="right">
                  {(close) => (
                    <MenuList close={close} items={[
                      ...(draftOf.has(t.id) ? [
                        { label: 'Exportar para o Sider', icon: 'folder', disabled: !!progress, title: 'Guarda os kits desta equipa numa pasta, no formato kitserver', onClick: () => exportKitserverTeams([t.id]) },
                        { label: 'Exportar .kitlab', icon: 'upload', title: 'Grava os kits guardados desta equipa que escolheres num só ficheiro .kitlab (com emblema, marca e imagens) para partilhar', onClick: () => exportKitlabOf(t) }
                      ] as MenuItem[] : []),
                      { label: 'Importar .kitlab', icon: 'download', title: 'Abre um ficheiro .kitlab e põe os kits numa versão nova desta equipa', onClick: () => pickKitlab(t.id) },
                      { label: 'Versões…', icon: 'history', onClick: () => setSnapTeam(t) },
                      ...(draftOf.has(t.id) ? ['sep', { label: 'Recomeçar…', icon: 'trash', danger: true, title: 'Apaga o rascunho guardado (não mexe no jogo nem nas versões exportadas)', onClick: async () => {
                        if (!(await askConfirm(`Apagar o trabalho guardado de ${t.name}? O que já estiver exportado no jogo não muda.`, { ok: 'Apagar', danger: true }))) return
                        await window.kc.deleteDraft(t.id); await refreshDrafts()
                      } }] as MenuItem[] : [])
                    ]} />
                  )}
                </Pop>
              </div>
            </div>
  )
  // referee sets: an accordion per category (the two international ones first, then one per country), in the order of the catalogue
  const [refOpen, setRefOpen] = useState<Record<string, boolean>>({})
  const refGroups = (() => {
    const order: string[] = []
    const by = new Map<string, TeamInfo[]>()
    for (const t of list) { if (!by.has(t.league)) { by.set(t.league, []); order.push(t.league) } by.get(t.league)!.push(t) }
    const rank = (g: string): number => (g.startsWith('Competições internacionais (seleções)') ? 0 : g.startsWith('Competições internacionais') ? 1 : 2)
    order.sort((a, b) => rank(a) - rank(b) || a.localeCompare(b, 'pt'))
    return order.map((g) => {
      const open = q ? true : refOpen[g] ?? false
      return (
        <div key={g} className="ref-group" style={{ gridColumn: '1 / -1' }}>
          <button className="ref-group-head" aria-expanded={open} onClick={() => setRefOpen({ ...refOpen, [g]: !open })}><Flag name={g} /><b>{g}</b><span className="chev">{open ? '▾' : '▸'}</span><span className="muted">{by.get(g)!.length}</span></button>
          {open && <div className="team-grid" style={{ gridTemplateColumns: `repeat(auto-fill, minmax(${gridW}px, 1fr))`, ['--thumb' as string]: `${Math.round(64 * gridW / 330)}px` }}>{by.get(g)!.map(renderCard)}</div>}
        </div>
      )
    })
  })()

  return (
    <div className="teams">
      <aside className="leagues">
        <div className="leagues-fixed">
          <button className={'league' + (showRecent ? ' active' : '')} onClick={() => setF({ recent: true })}><b className="grow">Kits recentes</b></button>
          <button className={'league' + (tpl !== null ? ' active' : '')} onClick={() => setF({ tpl: '' })}><b className="grow">Templates</b><span>{[...tplRows.byBrand.values()].reduce((n, l) => n + l.length, 0)}</span></button>
        </div>
        <div className="leagues-head">Países e ligas</div>
        <button className={'league' + (!showRecent && tpl === null && !league && !country ? ' active' : '')} onClick={() => { setF({ league: '', country: '', recent: false }) }}>Todas <span>{teams.filter(isPlayable).length}</span></button>
        {countries.map((c) => {
          const isOpen = open_[c.country] ?? c.country === country
          const single = c.leagues.length === 1
          return (
            <div key={c.country} className="country">
              <button
                className={'league country-head' + (!showRecent && tpl === null && country === c.country && !league ? ' active' : '')}
                onClick={() => { setCountry(c.country); setLeague(''); if (!single) setOpen({ ...open_, [c.country]: !isOpen }) }}
              >
                <Flag name={c.country} /><b>{c.country}</b>{!single && <span className="chev">{isOpen ? '▾' : '▸'}</span>}<span className="grow" /><span>{c.total}</span>
              </button>
              {!single && isOpen && c.leagues.map((l) => (
                <button key={l.league} className={'league sub' + (tpl === null && league === l.league ? ' active' : '')} onClick={() => { setCountry(c.country); setLeague(l.league) }}>
                  {l.tier < 99 && <span className="tier">{l.tier}ª</span>}<span className="grow">{l.league}</span><span>{l.n}</span>
                </button>
              ))}
            </div>
          )
        })}
        {refCount > 0 && (
          <>
            <div className="leagues-head" style={{ marginTop: 10, paddingTop: 12, borderTop: '1px solid var(--line2)' }}>Árbitros</div>
            <button className={'league' + (!showRecent && tpl === null && country === REFEREES ? ' active' : '')} onClick={() => { setCountry(REFEREES); setLeague('') }}><b className="grow">Kits de árbitro</b><span>{refCount}</span></button>
          </>
        )}
      </aside>
      {tpl !== null ? <section className="team-list"><TemplatesView row={tpl} /></section> : showRecent ? <section className="team-list"><Recent /></section> : <section className="team-list">
        <div className="toolbar">
          <input className="search" placeholder="Pesquisar equipa ou ID…" value={q} onChange={(e) => setQ(e.target.value)} />
          <select value={kitsF} onChange={(e) => setF({ kits: e.target.value as 'all' | 'with' | 'without' })}><option value="all">Todas as equipas</option><option value="with">Só com kits</option><option value="without">Sem kits</option></select>
          <label className="fh-size" title="Tamanho dos cartões"><Icon name="image" size={14} /><input type="range" aria-label="Tamanho dos cartões" min={240} max={640} value={gridW} onChange={(e) => { const v = Number(e.target.value); setGridW(v); try { localStorage.setItem('kc.teamGrid', String(v)) } catch { /* ignore */ } }} /></label>
          <div className="grow" />
          <button className="btn ghost" title="Cria um template de kit (com a marca que escolheres) e abre-o no editor" onClick={() => setNewTpl(true)}><Icon name="plus" size={14} /> Criar novo template</button>
          {list.length > 0 && <button className="btn ghost" onClick={() => setBulk([...new Set([...bulkSelection, ...list.map((t) => t.id)])])}>Selecionar todas ({list.length})</button>}
          <button className="btn ghost" title="Recarregar equipas e rascunhos" aria-label="Atualizar" onClick={() => { refreshTeams(); refreshDrafts() }}><Icon name="refresh" size={15} /></button>
        </div>
        <div className="team-grid" style={{ gridTemplateColumns: `repeat(auto-fill, minmax(${gridW}px, 1fr))`, ['--thumb' as string]: `${Math.round(64 * gridW / 330)}px` }}>
          {country === REFEREES ? refGroups : list.map(renderCard)}
          {!list.length && (
            <div className="pv-empty team-empty">
              <div className="muted">Nenhuma equipa corresponde aos filtros.</div>
              <button className="btn small" onClick={() => { setQ(''); setF({ kits: 'all', league: '', country: '', recent: false }) }}>Limpar filtros</button>
            </div>
          )}
          {filtered.length > list.length && <div className="muted small team-more">{`A mostrar ${list.length} de ${filtered.length} equipas — refina a pesquisa.`}</div>}
        </div>
        {(bulkSelection.length > 0 || pendingIds.length > 0 || compPending) && (
          <div className="sel-wrap">
            <div className="sel-bar">
              <b>{bulkSelection.length > 0 ? `${bulkSelection.length} selecionada(s)` : pendingIds.length || !compPending ? `${pendingIds.length} equipa(s) com alterações por importar` : 'Competições com alterações por importar'}</b>
              {bulkSelection.length > 0 && <button className="btn small ghost" onClick={() => setBulk([])}>Limpar seleção</button>}
              <div className="grow" />
              {compPending && <label className="small" title="Importa também as alterações do separador Competições (logos, badges, bolas, estádios, scoreboards, equipas e pacotes importados)"><input type="checkbox" checked={withComps} onChange={(e) => setWithComps(e.target.checked)} /> Incluir competições</label>}
              <button className={'btn' + (bulkSelection.length ? '' : ' primary')} disabled={(!pendingIds.length && !comps) || !!progress} title="Escreve no jogo todas as equipas com alterações guardadas" onClick={() => void importAll()}><Icon name="upload" size={14} /> Importar para o jogo{pendingIds.length || !comps ? ` (${pendingIds.length})` : ''}</button>
              {bulkSelection.length > 0 && <button className="btn" disabled={!!progress} title="Guarda os kits das equipas selecionadas numa pasta (uma pasta por clube), no formato do Sider kit-server" onClick={() => exportKitserverTeams(bulkSelection)}>Exportar para o Sider ({bulkSelection.length})</button>}
              {bulkSelection.length > 0 && <button className="btn primary" onClick={() => setView('bulk')}>Gerar em massa ({bulkSelection.length}) →</button>}
            </div>
          </div>
        )}
      </section>}
      {newTpl && <NewTemplateModal onClose={() => setNewTpl(false)} />}
      {snapTeam && <Snapshots team={snapTeam} onClose={() => setSnapTeam(null)} />}
    </div>
  )
}
