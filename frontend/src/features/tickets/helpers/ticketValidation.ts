/**
 * Esquema Zod para el formulario de creación de tickets y casos rápidos de prueba.
 */
import { z } from 'zod';
import type { TicketScenarioPreset } from '../types';

export const ticketReportSchema = z.object({
    solicitante: z
        .string()
        .max(80, 'El nombre o área no puede exceder 80 caracteres'),
    correo_solicitante: z
        .string()
        .trim()
        .min(1, 'Ingresa tu correo para enviarte el folio y consultar el estatus')
        .max(120, 'El correo no puede exceder 120 caracteres')
        .email('Ingresa un correo electrónico válido'),
    descripcion: z
        .string()
        .trim()
        .min(8, 'Describe lo que ocurre en al menos 8 caracteres')
        .max(3000, 'La descripción no puede superar los 3000 caracteres'),
});

export type TicketReportFormValues = z.infer<typeof ticketReportSchema>;

export const TICKET_SCENARIO_PRESETS: TicketScenarioPreset[] = [
    {
        key: 'ransomware',
        label: 'Archivos cifrados',
        solicitante: 'Roberto Díaz — Finanzas',
        correo_solicitante: 'roberto.diaz@empresa.com',
        descripcion:
            'Todos mis archivos de Excel aparecieron cifrados con una extensión desconocida y salió una nota en pantalla pidiendo un rescate en bitcoin.',
    },
    {
        key: 'oficina',
        label: 'Oficina sin red',
        solicitante: 'Laura Méndez — Operaciones',
        correo_solicitante: 'laura.mendez@empresa.com',
        descripcion:
            'Se cayó el internet y la red interna en toda la oficina del piso 2, nadie puede conectarse al sistema central desde hace 15 minutos.',
    },
    {
        key: 'phishing_clic',
        label: 'Correo sospechoso',
        solicitante: 'Sofía Castro — Recursos Humanos',
        correo_solicitante: 'sofia.castro@empresa.com',
        descripcion:
            'Recibí un correo sospechoso diciendo que mi cuenta iba a caducar, hice clic en el enlace y puse mi contraseña corporativa.',
    },
    {
        key: 'cuenta',
        label: 'Cuenta bloqueada',
        solicitante: 'Miguel Ángel Ruiz — Ventas',
        correo_solicitante: 'miguel.ruiz@empresa.com',
        descripcion:
            'Cambié mi clave ayer por la tarde y hoy mi cuenta aparece bloqueada cada vez que intento iniciar sesión en Windows.',
    },
    {
        key: 'correo',
        label: 'Firma en Outlook',
        solicitante: 'Elena Vargas — Marketing',
        correo_solicitante: 'elena.vargas@empresa.com',
        descripcion:
            'Outlook tarda en buscar correos viejos y necesito actualizar el teléfono que aparece en mi firma automática.',
    },
];
