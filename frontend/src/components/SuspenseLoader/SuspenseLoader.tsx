/**
 * Envoltorio estándar de React Suspense que reserva espacio para evitar Cumulative Layout Shift (CLS).
 */
import React, { Suspense } from 'react';
import { Box, Fade, LinearProgress, Skeleton } from '@mui/material';
import type { SxProps, Theme } from '@mui/material';

interface SuspenseLoaderProps {
    /** Contenido perezoso o con useSuspenseQuery */
    children: React.ReactNode;
    /** Altura mínima reservada durante la carga para evitar saltos de diseño */
    minHeight?: number | string;
}

const loaderStyles: Record<string, SxProps<Theme>> = {
    fallbackContainer: {
        width: '100%',
        p: 3,
        display: 'flex',
        flexDirection: 'column',
        gap: 1.5,
    },
    progressBar: {
        height: 2,
        borderRadius: 1,
        mb: 1,
    },
};

export const SuspenseLoader: React.FC<SuspenseLoaderProps> = ({
    children,
    minHeight = 280,
}) => {
    const fallback = (
        <Box sx={{ ...loaderStyles.fallbackContainer, minHeight }}>
            <LinearProgress color='primary' sx={loaderStyles.progressBar} />
            <Skeleton variant='text' width='36%' height={32} />
            <Skeleton variant='rounded' width='100%' height={140} />
            <Skeleton variant='text' width='68%' height={24} />
        </Box>
    );

    return (
        <Suspense fallback={fallback}>
            <Fade in timeout={180}>
                <Box sx={{ width: '100%', height: '100%' }}>{children}</Box>
            </Fade>
        </Suspense>
    );
};

export default SuspenseLoader;
