/**
 * Portal del Usuario (/) — Interfaz colorida, limpia y directa para reportar problemas de TI.
 */
import React, { useCallback, useState } from 'react';
import { Box, Button, Grid, Paper, TextField, Typography } from '@mui/material';
import type { SxProps, Theme } from '@mui/material';
import { SendRounded } from '@mui/icons-material';
import { zodResolver } from '@hookform/resolvers/zod';
import { useForm } from 'react-hook-form';
import { MONO_FONT_FAMILY } from '@/config/theme';
import type { Ticket } from '~types';
import {
    TICKET_SCENARIO_PRESETS,
    ticketReportSchema,
} from '../helpers/ticketValidation';
import type { TicketReportFormValues } from '../helpers/ticketValidation';
import { useCreateTicket } from '../hooks/useTicketMutations';
import type { TicketScenarioPreset } from '../types';
import { TicketReceiptCard } from './TicketReceiptCard';
import { TicketStatusLookup } from './TicketStatusLookup';

const PRESET_ACCENTS: Record<string, { bg: string; border: string; text: string }> = {
    ransomware: { bg: '#fff1f2', border: '#fecdd3', text: '#be123c' },
    oficina: { bg: '#ecfeff', border: '#a5f3fc', text: '#0e7490' },
    phishing_clic: { bg: '#f5f3ff', border: '#ddd6fe', text: '#6d28d9' },
    cuenta: { bg: '#fff7ed', border: '#fed7aa', text: '#c2410c' },
    correo: { bg: '#eff6ff', border: '#bfdbfe', text: '#1d4ed8' },
};

const portalStyles: Record<string, SxProps<Theme>> = {
    backdrop: {
        minHeight: 'calc(100vh - 62px)',
        background:
            'radial-gradient(circle at 15% 0%, #e0e7ff 0%, #e0f2fe 38%, #f4f7fb 78%)',
        py: { xs: 3.5, md: 6 },
        px: 2,
    },
    container: {
        maxWidth: 620,
        mx: 'auto',
    },
    headingBox: {
        textAlign: 'center',
        mb: 3.5,
    },
    card: {
        overflow: 'hidden',
        borderRadius: 3,
        boxShadow: '0 12px 32px rgba(79, 70, 229, 0.08)',
    },
    accentStrip: {
        height: 5,
        background: 'linear-gradient(90deg, #4f46e5 0%, #06b6d4 55%, #10b981 100%)',
    },
    formInner: {
        p: { xs: 2.5, md: 3.5 },
        display: 'flex',
        flexDirection: 'column',
        gap: 2.5,
    },
    labelRow: {
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'baseline',
        mb: 0.75,
    },
    counter: {
        fontFamily: MONO_FONT_FAMILY,
        fontSize: '0.72rem',
        color: 'text.secondary',
    },
    presetsWrap: {
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        gap: 0.85,
    },
};

export const TicketReportWorkspace: React.FC = () => {
    const createTicketMutation = useCreateTicket();
    const [submittedTicket, setSubmittedTicket] = useState<Ticket | null>(null);

    const {
        register,
        handleSubmit,
        setValue,
        watch,
        reset,
        formState: { errors },
    } = useForm<TicketReportFormValues>({
        resolver: zodResolver(ticketReportSchema),
        defaultValues: {
            solicitante: '',
            correo_solicitante: '',
            descripcion: '',
        },
    });

    const descripcionActual = watch('descripcion') ?? '';

    const handleApplyPreset = useCallback(
        (preset: TicketScenarioPreset): void => {
            setValue('solicitante', preset.solicitante, { shouldValidate: true });
            setValue('correo_solicitante', preset.correo_solicitante, { shouldValidate: true });
            setValue('descripcion', preset.descripcion, { shouldValidate: true });
        },
        [setValue],
    );

    const onSubmit = useCallback(
        (values: TicketReportFormValues): void => {
            const correoLimpio = values.correo_solicitante.trim().toLowerCase();
            createTicketMutation.mutate(
                {
                    solicitante: values.solicitante.trim() || undefined,
                    correo_solicitante: correoLimpio,
                    descripcion: values.descripcion.trim(),
                },
                {
                    onSuccess: (created: Ticket): void => {
                        try {
                            sessionStorage.setItem('TRIAGE_LAST_USER_EMAIL', correoLimpio);
                        } catch {
                            // Ignorar si sessionStorage no está disponible
                        }
                        setSubmittedTicket(created);
                    },
                },
            );
        },
        [createTicketMutation],
    );

    const handleReportAnother = useCallback((): void => {
        reset({ solicitante: '', correo_solicitante: '', descripcion: '' });
        setSubmittedTicket(null);
    }, [reset]);

    return (
        <Box sx={portalStyles.backdrop}>
            <Box sx={portalStyles.container}>
                {submittedTicket ? (
                    <TicketReceiptCard
                        ticket={submittedTicket}
                        onReportAnother={handleReportAnother}
                    />
                ) : (
                    <>
                        <Box sx={portalStyles.headingBox}>
                            <Typography
                                variant='h4'
                                sx={{
                                    fontSize: { xs: '1.5rem', md: '1.85rem' },
                                    fontWeight: 800,
                                    color: '#0f172a',
                                    mb: 0.75,
                                }}
                            >
                                ¿En qué podemos ayudarte hoy?
                            </Typography>
                            <Typography variant='body1' color='text.secondary'>
                                Cuéntanos tu problema de TI y recibe ayuda inmediata.
                            </Typography>
                        </Box>

                        <Paper sx={portalStyles.card}>
                            <Box sx={portalStyles.accentStrip} />
                            <form onSubmit={handleSubmit(onSubmit)} noValidate>
                                <Box sx={portalStyles.formInner}>
                                    <Grid container spacing={2}>
                                        <Grid size={{ xs: 12, sm: 6 }}>
                                            <Typography
                                                component='label'
                                                htmlFor='input-solicitante'
                                                sx={{
                                                    display: 'block',
                                                    fontSize: '0.84rem',
                                                    fontWeight: 700,
                                                    mb: 0.75,
                                                }}
                                            >
                                                Tu nombre y área
                                            </Typography>
                                            <TextField
                                                id='input-solicitante'
                                                {...register('solicitante')}
                                                placeholder='Ej. Laura Méndez — Operaciones'
                                                error={!!errors.solicitante}
                                                helperText={errors.solicitante?.message}
                                                size='small'
                                                fullWidth
                                            />
                                        </Grid>

                                        <Grid size={{ xs: 12, sm: 6 }}>
                                            <Typography
                                                component='label'
                                                htmlFor='input-correo'
                                                sx={{
                                                    display: 'block',
                                                    fontSize: '0.84rem',
                                                    fontWeight: 700,
                                                    mb: 0.75,
                                                }}
                                            >
                                                Tu correo electrónico
                                            </Typography>
                                            <TextField
                                                id='input-correo'
                                                type='email'
                                                {...register('correo_solicitante')}
                                                placeholder='nombre@empresa.com'
                                                error={!!errors.correo_solicitante}
                                                helperText={errors.correo_solicitante?.message}
                                                size='small'
                                                fullWidth
                                            />
                                        </Grid>
                                    </Grid>

                                    <Box>
                                        <Box sx={portalStyles.labelRow}>
                                            <Typography
                                                component='label'
                                                htmlFor='input-descripcion'
                                                sx={{ fontSize: '0.84rem', fontWeight: 700 }}
                                            >
                                                ¿Qué está ocurriendo?
                                            </Typography>
                                            <Typography component='span' sx={portalStyles.counter}>
                                                {descripcionActual.length} / 3000
                                            </Typography>
                                        </Box>

                                        <TextField
                                            id='input-descripcion'
                                            {...register('descripcion')}
                                            placeholder='Ej. No puedo conectarme a la red o mi cuenta aparece bloqueada...'
                                            error={!!errors.descripcion}
                                            helperText={errors.descripcion?.message}
                                            multiline
                                            minRows={5}
                                            fullWidth
                                        />
                                    </Box>

                                    <Box sx={portalStyles.presetsWrap}>
                                        <Typography
                                            sx={{
                                                fontSize: '0.75rem',
                                                fontWeight: 600,
                                                color: 'text.secondary',
                                                mr: 0.25,
                                            }}
                                        >
                                            Ejemplos:
                                        </Typography>
                                        {TICKET_SCENARIO_PRESETS.map((preset) => {
                                            const acc = PRESET_ACCENTS[preset.key] ?? {
                                                bg: '#f1f5f9',
                                                border: '#cbd5e1',
                                                text: '#334155',
                                            };
                                            return (
                                                <Box
                                                    key={preset.key}
                                                    component='button'
                                                    type='button'
                                                    onClick={() => handleApplyPreset(preset)}
                                                    sx={{
                                                        appearance: 'none',
                                                        cursor: 'pointer',
                                                        fontFamily: 'inherit',
                                                        fontSize: '0.74rem',
                                                        fontWeight: 600,
                                                        px: 1.25,
                                                        py: 0.45,
                                                        borderRadius: '999px',
                                                        border: '1px solid',
                                                        borderColor: acc.border,
                                                        backgroundColor: acc.bg,
                                                        color: acc.text,
                                                        transition: 'transform 0.12s ease',
                                                        '&:hover': {
                                                            transform: 'translateY(-1px)',
                                                        },
                                                    }}
                                                >
                                                    {preset.label}
                                                </Box>
                                            );
                                        })}
                                    </Box>

                                    <Button
                                        type='submit'
                                        variant='contained'
                                        size='large'
                                        endIcon={<SendRounded fontSize='small' />}
                                        disabled={createTicketMutation.isPending}
                                        sx={{ py: 1.3, fontSize: '0.93rem' }}
                                    >
                                        {createTicketMutation.isPending
                                            ? 'Procesando solicitud...'
                                            : 'Enviar solicitud'}
                                    </Button>
                                </Box>
                            </form>
                        </Paper>

                        <TicketStatusLookup />
                    </>
                )}
            </Box>
        </Box>
    );
};

export default TicketReportWorkspace;
