import Plot from 'react-plotly.js'
import type { ReportPayload } from '../types'

type Props = {
  report: ReportPayload
  theme: 'dark' | 'light'
}

function gridColor(theme: 'dark' | 'light') {
  return theme === 'dark' ? '#2a3142' : '#d8dee9'
}

function plotLayout(theme: 'dark' | 'light', title: string, yTitle: string) {
  return {
    title: { text: title, font: { size: 12, color: theme === 'dark' ? '#e8ecf4' : '#1a202c' } },
    paper_bgcolor: 'transparent',
    plot_bgcolor: 'transparent',
    font: { color: theme === 'dark' ? '#8b95a8' : '#64748b', size: 10 },
    margin: { l: 48, r: 12, t: 36, b: 36 },
    xaxis: {
      gridcolor: gridColor(theme),
      zerolinecolor: gridColor(theme),
      tickfont: { size: 9 },
    },
    yaxis: {
      title: yTitle,
      gridcolor: gridColor(theme),
      zerolinecolor: gridColor(theme),
      tickfont: { size: 9 },
    },
    showlegend: false,
    height: 200,
  }
}

export function ReportCharts({ report, theme }: Props) {
  const days = report.daily_pnl.map((d) => d.day.slice(5))
  const daily = report.daily_pnl.map((d) => d.pnl)
  let cumulative = 0
  const cumSeries = report.daily_pnl.map((d) => {
    cumulative += d.pnl
    return cumulative
  })

  const eqDays = report.equity_series.map((d) => d.day.slice(5))
  const eqVals = report.equity_series.map((d) => d.equity)

  const barColors = daily.map((v) => (v >= 0 ? '#3dd68c' : '#f56565'))

  return (
    <div className="report-chart-grid">
      <div className="card report-chart-card">
        <Plot
          data={[
            {
              x: days,
              y: cumSeries,
              type: 'scatter',
              mode: 'lines',
              fill: 'tozeroy',
              line: { color: '#3dd68c', width: 2 },
              fillcolor: 'rgba(61,214,140,0.12)',
            },
          ]}
          layout={plotLayout(theme, 'Cumulative closed PnL', 'USD')}
          config={{ displayModeBar: false, responsive: true }}
          style={{ width: '100%' }}
        />
      </div>
      <div className="card report-chart-card">
        <Plot
          data={[
            {
              x: days,
              y: daily,
              type: 'bar',
              marker: { color: barColors },
            },
          ]}
          layout={plotLayout(theme, 'Daily closed PnL', 'USD')}
          config={{ displayModeBar: false, responsive: true }}
          style={{ width: '100%' }}
        />
      </div>
      {eqVals.length > 0 ? (
        <div className="card report-chart-card">
          <Plot
            data={[
              {
                x: eqDays,
                y: eqVals,
                type: 'scatter',
                mode: 'lines',
                line: { color: '#63b3ed', width: 2 },
              },
            ]}
            layout={plotLayout(theme, 'Equity curve', 'USD')}
            config={{ displayModeBar: false, responsive: true }}
            style={{ width: '100%' }}
          />
        </div>
      ) : null}
    </div>
  )
}
