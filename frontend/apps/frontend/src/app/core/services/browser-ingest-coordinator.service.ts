import { Injectable, inject } from '@angular/core';
import { environment } from '../../../environments/environment';
import { TokenService } from './token.service';

interface IngestSession {
  refCount: number;
  ws: WebSocket | null;
  stream: MediaStream | null;
  sendTimer: ReturnType<typeof setInterval> | null;
  video: HTMLVideoElement;
  canvas: HTMLCanvasElement;
  ctx: CanvasRenderingContext2D;
  minIntervalMs: number;
  jpegQuality: number;
}

/**
 * One browser webcam push per ``feedId`` per tab — multiple Live / video-wall
 * slots on the same camera share a single getUserMedia + ingest WebSocket.
 */
@Injectable({ providedIn: 'root' })
export class BrowserIngestCoordinatorService {
  private tokenService = inject(TokenService);
  private sessions = new Map<string, IngestSession>();

  /** Returns false when another component already owns ingest for this feed. */
  acquire(
    feedId: string,
    canvas: HTMLCanvasElement,
    targetFps = 15,
  ): boolean {
    const id = feedId.trim();
    if (!id) return false;

    const existing = this.sessions.get(id);
    if (existing) {
      existing.refCount += 1;
      return false;
    }

    const fps = Math.max(5, Math.min(30, Math.round(targetFps) || 15));
    const video = document.createElement('video');
    video.playsInline = true;
    video.muted = true;

    const ctx = canvas.getContext('2d');
    if (!ctx) return false;

    this.sessions.set(id, {
      refCount: 1,
      ws: null,
      stream: null,
      sendTimer: null,
      video,
      canvas,
      ctx,
      minIntervalMs: Math.round(1000 / fps),
      jpegQuality: 0.68,
    });
    return true;
  }

  release(feedId: string): void {
    const id = feedId.trim();
    const session = this.sessions.get(id);
    if (!session) return;
    session.refCount -= 1;
    if (session.refCount > 0) return;
    this.stopSession(session);
    this.sessions.delete(id);
  }

  async start(feedId: string): Promise<void> {
    const id = feedId.trim();
    const session = this.sessions.get(id);
    if (!session || session.ws) return;

    if (!navigator.mediaDevices?.getUserMedia) {
      throw new Error('BROWSER_INGEST.UNSUPPORTED');
    }

    session.stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: 'user' }, width: { ideal: 1280 }, height: { ideal: 720 } },
      audio: false,
    });
    session.video.srcObject = session.stream;
    await session.video.play();

    const w = session.video.videoWidth;
    const h = session.video.videoHeight;
    const maxW = 854;
    const scale = w > maxW ? maxW / w : 1;
    const nw = Math.round(w * scale);
    const nh = Math.round(h * scale);
    if (session.canvas.width !== nw) session.canvas.width = nw;
    if (session.canvas.height !== nh) session.canvas.height = nh;

    const token = this.tokenService.getToken();
    if (!token) {
      throw new Error('BROWSER_INGEST.NOT_LOGGED_IN');
    }

    const wsUrl = `${environment.wsUrl}/browser-ingest/${id}?token=${encodeURIComponent(token)}`;
    const ws = new WebSocket(wsUrl);
    ws.binaryType = 'arraybuffer';
    await new Promise<void>((resolve, reject) => {
      ws.onopen = () => resolve();
      ws.onerror = () => reject(new Error('BROWSER_INGEST.WS_FAILED'));
    });
    session.ws = ws;

    session.sendTimer = setInterval(() => {
      const s = this.sessions.get(id);
      if (!s?.ws || s.ws.readyState !== WebSocket.OPEN) return;
      if (s.video.readyState < HTMLMediaElement.HAVE_CURRENT_DATA) return;
      s.ctx.drawImage(s.video, 0, 0, s.canvas.width, s.canvas.height);
      s.canvas.toBlob(
        (blob) => {
          if (!blob || !s.ws || s.ws.readyState !== WebSocket.OPEN) return;
          void blob.arrayBuffer().then((buf) => s.ws!.send(buf));
        },
        'image/jpeg',
        s.jpegQuality,
      );
    }, session.minIntervalMs);
  }

  isActive(feedId: string): boolean {
    const session = this.sessions.get(feedId.trim());
    return !!session?.ws && session.ws.readyState === WebSocket.OPEN;
  }

  hasSession(feedId: string): boolean {
    return this.sessions.has(feedId.trim());
  }

  private stopSession(session: IngestSession): void {
    if (session.sendTimer != null) {
      clearInterval(session.sendTimer);
      session.sendTimer = null;
    }
    if (session.ws) {
      try {
        session.ws.close(1000, 'ingest release');
      } catch {
        /* ignore */
      }
      session.ws = null;
    }
    session.video.srcObject = null;
    session.stream?.getTracks().forEach((t) => t.stop());
    session.stream = null;
  }
}
