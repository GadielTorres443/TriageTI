/**
 * Estado global ligero de cliente con Zustand.
 * Gestiona preferencias de UI, auto-refresco, token de sesión admin y endpoint de API Gateway.
 */
import { create } from 'zustand';

const STORAGE_KEY = 'TRIAGE_API_BASE_URL';
const ADMIN_TOKEN_KEY = 'TRIAGE_ADMIN_TOKEN';

function readStoredApiUrl(): string {
    try {
        return (localStorage.getItem(STORAGE_KEY) ?? '').trim().replace(/\/+$/, '');
    } catch {
        return '';
    }
}

function readStoredAdminToken(): string {
    try {
        return (sessionStorage.getItem(ADMIN_TOKEN_KEY) ?? '').trim();
    } catch {
        return '';
    }
}

export function getDefaultConfiguredApiUrl(): string {
    const runtimeUrl = window.TRIAGE_CONFIG?.API_BASE_URL ?? '';
    const envUrl =
        typeof import.meta.env.VITE_API_BASE_URL === 'string'
            ? import.meta.env.VITE_API_BASE_URL
            : '';
    return (runtimeUrl || envUrl).trim().replace(/\/+$/, '');
}

interface AppStoreState {
    /** Override manual de URL de API Gateway guardado en el navegador */
    customApiBaseUrl: string;
    /** Clave de sesión del panel admin (guardada solo en sessionStorage) */
    adminToken: string;
    /** Auto-refresco en vivo de la cola de admin cada 20s */
    liveRefreshEnabled: boolean;
    /** Abre o cierra el diálogo rápido de reglas fijas */
    rulesDialogOpen: boolean;
    /** Abre o cierra el diálogo de configuración de conexión API */
    apiDialogOpen: boolean;
    setCustomApiBaseUrl: (url: string) => void;
    resetCustomApiBaseUrl: () => void;
    setAdminToken: (token: string) => void;
    clearAdminToken: () => void;
    toggleLiveRefresh: () => void;
    setRulesDialogOpen: (open: boolean) => void;
    setApiDialogOpen: (open: boolean) => void;
}

export const useAppStore = create<AppStoreState>((set) => ({
    customApiBaseUrl: readStoredApiUrl(),
    adminToken: readStoredAdminToken(),
    liveRefreshEnabled: true,
    rulesDialogOpen: false,
    apiDialogOpen: false,
    setCustomApiBaseUrl: (url: string): void => {
        const clean = url.trim().replace(/\/+$/, '');
        try {
            if (clean) {
                localStorage.setItem(STORAGE_KEY, clean);
            } else {
                localStorage.removeItem(STORAGE_KEY);
            }
        } catch {
            // Ignorar errores de almacenamiento restringido
        }
        set({ customApiBaseUrl: clean });
    },
    resetCustomApiBaseUrl: (): void => {
        try {
            localStorage.removeItem(STORAGE_KEY);
        } catch {
            // Ignorar errores de almacenamiento restringido
        }
        set({ customApiBaseUrl: '' });
    },
    setAdminToken: (token: string): void => {
        const clean = token.trim();
        try {
            if (clean) {
                sessionStorage.setItem(ADMIN_TOKEN_KEY, clean);
            } else {
                sessionStorage.removeItem(ADMIN_TOKEN_KEY);
            }
        } catch {
            // Ignorar errores de sessionStorage restringido
        }
        set({ adminToken: clean });
    },
    clearAdminToken: (): void => {
        try {
            sessionStorage.removeItem(ADMIN_TOKEN_KEY);
        } catch {
            // Ignorar errores de sessionStorage restringido
        }
        set({ adminToken: '' });
    },
    toggleLiveRefresh: (): void =>
        set((state) => ({ liveRefreshEnabled: !state.liveRefreshEnabled })),
    setRulesDialogOpen: (open: boolean): void => set({ rulesDialogOpen: open }),
    setApiDialogOpen: (open: boolean): void => set({ apiDialogOpen: open }),
}));

export function getEffectiveApiBaseUrl(): string {
    const custom = useAppStore.getState().customApiBaseUrl;
    if (custom) {
        return custom;
    }
    return getDefaultConfiguredApiUrl();
}
