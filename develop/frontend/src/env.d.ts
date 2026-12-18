// src/env.d.ts
/// <reference types="vite/client" />

// Only if @types/react is absent.
declare namespace JSX {
  interface IntrinsicAttributes {
    key?: string | number;
  }
}

interface Window {
  webkitSpeechRecognition?: new () => any;
  SpeechRecognition?: new () => any;
}
