export interface TreemapInput {
  id: string
  value: number
}

export interface TreemapTile<T> extends TreemapInput {
  x: number
  y: number
  w: number
  h: number
  data: T
}

/** Squarified treemap — simplified version of Bruls/Huizing/van Wijk. */
export function squarify<T extends TreemapInput>(
  items: T[],
  x: number,
  y: number,
  w: number,
  h: number,
): TreemapTile<T>[] {
  const total = items.reduce((s, i) => s + i.value, 0)
  if (total <= 0 || !items.length) return []
  const scale = (w * h) / total
  const scaled = items.map((i) => ({ ...i, area: i.value * scale }))
  return layout(scaled, x, y, w, h)
}

interface Scaled extends TreemapInput {
  area: number
}

function layout<T extends Scaled>(items: T[], x: number, y: number, w: number, h: number): TreemapTile<T>[] {
  if (!items.length) return []
  const result: TreemapTile<T>[] = []
  let remaining = [...items]
  let rx = x,
    ry = y,
    rw = w,
    rh = h

  while (remaining.length) {
    const side = Math.min(rw, rh)
    let row: T[] = [remaining[0]]
    let rowArea = remaining[0].area
    let bestRatio = worstRatio(row, side)

    for (let i = 1; i < remaining.length; i++) {
      const next = [...row, remaining[i]]
      const nextArea = rowArea + remaining[i].area
      const ratio = worstRatio(next, side, nextArea)
      if (ratio <= bestRatio) {
        row = next
        rowArea = nextArea
        bestRatio = ratio
      } else break
    }

    const rowLen = row.length
    const horizontal = rw >= rh
    const rowThickness = side > 0 ? rowArea / side : 0

    let offset = 0
    for (const item of row) {
      const itemLen = rowThickness > 0 ? item.area / rowThickness : 0
      if (horizontal) {
        result.push({ ...item, x: rx, y: ry + offset, w: rowThickness, h: itemLen, data: item as unknown as T })
      } else {
        result.push({ ...item, x: rx + offset, y: ry, w: itemLen, h: rowThickness, data: item as unknown as T })
      }
      offset += itemLen
    }

    if (horizontal) {
      rx += rowThickness
      rw -= rowThickness
    } else {
      ry += rowThickness
      rh -= rowThickness
    }
    remaining = remaining.slice(rowLen)
  }

  return result as unknown as TreemapTile<T>[]
}

function worstRatio(row: Scaled[], side: number, totalArea?: number): number {
  const area = totalArea ?? row.reduce((s, i) => s + i.area, 0)
  if (area === 0 || side === 0) return Infinity
  const thickness = area / side
  if (thickness === 0) return Infinity
  let worst = 0
  for (const item of row) {
    const len = item.area / thickness
    const ratio = Math.max(thickness / len, len / thickness)
    if (ratio > worst) worst = ratio
  }
  return worst
}
