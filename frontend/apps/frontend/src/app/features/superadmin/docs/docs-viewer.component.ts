import { Component, inject, signal, Input, OnChanges, SimpleChanges, OnInit } from '@angular/core';
import { DomSanitizer, SafeResourceUrl } from '@angular/platform-browser';
import { TranslateModule } from '@ngx-translate/core';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatIconModule } from '@angular/material/icon';
import { animate, style, transition, trigger } from '@angular/animations';
import { ActivatedRoute } from '@angular/router';
import { MarkdownModule } from 'ngx-markdown';

@Component({
  selector: 'app-docs-viewer',
  standalone: true,
  imports: [TranslateModule, MatProgressSpinnerModule, MatIconModule, MarkdownModule],
  host: { class: 'flex-1 block w-full' },
  template: `
    <div class="w-full h-full relative flex flex-col" [@fadeIn]="'in'">
      @if (isLoading()) {
        <div class="absolute inset-0 flex items-center justify-center bg-black/5 z-10">
          <mat-spinner diameter="40"></mat-spinner>
        </div>
      }
      
      @if (hasError()) {
        <div class="absolute inset-0 flex flex-col items-center justify-center bg-[#0a0e17] z-10 text-gray-500">
          <mat-icon class="!text-5xl mb-4 text-gray-400">broken_image</mat-icon>
          <p class="text-lg font-medium">{{ 'DOCS_HUB.LOAD_ERROR' | translate }}</p>
        </div>
      }

      @if (safeUrl() && !isMarkdown()) {
        <iframe
          [src]="safeUrl()"
          class="w-full h-full border-0 flex-1 bg-transparent"
          (load)="onIframeLoad()"
          (error)="onIframeError()"
        ></iframe>
      }

      @if (docPath && isMarkdown()) {
        <div class="flex-1 w-full h-full overflow-y-auto p-6 md:p-10 bg-transparent text-[#e2e8f0]">
          <markdown
            class="prose prose-invert max-w-[900px] mx-auto prose-indigo"
            [src]="docPath"
            (load)="onMarkdownLoad()"
            (error)="onMarkdownError($event)"
          ></markdown>
        </div>
      }
    </div>
  `,
  animations: [
    trigger('fadeIn', [
      transition(':enter', [
        style({ opacity: 0, transform: 'translateY(10px)' }),
        animate('300ms ease-out', style({ opacity: 1, transform: 'translateY(0)' }))
      ])
    ])
  ]
})
export class DocsViewerComponent implements OnInit, OnChanges {
  private sanitizer = inject(DomSanitizer);
  private route = inject(ActivatedRoute);

  /** Passed from router data or route params. Expected format: '/docs/product-hub/ivap-product-overview.html' */
  @Input() docPath?: string;

  safeUrl = signal<SafeResourceUrl | null>(null);
  isLoading = signal(true);
  hasError = signal(false);
  isMarkdown = signal(false);

  ngOnInit() {
    // If not provided via input, try to get from route data
    this.route.data.subscribe(data => {
      if (!this.docPath && data['docPath']) {
        this.docPath = data['docPath'];
        this.updateUrl();
      }
    });
  }

  ngOnChanges(changes: SimpleChanges): void {
    if (changes['docPath']) {
      this.updateUrl();
    }
  }

  private updateUrl() {
    this.isLoading.set(true);
    this.hasError.set(false);
    
    if (this.docPath) {
      if (this.docPath.endsWith('.md')) {
        this.isMarkdown.set(true);
        this.safeUrl.set(null);
      } else {
        this.isMarkdown.set(false);
        this.safeUrl.set(this.sanitizer.bypassSecurityTrustResourceUrl(this.docPath));
      }
    } else {
      this.safeUrl.set(null);
      this.hasError.set(true);
      this.isLoading.set(false);
    }
  }

  onIframeLoad() {
    this.isLoading.set(false);
  }

  onIframeError() {
    this.isLoading.set(false);
    this.hasError.set(true);
  }
  
  onMarkdownLoad() {
    this.isLoading.set(false);
  }

  onMarkdownError(error: unknown) {
    console.error('Failed to load markdown', error);
    this.isLoading.set(false);
    this.hasError.set(true);
  }
}
