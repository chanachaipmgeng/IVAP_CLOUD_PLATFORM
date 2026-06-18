import { Component, HostListener, inject, OnInit, signal, ViewEncapsulation } from '@angular/core';
import { Title } from '@angular/platform-browser';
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
import { LandingCtaComponent } from './landing-cta.component';
import { AuroraBackdropComponent } from '../../shared/components/aurora-backdrop/aurora-backdrop.component';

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

  headerScrolled = signal(false);

  ngOnInit(): void {
    this.title.setTitle('IVAP Vision');
    if (typeof window !== 'undefined') {
      AOS.init({
        duration: 800,
        once: true,
        offset: 50,
      });
    }
  }

  @HostListener('window:scroll')
  onScroll(): void {
    this.headerScrolled.set(window.scrollY > 24);
  }
}
