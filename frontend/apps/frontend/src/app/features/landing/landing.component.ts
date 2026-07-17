import { Component, HostListener, inject, OnInit, signal, ViewEncapsulation } from '@angular/core';
import { Meta, Title } from '@angular/platform-browser';
import { TranslateService } from '@ngx-translate/core';
import * as AOS from 'aos';
import { LandingHeaderComponent } from './landing-header.component';
import { LandingHeroComponent } from './landing-hero.component';
import { LandingFeaturesComponent } from './landing-features.component';
import { LandingGalleryComponent } from './landing-gallery.component';
import { LandingHowItWorksComponent } from './landing-how-it-works.component';
import { LandingAboutComponent } from './landing-about.component';
import { LandingSolutionsComponent } from './landing-solutions.component';
import { LandingUsecasesComponent } from './landing-usecases.component';
import { LandingFooterComponent } from './landing-footer.component';
import { LandingTrustedComponent } from './landing-trusted.component';
import { LandingEnterpriseComponent } from './landing-enterprise.component';
import { LandingTestimonialsComponent } from './landing-testimonials.component';
import { LandingPricingComponent } from './landing-pricing.component';
import { LandingFaqComponent } from './landing-faq.component';
import { LandingCtaComponent } from './landing-cta.component';
import { AuroraBackdropComponent } from '@app/shared/components/aurora-backdrop/aurora-backdrop.component';

@Component({
  selector: 'app-landing',
  standalone: true,
  imports: [
    AuroraBackdropComponent,
    LandingHeaderComponent,
    LandingHeroComponent,
    LandingFeaturesComponent,
    LandingGalleryComponent,
    LandingHowItWorksComponent,
    LandingAboutComponent,
    LandingSolutionsComponent,
    LandingUsecasesComponent,
    LandingTrustedComponent,
    LandingEnterpriseComponent,
    LandingTestimonialsComponent,
    LandingPricingComponent,
    LandingFaqComponent,
    LandingCtaComponent,
    LandingFooterComponent,
  ],
  templateUrl: './landing.component.html',
  styleUrl: './landing.component.scss',
  // No encapsulation so the landing chrome (`_landing-page.scss`, @use'd below)
  // can style the child section components — but only when this lazy route is
  // loaded, keeping the marketing CSS out of the global app bundle.
  encapsulation: ViewEncapsulation.None,
})
export class LandingComponent implements OnInit {
  private title = inject(Title);
  private meta = inject(Meta);
  private translate = inject(TranslateService);

  headerScrolled = signal(false);

  ngOnInit(): void {
    this.applyMeta();
    // Re-apply on language switch so the title/description follow the locale.
    this.translate.onLangChange.subscribe(() => this.applyMeta());
    if (typeof window !== 'undefined') {
      AOS.init({
        duration: 800,
        once: true,
        offset: 50,
      });
    }
  }

  /** SEO title + description, localized. Static fallbacks live in index.html. */
  private applyMeta(): void {
    this.translate
      .get(['LANDING.META_TITLE', 'LANDING.META_DESCRIPTION'])
      .subscribe((t: Record<string, string>) => {
        const title = t['LANDING.META_TITLE'];
        const description = t['LANDING.META_DESCRIPTION'];
        this.title.setTitle(title);
        this.meta.updateTag({ name: 'description', content: description });
        this.meta.updateTag({ property: 'og:title', content: title });
        this.meta.updateTag({ property: 'og:description', content: description });
        this.meta.updateTag({ name: 'twitter:title', content: title });
        this.meta.updateTag({ name: 'twitter:description', content: description });
      });
  }

  @HostListener('window:scroll')
  onScroll(): void {
    this.headerScrolled.set(window.scrollY > 24);
  }
}
