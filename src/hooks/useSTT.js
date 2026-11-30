import { useState, useCallback, useRef } from 'react';
import { CONFIG } from '../lib/config';
import { enqueue } from '../lib/offlineQueue';

export function useSTT({ onTranscript, lowBandwidth }) {
  const [transcript, setTranscript] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [usingFallback, setUsingFallback] = useState(false);
  const recognitionRef = useRef(null);

  // Browser fallback STT
  const startBrowserSTT = useCallback((onResult) => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) { onResult('[Speech recognition not supported]'); return () => {}; }
    const rec = new SpeechRecognition();
    rec.continuous = false;
    rec.interimResults = true;
    rec.lang = 'en-US';
    rec.onresult = e => {
      const text = Array.from(e.results).map(r => r[0].transcript).join('');
      onResult(text, e.results[0]?.isFinal);
    };
    rec.onerror = () => onResult('[Speech recognition error]', true);
    rec.start();
    recognitionRef.current = rec;
    return () => rec.stop();
  }, []);

  const transcribeAudio = useCallback(async (wavBlob) => {
    setLoading(true);
    setError(null);
    try {
      const form = new FormData();
      form.append('audio', wavBlob, 'audio.wav');
      const res = await fetch(`${CONFIG.L1_URL}/transcribe`, { method: 'POST', body: form });
      if (!res.ok) throw new Error(`L1 error: ${res.status}`);
      const data = await res.json();
      setTranscript(data.text);
      onTranscript?.(data.text);
      setUsingFallback(false);
      return data.text;
    } catch (err) {
      setError('L1 unreachable – using browser STT');
      setUsingFallback(true);
      // Queue for later sync
      if (!navigator.onLine) {
        await enqueue({ type: 'transcribe', blobSize: wavBlob.size, timestamp: new Date().toISOString() });
      }
      return null;
    } finally {
      setLoading(false);
    }
  }, [onTranscript]);

  return { transcript, setTranscript, loading, error, usingFallback, transcribeAudio, startBrowserSTT };
}
