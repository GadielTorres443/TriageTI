import path from 'node:path';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { TanStackRouterVite } from '@tanstack/router-plugin/vite';

const backendTarget = process.env.VITE_DEV_API_PROXY ?? 'http://127.0.0.1:8000';

export default defineConfig({
    plugins: [
        TanStackRouterVite({
            target: 'react',
            routesDirectory: './src/routes',
            generatedRouteTree: './src/routeTree.gen.ts',
        }),
        react(),
    ],
    resolve: {
        alias: {
            '@': path.resolve(__dirname, './src'),
            '~types': path.resolve(__dirname, './src/types'),
            '~components': path.resolve(__dirname, './src/components'),
            '~features': path.resolve(__dirname, './src/features'),
        },
    },
    build: {
        rollupOptions: {
            output: {
                manualChunks: {
                    'vendor-react': ['react', 'react-dom'],
                    'vendor-mui': ['@mui/material', '@emotion/react', '@emotion/styled'],
                    'vendor-tanstack': ['@tanstack/react-query', '@tanstack/react-router'],
                },
            },
        },
    },
    server: {
        port: 5173,
        proxy: {
            '/tickets': {
                target: backendTarget,
                changeOrigin: true,
            },
            '/incidentes': {
                target: backendTarget,
                changeOrigin: true,
            },
            '/admin/verify': {
                target: backendTarget,
                changeOrigin: true,
            },
            '/rules': {
                target: backendTarget,
                changeOrigin: true,
            },
            '/health': {
                target: backendTarget,
                changeOrigin: true,
            },
        },
    },
});
