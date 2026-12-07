import React from 'react';
import { PageContainer } from '@vyasa/ui';
import { HeroSection } from './components/HeroSection';
import { VisionSection } from './components/VisionSection';
import { SignaturePillarsSection } from './components/SignaturePillarsSection';
import { FourDomainsSection } from './components/FourDomainsSection';
import { ShodhsetuShowcaseSection } from './components/ShodhsetuShowcaseSection';
import { AnudaanShowcaseSection } from './components/AnudaanShowcaseSection';
import { SamikshaHighlightSection } from './components/SamikshaHighlightSection';
import { NivaranOperationalSection } from './components/NivaranOperationalSection';
import { GrievanceGlanceSection } from './components/GrievanceGlanceSection';
import { IntegratedEcosystemSection } from './components/IntegratedEcosystemSection';
import { BuiltAtCsjmuSection } from './components/BuiltAtCsjmuSection';
import { ResearchInnovationSection } from './components/ResearchInnovationSection';
import { EntryGatewaySection } from './components/EntryGatewaySection';
import { InstitutionalReachSection } from './components/InstitutionalReachSection';
import { FinalVisionSection } from './components/FinalVisionSection';
import './LandingPage.css';

interface LandingPageProps {
  onEnterEcosystem?: () => void;
}

export const LandingPage: React.FC<LandingPageProps> = ({ onEnterEcosystem }) => {
  const handleScrollToVision = () => {
    document.getElementById('vision')?.scrollIntoView({ behavior: 'smooth' });
  };

  const handleEnterEcosystem = onEnterEcosystem || (() => {
    document.getElementById('operational-pillars')?.scrollIntoView({ behavior: 'smooth' });
  });

  return (
    <PageContainer>
      {/* 1. VYASAᴺ MAIN BRANDING & HERO */}
      <HeroSection
        onEnterEcosystem={handleEnterEcosystem}
        onExploreVision={handleScrollToVision}
      />

      {/* 2. THE VISION BEHIND VYASAᴺ (Institutional Purpose & Leadership) */}
      <VisionSection />

      {/* 3. THE FOUR DOMAINS OF VYASAᴺ (Institutional Architecture) */}
      <FourDomainsSection />

      {/* 4. FOUR OPERATIONAL PILLARS (SAMIKSHA, NIVARAN, ANUDAAN & SHODHSETU) */}
      <SignaturePillarsSection />

      {/* 5. SHODHSETU (Dedicated Showcase & Central Research Repository) */}
      <ShodhsetuShowcaseSection />

      {/* 6. ANUDAAN (Dedicated Showcase & Incentive Processing) */}
      <AnudaanShowcaseSection />

      {/* 6. SAMIKSHA (Detailed Branding & Research Services) */}
      <SamikshaHighlightSection />

      {/* 6. NIVARAN (Detailed Branding & Grievance Flow) */}
      <NivaranOperationalSection />

      {/* GRIEVANCE REDRESSAL AT A GLANCE (Live Grievance Transparency Statistics) */}
      <GrievanceGlanceSection />

      {/* 7. From Fragmented Processes to an Integrated Ecosystem */}
      <IntegratedEcosystemSection />

      {/* 8. Designed, Developed & Evolved at CSJMU Kanpur */}
      <BuiltAtCsjmuSection />

      {/* 9. One Step Toward Institutional Innovation */}
      <ResearchInnovationSection />

      {/* 10. Institutional Access Gateways (Scholar & Authority Access) */}
      <EntryGatewaySection />

      {/* 11. Institutional Reach (Live Main Website Visitor Counter) */}
      <InstitutionalReachSection />

      {/* 12. The Vision Continues */}
      <FinalVisionSection onEnterEcosystem={handleEnterEcosystem} />
    </PageContainer>
  );
};

export default LandingPage;
