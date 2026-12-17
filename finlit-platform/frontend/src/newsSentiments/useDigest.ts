// Task #709 (pack src/lib/useDigest.js): Play digest steps through the filings in view, one every `seconds`; the progress bar fills meanwhile.
// `advance()` moves the selection on and returns false at the end of the list; then it stops and calls `onEnd`.
import { useEffect, useRef, useState } from "react";

export type Digest = { playing: boolean; progress: number; toggle: () => void; stop: () => void; restart: () => void };

export function useDigest({ seconds, advance, onEnd }: { seconds: number; advance: () => boolean; onEnd?: () => void }): Digest {
  const [playing, setPlaying] = useState(false);
  const [progress, setProgress] = useState(0);
  const advanceRef = useRef(advance);
  const endRef = useRef(onEnd);
  useEffect(() => { advanceRef.current = advance; endRef.current = onEnd; });

  // the tick only adds to the progress (a pure updater)
  useEffect(() => {
    if (!playing) return undefined;
    const stepMs = 100, inc = 100 / ((seconds * 1000) / stepMs);
    const id = setInterval(() => setProgress((p) => Math.min(100, p + inc)), stepMs);
    return () => clearInterval(id);
  }, [playing, seconds]);

  // the step itself happens here, not in the updater
  useEffect(() => {
    if (!playing || progress < 100) return;
    if (advanceRef.current()) setProgress(0);
    else { setPlaying(false); setProgress(0); endRef.current?.(); }
  }, [playing, progress]);

  return {
    playing,
    progress: playing ? progress : 0,
    toggle: () => { setProgress(0); setPlaying((v) => !v); },
    stop: () => { setPlaying(false); setProgress(0); },
    restart: () => setProgress(0),
  };
}
