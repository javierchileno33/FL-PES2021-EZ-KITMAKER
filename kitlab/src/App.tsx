/// <reference types="vite/client" />
import { Icon } from './ui/icons'
import { DialogHost } from './ui/dialogs'
import { installSliders } from './ui/sliders'
import { useEffect, useState } from 'react'
import { useApp, type View } from './state'
import { Teams } from './ui/Teams'
import { Editor } from './ui/Editor'
import { Bulk } from './ui/Bulk'
import { Analyzer, azHooks } from './ui/Analyzer'
import { sbHooks } from './ui/sb/sbHistory'
import { Library } from './ui/Library'
import { Settings } from './ui/Settings'
import { Footer, KofiButton } from './ui/Footer'
import { UpdateModal, checkForUpdates } from './ui/UpdateModal'
import { WorldMismatchModal, checkWorldMismatch } from './ui/WorldMismatch'
import { setLang } from './i18n'
import { Competitions } from './ui/Competitions'
import { Scoreboards } from './ui/Scoreboards'
import { SbTab } from './ui/sb/SbTab'
import { CommandPalette, ShortcutSheet } from './ui/CommandPalette'
import { installShortcuts, registerHandlers, setUserKeys } from './ui/shortcuts'
import { KitlabDialogs } from './ui/KitlabImportModal'
import { dropKitlab, pickKitlab } from './kitlab'

const BETA = import.meta.env.VITE_BETA === '1' ? ' beta' : ''
// public releases leave the unfinished Scoreboards tabs out: build with VITE_NO_SB=1
const NAV = ([['teams', 'Kits'], ['editor', 'Editor'], ['bulk', 'Gerador em massa'], ['analyzer', 'Analisador'], ['competitions', 'Competições'], ['sb', 'Scoreboards'], ['scoreboards', 'Scoreboards (old)'], ['library', 'Biblioteca'], ['settings', 'Definições']] as [View, string][]).filter(([v]) => import.meta.env.VITE_NO_SB !== '1' || (v !== 'sb' && v !== 'scoreboards'))

function Wordmark(): JSX.Element {
  return <span className="wordmark">PES Kit<span>Lab</span></span>
}

function Brand({ version }: { version: string }): JSX.Element {
  return (
    <div className="splash-brand">
      <img src="/logo.png" alt="" />
      <h1><Wordmark />{version && <small>v{version}{BETA}</small>}</h1>
    </div>
  )
}

/** Start screen. First run (no game folder saved): folder picker. Later runs: a spinner with the loading step. */
function Splash({ version, booting }: { version: string; booting: boolean }): JSX.Element {
  const openGame = useApp((s) => s.openGame)
  const notify = useApp((s) => s.notify)
  const progress = useApp((s) => s.progress)
  const gameRoot = useApp((s) => s.settings?.gameRoot)
  const [busy, setBusy] = useState(false)
  const loading = booting || busy
  const pick = async (): Promise<void> => {
    const d = await window.kc.pickFolder('Pasta do jogo (onde está o FL_2027.exe)')
    if (!d) return
    setBusy(true)
    try { await openGame(d) } catch (e) { notify('err', String((e as Error).message ?? e)) } finally { setBusy(false) }
  }
  return (
    <div className="splash">
      <div className="splash-main">
        <Brand version={version} />
        {loading ? (
          <div className="splash-load">
            <span className="spinner big" />
            <div className="splash-step">{progress || 'A abrir o jogo…'}</div>
          </div>
        ) : (
          <div className="splash-pick">
            <button className="btn primary big" onClick={pick}>Escolher pasta do jogo…</button>
            <input readOnly value={gameRoot ?? ''} placeholder="Pasta do jogo (onde está o FL_2027.exe)" title={gameRoot ?? ''} />
          </div>
        )}
        <KofiButton />
      </div>
      <Footer />
    </div>
  )
}

export function App(): JSX.Element {
  const { status, view, setView, toast, progress, init, project, undo, redo, notify } = useApp()
  const lang = useApp((s) => s.settings?.lang)
  useEffect(() => { setLang(lang) }, [lang])
  useEffect(() => {
    const h = (e: MouseEvent): void => { const t = e.target as HTMLElement; if (!t.closest('input, textarea, [contenteditable]')) e.preventDefault() }
    window.addEventListener('contextmenu', h)
    return () => window.removeEventListener('contextmenu', h)
  }, [])
  // auto-save (Definições → Gravação automática): the open team, only when it has unsaved changes (not the
  // sandbox projects of the template editors)
  const autoSave = useApp((s) => s.settings?.autoSave ?? 0)
  useEffect(() => {
    if (!autoSave) return
    const t = setInterval(() => {
      const s = useApp.getState()
      if (!s.project || s.project.teamId < 0 || s.project === s.savedProject) return
      s.saveProject().then(() => s.notify('ok', 'Guardado automaticamente')).catch(() => undefined)
    }, autoSave * 60000)
    return () => clearInterval(t)
  }, [autoSave])
  const [version, setVersion] = useState('')
  const [booting, setBooting] = useState(true)
  useEffect(() => { init().finally(() => setBooting(false)); window.kc.getVersion().then(setVersion) }, [init])
  // look for a new version once, when the settings are loaded (Definições → Verificar ao abrir)
  const hasSettings = useApp((s) => !!s.settings)
  const autoUpd = useApp((s) => s.settings?.autoUpdateCheck ?? false)
  useEffect(() => { if (hasSettings && autoUpd) void checkForUpdates(false, () => undefined) }, [hasSettings]) // eslint-disable-line react-hooks/exhaustive-deps
  // stored kits whose team id changed in the game (world update): once per start, when the game is loaded
  const gameReady = useApp((s) => !!s.status)
  useEffect(() => { if (gameReady) void checkWorldMismatch() }, [gameReady])
  // keyboard shortcuts (ui/shortcuts.ts): the user's own keys come from the settings
  const userKeysSaved = useApp((s) => s.settings?.shortcuts)
  useEffect(() => { installShortcuts(); installSliders() }, [])
  useEffect(() => { setUserKeys(userKeysSaved) }, [userKeysSaved])
  // Esc closes the top-most modal (same path as a click on its backdrop)
  useEffect(() => {
    const h = (e: KeyboardEvent): void => {
      if (e.key !== 'Escape' || e.defaultPrevented) return
      const bg = [...document.querySelectorAll<HTMLElement>('.modal-bg')].pop()
      if (!bg) return
      bg.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true }))
      bg.dispatchEvent(new MouseEvent('click', { bubbles: true }))
    }
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [])
  // a .kitlab dragged onto the window (anywhere): the import dialog
  useEffect(() => {
    const kitlab = (e: DragEvent): File | undefined => [...(e.dataTransfer?.files ?? [])].find((f) => /\.kitlab$/i.test(f.name))
    const isFiles = (e: DragEvent): boolean => !!e.dataTransfer?.types.includes('Files')
    const over = (e: DragEvent): void => { if (isFiles(e)) e.preventDefault() }
    const drop = (e: DragEvent): void => {
      const f = kitlab(e)
      if (f) { e.preventDefault(); e.stopPropagation(); if (useApp.getState().status) void dropKitlab(f) }
      else if (isFiles(e) && !(e.target as HTMLElement | null)?.closest?.('.viewport')) e.preventDefault() // a file dropped elsewhere does not open as a page
    }
    window.addEventListener('dragover', over)
    window.addEventListener('drop', drop, true)
    return () => { window.removeEventListener('dragover', over); window.removeEventListener('drop', drop, true) }
  }, [])
  const [palette, setPalette] = useState(false)
  const [sheet, setSheet] = useState(false)
  useEffect(() => registerHandlers((id) => ({
    'palette.open': () => setPalette((v) => !v),
    'help.open': () => setSheet(true),
    'edit.undo': () => (useApp.getState().view === 'analyzer' ? azHooks.undo() : sbHooks.undo ? sbHooks.undo() : undo()),
    'edit.redo': () => (useApp.getState().view === 'analyzer' ? azHooks.redo() : sbHooks.redo ? sbHooks.redo() : redo())
  } as Record<string, () => void>)[id]), [undo, redo])

  return (
    <div className="app">
      {status && <header className="topbar">
        <div className="brand"><img className="brand-logo" src="/logo.png" alt="" /> <Wordmark /> <span className="version">v{version}{BETA}</span></div>
        {status && (
          <nav>
            {NAV.map(([v, l]) => (
              <button key={v} className={'nav' + (view === v ? ' active' : '')} onClick={() => setView(v)} disabled={v === 'editor' && !project}>{l}</button>
            ))}
          </nav>
        )}
        <div className="grow" />
        {status && progress && <div className="progress"><span className="spinner" />{progress}</div>}
        <button className="btn small" title="Abre um ficheiro .kitlab e põe os kits numa versão nova de uma equipa (também podes arrastar o ficheiro para a janela)" onClick={() => pickKitlab()}><Icon name="download" size={12} /> Importar .kitlab</button>
        <button className="btn play small" title="Arranca o Sider (se não estiver aberto) e depois o jogo" onClick={() => {
          window.kc.launchGame().then((m) => notify('ok', m), (e) => notify('err', String((e as Error)?.message ?? e)))
        }}><Icon name="play" size={12} /> Abrir jogo</button>
        <div className="game-chip" title={status.root}>{status.teamCount} equipas · {status.kitsRoot ? 'Sider kit-server ✓' : 'sem kit-server'}</div>
      </header>}
      <main className="content">
        {!status ? <Splash version={version} booting={booting} /> : view === 'teams' ? <Teams /> : view === 'editor' && project ? <Editor /> : view === 'bulk' ? <Bulk /> : view === 'analyzer' ? <Analyzer /> : view === 'competitions' ? <Competitions /> : view === 'sb' ? <SbTab /> : view === 'scoreboards' ? <Scoreboards /> : view === 'library' ? <Library /> : view === 'settings' ? <Settings /> : <Teams />}
      </main>
      <KitlabDialogs />
      <UpdateModal />
      <WorldMismatchModal />
      <DialogHost />
      {palette && <CommandPalette onClose={() => setPalette(false)} />}
      {sheet && <ShortcutSheet onClose={() => setSheet(false)} />}
      {toast && <div className={'toast ' + toast.kind} onClick={() => useApp.setState({ toast: null })}>{toast.text}</div>}
    </div>
  )
}
