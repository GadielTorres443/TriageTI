/**
 * Estado global ligero de cliente con Zustand.
 * Gestiona únicamente preferencias de UI y el endpoint de API Gateway si el usuario lo personaliza.
 */
import { create } from 'zustand';

const STORAGE_KEY = 'TRIAGE_API_BASE_URL';

function readStoredApiUrl(): string {
    try {
        return (localStorage.getItem(STORAGE_KEY) ?? '').trim().replace(/\/+$/, '');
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
    /** Abre o cierra el diálogo rápido de reglas fijas */
    rulesDialogOpen: boolean;
    /** Abre o cierra el diálogo de configuración de conexión API */
    apiDialogOpen: boolean;
    setCustomApiBaseUrl: (url: string) => void;
    resetCustomApiBaseUrl: () => void;
    setRulesDialogOpen: (open: boolean) => void;
    setApiDialogOpen: (open: boolean) => void;
}

export const useAppStore = create<AppStoreState>((set) => ({
    customApiBaseUrl: readStoredApiUrl(),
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
