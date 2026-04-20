import { Component } from '@angular/core';
import { RouterLink } from '@angular/router';
import { MatIconModule } from '@angular/material/icon';
import { TranslateModule } from '@ngx-translate/core';

@Component({
  selector: 'app-live-hub',
  standalone: true,
  imports: [RouterLink, MatIconModule, TranslateModule],
  templateUrl: './live-hub.component.html',
})
export class LiveHubComponent {}
