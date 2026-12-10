import React, { useMemo } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

export const ComponentScoreChart = React.memo(function ComponentScoreChart({ fundamental, news, market }) {
  const rows = useMemo(() => [
    {
      name: 'Fundamental (F)',
      score: fundamental?.available ? fundamental.score : 0,
      available: Boolean(fundamental?.available),
      weight: `${Math.round((fundamental?.effective_weight || 0) * 100)}% eff.`,
    },
    {
      name: 'News (N)',
      score: news?.available ? news.score : 0,
      available: Boolean(news?.available),
      weight: news?.available ? `${Math.round((news.effective_weight || 0) * 100)}% eff.` : 'Unavailable',
    },
    {
      name: 'Market (M)',
      score: market?.available ? market.score : 0,
      available: Boolean(market?.available),
      weight: `${Math.round((market?.effective_weight || 0) * 100)}% eff.`,
    },
  ], [fundamental, news, market]);

  const ariaSummary = rows
    .map((r) => `${r.name}: ${r.available ? r.score.toFixed(2) : 'unavailable'}`)
    .join(', ');

  return (
    <div
      className="h-44 w-full"
      role="img"
      aria-label={`Research component score breakdown — ${ariaSummary}`}
    >
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 20, left: 10, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="#94A3B8" opacity={0.18} horizontal={false} />
          <XAxis
            type="number"
            domain={[-1, 1]}
            ticks={[-1, -0.5, 0, 0.5, 1]}
            tick={{ fontSize: 11, fill: '#64748B' }}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            type="category"
            dataKey="name"
            width={110}
            tick={{ fontSize: 11, fill: '#64748B' }}
            axisLine={false}
            tickLine={false}
          />
          <Tooltip
            cursor={{ fill: 'rgba(148, 163, 184, 0.08)' }}
            formatter={(value, _name, item) => {
              if (!item?.payload?.available) return ['UNAVAILABLE (excluded)', 'Component'];
              const sign = Number(value) > 0 ? '+' : '';
              return [`${sign}${Number(value).toFixed(3)} (${item.payload.weight})`, 'Normalized Score'];
            }}
            contentStyle={{
              borderRadius: '0.5rem',
              borderColor: '#242933',
              backgroundColor: '#14171C',
              color: '#F8FAFC',
              fontSize: '12px',
            }}
          />
          <ReferenceLine x={0} stroke="#64748B" strokeWidth={1.2} />
          <Bar dataKey="score" radius={[4, 4, 4, 4]} barSize={20}>
            {rows.map((entry) => (
              <Cell
                key={entry.name}
                fill={
                  !entry.available
                    ? '#475569'
                    : entry.score >= 0
                      ? '#16A34A'
                      : '#DC2626'
                }
                fillOpacity={entry.available ? 0.92 : 0.25}
              />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
});
