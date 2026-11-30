import React, { useState } from 'react';

export function Ledger({ entries }) {
  const [open, setOpen] = useState(false);
  if (entries.length === 0 && !open) return (
    <button onClick={() => setOpen(true)} style={ghostBtn}>📒 Ledger (empty)</button>
  );
  if (!open) return (
    <button onClick={() => setOpen(true)} style={ghostBtn}>📒 Ledger ({entries.length})</button>
  );
  return (
    <div style={{ background: 'rgba(255,255,255,0.05)', borderRadius: 12, padding: 16, marginTop: 8 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 12 }}>
        <span style={{ color: '#fff', fontWeight: 600 }}>📒 Ledger</span>
        <button onClick={() => setOpen(false)} style={{ background: 'none', border: 'none', color: '#888', cursor: 'pointer', fontSize: 18 }}>×</button>
      </div>
      {entries.length === 0 && <div style={{ color: '#666', fontSize: 14 }}>No entries yet.</div>}
      {[...entries].reverse().map((e, i) => (
        <div key={i} style={{
          borderBottom: '1px solid rgba(255,255,255,0.08)', paddingBottom: 10, marginBottom: 10,
        }}>
          <div style={{ color: '#aaa', fontSize: 11 }}>{new Date(e.timestamp).toLocaleTimeString()}</div>
          <div style={{ color: '#ddd', fontSize: 13, marginTop: 2 }}>
            <span style={{ color: '#88aaff' }}>You:</span> {e.input}
          </div>
          <div style={{ color: '#ddd', fontSize: 13, marginTop: 2 }}>
            <span style={{ color: '#66ffaa' }}>L3:</span> {e.output}
          </div>
        </div>
      ))}
    </div>
  );
}

const ghostBtn = {
  background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.1)',
  color: '#aaa', borderRadius: 8, padding: '8px 16px', cursor: 'pointer',
  fontSize: 14, width: '100%', textAlign: 'left', marginTop: 8,
};
