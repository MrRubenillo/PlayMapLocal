let intervalId: number | null = null;

function startTicker(): void {
  if (intervalId !== null) {
    return;
  }
  intervalId = self.setInterval(() => {
    self.postMessage({ type: 'tick', now: performance.now() });
  }, 33);
}

function stopTicker(): void {
  if (intervalId !== null) {
    self.clearInterval(intervalId);
    intervalId = null;
  }
}

self.addEventListener('message', (event: MessageEvent<{ type?: string }>) => {
  const type = event.data?.type;
  if (type === 'start') {
    startTicker();
  } else if (type === 'stop') {
    stopTicker();
  }
});

startTicker();
