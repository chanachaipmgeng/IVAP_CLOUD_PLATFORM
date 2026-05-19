import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { TokenService } from '../services/token.service';

/** อนุญาตเฉพาะ company_admin หรือ superadmin (เช่น เปิด tenant พร้อม ``?company_id=``). */
export const companyAdminGuard: CanActivateFn = () => {
  const token = inject(TokenService);
  const router = inject(Router);
  const role = token.getRole();
  if (role === 'company_admin' || role === 'superadmin') {
    return true;
  }
  router.navigate(['/app/dashboard']);
  return false;
};
