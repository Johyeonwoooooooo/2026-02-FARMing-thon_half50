const defaultLanguage = 'ko-KR';
const defaultRate = 0.92;
const defaultPitch = 1.0;

export function isTtsSupported() {
  try {
    return (
      typeof window !== 'undefined' &&
      'speechSynthesis' in window &&
      typeof window.speechSynthesis?.speak === 'function' &&
      typeof window.SpeechSynthesisUtterance === 'function'
    );
  } catch (error) {
    return false;
  }
}

export function stopSpeaking() {
  if (!isTtsSupported()) {
    return false;
  }
  try {
    window.speechSynthesis.cancel();
    return true;
  } catch (error) {
    return false;
  }
}

export function speakGuideText(text, callbacks = {}) {
  const { onStart, onEnd, onError } = callbacks;

  if (!isTtsSupported() || typeof text !== 'string' || text.trim() === '') {
    if (typeof onEnd === 'function') {
      onEnd();
    }
    return false;
  }

  stopSpeaking();

  try {
    const utterance = new window.SpeechSynthesisUtterance(text);
    utterance.lang = defaultLanguage;
    utterance.rate = defaultRate;
    utterance.pitch = defaultPitch;

    const voices =
      typeof window.speechSynthesis.getVoices === 'function'
        ? window.speechSynthesis.getVoices() || []
        : [];
    const koreanVoice = voices.find(
      (voice) => voice.lang === defaultLanguage || (voice.lang && voice.lang.startsWith('ko'))
    );
    if (koreanVoice) {
      utterance.voice = koreanVoice;
    }

    utterance.onstart = () => {
      if (typeof onStart === 'function') {
        onStart();
      }
    };

    utterance.onend = () => {
      if (typeof onEnd === 'function') {
        onEnd();
      }
    };

    utterance.onerror = (event) => {
      if (typeof onError === 'function') {
        onError(event);
      }
    };

    window.speechSynthesis.speak(utterance);
    return true;
  } catch (error) {
    if (typeof onError === 'function') {
      onError(error);
    }
    if (typeof onEnd === 'function') {
      onEnd();
    }
    return false;
  }
}
