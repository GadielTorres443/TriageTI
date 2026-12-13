/**
 * Diálogo estándar (icono + botón cerrar + acciones) para configurar la URL de Amazon API Gateway.
 */
import React, { useCallback, useEffect } from 'react';
import {
    Box,
    Button,
    Dialog,
    DialogActions,
    DialogContent,
    DialogTitle,
    IconButton,
    TextField,
    Typography,
} from '@mui/material';
import type { SxProps, Theme } from '@mui/material';
import { Close, SettingsEthernet } from '@mui/icons-material';
import { zodResolver } from '@hookform/resolvers/zod';
import { useQueryClient } from '@tanstack/react-query';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import {
    getDefaultConfiguredApiUrl,
    getEffectiveApiBaseUrl,
    useAppStore,
} from '@/hooks/useAppStore';
import { useMuiSnackbar } from '@/hooks/useMuiSnackbar';

const apiUrlSchema = z.object({
    apiUrl: z
        .string()
        .trim()
        .refine(
            (val) => val === '' || /^https?:\/\/.+/i.test(val),
            'Ingresa una URL válida con http:// o https://, o déjala vacía para modo local',
        ),
});

type ApiUrlFormValues = z.infer<typeof apiUrlSchema>;

interface ApiConnectionDialogProps {
    /** Controla si el diálogo está abierto */
    open: boolean;
    /** Callback para cerrar el diálogo */
    onClose: () => void;
}

const dialogStyles: Record<string, SxProps<Theme>> = {
    titleRow: {
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
    },
    titleLeft: {
        display: 'flex',
        alignItems: 'center',
        gap: 1,
        fontSize: '0.98rem',
        fontWeight: 600,
    },
    actionsRow: {
        px: 3,
        pb: 2,
        pt: 1,
        display: 'flex',
        justifyContent: 'space-between',
    },
};

export const ApiConnectionDialog: React.FC<ApiConnectionDialogProps> = ({
    open,
    onClose,
}) => {
    const queryClient = useQueryClient();
    const { showSuccess, showInfo } = useMuiSnackbar();
    const setCustomApiBaseUrl = useAppStore((state) => state.setCustomApiBaseUrl);
    const resetCustomApiBaseUrl = useAppStore((state) => state.resetCustomApiBaseUrl);

    const {
        register,
        handleSubmit,
        reset,
        formState: { errors },
    } = useForm<ApiUrlFormValues>({
        resolver: zodResolver(apiUrlSchema),
        defaultValues: {
            apiUrl: getEffectiveApiBaseUrl(),
        },
    });

    useEffect(() => {
        if (open) {
            reset({ apiUrl: getEffectiveApiBaseUrl() });
        }
    }, [open, reset]);

    const onSubmit = useCallback(
        async (values: ApiUrlFormValues): Promise<void> => {
            setCustomApiBaseUrl(values.apiUrl);
            await queryClient.invalidateQueries();
            showSuccess('Endpoint de backend actualizado');
            onClose();
        },
        [onClose, queryClient, setCustomApiBaseUrl, showSuccess],
    );

    const handleRestoreDefault = useCallback(async (): Promise<void> => {
        resetCustomApiBaseUrl();
        reset({ apiUrl: getDefaultConfiguredApiUrl() });
        await queryClient.invalidateQueries();
        showInfo('Se restauró la conexión por defecto');
        onClose();
    }, [onClose, queryClient, reset, resetCustomApiBaseUrl, showInfo]);

    return (
        <Dialog open={open} onClose={onClose} maxWidth='sm' fullWidth>
            <DialogTitle>
                <Box sx={dialogStyles.titleRow}>
                    <Box sx={dialogStyles.titleLeft}>
                        <SettingsEthernet fontSize='small' color='primary' />
                        <span>Conexión con Amazon API Gateway</span>
                    </Box>
                    <IconButton onClick={onClose} size='small' aria-label='Cerrar'>
                        <Close fontSize='small' />
                    </IconButton>
                </Box>
            </DialogTitle>

            <form onSubmit={handleSubmit(onSubmit)} noValidate>
                <DialogContent sx={{ pt: 1 }}>
                    <Typography variant='body2' color='text.secondary' sx={{ mb: 2 }}>
                        Déjalo vacío para usar el servidor local o el proxy de desarrollo. En AWS
                        pega el Invoke URL de tu API Gateway (o defínelo en{' '}
                        <code>public/config.js</code>).
                    </Typography>

                    <TextField
                        {...register('apiUrl')}
                        label='URL Base de API Gateway'
                        placeholder='https://xxxxxx.execute-api.us-east-1.amazonaws.com'
                        error={!!errors.apiUrl}
                        helperText={errors.apiUrl?.message}
                        size='small'
                        fullWidth
                        autoFocus
                    />
                </DialogContent>

                <DialogActions sx={dialogStyles.actionsRow}>
                    <Button type='button' color='secondary' onClick={handleRestoreDefault}>
                        Restaurar por defecto
                    </Button>
                    <Box sx={{ display: 'flex', gap: 1 }}>
                        <Button type='button' variant='outlined' onClick={onClose}>
                            Cancelar
                        </Button>
                        <Button type='submit' variant='contained'>
                            Guardar conexión
                        </Button>
                    </Box>
                </DialogActions>
            </form>
        </Dialog>
    );
};

export default ApiConnectionDialog;
