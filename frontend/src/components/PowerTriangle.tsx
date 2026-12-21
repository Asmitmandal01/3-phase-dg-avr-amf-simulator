import React from 'react';

interface PowerTriangleProps {
  kw: number;
  kvar: number;
  kva: number;
  pf: number;
  targetPf: number;
  apfcKvar: number;
}

export const PowerTriangle: React.FC<PowerTriangleProps> = ({
  kw,
  kvar,
  kva,
  pf,
  targetPf,
  apfcKvar,
}) => {
  const width = 340;
  const height = 196;
  const originX = 28;
  const originY = 148;
  const maxDrawW = 212;
  const maxDrawH = 112;

  const safeKw = Math.max(kw, 1);
  const safeKvar = Math.max(kvar, 0);
  const targetKvar = Math.max(0, safeKvar - apfcKvar);

  // Scale cleanly to preserve geometric proportion without clipping
  const scaleX = maxDrawW / Math.max(safeKw, 1);
  const scaleY = safeKvar > 0 ? maxDrawH / safeKvar : scaleX;
  const scale = Math.min(scaleX, scaleY);

  const px = originX + safeKw * scale;
  const py = originY;
  const qy = originY - safeKvar * scale;
  const ty = originY - targetKvar * scale;

  const phiDeg = (Math.acos(Math.min(1, Math.max(0, pf))) * 180) / Math.PI;
  const arcR = Math.min(34, Math.max(18, (px - originX) * 0.22));
  const arcRad = (phiDeg * Math.PI) / 180;
  const arcX = originX + arcR * Math.cos(arcRad);
  const arcY = originY - arcR * Math.sin(arcRad);

  // Midpoint normal offset for apparent power label so it never touches the hypotenuse
  const midX = (originX + px) / 2;
  const midY = (originY + qy) / 2;
  const hypLen = Math.hypot(px - originX, originY - qy) || 1;
  const normX = -(originY - qy) / hypLen;
  const normY = -(px - originX) / hypLen;
  const sLabelX = midX + normX * 14;
  const sLabelY = Math.max(18, midY + normY * 14);

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      style={{ width: '100%', height: 'auto', display: 'block' }}
      role="img"
      aria-label="3-phase power triangle showing kW, kVAR, and kVA"
    >
      {/* Subtle drafting baseline */}
      <line x1="12" y1={originY} x2={px + 18} y2={originY} stroke="#e2e7ee" strokeWidth="1" />
      <line x1={originX} y1={14} x2={originX} y2={originY + 12} stroke="#e2e7ee" strokeWidth="1" />

      {/* Filled triangle */}
      <polygon
        points={`${originX},${originY} ${px},${py} ${px},${qy}`}
        fill="rgba(29, 91, 142, 0.08)"
        stroke="none"
      />

      {/* Active power P (kW) */}
      <line x1={originX} y1={originY} x2={px} y2={py} stroke="#1d5b8e" strokeWidth="2.6" />
      {/* Reactive power Q (kVAR) */}
      <line x1={px} y1={py} x2={px} y2={qy} stroke="#b37e00" strokeWidth="2.4" />
      {/* Apparent power S (kVA) */}
      <line x1={originX} y1={originY} x2={px} y2={qy} stroke="#14191e" strokeWidth="2.6" />

      {/* APFC corrected hypotenuse */}
      {apfcKvar > 1 && (
        <>
          <line
            x1={originX}
            y1={originY}
            x2={px}
            y2={ty}
            stroke="#0f7b55"
            strokeWidth="1.8"
            strokeDasharray="5 3"
          />
          <circle cx={px} cy={ty} r="3.2" fill="#0f7b55" />
          <line x1={px + 3} y1={ty} x2={px + 12} y2={ty} stroke="#0f7b55" strokeWidth="1" />
          <text
            x={px + 15}
            y={Math.max(qy + 12, ty + 3.5)}
            textAnchor="start"
            fontSize="9.2"
            fontFamily="IBM Plex Mono, monospace"
            fill="#0f7b55"
            fontWeight="600"
          >
            APFC → {targetPf.toFixed(2)}
          </text>
        </>
      )}

      {/* Right angle marker */}
      <polyline
        points={`${px - 8},${py} ${px - 8},${py - 8} ${px},${py - 8}`}
        fill="none"
        stroke="#667588"
        strokeWidth="1"
      />

      {/* Angle phi arc */}
      {safeKvar > 0.5 && (
        <path
          d={`M ${originX + arcR} ${originY} A ${arcR} ${arcR} 0 0 0 ${arcX} ${arcY}`}
          fill="none"
          stroke="#1d5b8e"
          strokeWidth="1.2"
        />
      )}

      {/* Vertices */}
      <circle cx={originX} cy={originY} r="3" fill="#14191e" />
      <circle cx={px} cy={qy} r="3.5" fill="#14191e" />

      {/* Labels — kept outside interior geometry to prevent overlap */}
      <text
        x={(originX + px) / 2}
        y={originY + 18}
        textAnchor="middle"
        fontSize="10.2"
        fontFamily="IBM Plex Mono, monospace"
        fill="#1d5b8e"
        fontWeight="600"
      >
        P = {kw.toFixed(1)} kW
      </text>

      <text
        x={px + 8}
        y={Math.max(16, qy - 6)}
        textAnchor="start"
        fontSize="9.8"
        fontFamily="IBM Plex Mono, monospace"
        fill="#9a6b00"
        fontWeight="600"
      >
        Q = {kvar.toFixed(0)} kVAR
      </text>

      <text
        x={sLabelX}
        y={sLabelY}
        textAnchor="middle"
        fontSize="10.2"
        fontFamily="IBM Plex Mono, monospace"
        fill="#14191e"
        fontWeight="700"
      >
        S = {kva.toFixed(1)} kVA
      </text>

      {/* Clean legend strip at bottom to avoid crowding inside small angles */}
      <g transform={`translate(${originX}, ${height - 10})`}>
        <text fontSize="9.5" fontFamily="IBM Plex Mono, monospace" fill="#435061">
          φ = {phiDeg.toFixed(1)}° (cos φ = {pf.toFixed(3)} lag)
          {apfcKvar > 1 ? ` · Dashed: -${apfcKvar.toFixed(0)} kVAR bank` : ''}
        </text>
      </g>
    </svg>
  );
};
