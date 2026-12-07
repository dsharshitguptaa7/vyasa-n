import React from 'react';
import { Card, Badge, Button } from '@vyasa/ui';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../../context/AuthContext';

export const RigVedaPlaceholder: React.FC = () => {
  const navigate = useNavigate();
  let canOpenAnveshan = false;
  try {
    const auth = useAuth();
    const userRoles = (auth?.user?.roles || []).map((r: string) => r.toLowerCase());
    const isSuperAdmin = !!auth?.isSuperAdmin || userRoles.includes('super_admin');
    const authorityRole = (auth?.authorityRole || auth?.user?.authority_role || '').toUpperCase();
    canOpenAnveshan =
      Boolean(auth?.isAuthenticated) &&
      !isSuperAdmin &&
      (Boolean(auth?.isManager) ||
        Boolean(auth?.isAssistantDean) ||
        Boolean(auth?.isDean) ||
        Boolean(auth?.isViceChancellor) ||
        ['MANAGER', 'ASSISTANT_DEAN', 'DEAN', 'VICE_CHANCELLOR'].includes(authorityRole) ||
        userRoles.includes('vice_chancellor'));
  } catch {
    canOpenAnveshan = false;
  }

  return (
    <Card
      variant="scholarly"
      title="Rig Veda: शोधसेतु (SHODHSETU) — Research & Knowledge Creation"
      subtitle="First Institutional Pillar — Research Centres & Ph.D. Supervisor Directories"
      headerAction={<Badge variant="teal">Active Pillar</Badge>}
    >
      <div style={{ padding: '12px 0', color: 'var(--vyasa-text-secondary)', lineHeight: 1.6 }}>
        <p style={{ margin: '0 0 16px', fontSize: '14px' }}>
          SHODHSETU governs foundational research &amp; knowledge creation under Rig Veda, housing the
          central Supervisor Directory and Research Centre Directory used across VYASAᴺ doctoral governance.
          Access to internal directory profiles is restricted to authorized university officials.
        </p>
        <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
          {canOpenAnveshan && (
            <>
              <Button variant="primary" size="sm" onClick={() => navigate('/modules/anveshan/supervisors')}>
                Open Supervisor Directory &rarr;
              </Button>
              <Button variant="outline" size="sm" onClick={() => navigate('/modules/anveshan/research-centres')}>
                Open Research Centre Directory &rarr;
              </Button>
            </>
          )}
          <Button variant="primary" size="sm" onClick={() => navigate('/anveshan/researchers')}>
            Verified Researchers Showcase &rarr;
          </Button>
          <Button variant="outline" size="sm" onClick={() => navigate('/')}>
            &larr; Return to Ecosystem Home
          </Button>
        </div>
      </div>
    </Card>
  );
};
