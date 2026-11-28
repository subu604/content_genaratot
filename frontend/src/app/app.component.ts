import { Component, OnDestroy, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { HttpErrorResponse } from '@angular/common/http';
import { ApiService, FormatMap, FormatRule, Job } from './api.service';

type Mode = 'url' | 'image' | 'video';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [FormsModule],
  templateUrl: './app.component.html',
  styleUrl: './app.component.css',
})
export class AppComponent implements OnInit, OnDestroy {
  api = inject(ApiService);

  formats = signal<FormatMap>({});
  mode = signal<Mode>('url');
  url = '';
  file = signal<File | null>(null);
  platform = signal('instagram');
  fmt = signal('reel');
  fit = signal<'fill' | 'fit'>('fill');

  job = signal<Job | null>(null);
  history = signal<Job[]>([]);
  error = signal('');
  submitting = signal(false);
  copied = signal(false);
  private timer?: ReturnType<typeof setTimeout>;

  platforms = computed(() => Object.keys(this.formats()));
  options = computed(() => Object.entries(this.formats()[this.platform()] ?? {}));
  rule = computed<FormatRule | undefined>(() => this.formats()[this.platform()]?.[this.fmt()]);
  busy = computed(() => ['queued', 'processing'].includes(this.job()?.status ?? ''));
  canSubmit = computed(() => !this.busy() && !this.submitting() && (this.mode() === 'url' ? this.url.trim().length > 7 : !!this.file()));
  accept = computed(() => (this.mode() === 'image' ? 'image/*' : 'video/*'));

  ngOnInit() {
    this.api.formats().subscribe({ next: (f) => this.formats.set(f), error: () => this.error.set('Cannot reach the server. Is the backend running?') });
    this.loadHistory();
  }
  ngOnDestroy() { clearTimeout(this.timer); }

  setMode(m: Mode) { this.mode.set(m); this.file.set(null); this.error.set(''); }
  setPlatform(p: string) { this.platform.set(p); this.fmt.set(Object.keys(this.formats()[p])[0]); }
  onFile(e: Event) { this.file.set((e.target as HTMLInputElement).files?.[0] ?? null); }

  generate() {
    this.error.set('');
    const body = new FormData();
    body.set('platform', this.platform()); body.set('fmt', this.fmt()); body.set('fit', this.fit());
    if (this.mode() === 'url') body.set('url', this.url.trim()); else body.set('file', this.file()!);
    this.submitting.set(true);
    this.api.create(body).subscribe({
      next: (j) => { this.submitting.set(false); this.job.set(j); this.poll(j.id); },
      error: (e: HttpErrorResponse) => { this.submitting.set(false); this.error.set(this.message(e)); },
    });
  }

  private poll(id: string, misses = 0) {
    clearTimeout(this.timer);
    this.api.job(id).subscribe({
      next: (j) => {
        this.job.set(j);
        if (j.status === 'done' || j.status === 'failed') { this.loadHistory(); return; }
        this.timer = setTimeout(() => this.poll(id), 1000);
      },
      error: () => {   // tolerate transient network errors, give up after 5 misses
        if (misses >= 5) this.error.set('Lost connection to the server.');
        else this.timer = setTimeout(() => this.poll(id, misses + 1), 2000);
      },
    });
  }

  retry() { const j = this.job(); if (j) this.api.retry(j.id).subscribe((r) => { this.job.set(r); this.poll(r.id); }); }
  open(j: Job) { clearTimeout(this.timer); this.job.set(j); if (j.status === 'queued' || j.status === 'processing') this.poll(j.id); }
  loadHistory() { this.api.jobs().subscribe((h) => this.history.set(h)); }

  async copyCaption() {
    const c = this.job()?.caption; if (!c) return;
    await navigator.clipboard.writeText(`${c.caption}\n\n${c.hashtags.join(' ')}`);
    this.copied.set(true); setTimeout(() => this.copied.set(false), 1500);
  }

  /** Frame shows the selected platform's exact aspect ratio, and the finished result once ready. */
  frameRatio = computed(() => { const j = this.job(), r = this.rule(); return j?.status === 'done' && j.width ? `${j.width} / ${j.height}` : r ? `${r.w} / ${r.h}` : '9 / 16'; });

  private message(e: HttpErrorResponse): string {
    const d = e.error?.detail;
    return typeof d === 'string' ? d : e.status === 0 ? 'Cannot reach the server.' : 'The request was rejected. Check your input and try again.';
  }
}
