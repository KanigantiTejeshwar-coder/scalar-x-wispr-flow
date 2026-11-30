import { useRef, useCallback } from 'react';
import { detectVoiceActivity } from '../lib/audio';

export function useVAD({ onSpeechStart, onSpeechEnd, threshold = 0.015, silenceDuration = 1500 }) {
  const analyserRef = useRef(null);
  const silenceTimerRef = useRef(null);
  const speakingRef = useRef(false);
  const rafRef = useRef(null);

  const start = useCallback((stream) => {
    const ctx = new AudioContext();
    const source = ctx.createMediaStreamSource(stream);
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 512;
    source.connect(analyser);
    analyserRef.current = { ctx, analyser };

    const data = new Float32Array(analyser.fftSize);
    const tick = () => {
      analyser.getFloatTimeDomainData(data);
      const isVoice = detectVoiceActivity(data, threshold);
      if (isVoice && !speakingRef.current) {
        speakingRef.current = true;
        clearTimeout(silenceTimerRef.current);
        onSpeechStart?.();
      } else if (!isVoice && speakingRef.current) {
        clearTimeout(silenceTimerRef.current);
        silenceTimerRef.current = setTimeout(() => {
          speakingRef.current = false;
          onSpeechEnd?.();
        }, silenceDuration);
      }
      rafRef.current = requestAnimationFrame(tick);
    };
    rafRef.current = requestAnimationFrame(tick);
  }, [onSpeechStart, onSpeechEnd, threshold, silenceDuration]);

  const stop = useCallback(() => {
    cancelAnimationFrame(rafRef.current);
    clearTimeout(silenceTimerRef.current);
    analyserRef.current?.ctx?.close();
    analyserRef.current = null;
    speakingRef.current = false;
  }, []);

  return { start, stop };
}
