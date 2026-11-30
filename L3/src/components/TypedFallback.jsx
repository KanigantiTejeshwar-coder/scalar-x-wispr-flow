import React, { useState } from 'react';

export function TypedFallback({ onSubmit, disabled }) {
  const [value, setValue] = useState('');
  const submit = () => {
    if (!value.trim()) return;
    onSubmit(value.trim());
    setValue('');
  };
  return (
    <div style={{ display: 'flex', gap: 8, marginTop: 8 }}>
      <input
        value={value}
        onChange={e => setValue(e.target.value)}
        onKeyDown={e => e.key === 'Enter' && submit()}
        placeholder="Or type here…"
        disabled={disabled}
        style={{
          flex: 1, background: 'rgba(255,255,255,0.08)', border: '1px solid rgba(255,255,255,0.15)',
          borderRadius: 10, padding: '12px 14px', color: '#fff', fontSize: 15,
          outline: 'none',
        }}
      />
      <button onClick={submit} disabled={disabled || !value.trim()} style={{
        background: '#4466ff', border: 'none', borderRadius: 10, padding: '12px 16px',
        color: '#fff', fontSize: 15, cursor: 'pointer', fontWeight: 600,
      }}>Send</button>
    </div>
  );
}
