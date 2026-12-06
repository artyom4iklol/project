import { readFile } from 'node:fs/promises'
import { resolve } from 'node:path'

// Read advance widths directly from the OpenType font used for the PNG export.
export function openTypeMetrics(bytes) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength)
  const u16 = offset => view.getUint16(offset)
  const s16 = offset => view.getInt16(offset)
  const u32 = offset => view.getUint32(offset)
  const tables = new Map()
  for (let index = 0; index < u16(4); index++) {
    const entry = 12 + index * 16
    const tag = String.fromCharCode(...bytes.subarray(entry, entry + 4))
    tables.set(tag, u32(entry + 8))
  }
  for (const name of ['head', 'hhea', 'hmtx', 'cmap']) {
    if (!tables.has(name)) throw new Error('Invalid OpenType font: missing ' + name)
  }
  const unitsPerEm = u16(tables.get('head') + 18)
  const numberOfMetrics = u16(tables.get('hhea') + 34)
  const hmtx = tables.get('hmtx')
  const cmap = tables.get('cmap')
  const unicode = []
  for (let index = 0; index < u16(cmap + 2); index++) {
    const entry = cmap + 4 + index * 8
    const platform = u16(entry), encoding = u16(entry + 2)
    if (platform === 0 || (platform === 3 && [1, 10].includes(encoding))) {
      const offset = cmap + u32(entry + 4)
      if ([4, 12].includes(u16(offset))) unicode.push(offset)
    }
  }
  const table = unicode.sort((a, b) => u16(b) - u16(a))[0]
  if (table === undefined) throw new Error('OpenType font has no Unicode character map')
  const glyphFor = u16(table) === 12
    ? code => {
      let low = 0, high = u32(table + 12) - 1
      while (low <= high) {
        const middle = (low + high) >> 1
        const group = table + 16 + 12 * middle
        const first = u32(group), last = u32(group + 4)
        if (code < first) high = middle - 1
        else if (code > last) low = middle + 1
        else return u32(group + 8) + code - first
      }
      return 0
    }
    : code => {
      const count = u16(table + 6) / 2
      const ends = table + 14
      const starts = ends + 2 * count + 2
      const deltas = starts + 2 * count
      const offsets = deltas + 2 * count
      for (let index = 0; index < count; index++) {
        const delta = s16(deltas + 2 * index)
        if (code > u16(ends + 2 * index)) continue
        if (code < u16(starts + 2 * index)) return 0
        const pointer = offsets + 2 * index
        const offset = u16(pointer)
        if (offset === 0) return (code + delta) & 0xffff
        const glyph = u16(pointer + offset + 2 * (code - u16(starts + 2 * index)))
        return glyph ? (glyph + delta) & 0xffff : 0
      }
      return 0
    }
  const advance = code => u16(hmtx + 4 * Math.min(glyphFor(code), numberOfMetrics - 1))
  return (value, size) => {
    let units = 0
    for (const character of value) units += advance(character.codePointAt(0))
    return units * size / unitsPerEm
  }
}

export async function useHseMetrics(echarts, checkout) {
  const fonts = await Promise.all(['Regular', 'SemiBold', 'Bold'].map(async name =>
    openTypeMetrics(await readFile(resolve(checkout, 'public/fonts', 'HSESans-' + name + '.otf')))))
  echarts.setPlatformAPI({
    measureText(value, font) {
      const css = font ?? '12px HSE Sans'
      const size = Number.parseFloat(css.match(/([\d.]+)px/)?.[1] ?? '12')
      const weight = Number(css.match(/\b([1-9]00)\b/)?.[1] ?? (/bold/i.test(css) ? '700' : '400'))
      const measure = fonts[weight >= 700 ? 2 : weight >= 500 ? 1 : 0]
      return { width: Math.max(...String(value).split('\n').map(line => measure(line, size))) }
    },
  })
}
