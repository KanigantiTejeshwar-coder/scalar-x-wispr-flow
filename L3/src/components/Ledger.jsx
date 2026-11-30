import React, { useState } from 'react';

function formatTimestamp(ts) {
  if (!ts) return '';
  const date = new Date(ts);
  return Number.isNaN(date.getTime()) ? String(ts) : date.toLocaleTimeString();
}

export function Ledger({ entries = [], balances = [] }) {
  const [open, setOpen] = useState(false);

  if (entries.length === 0 && !open) {
    return (
      <button onClick={() => setOpen(true)} style={ghostBtn}>📒 Ledger (empty)</button>
    );
  }
  if (!open) {
    return (
      <button onClick={() => setOpen(true)} style={ghostBtn}>📒 Ledger ({entries.length})</button>
    );
  }

  return (
    <div style={{ width: '100%', background: 'rgba(255,255,255,0.05)', borderRadius: 12, padding: 16, marginTop: 8 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 12 }}>
        <span style={{ color: '#fff', fontWeight: 600 }}>📒 Ledger</span>
        <button onClick={() => setOpen(false)} style={{ background: 'none', border: 'none', color: '#888', cursor: 'pointer', fontSize: 18 }}>×</button>
      </div>

      {balances.length > 0 && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginBottom: 12 }}>
          {balances.map((b) => (
            <span key={b.party} style={{
              fontSize: 11, padding: '3px 8px', borderRadius: 6,
              background: 'rgba(68,102,255,0.15)', color: '#aaccff',
            }}>
              {b.party}: ₹{b.balance}
            </span>
          ))}
        </div>
      )}

      {entries.length === 0 && <div style={{ color: '#666', fontSize: 14 }}>No entries yet.</div>}

      {entries.map((e, i) => {
        const isKhataEntry = typeof e.party === 'string' && typeof e.amount === 'number';
        const isCredit = e.type === 'credit_given';
        return (
          <div key={e.id ?? i} style={{
            borderBottom: '1px solid rgba(255,255,255,0.08)', paddingBottom: 10, marginBottom: 10,
          }}>
            <div style={{ color: '#aaa', fontSize: 11 }}>{formatTimestamp(e.timestamp)}</div>
            {isKhataEntry ? (
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 4 }}>
                <div style={{ color: '#ddd', fontSize: 13 }}>
                  <span style={{ color: isCredit ? '#ff9966' : '#66ffaa', fontWeight: 600 }}>
                    {isCredit ? 'Udhaar' : 'Jama'}
                  </span>{' '}
                  · {e.party}{e.item ? ` (${e.item})` : ''}
                </div>
                <div style={{ textAlign: 'right' }}>
                  <div style={{ color: isCredit ? '#ff9966' : '#66ffaa', fontSize: 14, fontWeight: 600 }}>
                    {isCredit ? '+' : '-'}₹{e.amount}
                  </div>
                  {typeof e.balance === 'number' && (
                    <div style={{ color: '#888', fontSize: 11 }}>Bal: ₹{e.balance}</div>
                  )}
                </div>
              </div>
            ) : (
              <>
                <div style={{ color: '#ddd', fontSize: 13, marginTop: 2 }}>
                  <span style={{ color: '#88aaff' }}>You:</span> {e.input}
                </div>
                <div style={{ color: '#ddd', fontSize: 13, marginTop: 2 }}>
                  <span style={{ color: '#66ffaa' }}>L3:</span> {e.output}
                </div>
              </>
            )}
          </div>
        );
      })}
    </div>
  );
}

const ghostBtn = {
  background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.1)',
  color: '#aaa', borderRadius: 8, padding: '8px 16px', cursor: 'pointer',
  fontSize: 14, width: '100%', textAlign: 'left', marginTop: 8,
};
