import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { NgModule, provideBrowserGlobalErrorListeners } from '@angular/core';
import { BrowserModule } from '@angular/platform-browser';
import { RouterModule } from '@angular/router';
import { App } from './app';
import { routes } from './app.routes';
import { jwtInterceptor } from './auth.service';
import { LoginModule } from './login/login.module';
import { SearchBarModule } from './search-bar/search-bar.module';

@NgModule({
  declarations: [App],
  imports: [BrowserModule, RouterModule.forRoot(routes), SearchBarModule, LoginModule],
  providers: [
    provideBrowserGlobalErrorListeners(),
    provideHttpClient(withInterceptors([jwtInterceptor])),
  ],
  bootstrap: [App],
})
export class AppModule {}
