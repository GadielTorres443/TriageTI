# ⚡ TriageTI — Mesa de Ayuda TI Híbrida (Amazon Bedrock + Reglas Deterministas)

Proyecto desarrollado para el **Hackathon AWS desde Cero** (Código Facilito + AWS).

> **Enlace Demo en Línea (AWS Amplify):** https://triageti-amwk85.amplify.app  
> **Consola Admin en Línea:** https://triageti-amwk85.amplify.app/admin  
> **Video de Presentación (≤ 5 min):** `PENDIENTE_PEGAR_ENLACE_DE_VIDEO_AQUI`

---

## 🎯 El Problema
En las mesas de ayuda de TI, los usuarios reportan incidentes con sus propias palabras (*"mis archivos tienen una extensión rara"*, *"nadie en el piso tiene red"*, *"puse mi clave en un link raro"*).
- El triage manual tarda minutos u horas críticas y satura al equipo de Nivel 1.
- Delegar el 100% de la decisión a un LLM puro es riesgoso: una respuesta ambigua del modelo podría clasificar como prioridad `media` o `baja` un ataque de **ransomware** o una **caída masiva**.

## 💡 Nuestra Solución: IA Generativa con Guardrails Deterministas
**TriageTI** procesa el reporte en lenguaje natural en pocos segundos:
1. **Clasifica el ticket:** `cuentas`, `correo`, `red`, `seguridad`, `servidores` o `equipos`.
2. **Prioriza (`crítica`, `alta`, `media`, `baja`) y explica por qué.**
3. **Protege datos sensibles (Amazon Bedrock Guardrails):** anonimiza contraseñas, correos, tarjetas o llaves AWS y bloquea intentos de *prompt injection* antes de guardar o enviar alertas.
4. **Detecta incidentes masivos por agrupación:** si 3+ usuarios distintos reportan un fallo similar en 15 minutos, agrupa los tickets y eleva automáticamente a incidente masivo crítico.
5. **Responde de inmediato al usuario** con pasos seguros y permite consultar su folio sin iniciar sesión (`GET /tickets/{id}/estado`).
6. **Equipa al técnico en `/admin` y `/admin/reporte`** (protegido opcionalmente con `ADMIN_TOKEN`): pasos concretos, comandos copiables, notas internas, auto-refresco en vivo, aviso por correo (Amazon SNS) y exportación a CSV.

### 🛡️ ¿Qué la hace distinta?
**La IA no decide sola.** Después de consultar a **Amazon Bedrock**, un **Motor de Reglas Deterministas** evalúa patrones críticos de seguridad y continuidad operativa (`SEC-RANSOMWARE`, `SEC-PHISHING-COMPROMISO`, `INF-IMPACTO-MASIVO`, `ACC-CUENTA-BLOQUEADA`, etc.). Si una regla coincide, **eleva o garantiza la prioridad mínima aunque el modelo se equivoque**, y la interfaz web muestra de forma transparente **qué regla actuó**.

---

## ☁️ Arquitectura Serverless en AWS

```mermaid
flowchart LR
    U["Usuario / Técnico TI"] -->|HTTPS| AMP["AWS Amplify<br/>Frontend Web"]
    AMP -->|REST JSON| APIGW["Amazon API Gateway<br/>HTTP API"]
    APIGW --> LAM["AWS Lambda<br/>Python 3.12"]
    LAM -->|1. Clasificación y<br/>pasos técnicos| BED["Amazon Bedrock<br/>Amazon Nova Lite"]
    LAM -->|2. Guardrails de<br/>prioridad mínima| RULES["Motor de Reglas<br/>Deterministas"]
    LAM -->|3. Cola y estados| DDB[("Amazon DynamoDB<br/>TriageTI-Tickets")]
    LAM -->|4. Si es CRÍTICO| SNS["Amazon SNS<br/>Correo a Guardia"]
    LAM -->|5. Auditoría JSON| CW["Amazon CloudWatch<br/>Logs"]
    IAM["AWS IAM<br/>Permisos Mínimos"] -.-> LAM
```

### Servicios de AWS Utilizados

| Servicio AWS | Rol dentro de TriageTI |
| :--- | :--- |
| **AWS Amplify** | Hosting web serverless con HTTPS continuo para las vistas de Usuario, Cola de Técnico y Catálogo de Reglas. |
| **Amazon API Gateway** | Puerta de enlace HTTP REST con CORS para `POST /tickets`, `GET /tickets`, `PATCH /tickets/{id}` y `GET /rules`. |
| **AWS Lambda (Python 3.12)** | Lógica serverless que integra Bedrock, aplica el motor de reglas fijas, persiste en DynamoDB y notifica por SNS. |
| **Amazon Bedrock** | Modelo generativo (`Amazon Nova Lite` vía API `converse`) para clasificación semántica, guía de usuario y comandos técnicos. |
| **Amazon DynamoDB** | Almacenamiento NoSQL serverless (`PAY_PER_REQUEST`) de tickets, trazabilidad de reglas y estados (`abierto`, `en curso`, `resuelto`). |
| **Amazon SNS** | Envío instantáneo de correo electrónico al técnico de guardia cuando un ticket alcanza prioridad `crítica`. |
| **Amazon CloudWatch** | Registro estructurado en JSON de cada ticket evaluado, regla disparada y transición de estado. |
| **AWS IAM** | Política de **privilegios mínimos** limitada estrictamente a `PutItem/GetItem/Scan/UpdateItem` en la tabla, `Publish` en el tópico SNS e `InvokeModel` en Bedrock. |

---

## 📂 Estructura del Repositorio

```text
TriageTI/
├── backend/
│   ├── lambda_function.py      # Handler oficial de AWS Lambda + DynamoDB + SNS + CloudWatch
│   ├── rules_engine.py         # Motor de reglas deterministas (guardrails de prioridad)
│   ├── bedrock_client.py       # Integración con Amazon Bedrock (converse API) + fallback seguro
│   ├── local_server.py         # Servidor local sin dependencias para desarrollo y pruebas
│   └── tests/                  # Pruebas unitarias automatizadas (unittest)
├── frontend/                   # SPA React 19 + TypeScript estricto + MUI v7 + Vite
│   ├── public/
│   │   ├── config.js           # Configuración en runtime de URL de Amazon API Gateway
│   │   └── _redirects          # Regla SPA para rutas de cliente en AWS Amplify
│   └── src/
│       ├── components/         # SuspenseLoader, LoadingOverlay, AppErrorBoundary, CustomAppBar
│       ├── features/
│       │   ├── tickets/        # API, hooks useSuspenseQuery cache-first, mutaciones optimistas y vistas
│       │   └── rules/          # Catálogo de reglas deterministas y estado del motor (useSuspenseQueries)
│       ├── routes/             # TanStack Router: / (Portal Usuario), /admin (Tickets) y /admin/reporte (Reporte)
│       ├── hooks/              # useMuiSnackbar, useAuth y store ligero Zustand
│       └── lib/                # apiClient (Axios) y utilidades de formato
├── infra/
│   └── template.yaml           # Infraestructura como Código (AWS SAM / CloudFormation)
├── amplify.yml                 # Configuración de despliegue automático para AWS Amplify
├── empaquetar_aws.ps1          # Genera ZIPs listos para Lambda y Amplify en Windows
└── GUIA_AWS_DESDE_CERO.md      # Tutorial clic por clic en la consola de AWS
```

---

## 🚀 Cómo Ejecutar y Probar Localmente

No necesitas instalar librerías externas para probar toda la interfaz, el motor de reglas y la cola localmente (solo Python 3.10+):

```powershell
# 1. Ejecutar las pruebas unitarias automatizadas
python -m unittest discover -s backend/tests -v

# 2. Iniciar el servidor local (Web + API simulando Lambda)
python backend/local_server.py
```

Abre **http://localhost:8000** en tu navegador.

---

## ☁️ Despliegue en AWS

Tienes dos caminos listos:
1. **Guía visual paso a paso desde la Consola Web de AWS (ideal si es tu primera vez en AWS):** sigue [GUIA_AWS_DESDE_CERO.md](./GUIA_AWS_DESDE_CERO.md).
2. **Despliegue automatizado con AWS SAM CLI:**
   ```powershell
   cd infra
   sam build
   sam deploy --guided
   ```

---

## 🎬 Estructura Sugerida para el Video Demo (Máximo 4:30 min)

> ⚠️ **Recuerda el reglamento:** Si el video supera los **5:00 minutos**, el proyecto queda descalificado. Apunta a **4:15 – 4:30 min**.

1. **0:00 – 0:40 | El Problema y la Propuesta:** Explicar cómo en soporte TI los reportes ambiguos retrasan emergencias, y por qué en **TriageTI** la IA no decide sola gracias a reglas deterministas.
2. **0:40 – 1:30 | Arquitectura en AWS:** Mostrar la pestaña *"Reglas & Arquitectura AWS"* de la web o el diagrama (`Amplify` → `API Gateway` → `Lambda Python` → `Bedrock` + `DynamoDB` + `SNS` + `CloudWatch` + `IAM` con permisos mínimos).
3. **1:30 – 2:50 | Demo en Vivo — Vista Usuario + Regla Crítica + Correo SNS:**
   - Crear un ticket normal (ej. Outlook) y mostrar los pasos de autoservicio.
   - Crear un ticket crítico (ej. Ransomware o *"toda la oficina sin red"*), mostrar el **banner de qué regla determinista actuó** y mostrar el **correo real recibido por Amazon SNS**.
4. **2:50 – 3:50 | Demo en Vivo — Cola del Técnico:**
   - Cambiar a *"Cola de Guardia"*, mostrar que los críticos están arriba, copiar un comando sugerido para el técnico y cambiar el estado de `Abierto` → `En curso` → `Resuelto` (guardado en DynamoDB).
5. **3:50 – 4:25 | Evidencia en AWS y Cierre:** Mostrar brevemente la tabla en DynamoDB / un log JSON en CloudWatch y cerrar con el impacto del proyecto.
