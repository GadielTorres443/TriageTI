/**
 * Instancia única centralizada de Axios para todas las peticiones HTTP.
 * Evita cabeceras personalizadas no estándar en GET para no provocar fallos de CORS preflight
 * en Amazon API Gateway, y propaga admin_token por parámetro seguro sobre HTTPS cuando aplica.
 */
import axios from 'axios';
import type { AxiosError } from 'axios';
import { getEffectiveApiBaseUrl, useAppStore } from '@/hooks/useAppStore';

export const apiClient = axios.create({
    timeout: 25000,
});

apiClient.interceptors.request.use((config) => {
    const dynamicBase = getEffectiveApiBaseUrl();
    config.baseURL = dynamicBase || '';

    const token = useAppStore.getState().adminToken;
    // El token solo viaja a los endpoints de administración: nunca a los públicos
    // (alta, consulta por correo/folio, autoservicio, health, reglas).
    // (/admin/verify tampoco: envía la clave nueva en el cuerpo y no debe mezclarse con la guardada).
    const path = (config.url ?? '').split('?')[0].replace(/\/+$/, '') || '/';
    const method = (config.method ?? 'get').toLowerCase();
    const esRutaAdmin =
        (/^\/tickets(\/[^/]+)?$/.test(path) && !(path === '/tickets' && method === 'post')) ||
        /^\/tickets\/[^/]+\/similares$/.test(path) ||
        path.startsWith('/incidentes/');
    const esPublica = path.startsWith('/tickets/por-correo');
    if (token && esRutaAdmin && !esPublica) {
        const existingParams =
            typeof config.params === 'object' && config.params !== null
                ? (config.params as Record<string, unknown>)
                : {};
        config.params = {
            ...existingParams,
            admin_token: token,
        };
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
