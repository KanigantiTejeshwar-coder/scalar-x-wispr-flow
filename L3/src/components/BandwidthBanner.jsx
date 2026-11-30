import React from 'react';

export function BandwidthBanner({ lowBandwidth, onToggle }) {
  return (
    <div style={{
      display: 'flex', alignItems: 'center', justifyContent: 'space-between',
      background: lowBandwidth ? 'rgba(255,160,0,0.15)' : 'rgba(255,255,255,0.03)',
      border: `1px solid ${lowBandwidth ? 'rgba(255,160,0,0.3)' : 'rgba(255,255,255,0.05)'}`,
      borderRadius: 8, padding: '8px 12px', marginBottom: 8, cursor: 'pointer',
    }} onClick={onToggle}>
      <span style={{ color: lowBandwidth ? '#ffaa00' : '#666', fontSize: 13 }}>
        {lowBandwidth ? '🌐 Low-bandwidth mode ON' : '🌐 Full quality mode'}
      </span>
      <span style={{
        fontSize: 11, color: lowBandwidth ? '#ffaa00' : '#555',
        background: lowBandwidth ? 'rgba(255,160,0,0.2)' : 'rgba(255,255,255,0.05)',
        borderRadius: 4, padding: '2px 6px',
      }}>{lowBandwidth ? 'Text only' : 'Audio enabled'}</span>
    </div>
  );
}
