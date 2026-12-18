import { isTtsSupported, speakGuideText, stopSpeaking } from './ttsHelper.js';

export const guideTexts = {
  '0': '복지 신청 도우미 버튼을 눌러 어르신 맞춤 복지 신청을 시작해 주세요.',
  '1': '오늘 복지 신청을 도와드릴 어르신을 선택해 주세요.',
  '2': '어르신께 이 혜택을 신청하실지 먼저 여쭤봐 주세요.',
  '3': '어르신의 신분증을 네모 칸에 맞춰주세요. 빛이 반사되지 않게 들어주세요.',
  '4': '휴대폰을 누운 어르신 눈앞 약 30센티미터 높이에 들어주세요.',
  '5': '어르신 얼굴을 화면에 맞추고, 어르신께서 직접 신청 의사를 말씀하실 수 있게 도와주세요.',
  '5-B': '본인 신청 의사가 확인되지 않아 신청을 중단했어요. 보호자님께 신청 시도 및 중단 알림을 보냈습니다.',
  '6': '어르신 손가락으로 아래 네모 칸에 서명하실 수 있게 휴대폰을 대주세요.',
  '7': '서류가 완성되었어요. 내용을 확인한 뒤 아래 버튼을 눌러 팩스를 보내주세요.',
  '8': '팩스 신청이 완료되었어요. 보호자님께 완료 알림을 보냈습니다.',
};

export const stepAudioFiles = {
  '0': 'step0.mp3',
  '1': 'step1.mp3',
  '2': 'step2.mp3',
  '3': 'step3.mp3',
  '4': 'step4.mp3',
  '5': 'step5.mp3',
  '5-B': 'step5B.mp3',
  '6': 'step6.mp3',
  '7': 'step7.mp3',
  '8': 'step8.mp3',
};

let playbackToken = 0;
let activeAudio = null;

export function getStepAudioUrl(stepKey) {
  const fileName = stepAudioFiles[stepKey];
  if (!fileName) {
    return null;
  }

  let baseUrl = import.meta.env?.BASE_URL || './';
  if (!baseUrl.endsWith('/')) {
    baseUrl = `${baseUrl}/`;
  }

  return `${baseUrl}audio/${fileName}`;
}

export function stopGuideAudio(onStopped) {
  playbackToken += 1;

  if (activeAudio) {
    activeAudio.onplay = null;
    activeAudio.onended = null;
    activeAudio.onerror = null;
    try {
      activeAudio.pause();
      activeAudio.currentTime = 0;
    } catch (error) {
      // ignore reset failures from detached media elements
    }
    activeAudio = null;
  }

  stopSpeaking();
  onStopped?.();
}

export function playStepGuideAudio(stepKey, { onPlay, onEnd, onError } = {}) {
  stopGuideAudio();

  playbackToken += 1;
  const token = playbackToken;

  let hasFallenBack = false;

  const fallbackToSpeech = () => {
    if (hasFallenBack || token !== playbackToken) {
      return;
    }
    hasFallenBack = true;

    const text = guideTexts[stepKey];
    if (!text || !isTtsSupported()) {
      onError?.();
      onEnd?.();
      return;
    }

    speakGuideText(text, {
      onStart: onPlay,
      onEnd,
      onError,
    });
  };

  const url = getStepAudioUrl(stepKey);

  if (!url || typeof Audio === 'undefined') {
    fallbackToSpeech();
    return;
  }

  const audio = new Audio(url);

  const clearAudioHandlers = () => {
    audio.onplay = null;
    audio.onended = null;
    audio.onerror = null;
    if (activeAudio === audio) {
      activeAudio = null;
    }
  };

  audio.onplay = () => {
    if (token !== playbackToken) {
      return;
    }
    onPlay?.();
  };

  audio.onended = () => {
    if (token !== playbackToken) {
      return;
    }
    clearAudioHandlers();
    onEnd?.();
  };

  audio.onerror = () => {
    if (token !== playbackToken) {
      return;
    }
    clearAudioHandlers();
    fallbackToSpeech();
  };

  activeAudio = audio;

  let playResult;
  try {
    playResult = audio.play();
  } catch (error) {
    clearAudioHandlers();
    fallbackToSpeech();
    return;
  }

  if (playResult && typeof playResult.catch === 'function') {
    playResult.catch(() => {
      if (token !== playbackToken) {
        return;
      }
      clearAudioHandlers();
      fallbackToSpeech();
    });
  }
}

export function playGuideMessage(text, { onPlay, onEnd, onError, audioUrl } = {}) {
  stopGuideAudio();
  playbackToken += 1;
  const token = playbackToken;

  const cleanupAudio = (audio) => {
    if (!audio) return;
    audio.onplay = null;
    audio.onended = null;
    audio.onerror = null;
    if (activeAudio === audio) {
      activeAudio = null;
    }
  };

  const playViaSpeech = () => {
    if (token !== playbackToken) return;
    if (typeof text !== 'string' || !text.trim() || !isTtsSupported()) {
      onError?.();
      onEnd?.();
      return;
    }

    speakGuideText(text, {
      onStart: () => {
        if (token === playbackToken) onPlay?.();
      },
      onEnd: () => {
        if (token === playbackToken) onEnd?.();
      },
      onError: (err) => {
        if (token === playbackToken) onError?.(err);
      },
    });
  };

  if (audioUrl && typeof Audio !== 'undefined') {
    let audio;
    try {
      audio = new Audio(audioUrl);
      activeAudio = audio;

      const handlePlay = () => {
        if (token === playbackToken) {
          onPlay?.();
        }
      };
      const handleEnded = () => {
        cleanupAudio(audio);
        if (token === playbackToken) {
          onEnd?.();
        }
      };
      const handleError = () => {
        cleanupAudio(audio);
        if (token === playbackToken) {
          playViaSpeech();
        }
      };

      audio.onplay = handlePlay;
      audio.onended = handleEnded;
      audio.onerror = handleError;

      const playPromise = audio.play();
      if (playPromise && typeof playPromise.catch === 'function') {
        playPromise.catch(() => {
          cleanupAudio(audio);
          if (token === playbackToken) {
            playViaSpeech();
          }
        });
      }
    } catch (err) {
      cleanupAudio(audio);
      if (token === playbackToken) {
        playViaSpeech();
      }
    }
  } else {
    playViaSpeech();
  }
}
