import { readFile, mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import { resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'

const checkout = process.argv[2]
if (!checkout) throw new Error('Usage: node scripts/render_viiiz.mjs /path/to/viiiz2')
const viiiz = resolve(checkout)
const require = createRequire(resolve(viiiz, 'package.json'))
const { rolldown } = await import(pathToFileURL(require.resolve('rolldown')).href)
const echarts = require('echarts')
const chartSpecs = JSON.parse(await readFile(new URL('./viiiz_charts.json', import.meta.url), 'utf8'))
const output = fileURLToPath(new URL('./viiiz_svg/', import.meta.url))

const width = 1200
const height = 610
const family = 'HSE Sans'
// Use the original viiiz2 semantic compiler, not a custom SVG chart generator.
const palette = ['#203B68', '#4F8386', '#A43F37', '#78668C', '#CC901E', '#91A6BA', '#547C60']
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

function makeConfig(defaults, spec, category, measures) {
  const assigned = new Set(spec.palette.filter(Boolean))
  const chartColors = measures.map((_, index) => {
    if (spec.palette[index]) return spec.palette[index]
    const available = palette.find(color => !assigned.has(color))
    assigned.add(available)
    return available ?? palette[index % palette.length]
  })
  const config = {
    ...defaults,
    kind: spec.horizontal ? 'horizontal-bar' : spec.kind, xField: category, yField: measures[0], yFields: measures,
    preferredDataSelection: { xField: category, yFields: measures, seriesField: '' },
    canvasWidth: width, canvasHeight: height, autoFitCanvas: false,
    canvasBackground: '#F6F3EE', canvasMarginLeft: spec.horizontal ? 145 : 65, canvasMarginRight: 74,
    canvasMarginTop: 36, canvasMarginBottom: 28,
    headerPlotGap: 18, headerLegendGap: 10, legendPlotGap: 13, plotFooterGap: 12,
    title: spec.title, subtitle: spec.subtitle, note: spec.note, source: spec.source,
    showTitle: true, showSubtitle: true, showNote: Boolean(spec.note), showSource: true,
    showLegend: measures.length > 1, legendPosition: 'top',
    showValues: spec.values ?? (spec.kind === 'bar' && spec.rows.length <= 8 && measures.length === 1), valueLabelHideOverlap: true,
    palette: chartColors, color: chartColors[0],
    yAxisMin: spec.yMin, yAxisMax: spec.yMax, yAxisStep: spec.yStep ?? null, showXTicks: true,
    xAxisStep: spec.xStep ?? (spec.rows.length > 20 ? Math.ceil(spec.rows.length / 9) : null),
    dateAxisStepUnit: spec.dateAxis ? 'year' : 'auto', dateLabelFormat: spec.dateAxis ? 'year-full' : 'auto',
    barOrientation: spec.horizontal ? 'horizontal' : 'vertical',
    showHorizontalGrid: !spec.horizontal, showVerticalGrid: !!spec.horizontal,
    missingMode: 'gap',
    seriesStyles: Object.fromEntries(measures.map((m,i)=>[m,{color:chartColors[i],lineWidth:3.3,showMarker:spec.markers ?? (spec.kind==='line' && spec.rows.length<=10),markerSize:6,markerFill:chartColors[i],markerBorder:chartColors[i],markerBorderWidth:1}])),
    axisLineColor: '#A6A39C', gridColor: '#C8C5BE', gridWidth: 1, lineWidth: 3,
    xAxisLabelRotate: 0, xAxisLabelOverflow: 'auto',
    numberDecimals: spec.kind === 'bar' ? (spec.slug.startsWith('06_') ? 2 : 1) : null,
  }
  for (const key of fontFields) {
    config[key] = { ...config[key], fontFamily: family, color: '#333333' }
  }
  config.titleText = { ...config.titleText, color: '#202020', size: spec.title.length > 65 ? 26 : 30, weight: 700 }
  config.subtitleText = { ...config.subtitleText, size: 18 }
  config.noteText = { ...config.noteText, size: 14 }
  config.sourceText = { ...config.sourceText, size: 14, color: '#5D5B57' }
  config.legendText = { ...config.legendText, size: 17 }
  config.xAxisLabelText = { ...config.xAxisLabelText, size: spec.rows.length >= 15 ? 13 : 16 }
  config.yAxisLabelText = { ...config.yAxisLabelText, size: 15 }
  config.valueText = { ...config.valueText, size: 18 }
  return config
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
  for (const spec of chartSpecs) {
    const [category, ...measures] = spec.columns
    const table = {
      name: spec.slug,
      columns: spec.columns,
      textColumns: spec.dateAxis ? [] : [category],
      rows: spec.rows.map(row => Object.fromEntries(spec.columns.map((column, index) => [column, index === 0 && spec.dateAxis ? new Date(row[index] + 'T12:00:00Z') : row[index]]))),
    }
    const config = makeConfig(createDefaultChartConfig(), spec, category, measures)
    const option = renderScene(getChartPlugin(config.kind).compile(table, config))
    option.animation = false
    option.textStyle = { ...option.textStyle, fontFamily: family }
    const chart = echarts.init(null, null, { renderer: 'svg', ssr: true, width, height })
    try {
      chart.setOption(option)
      const title = '<title>' + escapeXml(spec.title) + '</title>'
      const description = '<desc>' + escapeXml(spec.subtitle + '. ' + spec.source) + '</desc>'
      const svg = chart.renderToSVGString().replace(/(<svg\b[^>]*>)/, '$1' + title + description)
      if (!svg.includes(family) || !svg.includes('<path')) throw new Error('Empty or unstyled chart: ' + spec.slug)
      await writeFile(resolve(output, spec.slug + '.svg'), svg)
    } finally {
      chart.dispose()
    }
  }
  console.log('Rendered ' + chartSpecs.length + ' SVG charts via viiiz2')
} finally {
  await rm(scratch, { recursive: true, force: true })
}
