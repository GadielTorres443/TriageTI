/**
 * Proveedores raíz de la aplicación: MUI v7 Theme, TanStack Query resiliente, Snackbar y TanStack Router.
 */
import React from 'react';
import { CssBaseline, ThemeProvider } from '@mui/material';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { createRouter, RouterProvider } from '@tanstack/react-router';
import { appTheme } from '@/config/theme';
import { MuiSnackbarProvider } from '@/hooks/useMuiSnackbar';
import { routeTree } from './routeTree.gen';

const queryClient = new QueryClient({
    defaultOptions: {
        queries: {
            staleTime: 1000 * 10,
            gcTime: 1000 * 60 * 10,
            refetchOnWindowFocus: true,
            refetchOnReconnect: true,
            retry: 3,
            retryDelay: (attemptIndex: number): number =>
                Math.min(800 * 2 ** attemptIndex, 5000),
        },
    },
});

const router = createRouter({
    routeTree,
    defaultPreload: 'intent',
});

declare module '@tanstack/react-router' {
    interface Register {
        router: typeof router;
    }
}

export const App: React.FC = () => {
    return (
        <ThemeProvider theme={appTheme}>
            <CssBaseline />
            <QueryClientProvider client={queryClient}>
                <MuiSnackbarProvider>
                    <RouterProvider router={router} />
                </MuiSnackbarProvider>
            </QueryClientProvider>
        </ThemeProvider>
    );
};

export default App;
