import React from 'react';

export function Transcript({ text, interim, loading, usingFallback }) {
  if (!text && !interim && !loading) return null;
  return (
    <div style={{
      background: 'rgba(255,255,255,0.05)', borderRadius: 12, padding: '12px 16px',
      minHeight: 56, maxHeight: 180, overflowY: 'auto',
      border: '1px solid rgba(255,255,255,0.1)',
      marginBottom: 16,
    }}>
      {usingFallback && (
        <div style={{ fontSize: 11, color: '#ff9966', marginBottom: 4 }}>
          ⚠️ Using browser speech recognition (L1 offline)
        </div>
      )}
      {loading && !text && !interim && (
        <div style={{ color: '#888', fontSize: 14, fontStyle: 'italic' }}>Transcribing…</div>
      )}
      {interim && (
        <div style={{ color: '#aaa', fontSize: 15, fontStyle: 'italic' }}>{interim}</div>
      )}
      {text && (
        <div style={{ color: '#fff', fontSize: 16, lineHeight: 1.5 }}>{text}</div>
      )}
    </div>
  );
}
