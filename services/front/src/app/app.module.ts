import { NgModule, provideBrowserGlobalErrorListeners } from '@angular/core';
import { BrowserModule } from '@angular/platform-browser';
import { RouterModule } from '@angular/router';
import { App } from './app';
import { routes } from './app.routes';
import { SearchBarModule } from './search-bar/search-bar.module';

@NgModule({
  declarations: [App],
  imports: [BrowserModule, RouterModule.forRoot(routes), SearchBarModule],
  providers: [provideBrowserGlobalErrorListeners()],
  bootstrap: [App],
})
export class AppModule {}
