/**
 * Sistema unificado de notificaciones con MUI Snackbar (estándar obligatorio en lugar de react-toastify).
 */
import React, { createContext, useCallback, useContext, useMemo, useState } from 'react';
import { Alert, Snackbar } from '@mui/material';
import type { AlertColor } from '@mui/material';

interface SnackbarContextValue {
    showSuccess: (message: string) => void;
    showError: (message: string) => void;
    showWarning: (message: string) => void;
    showInfo: (message: string) => void;
}

interface SnackbarState {
    open: boolean;
    message: string;
    severity: AlertColor;
}

const SnackbarContext = createContext<SnackbarContextValue | null>(null);

interface MuiSnackbarProviderProps {
    /** Árbol de componentes de la aplicación */
    children: React.ReactNode;
}

export const MuiSnackbarProvider: React.FC<MuiSnackbarProviderProps> = ({ children }) => {
    const [state, setState] = useState<SnackbarState>({
        open: false,
        message: '',
        severity: 'info',
    });

    const openWithSeverity = useCallback((message: string, severity: AlertColor): void => {
        setState({
            open: true,
            message,
            severity,
        });
    }, []);

    const showSuccess = useCallback(
        (message: string): void => openWithSeverity(message, 'success'),
        [openWithSeverity],
    );

    const showError = useCallback(
        (message: string): void => openWithSeverity(message, 'error'),
        [openWithSeverity],
    );

    const showWarning = useCallback(
        (message: string): void => openWithSeverity(message, 'warning'),
        [openWithSeverity],
    );

    const showInfo = useCallback(
        (message: string): void => openWithSeverity(message, 'info'),
        [openWithSeverity],
    );

    const handleClose = useCallback(
        (_event?: React.SyntheticEvent | Event, reason?: string): void => {
            if (reason === 'clickaway') {
                return;
            }
            setState((prev) => ({ ...prev, open: false }));
        },
        [],
    );

    const contextValue = useMemo<SnackbarContextValue>(
        () => ({
            showSuccess,
            showError,
            showWarning,
            showInfo,
        }),
        [showSuccess, showError, showWarning, showInfo],
    );

    return (
        <SnackbarContext.Provider value={contextValue}>
            {children}
            <Snackbar
                open={state.open}
                autoHideDuration={3500}
                onClose={handleClose}
                anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }}
            >
                <Alert
                    onClose={handleClose}
                    severity={state.severity}
                    variant='filled'
                    sx={{ width: '100%', fontWeight: 500 }}
                >
                    {state.message}
                </Alert>
            </Snackbar>
        </SnackbarContext.Provider>
    );
};

export function useMuiSnackbar(): SnackbarContextValue {
    const ctx = useContext(SnackbarContext);
    if (!ctx) {
        throw new Error('useMuiSnackbar debe utilizarse dentro de MuiSnackbarProvider');
    }
    return ctx;
}
