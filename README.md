# ETL Tipo de Cambio USD/PEN

[![CI](https://github.com/Getaway2022/etl-tipo-cambio/actions/workflows/ci.yml/badge.svg)](https://github.com/Getaway2022/etl-tipo-cambio/actions/workflows/ci.yml)
[![ETL diario](https://github.com/Getaway2022/etl-tipo-cambio/actions/workflows/etl.yml/badge.svg)](https://github.com/Getaway2022/etl-tipo-cambio/actions/workflows/etl.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)

Pipeline de datos automatizado que **todos los días hábiles** descarga el tipo de cambio oficial
(sistema bancario SBS) desde la **API pública del BCRP**, lo limpia con **pandas**, lo carga en
**PostgreSQL** y envía un **reporte o una alerta por Telegram y/o correo**. Se ejecuta solo con
**GitHub Actions** (cron), sin servidores propios.

```
Tipo de cambio SBS - 21/12/2026

Compra:    S/ 3.470
Venta:     S/ 3.481
Spread:    S/ 0.011
Variación: ▲ +0.086% vs. día hábil anterior

Últimos 19 días hábiles (venta): mín S/ 3.455 | máx S/ 3.496
```

## Arquitectura

```mermaid
flowchart LR
    A[GitHub Actions<br/>cron L-V 18:00 Lima] --> B[Extract<br/>API BCRP]
    B --> C[Transform<br/>pandas: limpieza y validación]
    C --> D[(Load<br/>PostgreSQL · upsert)]
    D --> E[Report<br/>variación, mín/máx]
    E --> F[Telegram]
    E --> G[Correo SMTP]
    D --> H[Power BI]
    D --> I[CSV como artifact]
```

| Etapa | Módulo | Qué hace |
|---|---|---|
| Extract | [`extract.py`](etl_tipo_cambio/extract.py) | Llama a la API del BCRP (series `PD04639PD`, compra, y `PD04640PD`, venta) con reintentos y backoff exponencial. |
| Transform | [`transform.py`](etl_tipo_cambio/transform.py) | Convierte fechas `01.Dic.26` a `date`, descarta `n.d.` (feriados), valores fuera de rango y venta < compra, elimina duplicados y calcula el spread. |
| Load | [`load.py`](etl_tipo_cambio/load.py) | Upsert por fecha (`INSERT ... ON CONFLICT DO UPDATE`): se puede reejecutar sin duplicar datos y corrige los que hayan sido revisados. |
| Report | [`report.py`](etl_tipo_cambio/report.py) | Calcula la variación contra el día hábil anterior **usando el histórico de la BD** y marca una alerta si supera el umbral. |
| Notify | [`notify.py`](etl_tipo_cambio/notify.py) | Envía por Telegram y/o correo. Si un canal falla, el otro envía el mensaje de todos modos. Si el pipeline falla, avisa del error. |

## Stack

Python 3.11+ · pandas · SQLAlchemy 2 · psycopg 3 · PostgreSQL 16 · requests · pytest · Ruff ·
GitHub Actions · Docker Compose

## Estructura

```
etl-tipo-cambio/
├── etl_tipo_cambio/
│   ├── __main__.py      # CLI: python -m etl_tipo_cambio
│   ├── config.py        # configuración por variables de entorno
│   ├── extract.py
│   ├── transform.py
│   ├── load.py
│   ├── report.py
│   ├── notify.py
│   └── pipeline.py      # orquesta todas las etapas
├── tests/               # pytest: unitarios + integración con SQLite y PostgreSQL
├── sql/schema.sql       # tabla + vista analítica para Power BI
├── .github/workflows/
│   ├── ci.yml           # lint + tests en cada push/PR (Python 3.11-3.13, Postgres real)
│   └── etl.yml          # ejecución diaria programada
├── docker-compose.yml   # PostgreSQL local
└── .env.example
```

## Ejecutar en local

```bash
git clone https://github.com/Getaway2022/etl-tipo-cambio.git
cd etl-tipo-cambio
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/Mac: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env    # y completa los valores

# Solo ver qué se descargaría (no escribe nada)
python -m etl_tipo_cambio --dry-run

# PostgreSQL local con Docker
docker compose up -d
python -m etl_tipo_cambio --days 365 --csv data/tipo_cambio.csv   # carga un año de histórico
```

Si no defines `DATABASE_URL`, se usa SQLite (`data/tipo_cambio.db`), útil para probar sin Docker.

| Opción | Descripción |
|---|---|
| `--dry-run` | Extrae y transforma, pero no escribe en la BD ni notifica |
| `--days N` | Días hacia atrás a descargar (por defecto 10, cubre feriados) |
| `--csv ruta` | Exporta el histórico completo a CSV |
| `-v` | Logs detallados |

## Tests

```bash
pytest --cov          # tests + cobertura
ruff check . && ruff format --check .
```

- Las llamadas HTTP, SMTP y Telegram se simulan con mocks: los tests no dependen de internet.
- Los tests de carga corren contra **SQLite** en local y también contra **PostgreSQL real** en CI
  (servicio de GitHub Actions). Para correrlos en local contra Postgres:
  `TEST_DATABASE_URL=postgresql://etl:etl@localhost:5432/tipo_cambio pytest`
- CI exige una cobertura mínima del 85% (actualmente ~97%).

## Despliegue con GitHub Actions

El workflow [`etl.yml`](.github/workflows/etl.yml) corre de lunes a viernes a las 18:00 (Lima) y
también se puede lanzar a mano desde **Actions → ETL diario → Run workflow**.

1. **Base de datos gratuita**: crea un proyecto en [Neon](https://neon.tech) o
   [Supabase](https://supabase.com) y copia la cadena de conexión (`postgresql://...?sslmode=require`).
2. **Bot de Telegram** (opcional): habla con [@BotFather](https://t.me/BotFather) → `/newbot` para
   obtener el token; envía un mensaje a tu bot y obtén tu `chat_id` con
   [@userinfobot](https://t.me/userinfobot).
3. **Correo** (opcional): con Gmail, activa la verificación en dos pasos y crea una
   [contraseña de aplicación](https://myaccount.google.com/apppasswords).
4. En el repo, ve a **Settings → Secrets and variables → Actions** y crea:

| Secreto | Ejemplo |
|---|---|
| `DATABASE_URL` | `postgresql://user:pass@ep-xxx.neon.tech/neondb?sslmode=require` |
| `TELEGRAM_BOT_TOKEN` | `123456:ABC...` |
| `TELEGRAM_CHAT_ID` | `987654321` |
| `SMTP_HOST` / `SMTP_PORT` | `smtp.gmail.com` / `587` |
| `SMTP_USER` / `SMTP_PASSWORD` | tu correo / contraseña de aplicación |
| `EMAIL_FROM` / `EMAIL_TO` | remitente / destinatario |

Opcionalmente, en la pestaña **Variables**, puedes definir `NOTIFY_MODE` (`always`, `alert` o `never`) y
`ALERT_THRESHOLD_PCT` (por defecto `0.5`).

5. Ejecuta el workflow a mano una vez con `days = 365` para cargar el histórico.

> GitHub desactiva los workflows programados si el repositorio pasa 60 días sin actividad;
> basta con volver a activarlos desde la pestaña Actions.

## Conexión con Power BI

1. **Obtener datos → Base de datos PostgreSQL**, con el host y la base de datos de Neon/Supabase.
2. Usa la vista `v_tipo_cambio_analitica` (en [`sql/schema.sql`](sql/schema.sql)), que ya trae
   variación diaria, promedio móvil de 5 días, año y mes.
3. Programa la actualización del dataset después de las 18:00 para tener siempre el dato del día.

Sin base de datos en la nube, también puedes descargar el CSV que cada ejecución deja como
*artifact* en GitHub Actions.

## Decisiones técnicas

- **Idempotencia**: el upsert por fecha permite reejecutar el pipeline (o recargar un rango)
  sin duplicados. Por eso, cada corrida descarga los últimos 10 días y no solo "hoy".
- **Variación desde la BD**: se calcula con el histórico guardado; así, el lunes se compara con el
  viernes y los feriados no rompen el cálculo.
- **Fallar de forma visible**: si la API falla tras 3 reintentos, el job termina con error
  (GitHub lo marca en rojo) y se envía una alerta por los canales configurados.
- **Secretos fuera del código**: toda la configuración entra por variables de entorno; el token de
  Telegram nunca se escribe en los logs.
- **Inyección de dependencias**: `run()` recibe `fetch` y `notifier` como parámetros, lo que
  permite probar el pipeline completo sin red.

## Próximas mejoras

- Agregar otras fuentes (SUNAT, tipo de cambio paralelo por scraping) y compararlas.
- Tabla de auditoría con cada ejecución (fecha, filas, duración, estado).
- Gráfico de la última semana adjunto al mensaje de Telegram.
