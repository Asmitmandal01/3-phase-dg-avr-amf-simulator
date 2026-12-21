import React, { useMemo, useState } from 'react';

export interface ChartSeries {
  label: string;
  color: string;
  data: number[];
  dashed?: boolean;
  strokeWidth?: number;
}

export interface ThresholdLine {
  value: number;
  label: string;
  color: string;
  dashed?: boolean;
}

interface OscilloscopeChartProps {
  title: string;
  unit: string;
  times: number[];
  series: ChartSeries[];
  thresholds?: ThresholdLine[];
  yMin: number;
  yMax: number;
  cursorIndex?: number | null;
  height?: number;
  eventMarkers?: { time: number; label: string }[];
  yFormat?: (v: number) => string;
}

export const OscilloscopeChart: React.FC<OscilloscopeChartProps> = ({
  title,
  unit,
  times,
  series,
  thresholds = [],
  yMin,
  yMax,
  cursorIndex = null,
  height = 205,
  eventMarkers = [],
  yFormat = (v) => v.toFixed(2),
}) => {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  const width = 760;
  const padL = 56;
  const padR = 18;
  const padT = 20;
  const padB = 30;
  const innerW = width - padL - padR;
  const innerH = height - padT - padB;

  const tMin = times.length > 0 ? times[0] : 0;
  const tMax = times.length > 1 ? times[times.length - 1] : 14;
  const tSpan = Math.max(tMax - tMin, 0.001);
  const ySpan = Math.max(yMax - yMin, 0.001);

  const mapX = (t: number) => padL + ((t - tMin) / tSpan) * innerW;
  const mapY = (v: number) => padT + (1 - (Math.min(Math.max(v, yMin), yMax) - yMin) / ySpan) * innerH;

  const yTicks = useMemo(() => {
    const out: number[] = [];
    for (let i = 0; i <= 4; i++) {
      out.push(yMin + (ySpan * i) / 4);
    }
    return out;
  }, [yMin, ySpan]);

  const xTicks = useMemo(() => {
    const count = 7;
    const out: number[] = [];
    for (let i = 0; i <= count; i++) {
      out.push(tMin + (tSpan * i) / count);
    }
    return out;
  }, [tMin, tSpan]);

  const activeIdx = hoverIdx ?? cursorIndex;

  const handleMouseMove = (e: React.MouseEvent<SVGSVGElement>) => {
    if (times.length === 0) return;
    const rect = e.currentTarget.getBoundingClientRect();
    const relX = ((e.clientX - rect.left) / rect.width) * width;
    const t = tMin + ((relX - padL) / innerW) * tSpan;
    if (t < tMin || t > tMax) {
      setHoverIdx(null);
      return;
    }
    // Nearest sample index
    let best = 0;
    let bestDiff = Math.abs(times[0] - t);
    for (let i = 1; i < times.length; i++) {
      const d = Math.abs(times[i] - t);
      if (d < bestDiff) {
        bestDiff = d;
        best = i;
      }
    }
    setHoverIdx(best);
  };

  return (
    <div className="panel">
      <div className="panel-header">
        <h3 className="panel-title">
          {title}
          <span className="tag neutral">{unit}</span>
        </h3>
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
          {series.map((s) => (
            <span
              key={s.label}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: 5,
                fontSize: 11,
                fontFamily: 'var(--font-mono)',
                color: 'var(--text-secondary)',
              }}
            >
              <svg width="16" height="6" aria-hidden="true">
                <line
                  x1="0"
                  y1="3"
                  x2="16"
                  y2="3"
                  stroke={s.color}
                  strokeWidth={s.strokeWidth ?? 2}
                  strokeDasharray={s.dashed ? '3 2' : undefined}
                />
              </svg>
              {s.label}
            </span>
          ))}
        </div>
      </div>
      <div className="panel-body tight" style={{ position: 'relative' }}>
        <svg
          viewBox={`0 0 ${width} ${height}`}
          style={{ width: '100%', height: 'auto', display: 'block', cursor: 'crosshair' }}
          onMouseMove={handleMouseMove}
          onMouseLeave={() => setHoverIdx(null)}
          role="img"
          aria-label={`${title} transient waveform plot`}
        >
          {/* Plot background */}
          <rect x={padL} y={padT} width={innerW} height={innerH} fill="#fafbfd" stroke="#dce2ea" strokeWidth="1" />

          {/* Horizontal grid ticks */}
          {yTicks.map((val, i) => {
            const y = mapY(val);
            return (
              <g key={i}>
                <line x1={padL} y1={y} x2={width - padR} y2={y} stroke="#e9eef4" strokeWidth="1" />
                <text
                  x={padL - 7}
                  y={y + 3.5}
                  textAnchor="end"
                  fontSize="10"
                  fontFamily="IBM Plex Mono, monospace"
                  fill="#667588"
                >
                  {yFormat(val)}
                </text>
              </g>
            );
          })}

          {/* Vertical grid ticks */}
          {xTicks.map((t, i) => {
            const x = mapX(t);
            return (
              <g key={i}>
                <line x1={x} y1={padT} x2={x} y2={height - padB} stroke="#eef2f7" strokeWidth="1" />
                <text
                  x={x}
                  y={height - padB + 15}
                  textAnchor="middle"
                  fontSize="10"
                  fontFamily="IBM Plex Mono, monospace"
                  fill="#667588"
                >
                  {t.toFixed(1)}s
                </text>
              </g>
            );
          })}

          {/* Event markers (e.g. step applied) */}
          {eventMarkers.map((m) => {
            if (m.time < tMin || m.time > tMax) return null;
            const x = mapX(m.time);
            return (
              <g key={m.label}>
                <line x1={x} y1={padT} x2={x} y2={height - padB} stroke="#94a3b8" strokeWidth="1" strokeDasharray="3 3" />
                <text x={x + 4} y={padT + 10} fontSize="9.5" fontFamily="IBM Plex Mono, monospace" fill="#475569" fontWeight="600">
                  {m.label}
                </text>
              </g>
            );
          })}

          {/* Threshold lines (ISO 8528-5 limits) */}
          {thresholds.map((th) => {
            if (th.value < yMin || th.value > yMax) return null;
            const y = mapY(th.value);
            return (
              <g key={th.label}>
                <line
                  x1={padL}
                  y1={y}
                  x2={width - padR}
                  y2={y}
                  stroke={th.color}
                  strokeWidth="1.2"
                  strokeDasharray={th.dashed ? '4 3' : undefined}
                />
                <text
                  x={width - padR - 4}
                  y={y - 3.5}
                  textAnchor="end"
                  fontSize="9"
                  fontFamily="IBM Plex Mono, monospace"
                  fill={th.color}
                  fontWeight="600"
                >
                  {th.label}
                </text>
              </g>
            );
          })}

          {/* Waveform traces */}
          {series.map((s) => {
            const pts = s.data
              .slice(0, times.length)
              .map((v, i) => `${mapX(times[i]).toFixed(1)},${mapY(v).toFixed(1)}`)
              .join(' ');
            return (
              <polyline
                key={s.label}
                fill="none"
                stroke={s.color}
                strokeWidth={s.strokeWidth ?? 2}
                strokeDasharray={s.dashed ? '5 4' : undefined}
                strokeLinejoin="round"
                points={pts}
              />
            );
          })}

          {/* Active cursor / playback head */}
          {activeIdx !== null && activeIdx !== undefined && times[activeIdx] !== undefined && (
            <g>
              <line
                x1={mapX(times[activeIdx])}
                y1={padT}
                x2={mapX(times[activeIdx])}
                y2={height - padB}
                stroke="#14191e"
                strokeWidth="1"
                opacity="0.65"
              />
              {series.map((s) => {
                const v = s.data[activeIdx];
                if (v === undefined) return null;
                return (
                  <circle
                    key={s.label}
                    cx={mapX(times[activeIdx])}
                    cy={mapY(v)}
                    r="3.5"
                    fill={s.color}
                    stroke="#ffffff"
                    strokeWidth="1.2"
                  />
                );
              })}
            </g>
          )}
        </svg>

        {/* Precision readout bar below chart */}
        {activeIdx !== null && activeIdx !== undefined && times[activeIdx] !== undefined && (
          <div
            className="mono"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 14,
              fontSize: 11,
              color: 'var(--text-secondary)',
              padding: '4px 6px 0',
              flexWrap: 'wrap',
            }}
          >
            <span>
              t = <strong style={{ color: 'var(--text-primary)' }}>{times[activeIdx].toFixed(2)} s</strong>
            </span>
            {series.map((s) => (
              <span key={s.label}>
                <span style={{ color: s.color, fontWeight: 600 }}>{s.label}:</span>{' '}
                {s.data[activeIdx] !== undefined ? yFormat(s.data[activeIdx]) : '—'} {unit}
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
