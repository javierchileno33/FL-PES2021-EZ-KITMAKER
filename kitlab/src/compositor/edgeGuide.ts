/**
 * Names of the edges and areas of each garment, drawn over the 2D view only (never into the texture, the exported PNG
 * or the game). Coordinates are texture pixels; the short sleeves are given where the one-garment view shows them
 * (`s`: −1 the sleeve on the left, +1 on the right), and moved back for the full texture.
 */
import { t } from '../i18n'
import type { PartView } from './partview'

type Kind = 'seam' | 'end' | 'mid' | 'zone'
interface Mark { part: PartView; kind: Kind; text: string; at: [number, number]; line?: [number, number, number, number]; vert?: boolean; s?: -1 | 1 }

const mark = (part: PartView, kind: Kind, text: string, at: [number, number], line?: Mark['line'], vert?: boolean, s?: -1 | 1): Mark => ({ part, kind, text, at, line, vert, s })

/** One short sleeve of the view: shoulder and cuff lines, the line over the arm, the two underarm ends. */
function sleeve(s: -1 | 1): Mark[] {
  const x = (v: number): number => (s < 0 ? v : 2048 - v)
  const name = s < 0 ? 'Manga direita do jogador' : 'Manga esquerda do jogador'
  return [
    mark('shirt', 'zone', name, [x(215), 800], undefined, false, s),
    mark('shirt', 'seam', 'Ombro (une ao tronco)', [x(335), 1050], [x(362), 660, x(362), 1180], true, s),
    mark('shirt', 'end', 'Punho', [x(112), 1050], [x(90), 660, x(90), 1180], true, s),
    mark('shirt', 'mid', 'Cima do braço', [x(215), 922], [x(40), 922, x(350), 922], false, s),
    mark('shirt', 'seam', 'Axila (atrás)', [x(215), 690], [x(40), 656, x(300), 656], false, s),
    mark('shirt', 'seam', 'Axila (frente)', [x(215), 1155], [x(40), 1188, x(300), 1188], false, s)
  ]
}

/** One leg of the shorts (waist → hem along x). */
function leg(s: -1 | 1): Mark[] {
  const x = (v: number): number => (s < 0 ? v : 2048 - v)
  return [
    mark('shorts', 'zone', s < 0 ? 'Perna direita do jogador' : 'Perna esquerda do jogador', [x(330), 1480]),
    mark('shorts', 'seam', 'Cintura', [x(615), 1560], [x(640), 1230, x(640), 1890], true),
    mark('shorts', 'end', 'Bainha', [x(62), 1560], [x(33), 1170, x(33), 1945], true),
    mark('shorts', 'mid', 'Atrás', [x(330), 1370], [x(40), 1370, x(635), 1370]),
    mark('shorts', 'mid', 'Lado de fora', [x(330), 1590], [x(40), 1590, x(635), 1590]),
    mark('shorts', 'mid', 'Frente', [x(330), 1745], [x(40), 1745, x(635), 1745]),
    mark('shorts', 'seam', 'Costura de trás', [x(500), 1285], [x(345), 1254, x(640), 1254]),
    mark('shorts', 'seam', 'Costura da frente', [x(500), 1855], [x(340), 1888, x(640), 1888]),
    mark('shorts', 'seam', 'Entre as pernas', [x(150), 1200], [x(33), 1167, x(265), 1167]),
    mark('shorts', 'seam', 'Entre as pernas', [x(150), 1915], [x(33), 1946, x(265), 1946])
  ]
}

const sock = (name: string, x0: number, x1: number, front: number, back: number): Mark[] => {
  const mid = (x0 + x1) / 2
  return [
    mark('socks', 'zone', name, [Math.max(250, Math.min(1798, mid)), 590]),
    mark('socks', 'end', 'Topo (joelho)', [mid, 668], [x0, 640, x1, 640]),
    mark('socks', 'end', 'Pé', [mid, 1180], [x0, 1150, x1, 1150]),
    mark('socks', 'mid', 'Frente', [front, 850], [front, 700, front, 1140], true),
    mark('socks', 'seam', 'Costura de trás', [back, 990], [back, 700, back, 1140], true)
  ]
}

const MARKS: Mark[] = [
  mark('shirt', 'zone', 'Frente', [1024, 1450]),
  mark('shirt', 'zone', 'Costas (de cabeça para baixo)', [1024, 480]),
  mark('shirt', 'seam', 'Costura dos ombros', [860, 985], [704, 960, 1344, 960]),
  mark('shirt', 'zone', 'Decote', [1024, 940]),
  mark('shirt', 'end', 'Bainha da frente', [1024, 1835], [704, 1866, 1344, 1866]),
  mark('shirt', 'end', 'Bainha das costas', [1024, 80], [704, 50, 1344, 50]),
  mark('shirt', 'seam', 'Lado direito', [730, 1550], [704, 1240, 704, 1866], true),
  mark('shirt', 'seam', 'Lado esquerdo', [1318, 1550], [1344, 1240, 1344, 1866], true),
  mark('shirt', 'zone', 'Tira da gola', [1024, 1950]),
  mark('shirt', 'zone', 'Manga comprida (direita)', [340, 300]),
  mark('shirt', 'zone', 'Manga comprida (esquerda)', [1708, 300]),
  mark('shirt', 'end', 'Punho', [40, 390], [8, 218, 8, 566], true),
  mark('shirt', 'end', 'Punho', [2008, 390], [2040, 218, 2040, 566], true),
  ...sleeve(-1), ...sleeve(1),
  ...leg(-1), ...leg(1),
  ...sock('Meia direita do jogador', 10, 370, 264, 75),
  ...sock('Meia esquerda do jogador', 1678, 2038, 1780, 1966)
]

const COLOR: Record<Kind, string> = { seam: '#ffd400', end: '#00e5ff', mid: '#ffffff', zone: '#ffffff' }

/** `view`: the garment shown alone, or null for the full texture; `sc`: screen pixels per texture pixel. */
export function paintEdgeGuide(g: CanvasRenderingContext2D, sc: number, view: PartView | null): void {
  g.save()
  g.textAlign = 'center'
  g.textBaseline = 'middle'
  const px = Math.min(15, Math.max(9, 28 * sc)) / sc
  const marks = MARKS.filter((m) => !view || m.part === view).map((m) => {
    if (view || !m.s) return m
    const dx = -m.s * 400, dy = 30 // back to where the sleeve is on the texture
    return { ...m, at: [m.at[0] + dx, m.at[1] + dy] as Mark['at'], line: m.line && ([m.line[0] + dx, m.line[1] + dy, m.line[2] + dx, m.line[3] + dy] as Mark['line']) }
  })
  for (const m of marks) {
    if (!m.line) continue
    const [x0, y0, x1, y1] = m.line
    for (const [color, width, dash] of [['rgba(0,0,0,0.75)', 4, []], [COLOR[m.kind], 2, m.kind === 'mid' ? [7, 5] : []]] as [string, number, number[]][]) {
      g.strokeStyle = color; g.lineWidth = width / sc; g.setLineDash(dash.map((d) => d / sc))
      g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke()
    }
  }
  g.setLineDash([])
  for (const m of marks) {
    const text = t(m.text)
    g.font = `${m.kind === 'zone' ? 700 : 500} ${px}px sans-serif`
    const w = g.measureText(text).width + px * 0.6, h = px * 1.35
    g.save()
    g.translate(m.at[0], m.at[1])
    if (m.vert) g.rotate(-Math.PI / 2)
    g.fillStyle = 'rgba(0,0,0,0.72)'
    g.fillRect(-w / 2, -h / 2, w, h)
    g.fillStyle = COLOR[m.kind]
    g.fillText(text, 0, 0)
    g.restore()
  }
  g.restore()
}
