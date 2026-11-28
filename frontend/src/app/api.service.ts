import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

export interface FormatRule { label: string; ratio: string; w: number; h: number; kind: 'image' | 'video'; max_s?: number; }
export type FormatMap = Record<string, Record<string, FormatRule>>;
export interface Caption { hook: string; caption: string; hashtags: string[]; source: 'ai' | 'template'; }
export interface Job {
  id: string; status: 'queued' | 'processing' | 'done' | 'failed'; stage: string; progress: number;
  input_type: string; source: string; platform: string; fmt: string; fit: string;
  output_kind: 'image' | 'video' | null; width: number | null; height: number | null;
  caption: Caption | null; error: string | null;
}

@Injectable({ providedIn: 'root' })
export class ApiService {
  private http = inject(HttpClient);
  formats(): Observable<FormatMap> { return this.http.get<FormatMap>('/api/formats'); }
  jobs(): Observable<Job[]> { return this.http.get<Job[]>('/api/jobs'); }
  job(id: string): Observable<Job> { return this.http.get<Job>(`/api/jobs/${id}`); }
  create(body: FormData): Observable<Job> { return this.http.post<Job>('/api/jobs', body); }
  retry(id: string): Observable<Job> { return this.http.post<Job>(`/api/jobs/${id}/retry`, {}); }
  fileUrl(id: string) { return `/api/jobs/${id}/file`; }
  downloadUrl(id: string) { return `/api/jobs/${id}/download`; }
}
