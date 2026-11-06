import {
  ApplicationConfig,
  provideBrowserGlobalErrorListeners,
  provideZonelessChangeDetection,
  importProvidersFrom,
  ErrorHandler,
} from '@angular/core';
import { provideRouter, withInMemoryScrolling } from '@angular/router';
import { provideHttpClient, withFetch, withInterceptors } from '@angular/common/http';
import { provideAnimations } from '@angular/platform-browser/animations';
import { provideServiceWorker } from '@angular/service-worker';
import { provideToastr } from 'ngx-toastr';
import { provideEchartsCore } from 'ngx-echarts';
import {
  provideTranslateService,
  provideMissingTranslationHandler,
} from '@ngx-translate/core';
import { provideTranslateHttpLoader } from '@ngx-translate/http-loader';
import { MarkdownModule } from 'ngx-markdown';
import { HttpClient } from '@angular/common/http';
import { provideLuxonDateAdapter } from '@angular/material-luxon-adapter';
import { MAT_DATE_FORMATS } from '@angular/material/core';
import { MatPaginatorIntl } from '@angular/material/paginator';

import { routes } from './app.routes';
import { IvapPaginatorIntlService } from './core/i18n/ivap-paginator-intl.service';
import { IVAP_LUXON_DATE_FORMATS } from './core/config/luxon-date-formats';
import { cacheInterceptor } from './core/interceptors/cache.interceptor';
import { authInterceptor } from './core/interceptors/auth.interceptor';
import { errorInterceptor } from './core/interceptors/error.interceptor';
import { GlobalErrorHandler } from './core/errors/global-error-handler';
import { IvapMissingTranslationHandler } from './core/i18n/missing-translation-handler';
import { APP_M3_TOASTR_DEFAULTS } from './core/dialog/app-dialog-defaults';

export const appConfig: ApplicationConfig = {
  providers: [
    { provide: ErrorHandler, useClass: GlobalErrorHandler },
    provideBrowserGlobalErrorListeners(),
    provideZonelessChangeDetection(),
    provideRouter(
      routes,
      withInMemoryScrolling({
        scrollPositionRestoration: 'top',
        anchorScrolling: 'enabled',
      }),
    ),
    provideHttpClient(
      withFetch(),
      withInterceptors([cacheInterceptor, authInterceptor, errorInterceptor]),
    ),
    provideAnimations(),
    provideLuxonDateAdapter(),
    { provide: MAT_DATE_FORMATS, useValue: IVAP_LUXON_DATE_FORMATS },
    { provide: MatPaginatorIntl, useExisting: IvapPaginatorIntlService },
    provideToastr({
      positionClass: 'toast-top-right',
      maxOpened: 5,
      newestOnTop: true,
      timeOut: 5000,
      extendedTimeOut: 2000,
      easeTime: 320,
      preventDuplicates: true,
      progressBar: true,
      closeButton: true,
      enableHtml: false,
      ...APP_M3_TOASTR_DEFAULTS,
    }),
    provideEchartsCore({
      echarts: () => import('./core/echarts/register-echarts').then((m) => m.echarts),
    }),
    provideTranslateService({
      fallbackLang: 'th',
      loader: provideTranslateHttpLoader({ prefix: '/assets/i18n/', suffix: '.json' }),
      missingTranslationHandler: provideMissingTranslationHandler(
        IvapMissingTranslationHandler,
      ),
    }),
    importProvidersFrom(MarkdownModule.forRoot({ loader: HttpClient })),
    // Registration is gated at runtime by ENABLE_PWA via PwaService.bootstrap().
    provideServiceWorker('ngsw-worker.js', {
      enabled: false,
      registrationStrategy: 'registerWhenStable:30000',
    }),
  ],
};
