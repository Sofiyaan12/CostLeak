import ReactEChartsCore from 'echarts-for-react/lib/core'
import * as echarts from 'echarts/core'

import { BarChart } from 'echarts/charts'
import {
  GridComponent,
  TooltipComponent,
  AriaComponent,
} from 'echarts/components'

import { CanvasRenderer } from 'echarts/renderers'
import type { EChartsCoreOption } from 'echarts/core'

import type { FinancialKPI } from '../../types/api'
import { displayMoney } from '../../utils/display'
import { useTheme } from '../../hooks/useTheme'
import { chartTheme, compactAxis } from './chartTheme'

echarts.use([
  BarChart,
  GridComponent,
  TooltipComponent,
  AriaComponent,
  CanvasRenderer,
])

export function ReconciliationChart({
  kpi,
}: {
  kpi: FinancialKPI
}) {
  const { theme } = useTheme()
  const colors = chartTheme(theme === 'dark')

  const exactExposure = [kpi.raw_exposure, kpi.overlap_adjustment, kpi.reconciled_exposure]
  // ECharts uses numeric coordinates; financial tooltip strings remain exact.
  const raw = Number(kpi.raw_exposure)
  const adjustment = Number(kpi.overlap_adjustment)
  const reconciled = Number(kpi.reconciled_exposure)

  const option: EChartsCoreOption = {
    animation: false,

    aria: { enabled: true },

    grid: {
      left: 10,
      right: 15,
      top: 25,
      bottom: 20,
      containLabel: true,
    },

    tooltip: {
      trigger: 'item',
      renderMode: 'richText',
      confine: true,
      backgroundColor: colors.tooltip,
      borderColor: colors.border,
      textStyle: { color: colors.primaryText },

      valueFormatter: (_value: unknown, index: number) =>
        displayMoney(exactExposure[index], kpi.currency),
    },

    xAxis: {
      type: 'category',
      data: [
        'Raw\nexposure',
        'Overlap\nadjustment',
        'Reconciled\nexposure',
      ],
      axisLabel: {
        color: colors.text,
        interval: 0,
        fontSize: 11,
      },
      axisTick: { show: false },
      axisLine: {
        lineStyle: { color: colors.grid },
      },
    },

    yAxis: {
      type: 'value',
      min: 0,
      axisLabel: {
        color: colors.text,
        formatter: (value: number) =>
          compactAxis(value, kpi.currency),
      },
      splitLine: {
        lineStyle: {
          color: colors.grid,
          type: 'dashed',
        },
      },
    },

    series: [
      {
        name: 'Offset',
        type: 'bar',
        stack: 'exposure',
        silent: true,
        tooltip: { show: false },
        itemStyle: { color: 'transparent' },
        emphasis: { disabled: true },
        data: [0, reconciled, 0],
      },
      {
        name: 'Estimated exposure',
        type: 'bar',
        stack: 'exposure',
        barMaxWidth: 65,
        data: [
          {
            value: raw,
            itemStyle: { color: colors.primary },
          },
          {
            value: adjustment,
            itemStyle: { color: colors.success },
          },
          {
            value: reconciled,
            itemStyle: { color: colors.warning },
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
