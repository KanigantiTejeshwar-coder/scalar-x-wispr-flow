import { useCallback, useRef } from 'react';

export function useTTS() {
  const utteranceRef = useRef(null);

  const speak = useCallback((text) => {
    return new Promise((resolve) => {
      window.speechSynthesis?.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      utter.rate = 0.95;
      utter.pitch = 1;
      utter.lang = 'en-US';
      // prefer a natural voice
      const voices = window.speechSynthesis?.getVoices() || [];
      const pref = voices.find(v => v.name.includes('Google') || v.name.includes('Samantha') || v.lang === 'en-US');
      if (pref) utter.voice = pref;
      utter.onend = resolve;
      utter.onerror = resolve;
      utteranceRef.current = utter;
      window.speechSynthesis?.speak(utter);
    });
  }, []);

  const cancel = useCallback(() => {
    window.speechSynthesis?.cancel();
  }, []);

  return { speak, cancel };
}
