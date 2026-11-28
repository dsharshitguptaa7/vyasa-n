import React, { useEffect, useState, useRef } from 'react';
import { grievanceTransparencyService } from '../../../services/grievanceTransparencyService';
import { PublicGrievanceStats } from '../../../modules/atharva-veda/nivaran/types/grievance';
import './GrievanceGlanceSection.css';

interface AnimatedCounterProps {
  value: number;
  duration?: number;
}

const AnimatedCounter: React.FC<AnimatedCounterProps> = ({ value, duration = 850 }) => {
  const [displayValue, setDisplayValue] = useState<number>(0);
  const startTimeRef = useRef<number | null>(null);
  const targetRef = useRef<number>(value);

  useEffect(() => {
    targetRef.current = value;
    if (value <= 0) {
      setDisplayValue(0);
      return;
    }

    let animationFrameId: number;

    const animate = (timestamp: number) => {
      if (!startTimeRef.current) startTimeRef.current = timestamp;
      const progress = Math.min((timestamp - startTimeRef.current) / duration, 1);
      // Ease-out cubic
      const easeOut = 1 - Math.pow(1 - progress, 3);
      const current = Math.round(easeOut * targetRef.current);
      setDisplayValue(current);

      if (progress < 1) {
        animationFrameId = requestAnimationFrame(animate);
      } else {
        setDisplayValue(targetRef.current);
      }
    };

    startTimeRef.current = null;
    animationFrameId = requestAnimationFrame(animate);

    return () => {
      cancelAnimationFrame(animationFrameId);
    };
  }, [value, duration]);

  return <span>{displayValue.toLocaleString('en-IN')}</span>;
};

export const GrievanceGlanceSection: React.FC = () => {
  const [stats, setStats] = useState<PublicGrievanceStats | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isError, setIsError] = useState<boolean>(false);

  useEffect(() => {
    let isMounted = true;

    async function loadStats() {
      try {
        setIsLoading(true);
        setIsError(false);
        const data = await grievanceTransparencyService.getPublicStats();
        if (isMounted) {
          setStats(data);
        }
      } catch {
        if (isMounted) {
          setIsError(true);
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    }

    loadStats();

    return () => {
      isMounted = false;
    };
  }, []);

  return (
    <div
      id="grievance-glance"
      role="region"
      aria-label="Grievance Redressal at a Glance"
      className="vyasa-grievance-glance"
    >
      <div className="vyasa-grievance-glance__inner">
        {/* Section Header */}
        <div className="vyasa-grievance-glance__header">
          <div className="vyasa-glance-eyebrow">
            <span className="vyasa-glance-eyebrow__pulse" aria-hidden="true" />
            <span>Atharva Veda &bull; Grievance Transparency</span>
          </div>

          <h2 className="vyasa-glance-title">Grievance Redressal at a Glance</h2>

          <p className="vyasa-glance-subtitle">
            Live aggregated transparency metrics reflecting verified applicant registrations
            and successful grievance redressals across Chhatrapati Shahu Ji Maharaj University.
          </p>
        </div>

        {/* Two-Card Grid */}
        <div className="vyasa-glance-grid">
          {/* Card 1: Registered Applicants */}
          <div
            className="vyasa-glance-card vyasa-glance-card--applicants"
            data-testid="stat-card-registered-applicants"
          >
            <div className="vyasa-glance-card__top">
              <div
                className="vyasa-glance-card__icon-badge vyasa-glance-card__icon-badge--gold"
                aria-hidden="true"
              >
                <svg
                  width="22"
                  height="22"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
                  <circle cx="9" cy="7" r="4" />
                  <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
                  <path d="M16 3.13a4 4 0 0 1 0 7.75" />
                </svg>
              </div>

              <span className="vyasa-glance-card__badge vyasa-glance-card__badge--gold">
                Unique Scholars
              </span>
            </div>

            <div className="vyasa-glance-card__stat-wrapper">
              {isLoading ? (
                <span className="vyasa-glance-card__value vyasa-glance-card__value--fallback">
                  &hellip;
                </span>
              ) : isError || !stats ? (
                <span className="vyasa-glance-card__value vyasa-glance-card__value--fallback">
                  &mdash;
                </span>
              ) : (
                <span
                  className="vyasa-glance-card__value"
                  data-testid="stat-registered-applicants"
                >
                  <AnimatedCounter value={stats.registered_applicants} />
                </span>
              )}

              <h3 className="vyasa-glance-card__label">Registered Applicants</h3>
            </div>

            <p className="vyasa-glance-card__desc">
              Total unique applicants registered through the Grievance module across academic disciplines.
            </p>
          </div>

          {/* Card 2: Grievances Resolved */}
          <div
            className="vyasa-glance-card vyasa-glance-card--resolved"
            data-testid="stat-card-grievances-resolved"
          >
            <div className="vyasa-glance-card__top">
              <div
                className="vyasa-glance-card__icon-badge vyasa-glance-card__icon-badge--emerald"
                aria-hidden="true"
              >
                <svg
                  width="22"
                  height="22"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
                  <polyline points="22 4 12 14.01 9 11.01" />
                </svg>
              </div>

              <span className="vyasa-glance-card__badge vyasa-glance-card__badge--emerald">
                Statutory Redressal
              </span>
            </div>

            <div className="vyasa-glance-card__stat-wrapper">
              {isLoading ? (
                <span className="vyasa-glance-card__value vyasa-glance-card__value--fallback">
                  &hellip;
                </span>
              ) : isError || !stats ? (
                <span className="vyasa-glance-card__value vyasa-glance-card__value--fallback">
                  &mdash;
                </span>
              ) : (
                <span
                  className="vyasa-glance-card__value"
                  data-testid="stat-grievances-resolved"
                >
                  <AnimatedCounter value={stats.grievances_resolved} />
                </span>
              )}

              <h3 className="vyasa-glance-card__label">Grievances Resolved</h3>
            </div>

            <p className="vyasa-glance-card__desc">
              Total grievances successfully resolved through multi-tier review and institutional authority workflows.
            </p>
          </div>
        </div>

        {/* Institutional Transparency Footer */}
        <div className="vyasa-glance-footer">
          <div className="vyasa-glance-footer__item">
            <span className="vyasa-glance-footer__dot" aria-hidden="true" />
            <span>Live Aggregated Statistics</span>
          </div>
          <span className="vyasa-glance-footer__sep" aria-hidden="true">&bull;</span>
          <div className="vyasa-glance-footer__item">
            <span>Zero PII Exposure (Public Aggregate Only)</span>
          </div>
          <span className="vyasa-glance-footer__sep" aria-hidden="true">&bull;</span>
          <div className="vyasa-glance-footer__item">
            <span>Atharva Veda: निवारण Data Source</span>
          </div>
        </div>
      </div>
    </div>
  );
};

export default GrievanceGlanceSection;
