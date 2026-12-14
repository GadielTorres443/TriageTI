/**
 * Pantalla de acceso para el Panel Admin cuando el backend tiene ADMIN_TOKEN configurado.
 */
import React, { useCallback, useState } from 'react';
import { Alert, Box, Button, Paper, TextField, Typography } from '@mui/material';
import { ArrowBackRounded, LockOutlined } from '@mui/icons-material';
import { useQueryClient } from '@tanstack/react-query';
import { useNavigate } from '@tanstack/react-router';
import { useAppStore } from '@/hooks/useAppStore';
import { useMuiSnackbar } from '@/hooks/useMuiSnackbar';
import { ticketsApi } from '~features/tickets/api/ticketsApi';

export const AdminAuthGate: React.FC = () => {
    const navigate = useNavigate();
    const queryClient = useQueryClient();
    const { showSuccess } = useMuiSnackbar();
    const setAdminToken = useAppStore((state) => state.setAdminToken);

    const [pin, setPin] = useState<string>('');
    const [submitting, setSubmitting] = useState<boolean>(false);
    const [errorMsg, setErrorMsg] = useState<string | null>(null);

    const handleSubmit = useCallback(
        async (event: React.FormEvent<HTMLFormElement>): Promise<void> => {
            event.preventDefault();
            const clean = pin.trim();
            if (!clean) {
                return;
            }
            setSubmitting(true);
            setErrorMsg(null);
            try {
                await ticketsApi.verifyAdminToken(clean);
                setAdminToken(clean);
                await queryClient.invalidateQueries({ queryKey: ['tickets'] });
                showSuccess('Sesión de administrador iniciada');
            } catch (err: unknown) {
                setErrorMsg(
                    err instanceof Error ? err.message : 'Clave de administrador incorrecta.',
                );
            } finally {
                setSubmitting(false);
            }
        },
        [pin, queryClient, setAdminToken, showSuccess],
    );

    const handleBack = useCallback((): void => {
        void navigate({ to: '/' });
    }, [navigate]);

    return (
        <Box
            sx={{
                minHeight: '100vh',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                px: 2,
                background: 'linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%)',
            }}
        >
            <Paper sx={{ maxWidth: 410, width: '100%', p: 3.5, borderRadius: 3 }}>
                <Box
                    sx={{
                        width: 44,
                        height: 44,
                        borderRadius: '11px',
                        backgroundColor: '#eef2ff',
                        color: 'primary.main',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        mb: 2,
                    }}
                >
                    <LockOutlined />
                </Box>

                <Typography variant='h5' sx={{ mb: 0.5 }}>
                    Acceso al Panel Admin
                </Typography>
                <Typography variant='body2' color='text.secondary' sx={{ mb: 2.5 }}>
                    Ingresa la clave de administrador configurada para gestionar los tickets y ver
                    el reporte.
                </Typography>

                <form onSubmit={handleSubmit}>
                    <TextField
                        type='password'
                        label='Clave de administrador'
                        value={pin}
                        onChange={(e) => setPin(e.target.value)}
                        size='small'
                        fullWidth
                        autoFocus
                        sx={{ mb: 2 }}
                    />

                    {errorMsg && (
                        <Alert severity='error' sx={{ mb: 2, borderRadius: 2 }}>
                            {errorMsg}
                        </Alert>
                    )}

                    <Button
                        type='submit'
                        variant='contained'
                        fullWidth
                        disabled={submitting || !pin.trim()}
                        sx={{ mb: 1.25 }}
                    >
                        {submitting ? 'Verificando...' : 'Entrar al panel'}
                    </Button>

                    <Button
                        type='button'
                        variant='text'
                        size='small'
                        fullWidth
                        startIcon={<ArrowBackRounded fontSize='small' />}
                        onClick={handleBack}
                        sx={{ color: 'text.secondary' }}
                    >
                        Volver al portal de usuario
                    </Button>
                </form>
            </Paper>
        </Box>
    );
};

export default AdminAuthGate;
