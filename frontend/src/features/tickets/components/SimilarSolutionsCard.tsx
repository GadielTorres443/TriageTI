/**
 * «Soluciones pasadas»: tickets parecidos ya resueltos y cómo se arreglaron.
 * El backend compara embeddings de Amazon Bedrock (Titan Text Embeddings V2)
 * y, si no hay, las palabras clave del reporte.
 */
import React from 'react';
import { Alert, Box, Button, Chip, Paper, Skeleton, Typography } from '@mui/material';
import { AutoAwesomeRounded, NoteAddOutlined } from '@mui/icons-material';
import { useQuery } from '@tanstack/react-query';
import type { SimilarSolutionsResponse } from '~types';
import { ticketsApi } from '../api/ticketsApi';
import { PRIORITY_LABELS } from '../helpers/ticketHelpers';

interface SimilarSolutionsCardProps {
    ticketId: string;
    /** Copia la solución a las notas internas del técnico */
    onUseSolution: (text: string) => void;
}

export const SimilarSolutionsCard: React.FC<SimilarSolutionsCardProps> = ({
    ticketId,
    onUseSolution,
}) => {
    const { data, isPending, isError } = useQuery<SimilarSolutionsResponse, Error>({
        queryKey: ['tickets', 'similares', ticketId],
        queryFn: () => ticketsApi.getSimilarSolutions(ticketId),
        staleTime: 60 * 1000,
        throwOnError: false,
    });

    return (
        <Paper variant='outlined' sx={{ p: 2, mb: 2, borderColor: 'primary.light' }}>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1.5, flexWrap: 'wrap' }}>
                <AutoAwesomeRounded color='primary' fontSize='small' />
                <Typography sx={{ fontWeight: 700 }}>Soluciones pasadas</Typography>
                {data && (
                    <Chip
                        size='small'
                        variant='outlined'
                        label={
                            data.metodo === 'bedrock-titan'
                                ? 'Amazon Bedrock · Titan Embeddings'
                                : 'Coincidencia por palabras clave'
                        }
                    />
                )}
            </Box>

            {isPending && <Skeleton variant='rounded' height={64} />}
            {isError && (
                <Typography variant='body2' color='text.secondary'>
                    No se pudieron cargar las soluciones parecidas.
                </Typography>
            )}
            {data && data.similares.length === 0 && (
                <Typography variant='body2' color='text.secondary'>
                    Aún no hay tickets parecidos resueltos. Cuando cierres este con una nota,
                    servirá para los siguientes.
                </Typography>
            )}
            {data?.similares.map((item) => (
                <Alert
                    key={item.id}
                    severity='success'
                    variant='outlined'
                    icon={false}
                    sx={{ mb: 1, '& .MuiAlert-message': { width: '100%' } }}
                >
                    <Box
                        sx={{
                            display: 'flex',
                            justifyContent: 'space-between',
                            gap: 1,
                            flexWrap: 'wrap',
                            mb: 0.5,
                        }}
                    >
                        <Typography variant='body2' sx={{ fontWeight: 700 }}>
                            {item.id} · {item.titulo_resumen}
                        </Typography>
                        <Chip
                            size='small'
                            color='success'
                            label={`${item.similitud}% parecido · ${PRIORITY_LABELS[item.prioridad] ?? item.prioridad}`}
                        />
                    </Box>
                    <Typography variant='body2' sx={{ whiteSpace: 'pre-wrap', mb: 1 }}>
                        {item.solucion}
                    </Typography>
                    <Button
                        size='small'
                        startIcon={<NoteAddOutlined fontSize='small' />}
                        onClick={(): void =>
                            onUseSolution(`Según ${item.id} (resuelto antes): ${item.solucion}`)
                        }
                    >
                        Usar en mis notas
                    </Button>
                </Alert>
            ))}
        </Paper>
    );
};

export default SimilarSolutionsCard;
