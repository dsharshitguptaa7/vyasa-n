import React from 'react';
import { useNavigate } from 'react-router-dom';
import { Badge, Button, AppIcon } from '@vyasa/ui';

const SHODHSETU_CAPABILITIES = [
  {
    id: 'profiles',
    title: 'Supervisor, Researcher & Scholar Profiles',
    desc: 'Verified academic dossiers for Supervisors, faculty researchers and Ph.D. scholars.',
    icon: 'user' as const,
  },
  {
    id: 'connectivity',
    title: 'Supervisor–Scholar Connectivity',
    desc: 'Institutional bridge linking recognized supervisors with doctoral scholars.',
    icon: 'users' as const,
  },
  {
    id: 'centres',
    title: 'Research Centre Directory',
    desc: 'Unified directory of campus departments and recognized research centres.',
    icon: 'building' as const,
  },
  {
    id: 'scopus',
    title: 'Scopus Bibliometric Profiles',
    desc: 'Verified Scopus author identifiers, citations, and bibliometric indicators.',
    icon: 'bar-chart' as const,
  },
  {
    id: 'publications',
    title: 'Academic Publications',
    desc: 'Indexed scholarly works, journal articles, and research outputs across disciplines.',
    icon: 'book-open' as const,
  },
  {
    id: 'repository',
    title: 'Institutional Knowledge Repository',
    desc: 'Centralized public knowledge archive supporting CSJMU research governance.',
    icon: 'layers' as const,
  },
] as const;

export const ShodhsetuShowcaseSection: React.FC = () => {
  const navigate = useNavigate();

  return (
    <section
      id="anveshan"
      className="vyasa-story-section vyasa-shodhsetu-section"
      aria-label="शोधसेतु Operational System"
    >
      <div className="vyasa-shodhsetu-banner">
        <div className="vyasa-shodhsetu-banner__content">
          {/* Left Column: Vedic Eyebrow, Devanagari & English Headings, Institutional Narrative & CTAs */}
          <div className="vyasa-shodhsetu-banner__left">
            <div className="vyasa-shodhsetu-eyebrow-hindi vyasa-devanagari" lang="hi">
              ऋग्वेद · प्रथम स्तंभ
            </div>

            <div className="vyasa-shodhsetu-eyebrow">
              <span>RIG VEDA &bull; FIRST PILLAR OF RESEARCH GOVERNANCE</span>
              <span className="vyasa-shodhsetu-eyebrow-sep" aria-hidden="true">&bull;</span>
              <Badge variant="gold" size="sm">Operational Pillar</Badge>
            </div>

            <div className="vyasa-shodhsetu-header-block">
              <h2 className="vyasa-shodhsetu-title vyasa-devanagari" lang="hi">
                शोधसेतु
              </h2>
              <div className="vyasa-shodhsetu-subtitle-hindi vyasa-devanagari" lang="hi">
                केंद्रीय शोध एवं ज्ञान संग्रहालय
              </div>
              <div className="vyasa-shodhsetu-subtitle">
                SHODHSETU — Research &amp; Knowledge Creation
              </div>
              <div className="vyasa-shodhsetu-sub-tagline">
                Central Research Repository of CSJMU, Kanpur.
              </div>
            </div>

            <p className="vyasa-shodhsetu-desc">
              शोधसेतु serves as the institutional bridge of Chhatrapati Shahu Ji Maharaj University,
              Kanpur, connecting research supervisors, Ph.D. scholars, and university research
              resources within a single verified academic ecosystem.
            </p>

            <p className="vyasa-shodhsetu-sub-desc">
              Built on the Rig Veda pillar of Research &amp; Knowledge Creation, it unifies researcher
              profiles, research centre directories, Scopus bibliometric records, and published
              academic works into an open institutional knowledge repository.
            </p>

            <div className="vyasa-shodhsetu-tags" aria-label="शोधसेतु Core Pillars">
              <span className="vyasa-shodhsetu-tag">
                <AppIcon name="users" size={13} />
                <span>Supervisor–Scholar Bridge</span>
              </span>
              <span className="vyasa-shodhsetu-tag">
                <AppIcon name="bar-chart" size={13} />
                <span>Scopus Bibliometrics</span>
              </span>
              <span className="vyasa-shodhsetu-tag">
                <AppIcon name="building" size={13} />
                <span>CSJMU Research Centres</span>
              </span>
            </div>

            <div className="vyasa-shodhsetu-action-row">
              <Button
                variant="gold"
                size="lg"
                onClick={() => navigate('/anveshan')}
                className="vyasa-shodhsetu-cta-btn vyasa-shodhsetu-cta-btn--primary"
                aria-label="Explore शोधसेतु"
              >
                <span style={{ display: 'inline-flex', alignItems: 'center', gap: '8px' }}>
                  <span>Explore शोधसेतु</span>
                  <AppIcon name="arrow-right" size={16} />
                </span>
              </Button>

              <button
                type="button"
                onClick={() => navigate('/anveshan/supervisors')}
                className="vyasa-shodhsetu-cta-btn vyasa-shodhsetu-cta-btn--secondary"
                aria-label="Browse Supervisors in शोधसेतु"
              >
                <span>Supervisors Directory &rarr;</span>
              </button>

              <button
                type="button"
                onClick={() => navigate('/anveshan/scholars')}
                className="vyasa-shodhsetu-cta-btn vyasa-shodhsetu-cta-btn--secondary"
                aria-label="Browse Scholars in शोधसेतु"
              >
                <span>Scholars Directory &rarr;</span>
              </button>
            </div>
          </div>

          {/* Right Column: Verified Capabilities Grid */}
          <div className="vyasa-shodhsetu-banner__right">
            <div className="vyasa-shodhsetu-panel" aria-label="शोधसेतु verified capabilities">
              <div className="vyasa-shodhsetu-panel__header">
                <span className="vyasa-shodhsetu-panel__title">Verified Repository Capabilities</span>
                <span className="vyasa-shodhsetu-panel__badge">6 Core Modules</span>
              </div>

              <div className="vyasa-shodhsetu-capabilities-grid">
                {SHODHSETU_CAPABILITIES.map((cap) => (
                  <div key={cap.id} className="vyasa-shodhsetu-cap-card">
                    <div className="vyasa-shodhsetu-cap-card__icon" aria-hidden="true">
                      <AppIcon name={cap.icon} size={17} color="#f5d061" />
                    </div>
                    <div className="vyasa-shodhsetu-cap-card__body">
                      <h3 className="vyasa-shodhsetu-cap-card__title">{cap.title}</h3>
                      <p className="vyasa-shodhsetu-cap-card__desc">{cap.desc}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};

export default ShodhsetuShowcaseSection;
