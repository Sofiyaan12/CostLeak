import ReactEChartsCore from 'echarts-for-react/lib/core'
import * as echarts from 'echarts/core'

import { PieChart } from 'echarts/charts'
import {
  TooltipComponent,
  AriaComponent,
  GraphicComponent,
} from 'echarts/components'

import { CanvasRenderer } from 'echarts/renderers'
import type { EChartsCoreOption } from 'echarts/core'

import type { FinancialKPI } from '../../types/api'
import { useTheme } from '../../hooks/useTheme'
import { chartTheme } from './chartTheme'

echarts.use([
  PieChart,
  TooltipComponent,
  AriaComponent,
  GraphicComponent,
  CanvasRenderer,
])

export function TransactionImpactChart({
  kpi,
}: {
  kpi: FinancialKPI
}) {
  const { theme } = useTheme()
  const colors = chartTheme(theme === 'dark')

  const total = kpi.paid_transactions
  const affected = kpi.affected_transactions
  const remaining = total - affected

  if (total === 0) {
    return (
      <div className="flex h-[280px] items-center justify-center text-sm text-[var(--text-muted)]">
        No paid transactions to display.
      </div>
    )
  }

  const option: EChartsCoreOption = {
    animation: false,

    aria: { enabled: true },

    tooltip: {
      trigger: 'item',
      renderMode: 'richText',
      confine: true,
      backgroundColor: colors.tooltip,
      borderColor: colors.border,
      textStyle: { color: colors.primaryText },
      formatter: '{b}: {c} ({d}%)',
    },

    graphic: [
      {
        type: 'text',
        left: 'center',
        top: '42%',
        style: {
          text: kpi.affected_transaction_rate_pct === null
            ? '—'
            : `${kpi.affected_transaction_rate_pct}%`,
          fill: colors.primaryText,
          fontSize: 26,
          fontWeight: 600,
        },
      },
      {
        type: 'text',
        left: 'center',
        top: '54%',
        style: {
          text: 'Affected',
          fill: colors.text,
          fontSize: 12,
        },
      },
    ],

    series: [
      {
        type: 'pie',
        radius: ['62%', '82%'],
        center: ['50%', '50%'],
        label: { show: false },
        labelLine: { show: false },
        data: [
          {
            name: 'Affected transactions',
            value: affected,
            itemStyle: { color: colors.warning },
          },
          {
            name: 'Not flagged historically',
            value: remaining,
            itemStyle: { color: colors.primary },
          },
        ],
      },
    ],
  }

  return (
    <ReactEChartsCore
      echarts={echarts}
      option={option}
      notMerge
      style={{ height: 280, width: '100%' }}
    />
  )
}
