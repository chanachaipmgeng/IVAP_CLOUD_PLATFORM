import { Component } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';

@Component({
  selector: 'app-not-found',
  standalone: true,
  imports: [RouterLink, MatButtonModule, MatIconModule],
  template: `
    <div class="min-h-screen flex flex-col items-center justify-center bg-[#0a0e17] text-center px-4">
      <p class="text-8xl font-bold font-mono text-cyan-500/30 mb-2">404</p>
      <h1 class="text-2xl font-semibold text-gray-200 mb-2">ไม่พบหน้าที่ต้องการ</h1>
      <p class="text-gray-500 mb-8 max-w-md">URL ที่คุณเข้าถึงอาจถูกเปลี่ยนแปลง ลบออก หรือไม่เคยมีอยู่ในระบบ</p>
      <a mat-flat-button color="primary" routerLink="/app/dashboard">
        <mat-icon>home</mat-icon>
        กลับหน้าหลัก
      </a>
    </div>
  `,
})
export class NotFoundComponent {}
