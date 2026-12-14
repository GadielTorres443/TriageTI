/**
 * Consulta pública de estado por folio (GET /tickets/{id}/estado) en el Portal del Usuario.
 * Nunca expone comandos técnicos, notas internas ni datos de otros usuarios.
 */
import React, { useCallback, useState } from 'react';
import {
    Alert,
    Box,
    Button,
    Paper,
    TextField,
    Typography,
} from '@mui/material';
import type { SxProps, Theme } from '@mui/material';
import { SearchRounded } from '@mui/icons-material';
import { MONO_FONT_FAMILY } from '@/config/theme';
import { formatFullDateTime } from '@/lib/formatters';
import type { PublicTicketStatus } from '~types';
import { ticketsApi } from '../api/ticketsApi';
import { CategoryBadge, PriorityBadge, StatusIndicator } from './PriorityBadge';

const lookupStyles: Record<string, SxProps<Theme>> = {
    card: {
        mt: 3,
        p: { xs: 2.25, md: 2.75 },
        borderRadius: 3,
    },
    formRow: {
        display: 'flex',
        gap: 1,
        mt: 1.25,
        flexDirection: { xs: 'column', sm: 'row' },
    },
    resultBox: {
        mt: 2,
        p: 2,
        borderRadius: 2,
        backgroundColor: '#f8fafc',
        border: '1px solid',
        borderColor: 'divider',
    },
    badgesRow: {
        display: 'flex',
        alignItems: 'center',
        gap: 0.75,
        flexWrap: 'wrap',
        mb: 1,
    },
};

export const TicketStatusLookup: React.FC = () => {
    const [folio, setFolio] = useState<string>('');
    const [loading, setLoading] = useState<boolean>(false);
    const [errorMsg, setErrorMsg] = useState<string | null>(null);
    const [result, setResult] = useState<PublicTicketStatus | null>(null);

    const handleSearch = useCallback(
        async (event: React.FormEvent<HTMLFormElement>): Promise<void> => {
            event.preventDefault();
            const cleanId = folio.trim().toUpperCase();
            if (!cleanId) {
                return;
            }
            setLoading(true);
            setErrorMsg(null);
            try {
                const ticket = await ticketsApi.getPublicTicketStatus(cleanId);
                setResult(ticket);
            } catch (err: unknown) {
                setResult(null);
                setErrorMsg(
                    err instanceof Error
                        ? err.message
                        : 'No se encontró una solicitud con ese folio.',
                );
            } finally {
                setLoading(false);
            }
        },
        [folio],
    );

    return (
        <Paper sx={lookupStyles.card}>
            <Typography sx={{ fontWeight: 700, fontSize: '0.9rem' }}>
                ¿Ya tienes un folio? Consulta el estado de tu solicitud
            </Typography>

            <Box component='form' onSubmit={handleSearch} sx={lookupStyles.formRow}>
                <TextField
                    value={folio}
                    onChange={(e) => setFolio(e.target.value)}
                    placeholder='Ej. TI-1234ABCD'
                    size='small'
                    fullWidth
                    slotProps={{
                        input: {
                            sx: { fontFamily: MONO_FONT_FAMILY, fontSize: '0.84rem' },
                        },
                    }}
                />
                <Button
                    type='submit'
                    variant='outlined'
                    startIcon={<SearchRounded fontSize='small' />}
                    disabled={loading || !folio.trim()}
                    sx={{ whiteSpace: 'nowrap', px: 2.25 }}
                >
                    {loading ? 'Buscando...' : 'Consultar'}
                </Button>
            </Box>

            {errorMsg && (
                <Alert severity='warning' sx={{ mt: 1.5, borderRadius: 2 }}>
                    {errorMsg}
                </Alert>
            )}

            {result && (
                <Box sx={lookupStyles.resultBox}>
                    <Box sx={lookupStyles.badgesRow}>
                        <Typography
                            component='span'
                            sx={{
                                fontFamily: MONO_FONT_FAMILY,
                                fontSize: '0.76rem',
                                fontWeight: 700,
                                color: 'text.secondary',
                            }}
                        >
                            {result.id}
                        </Typography>
                        <StatusIndicator status={result.estado} />
                        <PriorityBadge priority={result.prioridad} />
                        <CategoryBadge category={result.categoria} />
                    </Box>

                    <Typography sx={{ fontWeight: 700, fontSize: '0.92rem', mb: 0.4 }}>
                        {result.titulo_resumen}
                    </Typography>

                    <Typography variant='body2' color='text.secondary' sx={{ fontSize: '0.78rem' }}>
                        Actualizado: {formatFullDateTime(result.actualizado_en)} · Estimado:{' '}
                        <strong>{result.tiempo_estimado}</strong>
                    </Typography>

                    {result.incidente_masivo && (
                        <Alert severity='error' sx={{ mt: 1.25, py: 0.25, borderRadius: 1.5 }}>
                            Incidencia general detectada ({result.incidente_masivo.usuarios}{' '}
                            usuarios afectados). Nuestro equipo ya está trabajando en ello.
                        </Alert>
                    )}
                </Box>
            )}
        </Paper>
    );
};

export default TicketStatusLookup;
