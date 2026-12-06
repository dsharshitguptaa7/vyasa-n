import { describe, it, expect, vi, beforeEach } from 'vitest';
import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import * as pdfjsLib from 'pdfjs-dist';
import { PdfDocumentViewer } from '../components/PdfDocumentViewer';

vi.mock('pdfjs-dist', () => ({
  GlobalWorkerOptions: { workerSrc: '' },
  getDocument: vi.fn(),
}));

function makeMockPdf(numPages: number) {
  return {
    numPages,
    cleanup: vi.fn().mockResolvedValue(undefined),
    destroy: vi.fn().mockResolvedValue(undefined),
    getPage: vi.fn(async () => ({
      getViewport: ({ scale }: { scale: number }) => ({
        width: 600 * scale,
        height: 800 * scale,
      }),
      render: () => ({
        promise: Promise.resolve(),
        cancel: vi.fn(),
      }),
    })),
  };
}

describe('PdfDocumentViewer — Embedded Academic CV Viewer', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockReturnValue({
      setTransform: vi.fn(),
    } as unknown as CanvasRenderingContext2D);
  });

  it('renders single-page PDF, toolbar, zoom controls, fit modes, fullscreen, and download link', async () => {
    const pdfBytes = new Uint8Array([37, 80, 68, 70, 45, 49, 46, 52]).buffer;
    vi.spyOn(globalThis, 'fetch').mockResolvedValue({
      ok: true,
      status: 200,
      arrayBuffer: async () => pdfBytes,
    } as Response);

    (pdfjsLib.getDocument as unknown as ReturnType<typeof vi.fn>).mockReturnValue({
      promise: Promise.resolve(makeMockPdf(1)),
    });

    render(
      <PdfDocumentViewer
        url="/api/modules/anveshan/public/supervisors/sup-1/cv?v=1"
        downloadUrl="/api/modules/anveshan/public/supervisors/sup-1/cv?download=true&v=1"
        updatedAt="2026-12-06T00:00:00Z"
        filename="sup-1-cv.pdf"
      />
    );

    expect(screen.getByTestId('pdf-viewer-loading')).toBeInTheDocument();
    expect(await screen.findByTestId('pdf-viewer-canvas')).toBeInTheDocument();
    expect(screen.getByTestId('pdf-page-indicator')).toHaveTextContent('Page 1 / 1');
    expect(screen.getByText('Academic Curriculum Vitae')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Download PDF/i })).toHaveAttribute(
      'href',
      '/api/modules/anveshan/public/supervisors/sup-1/cv?download=true&v=1'
    );

    // Zoom in & zoom out
    fireEvent.click(screen.getByRole('button', { name: /Zoom in/i }));
    fireEvent.click(screen.getByRole('button', { name: /Zoom out/i }));

    // Fit Width & Fit Page
    fireEvent.click(screen.getByRole('button', { name: /Fit Page/i }));
    expect(screen.getByRole('button', { name: /Fit Page/i })).toHaveAttribute('aria-pressed', 'true');
    fireEvent.click(screen.getByRole('button', { name: /Fit Width/i }));
    expect(screen.getByRole('button', { name: /Fit Width/i })).toHaveAttribute('aria-pressed', 'true');

    // Fullscreen toggle + Escape
    fireEvent.click(screen.getByRole('button', { name: /Fullscreen/i }));
    expect(screen.getByTestId('embedded-pdf-viewer')).toHaveClass('anveshan-pdf-viewer--fullscreen');
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(screen.getByTestId('embedded-pdf-viewer')).not.toHaveClass('anveshan-pdf-viewer--fullscreen');
  });

  it('supports multi-page navigation and reloads when replacement url changes', async () => {
    const pdfBytes = new Uint8Array([37, 80, 68, 70, 45, 49, 46, 52]).buffer;
    const fetchSpy = vi.spyOn(globalThis, 'fetch').mockResolvedValue({
      ok: true,
      status: 200,
      arrayBuffer: async () => pdfBytes,
    } as Response);

    (pdfjsLib.getDocument as unknown as ReturnType<typeof vi.fn>)
      .mockReturnValueOnce({ promise: Promise.resolve(makeMockPdf(3)) })
      .mockReturnValueOnce({ promise: Promise.resolve(makeMockPdf(2)) });

    const { rerender } = render(
      <PdfDocumentViewer url="/api/modules/anveshan/public/supervisors/sup-1/cv?v=1" />
    );

    await screen.findByTestId('pdf-viewer-canvas');
    expect(screen.getByTestId('pdf-page-indicator')).toHaveTextContent('Page 1 / 3');

    fireEvent.click(screen.getByRole('button', { name: /Next page/i }));
    await waitFor(() => {
      expect(screen.getByTestId('pdf-page-indicator')).toHaveTextContent('Page 2 / 3');
    });

    fireEvent.click(screen.getByRole('button', { name: /Previous page/i }));
    await waitFor(() => {
      expect(screen.getByTestId('pdf-page-indicator')).toHaveTextContent('Page 1 / 3');
    });

    // Replace CV -> new cache-busting URL triggers fresh fetch
    rerender(<PdfDocumentViewer url="/api/modules/anveshan/public/supervisors/sup-1/cv?v=2" />);
    await waitFor(() => {
      expect(screen.getByTestId('pdf-page-indicator')).toHaveTextContent('Page 1 / 2');
    });
    expect(fetchSpy).toHaveBeenCalledTimes(2);
  });

  it('displays clear error state on 404 / inaccessible CV and supports Retry', async () => {
    vi.spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce({
        ok: false,
        status: 404,
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        arrayBuffer: async () => new Uint8Array([37, 80, 68, 70]).buffer,
      } as Response);

    (pdfjsLib.getDocument as unknown as ReturnType<typeof vi.fn>).mockReturnValue({
      promise: Promise.resolve(makeMockPdf(1)),
    });

    render(<PdfDocumentViewer url="/api/modules/anveshan/public/supervisors/sup-1/cv" />);

    const alert = await screen.findByTestId('pdf-viewer-error');
    expect(alert).toHaveTextContent(/Academic CV is currently unavailable/i);

    fireEvent.click(screen.getByRole('button', { name: /Retry/i }));
    expect(await screen.findByTestId('pdf-viewer-canvas')).toBeInTheDocument();
  });
});
