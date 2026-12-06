import { readFile, mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import { resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { useHseMetrics } from './hse_text_metrics.mjs'
import { alignVerticalAxisText, applyPublicationAxes, hasPercentAxis, periodAxis, placeSignedBarLabels, valueScale } from './publication_axes.mjs'

const checkout = process.argv[2]
if (!checkout) throw new Error('Usage: node scripts/render_viiiz.mjs /path/to/viiiz2')
const viiiz = resolve(checkout)
const require = createRequire(resolve(viiiz, 'package.json'))
const { rolldown } = await import(pathToFileURL(require.resolve('rolldown')).href)
const echarts = require('echarts')
await useHseMetrics(echarts, viiiz)
const chartSpecs = JSON.parse(await readFile(new URL('../figures/charts.json', import.meta.url), 'utf8'))
const selected = new Set(process.argv.slice(3))
const activeSpecs = selected.size ? chartSpecs.filter(spec => selected.has(spec.slug.slice(0, 2))) : chartSpecs
if (activeSpecs.length === 0) throw new Error('No matching graph numbers')
const output = fileURLToPath(new URL('../figures/svg/', import.meta.url))

const width = 1200
const height = 635
const family = 'HSE Sans'
const palette = ['#124B91', '#007E78', '#A83847', '#8466A0', '#C0822C', '#517892', '#6F7971']
const fontFields = [
  'titleText', 'subtitleText', 'noteText', 'sourceText', 'axisTitleText', 'axisLabelText',
  'xAxisLabelText', 'yAxisLabelText', 'xAxisTitleText', 'yAxisTitleText', 'legendText',
  'valueText', 'directLabelText',
]
const exportsFromViiiz = {
  createDefaultChartConfig: 'src/entities/chart/model/defaultChartConfig.ts',
  getChartPlugin: 'src/core/chartRegistry.ts',
  renderScene: 'src/features/chart-renderer/echarts/renderScene.ts',
}

function escapeXml(value) {
  return value.replace(/[&<>"]/g, character => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;',
  })[character])
}

function makeConfig(defaults, spec, category, measures, scale, periods) {
  const assigned = new Set(spec.palette.filter(Boolean))
  const chartColors = measures.map((_, index) => {
    if (spec.palette[index]) return spec.palette[index]
    const available = palette.find(color => !assigned.has(color))
    assigned.add(available)
    return available ?? palette[index % palette.length]
  })
  const isRange = spec.kind === 'range-line'
  const horizontal = spec.kind.startsWith('horizontal-')
  const config = {
    ...defaults,
    kind: spec.kind, barOrientation: horizontal ? 'horizontal' : 'vertical', xField: category, yField: measures[0], yFields: measures,
    preferredDataSelection: { xField: category, yFields: measures, seriesField: '' },
    canvasWidth: width, canvasHeight: height, autoFitCanvas: false,
    canvasBackground: spec.theme === 'gold' ? '#FBF8F3' : '#FFFFFF', canvasMarginLeft: 66, canvasMarginRight: 49,
    canvasMarginTop: 37, canvasMarginBottom: 28,
    headerPlotGap: 19, headerLegendGap: 12, legendPlotGap: 14, plotFooterGap: 15,
    title: spec.title, subtitle: spec.subtitle, note: spec.note, source: spec.source,
    showTitle: true, showSubtitle: true, showNote: Boolean(spec.note), showSource: true,
    showLegend: measures.length > 1 && !isRange, legendPosition: spec.legendPosition ?? 'top',
    legendMarker: spec.kind === 'line' ? 'auto' : 'circle',
    showValues: spec.showValues ?? (['bar', 'horizontal-bar'].includes(spec.kind) && spec.rows.length <= 8),
    missingMode: 'gap',
    palette: chartColors, color: chartColors[0],
    yAxisMin: scale.min, yAxisMax: scale.max, yAxisStep: scale.step,
    showXTicks: Boolean(periods), tickLength: 4, xAxisLabelGap: 11, yAxisLabelGap: 12,
    axisLineColor: '#8B9EB0', gridColor: spec.theme === 'gold' ? '#DED5C7' : '#D8E2EB', lineWidth: 3,
    showVerticalGrid: horizontal, showHorizontalGrid: !horizontal,
    showZeroLine: spec.kind.endsWith('bar') && scale.min < 0, zeroLineColor: '#8B8174',
    xAxisLabelRotate: 0, xAxisLabelOverflow: periods ? 'truncate' : 'wrap',
    xAxisStep: spec.tickEvery ?? undefined,
    numberSuffix: !horizontal && hasPercentAxis(spec) ? ' %' : '',
    xAxisNumberSuffix: horizontal && hasPercentAxis(spec) ? ' %' : '',
    valueLabelAffixesLinked: false,
    barWidth: spec.kind === 'stacked-bar' ? 70 : 75,
    dateAxisStepUnit: spec.timeAxis ? 'year' : 'auto',
    dateLabelFormat: spec.timeAxis ? 'year-full' : 'auto',
    ...(spec.timeAxis ? {
      xAxisMin: spec.rows[0][0] + 'T00:00:00', xAxisMax: spec.rows.at(-1)[0] + 'T00:00:00',
    } : {}),
    ...(isRange ? {
      rangeLowerField: measures[0], rangeUpperField: measures[1],
      intervalFillMode: 'custom', intervalFillColor: '#6E9FC3', intervalFillOpacity: 0.28,
    } : {}),
    seriesStyles: Object.fromEntries(measures.map((name, index) => [name, {
      lineWidth: spec.rows.length > 45 ? 3.1 : 3.5,
      showMarker: spec.showMarkers || (spec.kind === 'line' && spec.rows.length <= 14) ||
        (['44', '47'].includes(spec.slug.slice(0, 2)) && name === 'Россия'),
      markerSize: 4,
      lineType: spec.slug.startsWith('55_') && index === 1 ? 'dashed' : 'solid',
    }])),
    numberDecimals: spec.decimals ?? (spec.kind.endsWith('bar') ? (spec.slug.startsWith('06_') ? 2 : 1) : null),
  }
  for (const key of fontFields) {
    config[key] = { ...config[key], fontFamily: family, color: '#334B64' }
  }
  config.titleText = { ...config.titleText, color: '#102C49', size: 33, weight: 700 }
  config.subtitleText = { ...config.subtitleText, size: 18 }
  config.noteText = { ...config.noteText, size: 15 }
  config.sourceText = { ...config.sourceText, size: 15, color: '#526D86' }
  config.legendText = { ...config.legendText, size: 18, align: 'left' }
  config.xAxisLabelText = { ...config.xAxisLabelText, size: 17 }
  config.yAxisLabelText = { ...config.yAxisLabelText, size: 17 }
  config.valueText = { ...config.valueText, size: 18 }
  return config
}

function alignLegend(option) {
  const legend = option.legend
  const grid = option.grid
  if (!legend?.show || !grid) return
  const vertical = legend.orient === 'vertical'
  legend.padding = 0
  legend.itemWidth = 20
  legend.itemHeight = 8
  legend.itemGap = vertical ? 12 : 20
  if (vertical) {
    legend.top = grid.top
  } else {
    legend.left = grid.left
    legend.width = width - grid.left - grid.right
    // The library reserves the legend row. Keep each label intact within that row.
    legend.formatter = name => name
  }
}

const scratch = await mkdtemp(resolve(tmpdir(), 'viiiz-reserves-'))
try {
  const entry = resolve(scratch, 'entry.ts')
  const modulePath = resolve(scratch, 'viiiz.mjs')
  const imports = Object.entries(exportsFromViiiz).map(([name, path]) =>
    'export { ' + name + ' } from ' + JSON.stringify(resolve(viiiz, path)))
  await writeFile(entry, imports.join('\n'))
  const bundle = await rolldown({ input: entry, platform: 'node', logLevel: 'warn' })
  await bundle.write({ file: modulePath, format: 'esm', codeSplitting: false })
  await bundle.close()

  const { createDefaultChartConfig, getChartPlugin, renderScene } =
    await import(pathToFileURL(modulePath).href)
  await mkdir(output, { recursive: true })
  for (const spec of activeSpecs) {
    const [category, ...measures] = spec.columns
    const table = {
      name: spec.slug,
      columns: spec.columns,
      textColumns: spec.timeAxis ? [] : [category],
      ...(spec.timeAxis ? { timeProfiles: { [category]: { frequency: 'annual', label: 'Годовые', confidence: 100, source: 'intervals' } } } : {}),
      rows: spec.rows.map(row => Object.fromEntries(spec.columns.map((column, index) => [column, spec.timeAxis && index === 0 ? new Date(row[0] + "T00:00:00") : row[index]]))),
    }
    const scale = valueScale(spec)
    const periods = periodAxis(spec)
    const config = makeConfig(createDefaultChartConfig(), spec, category, measures, scale, periods)
    const option = renderScene(getChartPlugin(spec.kind).compile(table, config))
    option.animation = false
    alignLegend(option)
    applyPublicationAxes(option, spec, scale, periods, width)
    if (scale.min < 0 && config.showValues) placeSignedBarLabels(option, config.barOrientation === 'horizontal')
    option.textStyle = { ...option.textStyle, fontFamily: family }
    const chart = echarts.init(null, null, { renderer: 'svg', ssr: true, width, height })
    try {
      chart.setOption(option)
      const title = '<title>' + escapeXml(spec.title) + '</title>'
      const description = '<desc>' + escapeXml(spec.subtitle + '. ' + spec.source) + '</desc>'
      const svg = alignVerticalAxisText(chart.renderToSVGString())
        .replace(/(<svg\b[^>]*>)/, '$1' + title + description)
        .replace(/style="font: (normal|italic) (\d+) ([\d.]+)px HSE Sans"/g,
          'style="font-style:$1;font-weight:$2;font-size:$3px;font-family:HSE Sans;"')
      if (!svg.includes(family) || !svg.includes('<path')) throw new Error('Empty or unstyled chart: ' + spec.slug)
      await writeFile(resolve(output, spec.slug + '.svg'), svg)
    } finally {
      chart.dispose()
    }
  }
  console.log('Rendered ' + activeSpecs.length + ' SVG charts via viiiz2')
} finally {
  await rm(scratch, { recursive: true, force: true })
}
