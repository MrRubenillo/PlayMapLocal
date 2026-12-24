import type { SyncMessage } from './types';

const CHANNEL_NAME = 'playmap-local-sync';
export const PROJECTOR_HEARTBEAT_MS = 1500;
export const PROJECTOR_TIMEOUT_MS = 3500;

export class SyncBus {
  private channel: BroadcastChannel;

  constructor() {
    this.channel = new BroadcastChannel(CHANNEL_NAME);
  }

  post(message: SyncMessage): void {
    this.channel.postMessage(message);
  }

  onMessage(handler: (message: SyncMessage) => void): () => void {
    const listener = (event: MessageEvent<SyncMessage>) => {
      if (event.data && typeof event.data === 'object' && 'type' in event.data) {
        handler(event.data);
      }
    };
    this.channel.addEventListener('message', listener);
    return () => {
      this.channel.removeEventListener('message', listener);
    };
  }

  close(): void {
    this.channel.close();
  }
}
