/**
 * Servicio centralizado de API para consultar el catálogo de reglas deterministas y estado del motor.
 */
import apiClient from '@/lib/apiClient';
import type { GuardrailRuleDefinition, HealthResponse } from '~types';
import type { RulesListResponse } from '../types';

export const rulesApi = {
    /**
     * Obtiene las reglas deterministas activas en el backend
     */
    getRules: async (): Promise<GuardrailRuleDefinition[]> => {
        const { data } = await apiClient.get<RulesListResponse>('/rules');
        return data.reglas;
    },

    /**
     * Consulta el estado operativo y región del backend
     */
    getHealth: async (): Promise<HealthResponse> => {
        const { data } = await apiClient.get<HealthResponse>('/health');
        return data;
    },
};
