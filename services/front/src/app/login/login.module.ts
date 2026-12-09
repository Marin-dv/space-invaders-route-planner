import { CommonModule } from '@angular/common';
import { NgModule } from '@angular/core';
import { Login } from './login';

@NgModule({
  declarations: [Login],
  imports: [CommonModule],
  exports: [Login],
})
export class LoginModule {}
