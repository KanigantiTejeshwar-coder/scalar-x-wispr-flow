import { useState, useCallback, useRef } from 'react';
import { CONFIG } from '../lib/config';
import { enqueue } from '../lib/offlineQueue';

export function useSTT({ onTranscript, lowBandwidth, language = 'en' }) {
  const [transcript, setTranscript] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [usingFallback, setUsingFallback] = useState(false);
  const recognitionRef = useRef(null);

  // Browser fallback STT
  const startBrowserSTT = useCallback((onResult) => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      onResult('[Speech recognition not supported]', false);
      return () => {};
    }
    const rec = new SpeechRecognition();
    rec.continuous = false;
    rec.interimResults = true;
    rec.lang = language === 'hi' ? 'hi-IN' : 'en-US';
    rec.onresult = (e) => {
      const results = Array.from(e.results);
      const text = results.map((r) => r[0].transcript).join('');
      const isFinal = Boolean(results[results.length - 1]?.isFinal);
      onResult(text, isFinal);
    };
    rec.onerror = () => onResult('', true);
    rec.start();
    recognitionRef.current = rec;
    return () => {
      try {
        rec.stop();
      } catch {
        // Ignore already-stopped recognition instances
      }
    };
  }, [language]);

  const transcribeAudio = useCallback(async (wavBlob) => {
    setLoading(true);
    setError(null);
    try {
      const form = new FormData();
      form.append('audio', wavBlob, 'audio.wav');
      const res = await fetch(`${CONFIG.L1_URL}/transcribe`, { method: 'POST', body: form });
      if (!res.ok) throw new Error(`L1 error: ${res.status}`);
      const data = await res.json();
      const text = (data.text || '').trim();
      const confidence = typeof data.confidence === 'number' ? data.confidence : 0.95;

      // Fall back to browser STT if L1 has faster-whisper disabled
      if (confidence === 0 && text.startsWith('[STT unavailable')) {
        setError('L1 STT unavailable – using browser STT');
        setUsingFallback(true);
        return null;
      }

      setTranscript(text);
      setUsingFallback(false);
      if (text) {
        onTranscript?.(text, confidence);
      }
      return text;
    } catch (err) {
      setError('L1 unreachable – using browser STT');
      setUsingFallback(true);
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
