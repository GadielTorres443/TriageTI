/**
 * Encuesta de satisfacción. El correo de cierre (Amazon SES) enlaza a
 *   /#valorar=TI-XXXX&clave=<clave>&v=si|no
 * La clave va en el fragmento (#): el navegador no lo manda a ningún servidor.
 * Se pide confirmar con un clic porque los antivirus de correo abren los enlaces solos.
 */
import React, { useCallback, useEffect, useState } from 'react';
import {
    Alert,
    Box,
    Button,
    Dialog,
    DialogActions,
    DialogContent,
    DialogTitle,
    TextField,
    ToggleButton,
    ToggleButtonGroup,
    Typography,
} from '@mui/material';
import { ticketsApi } from '../api/ticketsApi';

interface SurveyParams {
    ticketId: string;
    clave: string;
    util: boolean | null;
}

function readSurveyFromHash(): SurveyParams | null {
    const hash = window.location.hash.replace(/^#/, '');
    if (!hash.includes('valorar=')) {
        return null;
    }
    const params = new URLSearchParams(hash);
    const ticketId = params.get('valorar') ?? '';
    const clave = params.get('clave') ?? '';
    if (!/^[A-Za-z0-9_-]{1,40}$/.test(ticketId) || !clave) {
        return null;
    }
    const v = params.get('v');
    return { ticketId, clave, util: v === 'si' ? true : v === 'no' ? false : null };
}

function clearHash(): void {
    window.history.replaceState(null, '', window.location.pathname + window.location.search);
}

export const SatisfactionSurveyDialog: React.FC = () => {
    const [survey, setSurvey] = useState<SurveyParams | null>(null);
    const [util, setUtil] = useState<boolean | null>(null);
    const [comentario, setComentario] = useState('');
    const [sending, setSending] = useState(false);
    const [done, setDone] = useState(false);
    const [error, setError] = useState<string | null>(null);

    useEffect(() => {
        const load = (): void => {
            const parsed = readSurveyFromHash();
            if (parsed) {
                setSurvey(parsed);
                setUtil(parsed.util);
                setComentario('');
                setDone(false);
                setError(null);
            }
        };
        load();
        // El enlace puede abrirse en una pestaña que ya tenía el portal: solo cambia el #.
        window.addEventListener('hashchange', load);
        return (): void => window.removeEventListener('hashchange', load);
    }, []);

    const handleClose = useCallback((): void => {
        clearHash();
        setSurvey(null);
    }, []);

    const handleSubmit = useCallback(async (): Promise<void> => {
        if (!survey || util === null) {
            return;
        }
        setSending(true);
        setError(null);
        try {
            await ticketsApi.rateTicket(survey.ticketId, survey.clave, util, comentario.trim());
            setDone(true);
            clearHash();
        } catch (err: unknown) {
            setError(err instanceof Error ? err.message : 'No se pudo enviar tu valoración.');
        } finally {
            setSending(false);
        }
    }, [comentario, survey, util]);

    if (!survey) {
        return null;
    }

    return (
        <Dialog open onClose={handleClose} maxWidth='xs' fullWidth>
            <DialogTitle>¿Te ayudamos con tu solicitud {survey.ticketId}?</DialogTitle>
            <DialogContent>
                {done ? (
                    <Alert severity='success'>
                        ¡Gracias! Tu opinión llega directo al equipo de Soporte TI.
                    </Alert>
                ) : (
                    <Box sx={{ display: 'flex', flexDirection: 'column', gap: 2, pt: 1 }}>
                        <ToggleButtonGroup
                            exclusive
                            fullWidth
                            value={util === null ? null : util ? 'si' : 'no'}
                            onChange={(_e, v: string | null): void => {
                                if (v) {
                                    setUtil(v === 'si');
                                }
                            }}
                        >
                            <ToggleButton value='si' color='success'>
                                👍 Sí, quedó resuelto
                            </ToggleButton>
                            <ToggleButton value='no' color='error'>
                                👎 No del todo
                            </ToggleButton>
                        </ToggleButtonGroup>
                        <TextField
                            label='Comentario (opcional)'
                            multiline
                            minRows={2}
                            value={comentario}
                            onChange={(e): void => setComentario(e.target.value)}
                            slotProps={{ htmlInput: { maxLength: 500 } }}
                        />
                        <Typography variant='caption' color='text.secondary'>
                            Solo se puede valorar una vez por solicitud.
                        </Typography>
                        {error && <Alert severity='warning'>{error}</Alert>}
                    </Box>
                )}
            </DialogContent>
            <DialogActions>
                <Button onClick={handleClose}>{done ? 'Cerrar' : 'Ahora no'}</Button>
                {!done && (
                    <Button
                        variant='contained'
                        disabled={util === null || sending}
                        onClick={(): void => {
                            void handleSubmit();
                        }}
                    >
                        {sending ? 'Enviando…' : 'Enviar valoración'}
                    </Button>
                )}
            </DialogActions>
        </Dialog>
    );
};

export default SatisfactionSurveyDialog;
