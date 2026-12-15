import { useMemo } from 'react'
import Decimal from 'decimal.js'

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
import type { ExposureBreakdown } from '../../types/api'

import { displayMoney } from '../../utils/display'
import { chartTheme, compactAxis } from './chartTheme'

echarts.use([
  BarChart,
  GridComponent,
  TooltipComponent,
  AriaComponent,
  CanvasRenderer,
])

interface ExposureChartProps {
  title: string
  items: ExposureBreakdown[]
  currency: string
  dark: boolean
  limit?: number
}

export function ExposureChart({
  title,
  items,
  currency,
  dark,
  limit = 5,
}: ExposureChartProps) {
  const rows = useMemo(
    () =>
      items
        .filter(
          (item) =>
            item.currency === currency &&
            new Decimal(item.reconciled_exposure).gt(0),
        )
        .sort((a, b) =>
          new Decimal(b.reconciled_exposure)
            .comparedTo(a.reconciled_exposure),
        )
        .slice(0, limit),
    [items, currency, limit],
  )

  const colors = chartTheme(dark)

  const option = useMemo<EChartsCoreOption>(
    () => ({
      animation: false,

      aria: {
        enabled: true,
      },

      textStyle: {
        color: colors.text,
        fontFamily: 'inherit',
      },

      grid: {
        left: 12,
        right: 30,
        top: 15,
        bottom: 35,
        containLabel: true,
      },

      tooltip: {
        trigger: 'axis',
        renderMode: 'richText',
        confine: true,
        backgroundColor: colors.tooltip,
        borderColor: colors.border,
        textStyle: {
          color: colors.primaryText,
        },

        axisPointer: {
          type: 'shadow',
        },

        valueFormatter: (_value: unknown, index: number) =>
          displayMoney(rows[index]?.reconciled_exposure, currency),
      },

      xAxis: {
        type: 'value',

        axisLabel: {
          color: colors.text,
          fontSize: 11,
          formatter: (value: number) =>
            compactAxis(value, currency),
        },

        splitLine: {
          lineStyle: {
            color: dark ? '#263449' : '#e2e8f0',
            type: 'dashed',
          },
        },
      },

      yAxis: {
        type: 'category',
        inverse: true,

        data: rows.map((row, i) => (i + 1) + ". " + row.entity_name),

        axisLabel: {
          color: colors.text,
          fontSize: 12,
          width: 115,
          overflow: 'truncate',
        },

        axisLine: { show: false },
        axisTick: { show: false },
      },

      series: [
        {
          type: 'bar',

          data: rows.map((row) => ({
            value: Number(row.reconciled_exposure),
          })),

          barMaxWidth: 25,

          itemStyle: {
            color: dark ? '#38bdf8' : '#0284c7',
            borderRadius: [0, 4, 4, 0],
          },

          emphasis: {
            itemStyle: {
              color: dark ? '#7dd3fc' : '#0369a1',
            },
          },
        },
      ],
    }),
    [rows, currency, dark, colors],
  )

  return (
    <article className="surface min-w-0 p-5">
      <h2 className="text-lg font-semibold">
        {title}
      </h2>

      <p className="mt-2 text-xs text-[var(--text-muted)]">
        Top {limit} by reconciled historical exposure
        {' · '}{currency}
      </p>

      {rows.length > 0 ? (
        <>
          <ReactEChartsCore
            echarts={echarts}
            option={option}
            notMerge
            style={{
              height: 300,
              width: '100%',
            }}
          />

          <details open className="mt-3 text-sm">
            <summary className="cursor-pointer text-[var(--primary)]">
              Names and exact amounts
            </summary>

            <div className="mt-3 space-y-3">
              {rows.map((row, i) => (
                <div
                  key={row.entity_id}
                  className="flex flex-wrap justify-between gap-2"
                >
                  <span className="min-w-0 [overflow-wrap:anywhere]">{i + 1}. {row.entity_name}</span>

                  <span className="financial-value">
                    {displayMoney(
                      row.reconciled_exposure,
                      currency,
                    )}
                  </span>
                </div>
              ))}
            </div>
          </details>
        </>
      ) : (
        <div className="flex h-[300px] items-center justify-center text-sm text-[var(--text-muted)]">
          No historical exposure to display.
        </div>
      )}
    </article>
  )
}
