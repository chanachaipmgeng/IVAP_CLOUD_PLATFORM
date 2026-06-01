import { Component } from '@angular/core';

/** Fixed aurora + grid layer for app shells (tenant / superadmin main). */
@Component({
  selector: 'app-aurora-backdrop',
  standalone: true,
  template: `
    <div class="aurora-backdrop" aria-hidden="true">
      <div class="aurora-backdrop__bg"></div>
      <div class="aurora-backdrop__grid"></div>
      <div class="aurora-backdrop__orb aurora-backdrop__orb--1"></div>
      <div class="aurora-backdrop__orb aurora-backdrop__orb--2"></div>
      <div class="aurora-backdrop__orb aurora-backdrop__orb--3"></div>
    </div>
  `,
  styleUrl: './aurora-backdrop.component.scss',
})
export class AuroraBackdropComponent {}
