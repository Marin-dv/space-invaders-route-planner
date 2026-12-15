import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Component, ElementRef, HostListener, inject, signal } from '@angular/core';
import { finalize } from 'rxjs';
import { AuthService } from '../auth.service';

type AuthMode = 'login' | 'signup';

type LoginResponse = {
  access_token: string;
};

type AuthMessage = {
  kind: 'success' | 'error';
  text: string;
};

@Component({
  selector: 'app-login',
  styleUrl: './login.css',
  templateUrl: './login.html',
  standalone: false,
})
export class Login {
  private readonly http = inject(HttpClient);
  private readonly auth = inject(AuthService);
  private readonly host = inject(ElementRef<HTMLElement>);
  private readonly usersApiUrl = 'http://localhost:3202';

  readonly activeMode = signal<AuthMode | null>(null);
  readonly userId = signal('');
  readonly name = signal('');
  readonly currentUser = this.auth.currentUser;
  readonly submitting = signal(false);
  readonly message = signal<AuthMessage | null>(null);

  logout(): void {
    this.auth.clearSession();
  }

  toggleForm(mode: AuthMode): void {
    this.activeMode.set(this.activeMode() === mode ? null : mode);
    this.message.set(null);
  }

  closeForm(): void {
    this.activeMode.set(null);
    this.message.set(null);
  }

  @HostListener('document:click', ['$event'])
  closeOnOutsideClick(event: MouseEvent): void {
    if (this.activeMode() && event.target instanceof Node && !this.host.nativeElement.contains(event.target)) {
      this.closeForm();
    }
  }

  @HostListener('document:keydown.escape')
  closeOnEscape(): void {
    this.closeForm();
  }

  submit(event: Event): void {
    event.preventDefault();
    if (this.submitting()) {
      return;
    }

    const mode = this.activeMode();
    const id = this.userId().trim();
    const name = this.name().trim();
    if (!mode || !id || (mode === 'signup' && !name)) {
      this.message.set({
        kind: 'error',
        text: mode === 'signup' ? 'Enter a user ID and name.' : 'Enter your user ID.',
      });
      return;
    }

    this.message.set(null);
    this.submitting.set(true);

    if (mode === 'signup') {
      this.http
        .post(`${this.usersApiUrl}/signup`, { id, name })
        .pipe(finalize(() => this.submitting.set(false)))
        .subscribe({
          next: () => {
            this.userId.set(id);
            this.activeMode.set('login');
            this.message.set({
              kind: 'success',
              text: 'Account created. Sign in with your new user ID.',
            });
          },
          error: (error: unknown) => this.showError(error),
        });
      return;
    }

    this.http
      .post<LoginResponse>(
        `${this.usersApiUrl}/login`,
        null,
        {
          headers: { 'X-User-Id': id },
        },
      )
      .pipe(finalize(() => this.submitting.set(false)))
      .subscribe({
        next: (response) => {
          if (!response.access_token) {
            this.message.set({
              kind: 'error',
              text: 'The server did not return an access token. Please try again.',
            });
            return;
          }

          this.auth.setSession(id, response.access_token);
          this.closeForm();
        },
        error: (error: unknown) => this.showError(error),
      });
  }

  private showError(error: unknown): void {
    let text = 'Something went wrong. Please try again.';

    if (error instanceof HttpErrorResponse) {
      const body: unknown = error.error;
      if (typeof body === 'string') {
        text = body;
      } else if (
        body &&
        typeof body === 'object' &&
        'error' in body &&
        typeof body.error === 'string'
      ) {
        text = body.error;
      } else if (error.status === 0) {
        text = 'Could not reach the user service. Check that it is running and try again.';
      }
    }

    this.message.set({ kind: 'error', text });
  }
}
