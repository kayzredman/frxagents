import { useMemo } from 'react'
import Plot from 'react-plotly.js'
import type { ChartPayload } from '../types'

type Props = {
  data: ChartPayload | null
  theme: 'dark' | 'light'
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type PlotShape = Record<string, any>

export function PriceChart({ data, theme }: Props) {
  const fig = useMemo(() => {
    if (!data?.bars?.length) {
      return null
    }

    const times = data.bars.map((b) => new Date(b.time * 1000))
    const shapes: PlotShape[] = []
    const annotations: PlotShape[] = []

    const addHLine = (
      y: number,
      color: string,
      dash: string,
      label: string,
      side: 'left' | 'right' = 'right',
    ) => {
      shapes.push({
        type: 'line',
        xref: 'paper',
        x0: 0,
        x1: 1,
        yref: 'y',
        y0: y,
        y1: y,
        line: { color, width: 1, dash },
      })
      if (label) {
        annotations.push({
          xref: 'paper',
          x: side === 'right' ? 1.01 : -0.01,
          y,
          text: label,
          showarrow: false,
          font: { size: 10, color },
          xanchor: side === 'right' ? 'left' : 'right',
        })
      }
    }

    for (const price of data.levels.resistance || []) {
      addHLine(price, 'rgba(245,101,101,0.75)', 'dash', `R ${price}`)
    }
    for (const price of data.levels.support || []) {
      addHLine(price, 'rgba(61,214,140,0.75)', 'dash', `S ${price}`)
    }
    if (data.levels.pivot != null) {
      addHLine(data.levels.pivot, 'rgba(246,173,85,0.85)', 'dot', `P ${data.levels.pivot}`)
    }
    if (data.tick?.bid != null) {
      addHLine(data.tick.bid, 'rgba(99,179,237,0.95)', 'solid', `bid ${data.tick.bid}`, 'left')
    }

    for (const pos of data.positions || []) {
      const entry = Number(pos.price_open)
      const side = pos.type || ''
      const color = side === 'BUY' ? '#3dd68c' : '#f56565'
      addHLine(entry, color, 'solid', `${side} @ ${entry}`, 'left')
      if (pos.sl) {
        addHLine(Number(pos.sl), 'rgba(245,101,101,0.45)', 'dot', '', 'left')
      }
      if (pos.tp) {
        addHLine(Number(pos.tp), 'rgba(61,214,140,0.45)', 'dot', '', 'left')
      }
    }

    return {
      data: [
        {
          type: 'candlestick',
          x: times,
          open: data.bars.map((b) => b.open),
          high: data.bars.map((b) => b.high),
          low: data.bars.map((b) => b.low),
          close: data.bars.map((b) => b.close),
          increasing: { line: { color: '#3dd68c' } },
          decreasing: { line: { color: '#f56565' } },
        },
      ],
      layout: {
        autosize: true,
        margin: { l: 8, r: 72, t: 8, b: 24 },
        paper_bgcolor: 'transparent',
        plot_bgcolor: 'transparent',
        xaxis: {
          type: 'date',
          rangeslider: { visible: false },
          gridcolor: theme === 'dark' ? 'rgba(42,49,66,0.5)' : 'rgba(0,0,0,0.08)',
          tickfont: { size: 10, color: theme === 'dark' ? '#8b95a8' : '#64748b' },
        },
        yaxis: {
          gridcolor: theme === 'dark' ? 'rgba(42,49,66,0.5)' : 'rgba(0,0,0,0.08)',
          tickfont: { size: 10, color: theme === 'dark' ? '#8b95a8' : '#64748b' },
        },
        shapes,
        annotations,
        showlegend: false,
      },
      config: {
        displayModeBar: false,
        responsive: true,
      },
    }
  }, [data, theme])

  if (!fig) {
    return <div className="chart-empty">No bar data</div>
  }

  return (
    <Plot
      data={fig.data}
      layout={fig.layout}
      config={fig.config}
      useResizeHandler
      style={{ width: '100%', height: '100%' }}
    />
  )
}
