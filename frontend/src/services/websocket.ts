export type WebSocketMessageHandler = (payload: { type: string; data?: unknown }) => void;

export class QVaultWebSocketClient {
  private ws: WebSocket | null = null;
  private reconnectTimer: number | null = null;
  private pingTimer: number | null = null;
  private attempts = 0;
  private closedManually = false;

  constructor(
    private readonly path: string,
    private readonly onMessage: WebSocketMessageHandler,
    private readonly onStatusChange?: (connected: boolean) => void,
  ) {}

  connect(): void {
    this.closedManually = false;
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}${this.path}`;

    try {
      this.ws = new WebSocket(wsUrl);
    } catch {
      this.scheduleReconnect();
      return;
    }

    this.ws.onopen = () => {
      this.attempts = 0;
      this.onStatusChange?.(true);
      this.pingTimer = window.setInterval(() => {
        if (this.ws?.readyState === WebSocket.OPEN) {
          this.ws.send(this.path.includes('security') ? 'ping' : JSON.stringify({ action: 'ping' }));
        }
      }, 25000);
    };

    this.ws.onmessage = (event) => {
      try {
        const parsed = JSON.parse(String(event.data)) as { type: string; data?: unknown };
        this.onMessage(parsed);
      } catch {
        // Ignore malformed non-JSON frames
      }
    };

    this.ws.onclose = () => {
      this.clearTimers();
      this.onStatusChange?.(false);
      if (!this.closedManually) {
        this.scheduleReconnect();
      }
    };

    this.ws.onerror = () => {
      this.ws?.close();
    };
  }

  private scheduleReconnect(): void {
    if (this.closedManually || this.attempts >= 6) return;
    const delayMs = Math.min(1000 * Math.pow(2, this.attempts), 15000);
    this.attempts += 1;
    this.reconnectTimer = window.setTimeout(() => this.connect(), delayMs);
  }

  private clearTimers(): void {
    if (this.pingTimer !== null) {
      window.clearInterval(this.pingTimer);
      this.pingTimer = null;
    }
    if (this.reconnectTimer !== null) {
      window.clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
  }

  disconnect(): void {
    this.closedManually = true;
    this.clearTimers();
    this.ws?.close();
    this.ws = null;
  }
}
