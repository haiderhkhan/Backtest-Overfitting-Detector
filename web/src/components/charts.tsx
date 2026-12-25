/** The charts. The API sends finished rows; nothing is worked out here.
 *  Colours come from styles.css, and every chart has its numbers next to it as text or a table. */

import type { ReactElement } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  Legend,
  Rectangle,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  type BarShapeProps,
} from 'recharts'
import type { DsrDetails, FoldBar, LambdaBin, SharpeHistogram } from '../api'

const MAIN = 'var(--chart-main)'
const QUIET = 'var(--chart-quiet)'
const BAD = 'var(--chart-bad)'
const TEXT = { fill: 'var(--ink-2)', fontSize: 13 }
const HOVER = { fill: 'var(--wash)' }
const INK = { color: 'var(--ink)' } // words in a tooltip never wear the colour of a bar
const TOP_CORNERS: [number, number, number, number] = [4, 4, 0, 0]

/** Fills the width it gets. The first size only counts until the real one is measured. */
function Frame({ height, children }: { height: number; children: ReactElement }) {
  return (
    <figure>
      <ResponsiveContainer width="100%" height={height} initialDimension={{ width: 640, height }}>
        {children}
      </ResponsiveContainer>
    </figure>
  )
}

export function DsrChart({ rows, unit }: { rows: DsrDetails['chart']['rows']; unit: string }) {
  const numbers = rows.map((row) => `${row.bar} ${row.sharpe.toFixed(2)}`).join(', ')
  return (
    <Frame height={170}>
      <BarChart
        aria-label={`Bar chart: ${numbers}, ${unit}`}
        data={rows}
        layout="vertical"
        margin={{ right: 44 }}
      >
        <CartesianGrid horizontal={false} stroke="var(--line)" />
        <XAxis type="number" tick={TEXT} stroke="var(--line)" />
        <YAxis type="category" dataKey="bar" width={140} tick={TEXT} stroke="var(--line)" />
        <Tooltip cursor={HOVER} itemStyle={INK} formatter={(value) => [`${Number(value).toFixed(2)} ${unit}`, 'Sharpe']} />
        <Bar
          dataKey="sharpe"
          barSize={24}
          shape={(bar: BarShapeProps) => (
            <Rectangle {...bar} radius={[0, 4, 4, 0]} fill={bar.index === 0 ? MAIN : QUIET} />
          )}
        >
          <LabelList dataKey="sharpe" position="right" fill="var(--ink)" formatter={(value) => Number(value).toFixed(2)} />
        </Bar>
      </BarChart>
    </Frame>
  )
}

interface Bin {
  start: number
  end: number
  count: number
}

interface HistogramProps<T extends Bin> {
  label: string
  bins: T[]
  isMarked: (bin: T) => boolean
  marked: { name: string; color: string }
  others: string // the name of the bars that are not marked
  axis: string // what the ranges are
  counted: string // what the bars count
  line: ReactElement
}

/** Bars that touch, one per range. Marked bars have their own colour and their own name in the legend. */
function Histogram<T extends Bin>({ label, bins, isMarked, marked, others, axis, counted, line }: HistogramProps<T>) {
  const rows = bins.map((bin) => ({
    ...bin,
    middle: (bin.start + bin.end) / 2,
    marked: isMarked(bin) ? bin.count : 0,
    others: isMarked(bin) ? 0 : bin.count,
  }))
  const edges = [...bins.map((bin) => bin.start), bins[bins.length - 1].end]
  return (
    <Frame height={320}>
      <BarChart aria-label={label} data={rows} barCategoryGap={1} margin={{ top: 8, right: 16, bottom: 20 }}>
        <CartesianGrid vertical={false} stroke="var(--line)" />
        <XAxis
          type="number"
          dataKey="middle"
          domain={[edges[0], edges[edges.length - 1]]}
          ticks={edges}
          tick={TEXT}
          stroke="var(--line)"
          label={{ value: axis, position: 'bottom', ...TEXT }}
        />
        <YAxis
          tick={TEXT}
          stroke="var(--line)"
          width={56}
          allowDecimals={false}
          label={{ value: counted, angle: -90, position: 'insideLeft', ...TEXT }}
        />
        <Tooltip
          cursor={HOVER}
          itemStyle={INK}
          labelFormatter={(_, [bar]) => bar && `${axis} from ${bar.payload.start} to ${bar.payload.end}`}
          formatter={(value, name) => (value ? [`${value} ${counted}`, name] : null)}
        />
        <Legend verticalAlign="top" itemSorter={null} wrapperStyle={{ paddingBottom: 12 }} />
        <Bar dataKey="marked" name={marked.name} stackId="bins" fill={marked.color} radius={TOP_CORNERS} />
        <Bar dataKey="others" name={others} stackId="bins" fill={QUIET} radius={TOP_CORNERS} />
        {line}
      </BarChart>
    </Frame>
  )
}

/** 0 is always the edge of a bar, so each bar is wholly on one side of it. */
export function LambdaChart({ bins }: { bins: LambdaBin[] }) {
  return (
    <Histogram
      label="Bar chart: number of splits for each range of lambda"
      bins={bins}
      isMarked={(bin) => bin.worse}
      marked={{ name: 'Winner below the median', color: BAD }}
      others="Winner at or above the median"
      axis="λ"
      counted="splits"
      line={<ReferenceLine x={0} stroke="var(--ink)" strokeWidth={2} />}
    />
  )
}

export function SharpeChart({ histogram }: { histogram: SharpeHistogram }) {
  return (
    <Histogram
      label={`Bar chart: number of trials for each range of Sharpe. ${histogram.best_text}`}
      bins={histogram.bins}
      isMarked={(bin) => bin.best}
      marked={{ name: 'Range with the highest Sharpe', color: MAIN }}
      others="Other trials"
      axis={`Sharpe (${histogram.unit})`}
      counted="trials"
      line={<ReferenceLine x={histogram.best!} stroke="var(--ink)" strokeWidth={2} strokeDasharray="5 4" />}
    />
  )
}

/** The API leaves a missing Sharpe out of `rows`, so it has no bar here either. */
export function FoldChart({ rows, unit }: { rows: FoldBar[]; unit: string }) {
  const folds = [...new Set(rows.map((row) => row.fold))].map((fold) => ({
    fold,
    ...Object.fromEntries(rows.filter((row) => row.fold === fold).map((row) => [row.window, row.sharpe])),
  }))
  return (
    <Frame height={320}>
      <BarChart
        aria-label={`Bar chart: in-sample and out-of-sample Sharpe for each fold, ${unit}`}
        data={folds}
        barGap={2}
        margin={{ top: 8, bottom: 20 }}
      >
        <CartesianGrid vertical={false} stroke="var(--line)" />
        <XAxis dataKey="fold" tick={TEXT} stroke="var(--line)" label={{ value: 'Fold', position: 'bottom', ...TEXT }} />
        <YAxis
          tick={TEXT}
          stroke="var(--line)"
          width={56}
          niceTicks="snap125"
          label={{ value: `Sharpe (${unit})`, angle: -90, position: 'insideLeft', ...TEXT }}
        />
        <Tooltip
          cursor={HOVER}
          itemStyle={INK}
          labelFormatter={(fold) => `Fold ${fold}`}
          formatter={(value, name) => [`${Number(value).toFixed(2)} ${unit}`, name]}
        />
        <Legend verticalAlign="top" wrapperStyle={{ paddingBottom: 12 }} />
        <ReferenceLine y={0} stroke="var(--ink-2)" />
        <Bar dataKey="In-sample" fill={QUIET} maxBarSize={24} radius={TOP_CORNERS} />
        <Bar dataKey="Out-of-sample" fill={MAIN} maxBarSize={24} radius={TOP_CORNERS} />
      </BarChart>
    </Frame>
  )
}
