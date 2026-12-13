/**
 * Vista técnica del catálogo de reglas deterministas y arquitectura serverless AWS.
 * Usa carga paralela con useSuspenseQueries (reglas + salud del motor) y Grid v7 (size={{ xs, md }}).
 */
import React from 'react';
import {
    Box,
    Grid,
    Paper,
    Table,
    TableBody,
    TableCell,
    TableContainer,
    TableHead,
    TableRow,
    Typography,
} from '@mui/material';
import type { SxProps, Theme } from '@mui/material';
import { MONO_FONT_FAMILY } from '@/config/theme';
import { PriorityBadge, RuleCodeTag } from '~features/tickets/components/PriorityBadge';
import { AWS_ARCHITECTURE_SERVICES } from '../helpers/rulesHelpers';
import { useSuspenseRulesWithHealth } from '../hooks/useSuspenseRules';

const viewStyles: Record<string, SxProps<Theme>> = {
    page: {
        maxWidth: 1080,
        mx: 'auto',
        px: { xs: 2, md: 3 },
        py: 4,
    },
    headerRow: {
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'flex-start',
        gap: 2,
        flexWrap: 'wrap',
        mb: 3,
    },
    engineMeta: {
        px: 1.5,
        py: 0.75,
        borderRadius: 1,
        border: '1px solid',
        borderColor: 'divider',
        backgroundColor: 'background.paper',
        fontFamily: MONO_FONT_FAMILY,
        fontSize: '0.75rem',
        color: 'text.secondary',
    },
    sectionTitle: {
        mb: 1.5,
        mt: 4,
        fontWeight: 600,
    },
    serviceCard: {
        p: 2,
        height: '100%',
        display: 'flex',
        flexDirection: 'column',
        gap: 0.5,
    },
    layerLabel: {
        fontFamily: MONO_FONT_FAMILY,
        fontSize: '0.7rem',
        color: 'text.secondary',
        textTransform: 'uppercase',
    },
};

export const RulesCatalogView: React.FC = () => {
    const { rules, health } = useSuspenseRulesWithHealth();

    return (
        <Box sx={viewStyles.page}>
            <Box sx={viewStyles.headerRow}>
                <Box sx={{ maxWidth: 680 }}>
                    <Typography variant='h4' sx={{ mb: 0.75 }}>
                        Motor de reglas deterministas
                    </Typography>
                    <Typography variant='body1' color='text.secondary'>
                        La IA no decide sola. Después de clasificar el reporte con Amazon Bedrock,
                        estas reglas fijas evalúan riesgos de seguridad y continuidad operativa,
                        garantizando una prioridad mínima aunque el modelo sugiera menos.
                    </Typography>
                </Box>

                <Box sx={viewStyles.engineMeta}>
                    Motor activo · {rules.length} reglas ·{' '}
                    {health.modo_almacenamiento === 'local'
                        ? 'Modo Local'
                        : `DynamoDB (${health.region})`}
                </Box>
            </Box>

            <TableContainer component={Paper}>
                <Table size='small' aria-label='Tabla de reglas deterministas'>
                    <TableHead>
                        <TableRow sx={{ backgroundColor: '#fafafa' }}>
                            <TableCell sx={{ fontWeight: 600, width: 190 }}>Código</TableCell>
                            <TableCell sx={{ fontWeight: 600, width: 250 }}>Regla</TableCell>
                            <TableCell sx={{ fontWeight: 600, width: 150 }}>
                                Prioridad mínima
                            </TableCell>
                            <TableCell sx={{ fontWeight: 600 }}>Criterio de activación</TableCell>
                        </TableRow>
                    </TableHead>
                    <TableBody>
                        {rules.map((rule) => (
                            <TableRow key={rule.id} hover>
                                <TableCell sx={{ whiteSpace: 'nowrap', py: 1.5 }}>
                                    <RuleCodeTag ruleId={rule.id} />
                                </TableCell>
                                <TableCell sx={{ fontWeight: 600, py: 1.5 }}>
                                    {rule.nombre}
                                </TableCell>
                                <TableCell sx={{ whiteSpace: 'nowrap', py: 1.5 }}>
                                    <PriorityBadge priority={rule.prioridad_minima} />
                                </TableCell>
                                <TableCell sx={{ color: 'text.secondary', py: 1.5 }}>
                                    {rule.motivo}
                                </TableCell>
                            </TableRow>
                        ))}
                    </TableBody>
                </Table>
            </TableContainer>

            <Typography variant='h6' sx={viewStyles.sectionTitle}>
                Servicios AWS integrados en la solución
            </Typography>

            <Grid container spacing={1.5}>
                {AWS_ARCHITECTURE_SERVICES.map((item) => (
                    <Grid key={item.servicio} size={{ xs: 12, sm: 6, md: 3 }}>
                        <Paper sx={viewStyles.serviceCard}>
                            <Typography sx={viewStyles.layerLabel}>{item.capa}</Typography>
                            <Typography sx={{ fontWeight: 600, fontSize: '0.9rem' }}>
                                {item.servicio}
                            </Typography>
                            <Typography variant='body2' color='text.secondary'>
                                {item.responsabilidad}
                            </Typography>
                        </Paper>
                    </Grid>
                ))}
            </Grid>
        </Box>
    );
};

export default RulesCatalogView;
