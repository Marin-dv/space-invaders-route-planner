import { CommonModule } from '@angular/common';
import { NgModule } from '@angular/core';
import { GoogleMapsModule } from '@angular/google-maps';
import { SearchBar } from './search-bar';

@NgModule({
  declarations: [SearchBar],
  imports: [CommonModule, GoogleMapsModule],
  exports: [SearchBar],
})
export class SearchBarModule {}
