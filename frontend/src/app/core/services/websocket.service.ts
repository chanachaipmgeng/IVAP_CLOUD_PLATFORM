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
      return `${environment.wsUrl}/stream/${pipelineId}?token=${token}`;
    }, 'blob');
  }

  connectEvents(): Observable<Record<string, unknown>> {
    return this.createWebSocketObservable<Record<string, unknown>>(() => {
      const token = this.tokenService.getToken();
      return `${environment.wsUrl}/events?token=${token}`;
    });
  }
}
