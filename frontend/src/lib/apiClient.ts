/**
 * Instancia única centralizada de Axios para todas las peticiones HTTP.
 * Adjunta X-Admin-Token automáticamente cuando existe sesión admin activa.
 */
import axios from 'axios';
import type { AxiosError } from 'axios';
import { getEffectiveApiBaseUrl, useAppStore } from '@/hooks/useAppStore';

export const apiClient = axios.create({
    timeout: 28000,
    headers: {
        'Content-Type': 'application/json',
    },
});

apiClient.interceptors.request.use((config) => {
    const dynamicBase = getEffectiveApiBaseUrl();
    config.baseURL = dynamicBase || '';

    const token = useAppStore.getState().adminToken;
    if (token && !config.headers['X-Admin-Token']) {
        config.headers['X-Admin-Token'] = token;
    }
    return config;
});

function hasErrorMessage(data: unknown): data is { error: string } {
    return (
        typeof data === 'object' &&
        data !== null &&
        'error' in data &&
        typeof (data as { error: unknown }).error === 'string'
    );
}

apiClient.interceptors.response.use(
    (response) => response,
    (error: AxiosError) => {
        if (error.response?.status === 401 && useAppStore.getState().adminToken) {
            useAppStore.getState().clearAdminToken();
        }
        const payload = error.response?.data;
        if (hasErrorMessage(payload)) {
            return Promise.reject(new Error(payload.error));
        }
        return Promise.reject(
            new Error(error.message || 'No fue posible comunicarse con el backend de TriageTI'),
        );
    },
);

export default apiClient;
