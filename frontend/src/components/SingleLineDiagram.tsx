import React from 'react';
import type { AmfSnapshot } from '../types';

interface SingleLineDiagramProps {
  snap: AmfSnapshot;
  dgModelLabel?: string;
}

export const SingleLineDiagram: React.FC<SingleLineDiagramProps> = ({ snap, dgModelLabel = 'Cat® DG Set' }) => {
  const mainsColor = snap.mains_healthy ? '#1d5b8e' : '#b91c1c';
  const mainsPathColor = snap.mains_healthy ? '#2474b5' : '#94a3b8';
  const dgColor = snap.dg_healthy ? '#c98e00' : snap.dg_running ? '#b45309' : '#667588';
  const dgPathColor = snap.dg_healthy ? '#f0b000' : '#94a3b8';

  const busColor =
    snap.bus_source === 'MAINS'
      ? '#2474b5'
      : snap.bus_source === 'DG'
        ? '#f0b000'
        : '#94a3b8';

  const mainsWeld = snap.active_faults.includes('BREAKER_WELD_MAINS_ACB');
  const dgWeld = snap.active_faults.includes('BREAKER_WELD_DG_ACB');
  const deadShortAlarm = snap.interlock_violations > 0;

  return (
    <svg
      viewBox="0 0 720 300"
      style={{ width: '100%', height: 'auto', display: 'block', background: '#fafbfd', borderRadius: 4 }}
      role="img"
      aria-label="AMF Switchgear Single-Line Diagram with Mains ACB, DG ACB, Mechanical Interlock Bar, and Essential Factory Busbar"
    >
      {/* Subtle panel title stamp */}
      <text x="16" y="20" fontSize="10" fontFamily="IBM Plex Mono, monospace" fill="#667588" fontWeight="600">
        AMF CHANGEOVER MIMIC BUS — 415 V / 50 Hz / 3Φ / 4W (BREAK-BEFORE-MAKE)
      </text>
      <text
        x="704"
        y="20"
        textAnchor="end"
        fontSize="10"
        fontFamily="IBM Plex Mono, monospace"
        fill={deadShortAlarm ? '#b91c1c' : '#0f7b55'}
        fontWeight="700"
      >
        {deadShortAlarm ? 'INTERLOCK VIOLATION!' : 'INTERLOCK: HEALTHY (0 VIOLATIONS)'}
      </text>

      {/* === LEFT SIDE: UTILITY MAINS SOURCE === */}
      <g transform="translate(170, 56)">
        <rect
          x="-64"
          y="-20"
          width="128"
          height="46"
          rx="4"
          fill={snap.mains_healthy ? '#edf4fb' : '#fef2f2'}
          stroke={mainsColor}
          strokeWidth="1.6"
        />
        <text x="0" y="-4" textAnchor="middle" fontSize="10" fontWeight="700" fill={mainsColor} fontFamily="IBM Plex Sans, sans-serif">
          UTILITY MAINS
        </text>
        <text x="0" y="10" textAnchor="middle" fontSize="10.5" fontFamily="IBM Plex Mono, monospace" fill="#14191e" fontWeight="600">
          {snap.mains_voltage_v.toFixed(0)} V · {snap.mains_freq_hz.toFixed(1)} Hz
        </text>
        <text x="0" y="22" textAnchor="middle" fontSize="8.8" fontFamily="IBM Plex Mono, monospace" fill={snap.mains_healthy ? '#0f7b55' : '#b91c1c'}>
          {snap.mains_healthy ? 'HEALTHY' : snap.mains_phase_ok ? 'OUT OF WINDOW' : 'PHASE LOSS'}
        </text>
      </g>

      {/* Line from Mains source to Mains ACB */}
      <line x1="170" y1="82" x2="170" y2="118" stroke={mainsPathColor} strokeWidth="4" />

      {/* === MAINS ACB (4P) === */}
      <g>
        <rect
          x="130"
          y="114"
          width="80"
          height="58"
          rx="4"
          fill="#ffffff"
          stroke={mainsWeld ? '#b91c1c' : snap.mains_breaker_closed ? '#1d5b8e' : '#b6bfcb'}
          strokeWidth={mainsWeld ? 2.2 : 1.5}
        />
        {/* Fixed terminals */}
        <circle cx="170" cy="122" r="3.5" fill={mainsPathColor} />
        <circle cx="170" cy="164" r="3.5" fill={snap.mains_breaker_closed ? mainsPathColor : busColor} />
        {/* Moving breaker blade */}
        <line
          x1="170"
          y1="164"
          x2={snap.mains_breaker_closed ? '170' : '150'}
          y2={snap.mains_breaker_closed ? '122' : '130'}
          stroke={mainsWeld ? '#b91c1c' : snap.mains_breaker_closed ? '#1d5b8e' : '#475569'}
          strokeWidth="3.5"
          strokeLinecap="round"
        />
        <text x="118" y="130" textAnchor="end" fontSize="10" fontWeight="700" fill="#14191e" fontFamily="IBM Plex Mono, monospace">
          Q1 · MAINS ACB
        </text>
        <text
          x="118"
          y="143"
          textAnchor="end"
          fontSize="9.5"
          fontWeight="700"
          fontFamily="IBM Plex Mono, monospace"
          fill={mainsWeld ? '#b91c1c' : snap.mains_breaker_closed ? '#1d5b8e' : '#64748b'}
        >
          {mainsWeld ? 'WELDED CLOSED!' : snap.mains_breaker_closed ? 'CLOSED (52a)' : 'OPEN (52b)'}
        </text>
        <text x="118" y="156" textAnchor="end" fontSize="8.8" fontFamily="IBM Plex Mono, monospace" fill="#667588">
          52b: {snap.mains_52b_open ? 'TRUE' : 'FALSE'}
        </text>
      </g>

      {/* === RIGHT SIDE: DG SET SOURCE === */}
      <g transform="translate(550, 56)">
        <rect
          x="-72"
          y="-20"
          width="144"
          height="46"
          rx="4"
          fill={snap.dg_healthy ? '#fff7e0' : '#f1f5f9'}
          stroke={dgColor}
          strokeWidth="1.6"
        />
        <text x="0" y="-4" textAnchor="middle" fontSize="10" fontWeight="700" fill={snap.dg_healthy ? '#9a6b00' : '#475569'} fontFamily="IBM Plex Sans, sans-serif">
          {dgModelLabel.toUpperCase()}
        </text>
        <text x="0" y="10" textAnchor="middle" fontSize="10.5" fontFamily="IBM Plex Mono, monospace" fill="#14191e" fontWeight="600">
          {snap.dg_voltage_v.toFixed(0)} V · {snap.dg_freq_hz.toFixed(1)} Hz
        </text>
        <text x="0" y="22" textAnchor="middle" fontSize="8.8" fontFamily="IBM Plex Mono, monospace" fill={snap.dg_healthy ? '#0f7b55' : snap.dg_running ? '#b45309' : '#64748b'}>
          {snap.dg_healthy ? 'RUNNING & HEALTHY' : snap.state === 'CRANK_DELAY' ? `CRANKING (${snap.crank_attempt}/${snap.max_crank_attempts})` : 'STOPPED / STANDBY'}
        </text>
      </g>

      {/* Line from DG to DG ACB */}
      <line x1="550" y1="82" x2="550" y2="118" stroke={dgPathColor} strokeWidth="4" />

      {/* === DG ACB (4P) === */}
      <g>
        <rect
          x="510"
          y="114"
          width="80"
          height="58"
          rx="4"
          fill="#ffffff"
          stroke={dgWeld ? '#b91c1c' : snap.dg_breaker_closed ? '#b37e00' : '#b6bfcb'}
          strokeWidth={dgWeld ? 2.2 : 1.5}
        />
        <circle cx="550" cy="122" r="3.5" fill={dgPathColor} />
        <circle cx="550" cy="164" r="3.5" fill={snap.dg_breaker_closed ? dgPathColor : busColor} />
        <line
          x1="550"
          y1="164"
          x2={snap.dg_breaker_closed ? '550' : '530'}
          y2={snap.dg_breaker_closed ? '122' : '130'}
          stroke={dgWeld ? '#b91c1c' : snap.dg_breaker_closed ? '#b37e00' : '#475569'}
          strokeWidth="3.5"
          strokeLinecap="round"
        />
        <text x="602" y="130" textAnchor="start" fontSize="10" fontWeight="700" fill="#14191e" fontFamily="IBM Plex Mono, monospace">
          Q2 · DG ACB
        </text>
        <text
          x="602"
          y="143"
          textAnchor="start"
          fontSize="9.5"
          fontWeight="700"
          fontFamily="IBM Plex Mono, monospace"
          fill={dgWeld ? '#b91c1c' : snap.dg_breaker_closed ? '#9a6b00' : '#64748b'}
        >
          {dgWeld ? 'WELDED CLOSED!' : snap.dg_breaker_closed ? 'CLOSED (52a)' : 'OPEN (52b)'}
        </text>
        <text x="602" y="156" textAnchor="start" fontSize="8.8" fontFamily="IBM Plex Mono, monospace" fill="#667588">
          52b: {snap.dg_52b_open ? 'TRUE' : 'FALSE'}
        </text>
      </g>

      {/* === MECHANICAL WALKING-BEAM INTERLOCK BAR === */}
      <g>
        <line x1="210" y1="143" x2="510" y2="143" stroke="#334155" strokeWidth="2.5" strokeDasharray="8 5" />
        <rect
          x="284"
          y="128"
          width="152"
          height="30"
          rx="4"
          fill={snap.emergency_stop ? '#b91c1c' : '#14191e'}
          stroke={snap.emergency_stop ? '#fecaca' : '#f0b000'}
          strokeWidth="1.4"
        />
        <text x="360" y="141" textAnchor="middle" fontSize="9" fontWeight="700" fontFamily="IBM Plex Mono, monospace" fill={snap.emergency_stop ? '#ffffff' : '#f0b000'}>
          {snap.emergency_stop ? 'E-STOP LATCHED' : 'MECH + 52b INTERLOCK'}
        </text>
        <text x="360" y="152" textAnchor="middle" fontSize="8.4" fontFamily="IBM Plex Mono, monospace" fill="#cbd5e1">
          {snap.blocked_unsafe_commands > 0
            ? `BLOCKED: ${snap.blocked_unsafe_commands} UNSAFE CMD`
            : 'MUTUAL EXCLUSION ACTIVE'}
        </text>
      </g>

      {/* Vertical drops to common busbar */}
      <line x1="170" y1="172" x2="170" y2="218" stroke={snap.mains_breaker_closed ? mainsPathColor : busColor} strokeWidth="4" />
      <line x1="550" y1="172" x2="550" y2="218" stroke={snap.dg_breaker_closed ? dgPathColor : busColor} strokeWidth="4" />

      {/* === COMMON ESSENTIAL FACTORY BUSBAR === */}
      <line x1="120" y1="218" x2="600" y2="218" stroke={busColor} strokeWidth="7" strokeLinecap="round" />
      <rect
        x="266"
        y="206"
        width="188"
        height="24"
        rx="3"
        fill="#ffffff"
        stroke={busColor}
        strokeWidth="1.6"
      />
      <text x="360" y="221.5" textAnchor="middle" fontSize="9.8" fontWeight="700" fontFamily="IBM Plex Mono, monospace" fill="#14191e">
        BUSBAR: {snap.bus_source === 'MAINS' ? 'LIVE — UTILITY' : snap.bus_source === 'DG' ? 'LIVE — DG SET' : 'DE-ENERGIZED'}
      </text>

      {/* Load feeder drops */}
      {[210, 360, 510].map((fx, i) => (
        <g key={fx}>
          <line x1={fx} y1="222" x2={fx} y2="249" stroke={busColor} strokeWidth="3" />
          <polygon points={`${fx - 6},247 ${fx + 6},247 ${fx},256`} fill={busColor} />
          <rect
            x={fx - 54}
            y="258"
            width="108"
            height="28"
            rx="3"
            fill={snap.bus_source === 'DEAD' ? '#f1f5f9' : '#ffffff'}
            stroke={snap.bus_source === 'DEAD' ? '#cbd5e1' : busColor}
            strokeWidth="1.2"
          />
          <text x={fx} y="275.5" textAnchor="middle" fontSize="9" fontWeight="600" fontFamily="IBM Plex Mono, monospace" fill="#1e293b">
            {['MOTORS / HVAC', 'PLANT ESSENTIAL', 'SCADA / UPS'][i]}
          </text>
        </g>
      ))}
    </svg>
  );
};
