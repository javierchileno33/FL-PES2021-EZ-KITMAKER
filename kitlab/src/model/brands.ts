/** Kit brands, from the logo files in the library's `Brands` folder: `adidas.png`, `adidas_2.png`, `adidas_2026_3d.png`
 *  … are all the brand "adidas". The key is what a template stores as its brand tag. */
import type { LibraryItem } from '@shared/ipc'

export interface Brand { key: string; label: string; logo: string; files: string[] }

// variants of one brand logo: numbered copies, years, 3D / icon / monochrome / colour versions
const VARIANT = /^(\d{1,2}|20\d\d|3d|icon|monochrome|mono|colou?rs?|white|black|logo|text|wordmark|alt|old|new)$/i

/** "adidas_2026_3d" → "adidas"; "7_saber_2" → "7_saber". */
export function brandKey(stem: string): string {
  const t = stem.toLowerCase().replace(/[\s-]+/g, '_').split('_').filter(Boolean)
  while (t.length > 1 && VARIANT.test(t[t.length - 1])) t.pop()
  return t.join('_')
}

/** "7_saber" → "7 Saber". */
export const brandLabel = (key: string): string => key.split('_').map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(' ')

export const isBrandFile = (path: string): boolean => /[\\/]brands[\\/][^\\/]+$/i.test(path)

/** The brands of the library, A→Z; each one's logo is its plainest file (the shortest name). */
export function libraryBrands(library: LibraryItem[]): Brand[] {
  const m = new Map<string, Brand>()
  for (const it of library) {
    if (!isBrandFile(it.path)) continue
    const key = brandKey(it.name)
    if (!key) continue
    const b = m.get(key) ?? { key, label: brandLabel(key), logo: it.path, files: [] }
    b.files.push(it.path)
    if (it.name.length < (b.logo.split(/[\\/]/).pop() ?? '').replace(/\.[^.]+$/, '').length) b.logo = it.path
    m.set(key, b)
  }
  return [...m.values()].sort((a, b) => a.label.localeCompare(b.label, 'pt'))
}
