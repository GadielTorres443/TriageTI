/**
 * Instancia única centralizada de Axios para todas las peticiones HTTP.
 * Nunca se usa prefijo /api/; las rutas apuntan directo a /tickets, /rules y /health.
 */
import axios from 'axios';
import type { AxiosError } from 'axios';
import { getEffectiveApiBaseUrl } from '@/hooks/useAppStore';

export const apiClient = axios.create({
    timeout: 28000,
    headers: {
        'Content-Type': 'application/json',
    },
});

apiClient.interceptors.request.use((config) => {
    const dynamicBase = getEffectiveApiBaseUrl();
    config.baseURL = dynamicBase || '';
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
