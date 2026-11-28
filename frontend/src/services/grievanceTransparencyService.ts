import { apiClient } from './apiClient';
import { PublicGrievanceStats } from '../modules/atharva-veda/nivaran/types/grievance';

const STATS_ENDPOINT = '/modules/atharva-veda/nivaran/public/stats';

export const grievanceTransparencyService = {
  /**
   * Fetches live aggregated public grievance transparency statistics
   * from the Grievance (Nivaran) backend.
   * Exposes zero PII, only aggregate counts.
   */
  async getPublicStats(): Promise<PublicGrievanceStats> {
    const response = await apiClient.get<PublicGrievanceStats>(STATS_ENDPOINT);
    return response.data || {
      registered_applicants: 0,
      grievances_resolved: 0,
    };
  },
};

export default grievanceTransparencyService;
