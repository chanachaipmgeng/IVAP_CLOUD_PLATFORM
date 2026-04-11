import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import { environment } from '../../../environments/environment';
import { TokenService } from './token.service';

@Injectable({ providedIn: 'root' })
export class WebSocketService {
  private tokenService = inject(TokenService);

  connectStream(pipelineId: string): Observable<Blob> {
    return new Observable((subscriber) => {
      const token = this.tokenService.getToken();
      const url = `${environment.wsUrl}/stream/${pipelineId}?token=${token}`;
      const ws = new WebSocket(url);
      ws.binaryType = 'blob';

      ws.onmessage = (event) => subscriber.next(event.data as Blob);
      ws.onerror = (err) => subscriber.error(err);
      ws.onclose = () => subscriber.complete();

      return () => {
        if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
          ws.close();
        }
      };
    });
  }

  connectEvents(): Observable<Record<string, unknown>> {
    return new Observable((subscriber) => {
      const token = this.tokenService.getToken();
      const url = `${environment.wsUrl}/events?token=${token}`;
      const ws = new WebSocket(url);

      ws.onmessage = (event) => {
        try {
          subscriber.next(JSON.parse(event.data));
        } catch {
          // skip malformed JSON
        }
      };
      ws.onerror = (err) => subscriber.error(err);
      ws.onclose = () => subscriber.complete();

      return () => {
        if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
          ws.close();
        }
      };
    });
  }
}
