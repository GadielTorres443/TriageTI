import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const distDir = path.resolve(__dirname, '..', 'dist');
const indexHtml = path.join(distDir, 'index.html');

if (!fs.existsSync(indexHtml)) {
    throw new Error(`No se encontró ${indexHtml}`);
}

const staticRoutes = [
    path.join(distDir, 'admin', 'index.html'),
    path.join(distDir, 'admin', 'reporte', 'index.html'),
    path.join(distDir, '404.html'),
];

for (const target of staticRoutes) {
    fs.mkdirSync(path.dirname(target), { recursive: true });
    fs.copyFileSync(indexHtml, target);
}
