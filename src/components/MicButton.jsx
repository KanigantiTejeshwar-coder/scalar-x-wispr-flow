import React from 'react';

export function MicButton({ isRecording, isSpeaking, onClick, disabled }) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      aria-label={isRecording ? 'Stop recording' : 'Start recording'}
      style={{
        width: 120, height: 120, borderRadius: '50%',
        background: isRecording
          ? 'radial-gradient(circle, #ff4466, #cc0033)'
          : 'radial-gradient(circle, #4466ff, #2244cc)',
        border: 'none', cursor: disabled ? 'not-allowed' : 'pointer',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        boxShadow: isRecording
          ? '0 0 0 12px rgba(255,68,102,0.3), 0 0 0 24px rgba(255,68,102,0.1)'
          : '0 0 0 8px rgba(68,102,255,0.2)',
        transition: 'all 0.2s ease',
        outline: 'none',
        WebkitTapHighlightColor: 'transparent',
      }}
    >
      {isRecording ? (
        <svg width="40" height="40" viewBox="0 0 40 40" fill="white">
          <rect x="10" y="10" width="20" height="20" rx="4" />
        </svg>
      ) : (
        <svg width="40" height="40" viewBox="0 0 40 40" fill="white">
          <rect x="15" y="8" width="10" height="18" rx="5" />
          <path d="M8 20 C8 28 32 28 32 20" stroke="white" strokeWidth="2.5" fill="none" strokeLinecap="round"/>
          <line x1="20" y1="28" x2="20" y2="34" stroke="white" strokeWidth="2.5" strokeLinecap="round"/>
          <line x1="14" y1="34" x2="26" y2="34" stroke="white" strokeWidth="2.5" strokeLinecap="round"/>
        </svg>
      )}
    </button>
  );
}
