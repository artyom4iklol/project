const axisColor = '#8B9EB0'
const labelColor = '#405770'
const stepChoices = [1, 2, 2.5, 5, 10]

const scaleOverrides = {
  '07': { max: 70, step: 10 },
  '12': { max: 10 },
  '20': { max: 100, step: 20 },
  '27': { max: 200, step: 50 },
  '29': { max: 60, step: 10 },
  '32': { step: 0.2 },
  '36': { max: 30, step: 10 },
  '38': { step: 40 },
  '39': { max: 100, step: 20 },
  '45': { max: 2500, step: 500 },
  '55': { min: 3500, max: 4750, step: 250 },
}

const roundTick = value => Number(value.toPrecision(12))
export const hasPercentAxis = spec => spec.subtitle.includes('%')

export function valueScale(spec) {
  const horizontal = spec.kind.startsWith('horizontal-')
  const stacked = spec.kind.includes('stacked')
  const endpoints = spec.rows.flatMap(([, ...values]) => {
    const numbers = values.filter(Number.isFinite)
    return stacked
      ? [numbers.reduce((sum, x) => sum + Math.min(x, 0), 0),
         numbers.reduce((sum, x) => sum + Math.max(x, 0), 0)]
      : numbers
  })
  const minimum = Math.min(...endpoints)
  const maximum = Math.max(...endpoints)
  const override = scaleOverrides[spec.slug.slice(0, 2)] ?? {}
  const lower = Math.min(override.min ?? spec.yMin ?? 0, minimum)
  const specifiedMax = override.max ?? spec.yMax
  // Published shares can sum a fraction of a basis point above 100 after rounding.
  const roundedToFullShare = stacked && specifiedMax === 100 && hasPercentAxis(spec) && maximum <= 100.001
  const upper = roundedToFullShare ? 100 : Math.max(specifiedMax ?? 0, maximum * (spec.yMax == null ? 1.06 : 1))
  const target = (upper - lower) / (horizontal ? 6 : 5)
  const power = 10 ** Math.floor(Math.log10(target || 1))
  const closest = stepChoices.reduce((best, candidate) =>
    Math.abs(candidate * power - target) < Math.abs(best * power - target) ? candidate : best)
  const step = override.step ?? spec.valueStep ?? roundTick(closest * power)
  const min = spec.yMin == null || (lower < 0 && upper > 0)
    ? roundTick(Math.floor(roundTick(lower / step)) * step)
    : lower
  const max = roundTick(min + Math.ceil(roundTick((upper - min) / step)) * step)
  return { min, max, step }
}

export function periodAxis(spec) {
  if (spec.timeAxis) return { time: true, yearStep: spec.tickEvery }
  const periods = spec.rows.map(row => String(row[0]))
  if (periods.every(period => /^\d{4}-Q[1-4]$/.test(period))) {
    return { time: false, yearStep: Math.max(1, Math.round((spec.tickEvery ?? 4) / 4)) }
  }
  if (periods.every(period => /^\d{4}-(0[1-9]|1[0-2])$/.test(period))) {
    return { time: false, yearStep: Math.max(1, Math.round((spec.tickEvery ?? 12) / 12)) }
  }
  return null
}

function yearMarks(spec, periods, axis, plotWidth) {
  const observations = spec.rows.map(row => String(row[0]))
  const years = observations.map(observation => Number(observation.slice(0, 4)))
  const last = years.length - 1
  const keys = periods.time
    ? observations.map(observation => new Date(observation + 'T00:00:00').getTime())
    : observations.map((_, index) => index)
  const distance = (a, b) => plotWidth * (keys[b] - keys[a]) / (keys[last] - keys[0])
  const band = !periods.time && axis.boundaryGap
  const minimumSpace = band ? 78 * keys.length / last : 78

  const indices = [0]
  for (let index = 1; index < last; index++) {
    const year = years[index]
    if (year !== years[index - 1] && year !== years[last] &&
      (year - years[0]) % periods.yearStep === 0 &&
      distance(indices.at(-1), index) >= minimumSpace && distance(index, last) >= minimumSpace) {
      indices.push(index)
    }
  }
  if (years[last] !== years[0]) indices.push(last)
  return new Map(indices.map(index => [keys[index], String(years[index])]))
}

export function applyPublicationAxes(option, spec, scale, periods, canvasWidth) {
  const horizontal = spec.kind.startsWith('horizontal-')
  const value = horizontal ? option.xAxis : option.yAxis
  const category = horizontal ? option.yAxis : option.xAxis
  if (!value?.axisLabel || !category?.axisLabel) {
    throw new Error('Expected Cartesian axes for ' + spec.slug)
  }
  // Axis tick precision is independent of the precision of bar values.
  const digits = String(scale.step).split('.')[1]?.length ?? 0
  const number = new Intl.NumberFormat('ru-RU', {
    minimumFractionDigits: digits, maximumFractionDigits: digits,
  })
  const percent = hasPercentAxis(spec) ? '\u00a0%' : ''
  value.axisLabel.formatter = tick => number.format(tick === 0 ? 0 : tick).replace('-', '−') + percent
  value.axisLabel.color = labelColor
  value.axisLabel.fontSize = 17
  value.axisLabel.align = horizontal ? 'center' : 'right'
  value.axisLabel.margin = horizontal ? 10 : 12
  value.axisLine.onZero = false
  if (horizontal) {
    value.axisLine.show = true
    value.axisTick = { show: true, length: 4, lineStyle: { color: axisColor } }
    category.axisLine.show = false
    category.axisLabel.margin = 12
    category.axisLabel.color = labelColor
  }

  if (periods) {
    const marks = yearMarks(spec, periods, category, canvasWidth - option.grid.left - option.grid.right)
    Object.assign(category.axisLabel, {
      color: labelColor, fontSize: 17, rotate: 0, width: undefined, overflow: undefined,
      align: 'center', verticalAlign: 'top', margin: 10, hideOverlap: false,
      showMinLabel: true, showMaxLabel: true,
    })
    Object.assign(category.axisTick, { show: true, length: 4, lineStyle: { color: axisColor } })
    if (periods.time) {
      const dates = [...marks.keys()]
      category.axisLabel.customValues = dates
      category.axisLabel.formatter = date => marks.get(date) ?? ''
      category.axisTick.customValues = dates
    } else {
      category.axisLabel.interval = index => marks.has(index)
      category.axisLabel.formatter = (_, index) => marks.get(index) ?? ''
      category.axisTick.interval = index => marks.has(index)
    }
  }
}

export function placeSignedBarLabels(option, horizontal) {
  for (const series of option.series) {
    if (series.type !== 'bar') continue
    for (const point of series.data) {
      if (point.value >= 0 || !point.label?.show) continue
      point.label.position = horizontal ? 'left' : 'bottom'
      point.label.align = horizontal ? 'right' : 'center'
      point.label.verticalAlign = horizontal ? 'middle' : 'top'
      point.label.formatter = point.label.formatter.replace('-', '−')
    }
  }
}

// QSvg paints these text nodes on an alphabetic baseline. Set it explicitly
// so the ink on vertical labels is centered on the tick or category row.
export function alignVerticalAxisText(svg) {
  return svg.replaceAll(/<text dominant-baseline="central" text-anchor="end" ([^>]+)>/g, (tag, attributes) =>
    attributes.includes(`fill="${labelColor}"`)
      ? `<text text-anchor="end" y="6" ${attributes}>`
      : tag)
}
