import React from 'react';
import {
  AnveshanScopusCitationAnalytics,
  type AnveshanScopusCitationAnalyticsProps,
} from './AnveshanScopusCitationAnalytics';

export type AnveshanCitationTrendChartProps = AnveshanScopusCitationAnalyticsProps;

/**
 * Compatibility wrapper around AnveshanScopusCitationAnalytics.
 */
export const AnveshanCitationTrendChart: React.FC<AnveshanCitationTrendChartProps> = (props) => (
  <AnveshanScopusCitationAnalytics {...props} />
);
