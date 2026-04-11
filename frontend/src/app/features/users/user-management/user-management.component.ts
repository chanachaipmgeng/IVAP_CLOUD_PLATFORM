import { Component, inject, OnInit } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatChipsModule } from '@angular/material/chips';
import { UserService } from '../../../core/services/user.service';
import { UserResponse } from '../../../core/models';
import { TokenService } from '../../../core/services/token.service';

@Component({
  selector: 'app-user-management',
  standalone: true,
  imports: [RouterLink, MatTableModule, MatButtonModule, MatIconModule, MatChipsModule],
  templateUrl: './user-management.component.html',
})
export class UserManagementComponent implements OnInit {
  private userService = inject(UserService);
  private tokenService = inject(TokenService);
  users: UserResponse[] = [];
  total = 0;
  displayedColumns = ['full_name', 'email', 'role', 'is_active', 'actions'];

  ngOnInit(): void {
    const companyId = this.tokenService.getCompanyId() ?? undefined;
    this.userService.list({ company_id: companyId }).subscribe({
      next: (data) => {
        this.users = data.items;
        this.total = data.total;
      },
    });
  }
}
