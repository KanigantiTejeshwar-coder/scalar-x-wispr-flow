import { useCallback, useRef } from 'react';

export function useTTS() {
  const utteranceRef = useRef(null);

  const speak = useCallback((text, language = 'en') => {
    return new Promise((resolve) => {
      if (!window.speechSynthesis || typeof SpeechSynthesisUtterance === 'undefined') {
        resolve();
        return;
      }
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      utter.rate = 0.95;
      utter.pitch = 1;
      utter.lang = language === 'hi' ? 'hi-IN' : 'en-US';
      const voices = window.speechSynthesis.getVoices() || [];
      const pref = language === 'hi'
        ? voices.find((v) => v.lang.startsWith('hi') || v.lang === 'en-IN')
        : voices.find((v) => v.name.includes('Google') || v.name.includes('Samantha') || v.lang === 'en-US');
      if (pref) utter.voice = pref;
      utter.onend = resolve;
      utter.onerror = resolve;
      utteranceRef.current = utter;
      window.speechSynthesis.speak(utter);
    });
  }, []);

  const cancel = useCallback(() => {
    window.speechSynthesis?.cancel();
  }, []);

  return { speak, cancel };
}
