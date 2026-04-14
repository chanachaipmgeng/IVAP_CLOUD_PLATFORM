import { Injectable, inject } from '@angular/core';
import { Observable, timer } from 'rxjs';
import { retry } from 'rxjs/operators';
import { environment } from '../../../environments/environment';
import { TokenService } from './token.service';

@Injectable({ providedIn: 'root' })
export class WebSocketService {
  private tokenService = inject(TokenService);

  private createWebSocketObservable<T>(urlFactory: () => string, binaryType?: BinaryType): Observable<T> {
    return new Observable<T>((subscriber: any) => {
      const url = urlFactory();
      const ws = new WebSocket(url);
      if (binaryType) ws.binaryType = binaryType;

      ws.onmessage = (event) => {
        if (binaryType === 'blob') {
          subscriber.next(event.data as T);
        } else {
          try {
            subscriber.next(JSON.parse(event.data) as T);
          } catch {
            // skip malformed JSON
          }
        }
      };
      
      ws.onerror = (err) => {
        console.error('WebSocket error:', err);
        subscriber.error(err);
      };
      
      ws.onclose = (event) => {
        if (!event.wasClean) {
           subscriber.error(new Error(`WebSocket closed unexpectedly: ${event.code} ${event.reason}`));
        } else {
           subscriber.complete();
        }
      };

      return () => {
        if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
          ws.close();
        }
      };
    }).pipe(
      retry({
        delay: (error: any, retryCount: number) => {
          console.log(`WebSocket retry attempt ${retryCount}...`);
          // Exponential backoff: 1s, 2s, 4s, 8s, 16s, max 30s
          const delayMs = Math.min(Math.pow(2, retryCount - 1) * 1000, 30000);
          return timer(delayMs);
        }
      })
    );
  }

  connectStream(pipelineId: string): Observable<Blob> {
    return this.createWebSocketObservable<Blob>(() => {
      const token = this.tokenService.getToken();
      const q = encodeURIComponent(token ?? '');
      return `${environment.wsUrl}/stream/${pipelineId}?token=${q}`;
    }, 'blob');
  }

  /** Camera registration preview: single connection, no auto-retry (avoid hammering worker). */
  connectCameraPreview(sessionId: string): Observable<Blob> {
    return new Observable<Blob>((subscriber) => {
      const token = this.tokenService.getToken();
      const ws = new WebSocket(
        `${environment.wsUrl}/camera-preview/${sessionId}?token=${encodeURIComponent(token ?? '')}`,
      );
      ws.binaryType = 'blob';
      ws.onmessage = (event) => subscriber.next(event.data as Blob);
      ws.onerror = () => subscriber.error(new Error('WebSocket error'));
      ws.onclose = (event) => {
        if (event.wasClean) {
          subscriber.complete();
        } else {
          subscriber.error(
            new Error(`WebSocket closed: ${event.code} ${event.reason || ''}`),
          );
        }
      };
      return () => {
        if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
          ws.close();
        }
      };
    });
  }

  connectEvents(pipelineId?: string): Observable<Record<string, unknown>> {
    return this.createWebSocketObservable<Record<string, unknown>>(() => {
      const token = this.tokenService.getToken();
      let url = `${environment.wsUrl}/events?token=${encodeURIComponent(token ?? '')}`;
      if (pipelineId) {
        url += `&pipeline_id=${encodeURIComponent(pipelineId)}`;
      }
      return url;
    });
  }
}
