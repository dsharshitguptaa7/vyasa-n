import React from 'react';
import { PageContainer } from '@vyasa/ui';
import { YajurVedaPlaceholder } from '../components/YajurVedaPlaceholder';

export const YajurVedaDashboardPage: React.FC = () => {
  return (
    <PageContainer style={{ paddingTop: '40px', paddingBottom: '40px' }}>
      <YajurVedaPlaceholder />
    </PageContainer>
  );
};
