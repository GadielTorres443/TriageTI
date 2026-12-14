/**
 * Tipos comunes de estado del backend, autenticación local y configuración.
 */

export interface HealthResponse {
    status: string;
    servicio: string;
    region: string;
    modo_almacenamiento: 'local' | 'dynamodb' | string;
    admin_protegido?: boolean;
}

export interface CurrentUser {
    id: string;
    email: string;
    username: string;
    roles: string[];
}

export type TicketFilterTab =
    | 'pendientes'
    | 'abierto'
    | 'en curso'
    | 'resuelto'
    | 'todos';

declare global {
    interface Window {
        TRIAGE_CONFIG?: {
            API_BASE_URL?: string;
        };
    }
}
