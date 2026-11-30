import React from 'react';

export function KeyBanner({ features }) {
  // features: array of { name, missing }
  const missing = features.filter(f => f.missing);
  if (missing.length === 0) return null;
  return (
    <div style={{
      background: 'rgba(255,68,102,0.1)', border: '1px solid rgba(255,68,102,0.3)',
      borderRadius: 8, padding: '8px 12px', marginBottom: 8,
    }}>
      <div style={{ color: '#ff4466', fontSize: 12, fontWeight: 600, marginBottom: 4 }}>⚠️ Key not set</div>
      {missing.map(f => (
        <div key={f.name} style={{ color: '#ff8899', fontSize: 12 }}>
          • {f.name}: {f.hint}
        </div>
      ))}
    </div>
  );
}
