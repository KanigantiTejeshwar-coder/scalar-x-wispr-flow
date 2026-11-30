import React, { useEffect } from 'react';

export function ConfirmUI({ question, onYes, onNo, visible }) {
  useEffect(() => {
    if (!visible) return;
    const handler = (e) => {
      if (e.type === 'keydown') {
        if (e.key === 'y' || e.key === 'Y') onYes?.();
        if (e.key === 'n' || e.key === 'N') onNo?.();
      }
    };
    window.addEventListener('keydown', handler);

    // Voice confirmation listener ("yes" / "no")
    let rec = null;
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (SpeechRecognition) {
      try {
        rec = new SpeechRecognition();
        rec.continuous = false;
        rec.interimResults = false;
        rec.lang = 'en-US';
        rec.onresult = (e) => {
          const spoken = Array.from(e.results).map(r => r[0].transcript).join(' ').toLowerCase();
          if (/\b(yes|yeah|yep|confirm|ok|okay)\b/.test(spoken)) {
            onYes?.();
          } else if (/\b(no|nope|cancel|stop)\b/.test(spoken)) {
            onNo?.();
          }
        };
        rec.start();
      } catch {
        // Ignore if mic/speech recognition is unavailable
      }
    }

    return () => {
      window.removeEventListener('keydown', handler);
      try { rec?.stop(); } catch {}
    };
  }, [visible, onYes, onNo]);

  if (!visible) return null;
  return (
    <div style={{
      background: 'rgba(255,255,255,0.08)', borderRadius: 16, padding: '20px 24px',
      border: '1px solid rgba(255,255,255,0.15)', marginBottom: 16,
      animation: 'fadeIn 0.2s ease',
    }}>
      <div style={{ color: '#fff', fontSize: 16, marginBottom: 6, lineHeight: 1.4 }}>{question}</div>
      <div style={{ color: '#888', fontSize: 12, marginBottom: 14 }}>Say "Yes" or "No", or tap below</div>
      <div style={{ display: 'flex', gap: 12 }}>
        <button onClick={onYes} style={btnStyle('#22cc66')}>✓ Yes (Y)</button>
        <button onClick={onNo} style={btnStyle('#ff4466')}>✗ No (N)</button>
      </div>
    </div>
  );
}

function btnStyle(color) {
  return {
    flex: 1, padding: '12px 0', borderRadius: 10, border: 'none',
    background: color, color: '#fff', fontSize: 16, fontWeight: 600,
    cursor: 'pointer', letterSpacing: 0.5,
  };
}
