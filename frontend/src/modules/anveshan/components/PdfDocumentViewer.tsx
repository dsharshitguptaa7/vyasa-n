import React, { useCallback, useEffect, useRef, useState } from 'react';
import * as pdfjsLib from 'pdfjs-dist';
import pdfWorkerSrc from 'pdfjs-dist/build/pdf.worker.min.mjs?url';

if (typeof window !== 'undefined' && pdfjsLib.GlobalWorkerOptions) {
  pdfjsLib.GlobalWorkerOptions.workerSrc = pdfWorkerSrc;
}

export interface PdfDocumentViewerProps {
  url: string;
  downloadUrl?: string;
  title?: string;
  updatedAt?: string | null;
  filename?: string;
}

type FitMode = 'width' | 'page' | 'custom';

const MIN_ZOOM = 0.5;
const MAX_ZOOM = 2.5;
const ZOOM_STEP = 0.2;

export const PdfDocumentViewer: React.FC<PdfDocumentViewerProps> = ({
  url,
  downloadUrl,
  title = 'Academic Curriculum Vitae',
  updatedAt,
  filename = 'academic-cv.pdf',
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const stageRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const pdfDocRef = useRef<pdfjsLib.PDFDocumentProxy | null>(null);
  const renderTaskRef = useRef<pdfjsLib.RenderTask | null>(null);

  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [numPages, setNumPages] = useState(0);
  const [currentPage, setCurrentPage] = useState(1);
  const [fitMode, setFitMode] = useState<FitMode>('width');
  const [zoomScale, setZoomScale] = useState(1);
  const [effectiveScale, setEffectiveScale] = useState(1);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [reloadNonce, setReloadNonce] = useState(0);

  const resolvedDownloadUrl = downloadUrl || url;

  const formattedUpdated = updatedAt
    ? new Date(updatedAt).toLocaleDateString(undefined, {
        year: 'numeric',
        month: 'short',
        day: 'numeric',
      })
    : null;

  // Load PDF document via fetch (cache: no-store) -> pdfjs-dist
  useEffect(() => {
    let cancelled = false;
    const controller = new AbortController();

    const loadPdf = async () => {
      setLoading(true);
      setErrorMsg(null);
      setNumPages(0);
      setCurrentPage(1);

      if (pdfDocRef.current) {
        try {
          await pdfDocRef.current.cleanup();
        } catch {
          // ignore cleanup errors
        }
        pdfDocRef.current = null;
      }

      try {
        const resp = await fetch(url, {
          method: 'GET',
          cache: 'no-store',
          signal: controller.signal,
        });
        if (!resp.ok) {
          throw new Error(
            resp.status === 404
              ? 'Academic CV is currently unavailable.'
              : `Unable to load CV (HTTP ${resp.status}).`
          );
        }
        const buf = await resp.arrayBuffer();
        if (cancelled) return;
        if (!buf || buf.byteLength === 0) {
          throw new Error('The CV file appears to be empty.');
        }

        const loadingTask = pdfjsLib.getDocument({ data: new Uint8Array(buf) });
        const doc = await loadingTask.promise;
        if (cancelled) {
          await doc.cleanup();
          return;
        }
        pdfDocRef.current = doc;
        setNumPages(doc.numPages);
        setCurrentPage(1);
      } catch (err: unknown) {
        if (cancelled) return;
        if (err instanceof DOMException && err.name === 'AbortError') return;
        const msg =
          err instanceof Error && err.message
            ? err.message
            : 'Unable to render the Academic CV PDF.';
        setErrorMsg(msg);
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    };

    void loadPdf();

    return () => {
      cancelled = true;
      controller.abort();
      if (renderTaskRef.current) {
        try {
          renderTaskRef.current.cancel();
        } catch {
          // ignore
        }
      }
      if (pdfDocRef.current) {
        void pdfDocRef.current.cleanup().catch(() => undefined);
        pdfDocRef.current = null;
      }
    };
  }, [url, reloadNonce]);

  const renderCurrentPage = useCallback(async () => {
    const doc = pdfDocRef.current;
    const canvas = canvasRef.current;
    const stage = stageRef.current;
    if (!doc || !canvas || !stage || currentPage < 1 || currentPage > doc.numPages) {
      return;
    }

    if (renderTaskRef.current) {
      try {
        renderTaskRef.current.cancel();
      } catch {
        // ignore
      }
      renderTaskRef.current = null;
    }

    try {
      const page = await doc.getPage(currentPage);
      const baseViewport = page.getViewport({ scale: 1 });
      const stageRect = stage.getBoundingClientRect();
      const availWidth = Math.max(240, (stageRect.width || 640) - 32);
      const availHeight = Math.max(320, (stageRect.height || 560) - 32);

      let targetScale = zoomScale;
      if (fitMode === 'width') {
        targetScale = Math.min(2.0, Math.max(0.4, availWidth / baseViewport.width));
      } else if (fitMode === 'page') {
        const wScale = availWidth / baseViewport.width;
        const hScale = availHeight / baseViewport.height;
        targetScale = Math.min(2.0, Math.max(0.4, Math.min(wScale, hScale)));
      }
      setEffectiveScale(targetScale);

      const dpr = typeof window !== 'undefined' ? Math.min(window.devicePixelRatio || 1, 2) : 1;
      const viewport = page.getViewport({ scale: targetScale });

      canvas.width = Math.floor(viewport.width * dpr);
      canvas.height = Math.floor(viewport.height * dpr);
      canvas.style.width = `${Math.floor(viewport.width)}px`;
      canvas.style.height = `${Math.floor(viewport.height)}px`;

      const ctx = canvas.getContext('2d');
      if (!ctx) return;

      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const task = page.render({
        canvasContext: ctx,
        viewport,
        canvas,
      });
      renderTaskRef.current = task;
      await task.promise;
    } catch (err: unknown) {
      if (
        typeof err === 'object' &&
        err !== null &&
        'name' in err &&
        (err as { name?: string }).name === 'RenderingCancelledException'
      ) {
        return;
      }
    }
  }, [currentPage, fitMode, zoomScale]);

  useEffect(() => {
    if (!loading && !errorMsg && numPages > 0) {
      void renderCurrentPage();
    }
  }, [loading, errorMsg, numPages, renderCurrentPage]);

  // Re-fit on container resize
  useEffect(() => {
    const stage = stageRef.current;
    if (!stage || typeof ResizeObserver === 'undefined') return;
    const ro = new ResizeObserver(() => {
      if (fitMode !== 'custom' && !loading && !errorMsg && numPages > 0) {
        void renderCurrentPage();
      }
    });
    ro.observe(stage);
    return () => ro.disconnect();
  }, [fitMode, loading, errorMsg, numPages, renderCurrentPage]);

  // Sync native fullscreen changes + Escape fallback
  useEffect(() => {
    const onFsChange = () => {
      const fsEl = document.fullscreenElement;
      setIsFullscreen(Boolean(fsEl && containerRef.current && fsEl === containerRef.current));
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && isFullscreen && !document.fullscreenElement) {
        setIsFullscreen(false);
      }
    };
    document.addEventListener('fullscreenchange', onFsChange);
    window.addEventListener('keydown', onKeyDown);
    return () => {
      document.removeEventListener('fullscreenchange', onFsChange);
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [isFullscreen]);

  const toggleFullscreen = async () => {
    const el = containerRef.current;
    if (!el) return;
    try {
      if (!isFullscreen) {
        if (typeof el.requestFullscreen === 'function') {
          await el.requestFullscreen();
        } else {
          setIsFullscreen(true);
        }
      } else if (document.fullscreenElement && typeof document.exitFullscreen === 'function') {
        await document.exitFullscreen();
      } else {
        setIsFullscreen(false);
      }
    } catch {
      setIsFullscreen((prev) => !prev);
    }
  };

  const handleZoomOut = () => {
    const base = fitMode === 'custom' ? zoomScale : effectiveScale;
    setFitMode('custom');
    setZoomScale(Math.max(MIN_ZOOM, Number((base - ZOOM_STEP).toFixed(2))));
  };

  const handleZoomIn = () => {
    const base = fitMode === 'custom' ? zoomScale : effectiveScale;
    setFitMode('custom');
    setZoomScale(Math.min(MAX_ZOOM, Number((base + ZOOM_STEP).toFixed(2))));
  };

  const displayPercent = Math.round((fitMode === 'custom' ? zoomScale : effectiveScale) * 100);

  return (
    <div
      ref={containerRef}
      data-testid="embedded-pdf-viewer"
      className={`anveshan-pdf-viewer ${isFullscreen ? 'anveshan-pdf-viewer--fullscreen' : ''}`}
      style={{
        display: 'flex',
        flexDirection: 'column',
        border: '1px solid #cbd5e1',
        borderRadius: isFullscreen ? 0 : '12px',
        backgroundColor: '#ffffff',
        overflow: 'hidden',
        boxShadow: '0 4px 16px rgba(15, 43, 72, 0.06)',
        ...(isFullscreen
          ? {
              position: 'fixed',
              inset: 0,
              zIndex: 1100,
              width: '100vw',
              height: '100vh',
            }
          : {}),
      }}
    >
      {/* Viewer Header & Toolbar */}
      <div
        className="anveshan-pdf-toolbar"
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '0.65rem',
          padding: '0.75rem 1rem',
          backgroundColor: '#0f2b48',
          color: '#ffffff',
          borderBottom: '2px solid #b2811a',
        }}
      >
        <div style={{ minWidth: 0 }}>
          <div
            style={{
              fontSize: '0.92rem',
              fontWeight: 700,
              color: '#ffffff',
              lineHeight: 1.25,
            }}
          >
            {title}
          </div>
          {formattedUpdated && (
            <div style={{ fontSize: '0.74rem', color: 'rgba(236, 223, 186, 0.9)', marginTop: '2px' }}>
              Last updated: {formattedUpdated}
            </div>
          )}
        </div>

        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'center',
            gap: '0.35rem',
          }}
        >
          {/* Page Navigation */}
          <div
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '0.25rem',
              background: 'rgba(255, 255, 255, 0.08)',
              borderRadius: '6px',
              padding: '2px 4px',
            }}
          >
            <button
              type="button"
              aria-label="Previous page"
              disabled={loading || currentPage <= 1}
              onClick={() => setCurrentPage((p) => Math.max(1, p - 1))}
              style={toolbarBtnStyle(loading || currentPage <= 1)}
            >
              &larr; Prev
            </button>
            <span
              data-testid="pdf-page-indicator"
              style={{ fontSize: '0.75rem', fontWeight: 600, padding: '0 6px', whiteSpace: 'nowrap' }}
            >
              {numPages > 0 ? `Page ${currentPage} / ${numPages}` : 'Page —'}
            </span>
            <button
              type="button"
              aria-label="Next page"
              disabled={loading || currentPage >= numPages}
              onClick={() => setCurrentPage((p) => Math.min(numPages, p + 1))}
              style={toolbarBtnStyle(loading || currentPage >= numPages)}
            >
              Next &rarr;
            </button>
          </div>

          {/* Zoom Controls */}
          <div
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '0.2rem',
              background: 'rgba(255, 255, 255, 0.08)',
              borderRadius: '6px',
              padding: '2px 4px',
            }}
          >
            <button
              type="button"
              aria-label="Zoom out"
              disabled={loading || (fitMode === 'custom' && zoomScale <= MIN_ZOOM)}
              onClick={handleZoomOut}
              style={toolbarBtnStyle(loading)}
            >
              −
            </button>
            <span
              data-testid="pdf-zoom-indicator"
              style={{ fontSize: '0.74rem', fontWeight: 600, minWidth: '40px', textAlign: 'center' }}
            >
              {displayPercent}%
            </span>
            <button
              type="button"
              aria-label="Zoom in"
              disabled={loading || (fitMode === 'custom' && zoomScale >= MAX_ZOOM)}
              onClick={handleZoomIn}
              style={toolbarBtnStyle(loading)}
            >
              +
            </button>
          </div>

          {/* Fit Modes */}
          <button
            type="button"
            aria-pressed={fitMode === 'width'}
            onClick={() => setFitMode('width')}
            style={toolbarBtnStyle(false, fitMode === 'width')}
          >
            Fit Width
          </button>
          <button
            type="button"
            aria-pressed={fitMode === 'page'}
            onClick={() => setFitMode('page')}
            style={toolbarBtnStyle(false, fitMode === 'page')}
          >
            Fit Page
          </button>

          {/* Fullscreen */}
          <button
            type="button"
            aria-label={isFullscreen ? 'Exit fullscreen' : 'Fullscreen'}
            onClick={() => void toggleFullscreen()}
            style={toolbarBtnStyle(false, isFullscreen)}
          >
            {isFullscreen ? 'Exit Fullscreen' : 'Fullscreen'}
          </button>

          {/* Download PDF */}
          <a
            href={resolvedDownloadUrl}
            download={filename}
            target="_blank"
            rel="noreferrer"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '4px',
              padding: '5px 10px',
              borderRadius: '6px',
              backgroundColor: '#b2811a',
              color: '#ffffff',
              fontSize: '0.75rem',
              fontWeight: 700,
              textDecoration: 'none',
              whiteSpace: 'nowrap',
            }}
          >
            Download PDF
          </a>
        </div>
      </div>

      {/* Document Stage */}
      <div
        ref={stageRef}
        className="anveshan-pdf-stage"
        style={{
          position: 'relative',
          flex: 1,
          minHeight: isFullscreen ? 'calc(100vh - 64px)' : '520px',
          maxHeight: isFullscreen ? 'calc(100vh - 64px)' : '75vh',
          overflow: 'auto',
          backgroundColor: '#e2e8f0',
          padding: '16px',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: loading || errorMsg ? 'center' : 'flex-start',
          boxSizing: 'border-box',
        }}
      >
        {loading && (
          <div
            data-testid="pdf-viewer-loading"
            style={{
              padding: '2rem',
              textAlign: 'center',
              color: '#334155',
              fontSize: '0.88rem',
              fontWeight: 500,
            }}
          >
            Loading Academic Curriculum Vitae...
          </div>
        )}

        {!loading && errorMsg && (
          <div
            data-testid="pdf-viewer-error"
            role="alert"
            style={{
              maxWidth: '420px',
              padding: '1.25rem',
              borderRadius: '10px',
              backgroundColor: '#ffffff',
              border: '1px solid #fecaca',
              textAlign: 'center',
              color: '#991b1b',
              boxShadow: '0 4px 12px rgba(0, 0, 0, 0.06)',
            }}
          >
            <div style={{ fontWeight: 700, fontSize: '0.9rem', marginBottom: '0.35rem' }}>
              Unable to display PDF
            </div>
            <div style={{ fontSize: '0.8rem', color: '#475569', marginBottom: '0.85rem' }}>
              {errorMsg}
            </div>
            <div style={{ display: 'flex', justifyContent: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
              <button
                type="button"
                className="vyasa-btn vyasa-btn--outline vyasa-btn--sm"
                onClick={() => setReloadNonce((n) => n + 1)}
              >
                Retry
              </button>
              <a
                href={resolvedDownloadUrl}
                download={filename}
                target="_blank"
                rel="noreferrer"
                className="vyasa-btn vyasa-btn--primary vyasa-btn--sm"
              >
                Download PDF
              </a>
            </div>
          </div>
        )}

        {!loading && !errorMsg && numPages > 0 && (
          <div
            style={{
              backgroundColor: '#ffffff',
              boxShadow: '0 10px 28px rgba(15, 43, 72, 0.16)',
              borderRadius: '4px',
              border: '1px solid #cbd5e1',
              padding: '4px',
              maxWidth: '100%',
              overflowX: 'auto',
            }}
          >
            <canvas
              ref={canvasRef}
              data-testid="pdf-viewer-canvas"
              aria-label={`${title} page ${currentPage} of ${numPages}`}
              style={{ display: 'block', margin: '0 auto' }}
            />
          </div>
        )}
      </div>
    </div>
  );
};

function toolbarBtnStyle(disabled: boolean, active = false): React.CSSProperties {
  return {
    padding: '4px 8px',
    borderRadius: '5px',
    border: active ? '1px solid #d4a017' : '1px solid rgba(255, 255, 255, 0.18)',
    backgroundColor: active ? 'rgba(212, 160, 23, 0.25)' : 'transparent',
    color: disabled ? 'rgba(255, 255, 255, 0.4)' : '#ffffff',
    fontSize: '0.74rem',
    fontWeight: 600,
    cursor: disabled ? 'not-allowed' : 'pointer',
    whiteSpace: 'nowrap',
  };
}
