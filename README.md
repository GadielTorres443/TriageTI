# TriageTI — Mesa de Ayuda TI Híbrida (Amazon Bedrock + Reglas Deterministas)

Proyecto desarrollado para el **Hackathon AWS desde Cero** (Código Facilito + AWS).

> **Portal de Usuario (Demo en Línea):** https://triageti-amwk85.amplify.app  
> **Consola Admin (Tickets en Vivo):** https://triageti-amwk85.amplify.app/admin  
> **Reporte Ejecutivo y Reglas:** https://triageti-amwk85.amplify.app/admin/reporte  
> **Video de Presentación (≤ 5 min):** `PENDIENTE_PEGAR_ENLACE_DE_VIDEO_AQUI`

---

## El Problema

En las mesas de ayuda de TI, los usuarios reportan incidentes con sus propias palabras (*"mis archivos tienen una extensión rara"*, *"nadie en el piso tiene red"*, *"puse mi clave en un link raro"*).
- El triage manual tarda minutos u horas críticas y satura al equipo de Nivel 1.
- Delegar el 100% de la decisión a un LLM puro es riesgoso: una respuesta ambigua del modelo podría clasificar como prioridad `media` o `baja` un ataque de **ransomware** o una **caída masiva**.
- Los usuarios no saben en qué estatus va su solicitud sin volver a escribir o llamar a soporte.

---

## Nuestra Solución: IA Generativa con Guardrails Deterministas

**TriageTI** procesa el reporte en lenguaje natural en pocos segundos y conecta al usuario con el equipo de soporte de extremo a extremo:

1. **Clasifica el ticket:** `cuentas`, `correo`, `red`, `seguridad`, `servidores` o `equipos`.
2. **Prioriza (`crítica`, `alta`, `media`, `baja`) y explica por qué.**
3. **Protege datos sensibles (Amazon Bedrock Guardrails):** anonimiza contraseñas, llaves AWS, tarjetas, teléfonos y correos incluidos en la descripción, y bloquea intentos de *prompt injection* (`SEC-INYECCION-PROMPT`) antes de guardar o consultar al modelo.
4. **Detecta incidentes masivos por agrupación (`INF-REPORTES-MULTIPLES`):** si 3 o más usuarios distintos reportan un problema similar en 15 minutos, agrupa los tickets en un incidente crítico único, evita duplicar alertas y permite al técnico cerrarlos todos en 1 clic.
5. **Confirma por correo (Amazon SES) y da autoservicio inmediato:** al registrar un ticket con su correo, el usuario recibe confirmación con su folio, prioridad y pasos seguros; si los pasos lo resuelven, puede cerrar su propio ticket en 1 clic.
6. **Seguimiento en vivo por correo o folio:** desde el portal de usuario (`/`), cualquier persona puede ingresar su **correo electrónico** o **folio** para ver el avance en tiempo real (`Abierto` → `En curso` → `Resuelto`) sin exponer notas internas ni comandos técnicos.
7. **Consola Admin separada y en tiempo real (`/admin` y `/admin/reporte`):** pestaña independiente (sin enlaces visibles desde el portal de usuario), sincronización automática en vivo, protección opcional con `ADMIN_TOKEN`, cambio de estado con notificación por correo al usuario vía **Amazon SES**, notas internas, SLA ITIL en vivo, comandos técnicos filtrados contra instrucciones destructivas, alerta a guardia por **Amazon SNS** y exportación a CSV.
8. **Soluciones pasadas con IA (Amazon Bedrock Titan Text Embeddings V2):** cada ticket se convierte en un vector; al abrir uno nuevo, el técnico ve los 3 tickets **ya resueltos** más parecidos, con la nota que los resolvió y un botón «Usar en mis notas». Si Bedrock no responde, compara por palabras clave.
9. **SLA que se vigila solo (Amazon EventBridge Scheduler):** cada 5 minutos revisa los tickets críticos (15 min) y altos (60 min) que siguen **abiertos** fuera de SLA y manda **un solo** aviso SNS a guardia con todos ellos; el ticket queda marcado `ESCALADO` en la cola.
10. **Encuesta de satisfacción (Amazon SES):** el correo de cierre trae 👍/👎; el usuario confirma en el portal (un voto por ticket, protegido con su clave) y el Reporte muestra el % de satisfacción y los últimos comentarios.
11. **Panel de Amazon CloudWatch:** métricas propias con *Embedded Metric Format* (tickets por prioridad y categoría, Bedrock vs. heurística, latencia p50/p90, tiempo de resolución, SLA vencidos, satisfacción) en un dashboard creado por el template.

### ¿Qué la hace distinta?

**La IA no decide sola.** Después de consultar a **Amazon Bedrock**, un **Motor de Reglas Deterministas** evalúa patrones críticos de seguridad y continuidad operativa (`SEC-RANSOMWARE`, `SEC-PHISHING-COMPROMISO`, `INF-IMPACTO-MASIVO`, `ACC-CUENTA-BLOQUEADA`, `SEC-INYECCION-PROMPT`, `INF-REPORTES-MULTIPLES`, etc.). Si una regla coincide, **eleva o garantiza la prioridad mínima aunque el modelo se equivoque**, y la interfaz web muestra con total transparencia **qué regla actuó**.

---

## Arquitectura Serverless en AWS

```mermaid
flowchart LR
    U["Usuario (/)"] -->|HTTPS| AMP["AWS Amplify<br/>Portal Usuario y Admin"]
    A["Técnico TI (/admin)"] -->|HTTPS| AMP
    AMP -->|REST JSON| APIGW["Amazon API Gateway<br/>HTTP API"]
    APIGW --> LAM["AWS Lambda<br/>Python 3.12"]
    LAM -->|0. PII y Prompt Injection| GR["Amazon Bedrock Guardrails<br/>(con filtro local de respaldo)"]
    LAM -->|1. Clasificación y pasos| BED["Amazon Bedrock<br/>Amazon Nova Lite"]
    LAM -->|2. Guardrails fijos e<br/>Incidentes Masivos| RULES["Motor de Reglas<br/>Deterministas"]
    LAM -->|3. Cola, notas y estados| DDB[("Amazon DynamoDB<br/>TriageTI-Tickets")]
    LAM -->|4. Alerta si CRÍTICO| SNS["Amazon SNS<br/>Correo a Guardia TI"]
    LAM -->|5. Folio y cambios de<br/>estatus al usuario| SES["Amazon SES<br/>Correo al Solicitante"]
    LAM -->|6. Auditoría JSON y métricas EMF| CW["Amazon CloudWatch<br/>Logs + Dashboard"]
    LAM -->|7. Soluciones pasadas| EMB["Amazon Bedrock<br/>Titan Text Embeddings V2"]
    SCH["Amazon EventBridge<br/>Scheduler (cada 5 min)"] -->|Revisión de SLA| LAM
    IAM["AWS IAM<br/>Permisos Mínimos"] -.-> LAM
```

### Servicios de AWS Utilizados

| Servicio AWS | Rol dentro de TriageTI |
| :--- | :--- |
| **AWS Amplify** | Hosting web serverless con HTTPS continuo para el Portal de Usuario (`/`), Consola Admin (`/admin`) y Reporte Ejecutivo (`/admin/reporte`), con generación de rutas estáticas para acceso directo `200 OK`. |
| **Amazon API Gateway** | Puerta de enlace HTTP API con CORS para todos los endpoints públicos y administrativos. |
| **AWS Lambda (Python 3.12)** | Backend serverless que orquesta Bedrock Guardrails, Bedrock Nova Lite, el motor de reglas deterministas, la agrupación de incidentes masivos, DynamoDB, SNS y SES. |
| **Amazon Bedrock** | Modelo generativo (`Amazon Nova Lite` vía API `converse`) para clasificación semántica, guía de autoservicio y comandos técnicos (con filtro de seguridad que descarta comandos destructivos). |
| **Amazon Bedrock Guardrails** | Anonimización de datos sensibles (PII) y detección de ataques de *prompt injection* (`ApplyGuardrail`), con respaldo determinista local si no está configurado. |
| **Amazon DynamoDB** | Almacenamiento NoSQL serverless (`PAY_PER_REQUEST`) de tickets, correos, notas del técnico, incidentes masivos, trazabilidad de reglas y estados (`abierto`, `en curso`, `resuelto`). |
| **Amazon SNS** | Envío instantáneo de alerta por correo al técnico de guardia cuando un ticket alcanza prioridad `crítica` (con control anti-duplicados en incidentes masivos y tope diario configurable). |
| **Amazon SES** | Envío de correos transaccionales HTML/texto al solicitante con su folio e información al crear el ticket, y actualización automática cuando el técnico cambia el estatus hasta quedar `resuelto`. |
| **Amazon Bedrock (Titan Text Embeddings V2)** | Vector de 256 dimensiones de cada ticket (ya anonimizado por Guardrails) para encontrar tickets parecidos ya resueltos y reutilizar su solución. |
| **Amazon EventBridge Scheduler** | Invoca la Lambda cada 5 minutos para escalar por SNS los tickets críticos/altos abiertos fuera de SLA (marca atómica: un aviso por ticket). |
| **Amazon CloudWatch** | Dashboard `TriageTI` con métricas propias (*Embedded Metric Format*, sin permisos extra) y registro estructurado en JSON de cada ticket creado, regla activada, detección de guardrail, resolución por autoservicio o incidente masivo y transición de estado. |
| **AWS IAM** | Política de **privilegios mínimos** limitada estrictamente a `PutItem/GetItem/Scan/UpdateItem` en la tabla DynamoDB, `Publish` en el tópico SNS, `SendEmail` en SES e `InvokeModel`/`ApplyGuardrail` en Bedrock. |

---

## Endpoints de la API

| Método | Ruta | Acceso | Descripción |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Público | Estado del servicio, región AWS, modo de almacenamiento y si `ADMIN_TOKEN` está activo. |
| `GET` | `/rules` | Público | Catálogo completo de reglas deterministas activas. |
| `POST` | `/tickets` | Público | Crea y analiza un ticket (recibe `solicitante`, `correo_solicitante`, `descripcion`), aplica Guardrails + Bedrock + Reglas, dispara SNS/SES y guarda en DynamoDB. |
| `GET` | `/tickets/por-correo?correo=...` | Público | Devuelve la lista de tickets asociados a ese correo con solo campos públicos seguros (folio, estado, prioridad, pasos de usuario). |
| `GET` | `/tickets/{id}/estado` | Público | Consulta pública acotada por folio sin exponer notas internas ni comandos técnicos. |
| `POST` | `/tickets/{id}/autoservicio` | Creador del ticket | Cierra el ticket si los pasos funcionaron. Exige la `clave_autoservicio` que solo recibe quien lo creó (respuesta del alta). No vale para tickets críticos ni de un incidente masivo. |
| `POST` | `/admin/verify` | Admin | Valida el `ADMIN_TOKEN`. Si la Lambda no tiene `ADMIN_TOKEN`, responde 409 (no da por buena ninguna clave). |
| `GET` | `/tickets` | Admin | Lista la cola priorizada (`?estado=...&limite=...`) y el resumen de métricas en vivo. |
| `GET` | `/tickets/{id}` | Admin | Detalle completo de un ticket (comandos técnicos, explicación de regla, notas, guardrail). |
| `PATCH` / `PUT` | `/tickets/{id}` | Admin | Actualiza `estado` (`abierto`, `en curso`, `resuelto`) y/o `notas_tecnico`; si cambia el estado y el ticket tiene correo, notifica vía **Amazon SES**. |
| `GET` | `/tickets/{id}/similares` | Admin | Hasta 3 tickets resueltos parecidos (Titan Embeddings o palabras clave) con la solución que se aplicó. |
| `POST` | `/tickets/{id}/valoracion` | Creador del ticket | Encuesta de satisfacción: `{clave, util, comentario}`; un voto por ticket y solo si está resuelto. |
| `POST` | `/incidentes/{id}/resolver` | Admin | Resuelve en bloque todos los tickets activos de un incidente masivo con una nota común. |

---

## Variables de Entorno (AWS Lambda)

| Variable | Requerida en AWS | Descripción |
| :--- | :--- | :--- |
| `TICKETS_TABLE` | Sí | Nombre de la tabla DynamoDB (ej. `TriageTI-Tickets`). |
| `SNS_TOPIC_ARN` | Sí (para alertas críticas) | ARN del tópico estándar de Amazon SNS para guardia TI. |
| `BEDROCK_MODEL_ID` | Recomendada | ID del modelo/perfil de inferencia (por defecto `us.amazon.nova-lite-v1:0`). |
| `SES_FROM_EMAIL` | Recomendada | Correo verificado en Amazon SES para enviar confirmación con folio y cambios de estatus al usuario. |
| `PORTAL_URL` | Opcional | URL pública del portal en Amplify incluida en los correos SES (por defecto `https://triageti-amwk85.amplify.app`). |
| `ADMIN_TOKEN` | Recomendada (12+ caracteres) | Clave secreta para exigir inicio de sesión en `/admin` y proteger endpoints administrativos (`hmac.compare_digest`). |
| `BEDROCK_GUARDRAIL_ID` | Opcional | ID de un Guardrail creado en Amazon Bedrock para anonimización PII y bloqueo de inyección. |
| `BEDROCK_GUARDRAIL_VERSION` | Opcional | Versión publicada del Guardrail (por defecto `DRAFT`). |
| `EMBEDDINGS_MODEL_ID` | Opcional | Modelo de embeddings para soluciones pasadas (por defecto `amazon.titan-embed-text-v2:0`). |
| `MAX_ALERTAS_SNS_DIA` | Opcional | Tope diario de alertas SNS para control de costos y anti-abuso (por defecto `50`). |

---

## Seguridad Implementada (Defensa en Profundidad)

- **Consola Admin aislada y autenticada:** `/admin` no está enlazada desde el portal público (`/`), exige `ADMIN_TOKEN` validado en tiempo constante (`hmac.compare_digest` en bytes), guarda la sesión solo en `sessionStorage` y nunca envía el token a rutas públicas.
- **Datos públicos acotados:** `GET /tickets/por-correo` y `GET /tickets/{id}/estado` jamás devuelven `notas_tecnico`, `pasos_tecnico`, `comandos_sugeridos`, `embedding` ni `clave_autoservicio`.
- **Autoservicio y encuesta con clave única por ticket:** `clave_autoservicio` (generada con `secrets.token_urlsafe`) solo se entrega al creador del ticket (ni siquiera viaja al panel admin), impide cerrar tickets críticos o incidentes masivos y exige escrituras condicionales atómicas en DynamoDB.
- **Protección contra PII e Inyección de Prompt:** Amazon Bedrock Guardrails (más filtro local de respaldo) anonimiza contraseñas, tarjetas, llaves AWS (`AKIA`/`ASIA`) y datos personales antes de persistir o enviar correos, y bloquea ataques de *prompt injection* (`SEC-INYECCION-PROMPT`) sin pasarlos al LLM.
- **Filtro de comandos peligrosos y endurecimiento HTTP:** descarta cualquier comando destructivo sugerido por el modelo (`rm -rf /`, `Remove-Item -Recurse`, `iwr | iex`, etc.), oculta trazas internas en respuestas `500`, aplica *throttling* en API Gateway + tope diario en SNS y añade `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` y `Cache-Control: no-store`.

---

## Estructura del Repositorio

```text
TriageTI/
├── backend/
│   ├── lambda_function.py      # Handler oficial de AWS Lambda + DynamoDB + SNS + SES + CloudWatch
│   ├── rules_engine.py         # Motor de reglas deterministas (guardrails de prioridad)
│   ├── bedrock_client.py       # Integración con Amazon Bedrock (converse API) + filtro de comandos + fallback
│   ├── guardrails.py           # Amazon Bedrock Guardrails (PII / prompt injection) + filtro local
│   ├── incidentes.py           # Detección y agrupación de incidentes masivos (3+ usuarios en 15 min)
│   ├── nivel_pro.py            # Soluciones pasadas (Titan Embeddings), SLA vencido y métricas EMF
│   ├── local_server.py         # Servidor local sin dependencias externas para desarrollo y pruebas
│   └── tests/                  # 99 pruebas unitarias automatizadas (unittest)
├── frontend/                   # SPA React 19 + TypeScript estricto + MUI v7 + TanStack + Vite
│   ├── public/
│   │   ├── config.js           # Configuración en runtime de URL de Amazon API Gateway
│   │   └── _redirects          # Regla SPA de respaldo para hosting estático
│   ├── scripts/
│   │   └── prepare-static-routes.mjs  # Genera admin/index.html, admin/reporte/index.html y 404.html
│   └── src/
│       ├── components/         # SuspenseLoader, LoadingOverlay, AppErrorBoundary, AdminShellLayout y AdminAuthGate
│       ├── features/
│       │   ├── tickets/        # API, hooks TanStack Query en vivo, formulario con correo, seguimiento, encuesta y similares
│       │   └── rules/          # Reporte ejecutivo, métricas, exportación CSV y catálogo de reglas
│       ├── routes/             # TanStack Router: / (Portal Usuario), /admin (Tickets) y /admin/reporte (Reporte)
│       ├── hooks/              # useMuiSnackbar, useAuth y store Zustand
│       └── lib/                # apiClient (Axios sin preflight extra), realtimeSync (BroadcastChannel) y formato SLA
├── infra/
│   └── template.yaml           # Infraestructura como Código (AWS SAM / CloudFormation)
├── amplify.yml                 # Configuración de build y despliegue automático para AWS Amplify
├── package.json                # Scripts raíz para build de Amplify
├── empaquetar_aws.ps1          # Compila el frontend y genera ZIPs listos para Lambda y Amplify en Windows
└── GUIA_AWS_DESDE_CERO.md      # Tutorial paso a paso en la Consola de AWS (incluye DynamoDB, SNS, SES, Lambda y Amplify)
```

---

## Cómo Ejecutar y Probar Localmente

No necesitas credenciales de AWS para ejecutar pruebas unitarias ni probar el flujo completo localmente (solo Python 3.10+ y Node.js 20+ si deseas recompilar el frontend):

```powershell
# 1. Ejecutar las 99 pruebas unitarias automatizadas
python -m unittest discover -s backend/tests -v

# 2. (Opcional) Compilar frontend y empaquetar ZIPs de AWS
.\empaquetar_aws.ps1

# 3. Iniciar el servidor local (Web + API simulando Lambda)
python backend/local_server.py
```

Abre **http://localhost:8000** para el Portal de Usuario y **http://localhost:8000/admin** para la Consola Admin.

---

## Despliegue en AWS

Tienes dos caminos listos:
1. **Guía visual paso a paso desde la Consola Web de AWS (ideal si es tu primera vez en AWS):** sigue [GUIA_AWS_DESDE_CERO.md](./GUIA_AWS_DESDE_CERO.md).
2. **Despliegue automatizado con AWS SAM CLI:**
   ```powershell
   cd infra
   sam build
   sam deploy --guided
   ```

---

## Estructura Sugerida para el Video Demo (Máximo 4:30 min)

> **Recuerda el reglamento:** Si el video supera los **5:00 minutos**, el proyecto queda descalificado. Apunta a **4:15 – 4:30 min**.

1. **0:00 – 0:40 | El Problema y la Propuesta:** Explicar cómo en soporte TI los reportes ambiguos retrasan emergencias, y por qué en **TriageTI** la IA no decide sola gracias a reglas deterministas y Bedrock Guardrails.
2. **0:40 – 1:25 | Arquitectura en AWS:** Mostrar `/admin/reporte` o el diagrama (`Amplify` → `API Gateway` → `Lambda Python` → `Bedrock + Guardrails` + `DynamoDB` + `SNS` + `SES` + `CloudWatch` + `IAM` con permisos mínimos).
3. **1:25 – 2:45 | Demo en Vivo — Portal Usuario (`/`), Regla Crítica y Correos:**
   - Reportar un ticket ingresando nombre y correo; mostrar el comprobante con folio, los pasos de autoservicio y el **correo recibido por Amazon SES**.
   - Reportar un incidente crítico (ej. Ransomware o *"toda la oficina sin red"*), mostrar el banner de qué **regla determinista actuó** y la **alerta recibida por Amazon SNS**.
4. **2:45 – 3:50 | Demo en Vivo — Consola Admin (`/admin`) y Seguimiento en Tiempo Real:**
   - Abrir `/admin` en otra pestaña: mostrar la cola priorizada en tiempo real, copiar un comando técnico, agregar una nota interna y cambiar el estado de `Abierto` → `En curso` → `Resuelto`.
   - Volver al Portal de Usuario (`/`), buscar por correo en **Consultar estatus** y mostrar el progreso actualizado a `Resuelto` (y el correo de actualización de Amazon SES).
5. **3:50 – 4:25 | Evidencia en AWS y Cierre:** Mostrar brevemente DynamoDB / un log JSON en CloudWatch y cerrar con el impacto del proyecto.

---

## Equipo / Colaboradores

- **Gadiel Torres** — [@GadielTorres443](https://github.com/GadielTorres443)
- **Vladimir Carpio Morales** — [@vladimircarpiomorales](https://github.com/vladimircarpiomorales) · `vladimir.carpio.morales@gmail.com`
