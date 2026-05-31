import { Injectable, inject } from '@angular/core';
import { Observable, timer, Subject } from 'rxjs';
import { filter, retry, shareReplay } from 'rxjs/operators';
import { environment } from '../../../environments/environment';
import { TokenService } from './token.service';
import { BboxOverlayFrame } from '../models/bbox-overlay.model';

/** Multiplexed pipeline WebSocket: binary JPEG + optional JSON detection metadata. */
export type PipelineStreamMessage =
  | { kind: 'frame'; blob: Blob }
  | { kind: 'detections'; frame: BboxOverlayFrame };

@Injectable({ providedIn: 'root' })
export class WebSocketService {
  private tokenService = inject(TokenService);

  /** สาย `/events` เดียวต่อแอป — subscriber หลายตัวแชร์ WebSocket เดียว (กรอง pipeline ฝั่ง client) */
  private sharedCompanyEvents$: Observable<Record<string, unknown>> | null = null;

  public readonly wsReconnected$ = new Subject<void>();
  private _wasDisconnected = false;

  private createWebSocketObservable<T>(urlFactory: () => string, binaryType?: BinaryType): Observable<T> {
    return new Observable<T>((subscriber: any) => {
      const url = urlFactory();
      const ws = new WebSocket(url);
      if (binaryType) ws.binaryType = binaryType;

      ws.onopen = () => {
        if (this._wasDisconnected) {
          this.wsReconnected$.next();
        }
        this._wasDisconnected = false;
      };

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
        this._wasDisconnected = true;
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
        count: environment.wsMaxRetries ?? 10,
        delay: (error: any, retryCount: number) => {
          const cap = environment.wsMaxRetries ?? 10;
          console.warn(`WebSocket retry ${retryCount}/${cap} after error:`, error?.message ?? error);
          // Exponential backoff: 1s, 2s, 4s, 8s, 16s, max 30s
          const delayMs = Math.min(Math.pow(2, retryCount - 1) * 1000, 30000);
          return timer(delayMs);
        },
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

  /**
   * Pipeline live view: same WS as ``connectStream`` but also emits JSON detection
   * metadata (text frames) so the bbox overlay does not need a second connection.
   */
  connectPipelineStream(pipelineId: string): Observable<PipelineStreamMessage> {
    return new Observable<PipelineStreamMessage>((subscriber) => {
      const token = this.tokenService.getToken();
      const q = encodeURIComponent(token ?? '');
      const ws = new WebSocket(`${environment.wsUrl}/stream/${pipelineId}?token=${q}`);
      ws.binaryType = 'blob';

      ws.onopen = () => {
        if (this._wasDisconnected) {
          this.wsReconnected$.next();
        }
        this._wasDisconnected = false;
      };

      ws.onmessage = (event) => {
        const data = event.data;
        if (data instanceof Blob) {
          subscriber.next({ kind: 'frame', blob: data });
          return;
        }
        if (typeof data === 'string') {
          try {
            subscriber.next({ kind: 'detections', frame: JSON.parse(data) as BboxOverlayFrame });
          } catch {
            // skip malformed JSON sidecar
          }
        }
      };

      ws.onerror = (err) => {
        console.error('WebSocket error:', err);
        subscriber.error(err);
      };

      ws.onclose = (event) => {
        this._wasDisconnected = true;
        if (!event.wasClean) {
          subscriber.error(new Error(`WebSocket closed unexpectedly: ${event.code} ${event.reason}`));
        } else {
          subscriber.complete();
        }
      };

      return () => {
        if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
          ws.close(1000, 'client disconnect');
        }
      };
    }).pipe(
      retry({
        count: environment.wsMaxRetries ?? 10,
        delay: (error: unknown, retryCount: number) => {
          const cap = environment.wsMaxRetries ?? 10;
          console.warn(`WebSocket retry ${retryCount}/${cap} after error:`, (error as Error)?.message ?? error);
          const delayMs = Math.min(Math.pow(2, retryCount - 1) * 1000, 30000);
          return timer(delayMs);
        },
      }),
    );
  }

  /**
   * Per-frame detection metadata for the smooth client-rendered bbox overlay
   * (`/ws/detections/{pipelineId}`). Emits normalized, stable-id boxes the
   * overlay canvas animates on top of the video. Auto-reconnects like the
   * stream so it survives transient drops.
   */
  connectDetections(pipelineId: string): Observable<BboxOverlayFrame> {
    return this.createWebSocketObservable<BboxOverlayFrame>(() => {
      const token = this.tokenService.getToken();
      const q = encodeURIComponent(token ?? '');
      return `${environment.wsUrl}/detections/${pipelineId}?token=${q}`;
    });
  }

  /** Camera registration preview: single connection, no auto-retry (avoid hammering worker). */
  connectCameraPreview(sessionId: string): Observable<Blob> {
    return new Observable<Blob>((subscriber) => {
      const token = this.tokenService.getToken();
      const ws = new WebSocket(
        `${environment.wsUrl}/camera-preview/${sessionId}?token=${encodeURIComponent(token ?? '')}`,
      );
      ws.binaryType = 'blob';
      let frameCount = 0;
      ws.onopen = () => {
        // #region agent log
        fetch('http://127.0.0.1:7796/ingest/123b31d4-061c-4d52-8de2-7a876a0e08c3',{method:'POST',headers:{'Content-Type':'application/json','X-Debug-Session-Id':'f34158'},body:JSON.stringify({sessionId:'f34158',location:'websocket.service.ts:connectCameraPreview.onopen',message:'camera preview WS open',data:{sessionId,wsUrl:`${environment.wsUrl}/camera-preview/${sessionId}`},timestamp:Date.now(),hypothesisId:'D',runId:'pre-fix'})}).catch(()=>{});
        // #endregion
      };
      ws.onmessage = (event) => {
        frameCount += 1;
        if (frameCount === 1) {
          // #region agent log
          const blob = event.data as Blob;
          fetch('http://127.0.0.1:7796/ingest/123b31d4-061c-4d52-8de2-7a876a0e08c3',{method:'POST',headers:{'Content-Type':'application/json','X-Debug-Session-Id':'f34158'},body:JSON.stringify({sessionId:'f34158',location:'websocket.service.ts:connectCameraPreview.onmessage',message:'first WS blob',data:{sessionId,blobSize:blob?.size??0,blobType:blob?.type??null},timestamp:Date.now(),hypothesisId:'B',runId:'pre-fix'})}).catch(()=>{});
          // #endregion
        }
        subscriber.next(event.data as Blob);
      };
      ws.onerror = () => {
        // #region agent log
        fetch('http://127.0.0.1:7796/ingest/123b31d4-061c-4d52-8de2-7a876a0e08c3',{method:'POST',headers:{'Content-Type':'application/json','X-Debug-Session-Id':'f34158'},body:JSON.stringify({sessionId:'f34158',location:'websocket.service.ts:connectCameraPreview.onerror',message:'camera preview WS error',data:{sessionId,readyState:ws.readyState},timestamp:Date.now(),hypothesisId:'C',runId:'pre-fix'})}).catch(()=>{});
        // #endregion
        subscriber.error(new Error('WebSocket error'));
      };
      ws.onclose = (event) => {
        // #region agent log
        fetch('http://127.0.0.1:7796/ingest/123b31d4-061c-4d52-8de2-7a876a0e08c3',{method:'POST',headers:{'Content-Type':'application/json','X-Debug-Session-Id':'f34158'},body:JSON.stringify({sessionId:'f34158',location:'websocket.service.ts:connectCameraPreview.onclose',message:'camera preview WS closed',data:{sessionId,code:event.code,reason:event.reason,wasClean:event.wasClean,framesReceived:frameCount},timestamp:Date.now(),hypothesisId:'C',runId:'pre-fix'})}).catch(()=>{});
        // #endregion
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

  /**
   * Events แชร์ WebSocket เดียว — ไม่ส่ง `pipeline_id` ใน URL (ลด connection ซ้ำกับ layout)
   * ถ้าส่ง `pipelineId` จะกรองข้อความฝั่ง client ให้เทียบเท่าเดิม
   */
  connectEvents(pipelineId?: string): Observable<Record<string, unknown>> {
    const shared = this.getSharedCompanyEvents();
    const id = pipelineId?.trim();
    if (!id) {
      return shared;
    }
    return shared.pipe(filter((e) => String(e['pipeline_id'] ?? '') === id));
  }

  /** เรียกเมื่อ logout (หรือต้องการบังคับสร้างสายใหม่ด้วย token ใหม่) — cache ถัดไป subscribe จะเปิด WS ใหม่ */
  resetSharedEventsConnection(): void {
    this.sharedCompanyEvents$ = null;
  }

  private getSharedCompanyEvents(): Observable<Record<string, unknown>> {
    if (!this.sharedCompanyEvents$) {
      this.sharedCompanyEvents$ = this.createWebSocketObservable<Record<string, unknown>>(() => {
        const token = this.tokenService.getToken();
        return `${environment.wsUrl}/events?token=${encodeURIComponent(token ?? '')}`;
      }).pipe(shareReplay({ bufferSize: 1, refCount: true }));
    }
    return this.sharedCompanyEvents$;
  }

  /** สาย `/pipeline-status` ใหม่สำหรับ P2 แยกจาก `/events` หลัก เพื่อลดภาระหน้า UI */
  connectPipelineStatus(): Observable<Record<string, unknown>> {
    return this.createWebSocketObservable<Record<string, unknown>>(() => {
      const token = this.tokenService.getToken();
      return `${environment.wsUrl}/pipeline-status?token=${encodeURIComponent(token ?? '')}`;
    });
  }

  /** Phase 2.2 — live training log/progress events for a single job. */
  connectTrainingLog(jobId: string): Observable<Record<string, unknown>> {
    return this.createWebSocketObservable<Record<string, unknown>>(() => {
      const token = this.tokenService.getToken();
      return `${environment.wsUrl}/training-log/${jobId}?token=${encodeURIComponent(token ?? '')}`;
    });
  }
}
