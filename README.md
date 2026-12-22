# ETL Tipo de Cambio USD/PEN

[![CI](https://github.com/Getaway2022/etl-tipo-cambio/actions/workflows/ci.yml/badge.svg)](https://github.com/Getaway2022/etl-tipo-cambio/actions/workflows/ci.yml)
[![ETL diario](https://github.com/Getaway2022/etl-tipo-cambio/actions/workflows/etl.yml/badge.svg)](https://github.com/Getaway2022/etl-tipo-cambio/actions/workflows/etl.yml)
![Python](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue)

Pipeline de datos automatizado que **todos los dÃ­as hÃ¡biles** descarga el tipo de cambio oficial
(sistema bancario SBS) desde la **API pÃºblica del BCRP**, lo limpia con **pandas**, lo carga en
**PostgreSQL** y envÃ­a un **reporte o alerta por Telegram y/o correo**. Se ejecuta solo con
**GitHub Actions** (cron), sin servidores propios.

```
Tipo de cambio SBS - 21/12/2026

Compra:    S/ 3.470
Venta:     S/ 3.481
Spread:    S/ 0.011
VariaciÃ³n: â–² +0.086% vs. dÃ­a hÃ¡bil anterior

Ãšltimos 19 dÃ­as hÃ¡biles (venta): mÃ­n S/ 3.455 | mÃ¡x S/ 3.496
```

## Arquitectura

```mermaid
flowchart LR
    A[GitHub Actions<br/>cron L-V 18:00 Lima] --> B[Extract<br/>API BCRP]
    B --> C[Transform<br/>pandas: limpieza y validaciÃ³n]
    C --> D[(Load<br/>PostgreSQL Â· upsert)]
    D --> E[Report<br/>variaciÃ³n, mÃ­n/mÃ¡x]
    E --> F[Telegram]
    E --> G[Correo SMTP]
    D --> H[Power BI]
    D --> I[CSV como artifact]
```

| Etapa | MÃ³dulo | QuÃ© hace |
|---|---|---|
| Extract | [`extract.py`](etl_tipo_cambio/extract.py) | Llama a la API del BCRP (series `PD04639PD` compra y `PD04640PD` venta) con reintentos y backoff exponencial. |
| Transform | [`transform.py`](etl_tipo_cambio/transform.py) | Convierte fechas `01.Dic.26` a `date`, descarta `n.d.` (feriados), valores fuera de rango y venta < compra, elimina duplicados y calcula el spread. |
| Load | [`load.py`](etl_tipo_cambio/load.py) | Upsert por fecha (`INSERT ... ON CONFLICT DO UPDATE`): se puede re-ejecutar sin duplicar y corrige datos revisados. |
| Report | [`report.py`](etl_tipo_cambio/report.py) | Calcula la variaciÃ³n contra el dÃ­a hÃ¡bil anterior **usando el histÃ³rico de la BD** y marca alerta si supera el umbral. |
| Notify | [`notify.py`](etl_tipo_cambio/notify.py) | EnvÃ­a por Telegram y/o correo. Si un canal falla, el otro igual se envÃ­a. Si el pipeline falla, avisa del error. |

## Stack

Python 3.11+ Â· pandas Â· SQLAlchemy 2 Â· psycopg 3 Â· PostgreSQL 16 Â· requests Â· pytest Â· Ruff Â·
GitHub Actions Â· Docker Compose

## Estructura

```
etl-tipo-cambio/
â”œâ”€â”€ etl_tipo_cambio/
â”‚   â”œâ”€â”€ __main__.py      # CLI: python -m etl_tipo_cambio
â”‚   â”œâ”€â”€ config.py        # configuraciÃ³n por variables de entorno
â”‚   â”œâ”€â”€ extract.py
â”‚   â”œâ”€â”€ transform.py
â”‚   â”œâ”€â”€ load.py
â”‚   â”œâ”€â”€ report.py
â”‚   â”œâ”€â”€ notify.py
â”‚   â””â”€â”€ pipeline.py      # orquesta todas las etapas
â”œâ”€â”€ tests/               # pytest: unitarios + integraciÃ³n con SQLite y PostgreSQL
â”œâ”€â”€ sql/schema.sql       # tabla + vista analÃ­tica para Power BI
â”œâ”€â”€ .github/workflows/
â”‚   â”œâ”€â”€ ci.yml           # lint + tests en cada push/PR (Python 3.11-3.13, Postgres real)
â”‚   â””â”€â”€ etl.yml          # ejecuciÃ³n diaria programada
â”œâ”€â”€ docker-compose.yml   # PostgreSQL local
â””â”€â”€ .env.example
```

## Ejecutar en local

```bash
git clone https://github.com/Getaway2022/etl-tipo-cambio.git
cd etl-tipo-cambio
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/Mac: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env    # y completa los valores

# Solo ver quÃ© se descargarÃ­a (no escribe nada)
python -m etl_tipo_cambio --dry-run

# PostgreSQL local con Docker
docker compose up -d
python -m etl_tipo_cambio --days 365 --csv data/tipo_cambio.csv   # carga un aÃ±o de histÃ³rico
```

Si no defines `DATABASE_URL` se usa SQLite (`data/tipo_cambio.db`), Ãºtil para probar sin Docker.

| OpciÃ³n | DescripciÃ³n |
|---|---|
| `--dry-run` | Extrae y transforma, pero no escribe en la BD ni notifica |
| `--days N` | DÃ­as hacia atrÃ¡s a descargar (por defecto 10, cubre feriados) |
| `--csv ruta` | Exporta el histÃ³rico completo a CSV |
| `-v` | Logs detallados |

## Tests

```bash
pytest --cov          # tests + cobertura
ruff check . && ruff format --check .
```

- Las llamadas HTTP, SMTP y Telegram se simulan con mocks: los tests no dependen de internet.
- Los tests de carga corren contra **SQLite** en local y tambiÃ©n contra **PostgreSQL real** en CI
  (servicio de GitHub Actions). Para correrlos en local contra Postgres:
  `TEST_DATABASE_URL=postgresql://etl:etl@localhost:5432/tipo_cambio pytest`
- CI exige una cobertura mÃ­nima de 85% (actualmente ~97%).

## Despliegue con GitHub Actions

El workflow [`etl.yml`](.github/workflows/etl.yml) corre de lunes a viernes a las 18:00 (Lima) y
tambiÃ©n se puede lanzar a mano desde **Actions â†’ ETL diario â†’ Run workflow**.

1. **Base de datos gratuita**: crea un proyecto en [Neon](https://neon.tech) o
   [Supabase](https://supabase.com) y copia la cadena de conexiÃ³n (`postgresql://...?sslmode=require`).
2. **Bot de Telegram** (opcional): habla con [@BotFather](https://t.me/BotFather) â†’ `/newbot` para
   obtener el token; envÃ­a un mensaje a tu bot y obtÃ©n tu `chat_id` con
   [@userinfobot](https://t.me/userinfobot).
3. **Correo** (opcional): con Gmail activa la verificaciÃ³n en dos pasos y crea una
   [contraseÃ±a de aplicaciÃ³n](https://myaccount.google.com/apppasswords).
4. En el repo: **Settings â†’ Secrets and variables â†’ Actions** y crea:

| Secreto | Ejemplo |
|---|---|
| `DATABASE_URL` | `postgresql://user:pass@ep-xxx.neon.tech/neondb?sslmode=require` |
| `TELEGRAM_BOT_TOKEN` | `123456:ABC...` |
| `TELEGRAM_CHAT_ID` | `987654321` |
| `SMTP_HOST` / `SMTP_PORT` | `smtp.gmail.com` / `587` |
| `SMTP_USER` / `SMTP_PASSWORD` | tu correo / contraseÃ±a de aplicaciÃ³n |
| `EMAIL_FROM` / `EMAIL_TO` | remitente / destinatario |

Opcionalmente, en la pestaÃ±a **Variables**: `NOTIFY_MODE` (`always`, `alert` o `never`) y
`ALERT_THRESHOLD_PCT` (por defecto `0.5`).

5. Ejecuta el workflow a mano una vez con `days = 365` para cargar el histÃ³rico.

> GitHub desactiva los workflows programados si el repositorio pasa 60 dÃ­as sin actividad;
> basta con volver a activarlo desde la pestaÃ±a Actions.

## ConexiÃ³n con Power BI

1. **Obtener datos â†’ Base de datos PostgreSQL**, con el host y la base de Neon/Supabase.
2. Usa la vista `v_tipo_cambio_analitica` (en [`sql/schema.sql`](sql/schema.sql)), que ya trae
   variaciÃ³n diaria, promedio mÃ³vil de 5 dÃ­as, aÃ±o y mes.
3. Programa la actualizaciÃ³n del dataset despuÃ©s de las 18:00 para tener siempre el dato del dÃ­a.

Sin base de datos en la nube, tambiÃ©n puedes descargar el CSV que cada ejecuciÃ³n deja como
*artifact* en GitHub Actions.

## Decisiones tÃ©cnicas

- **Idempotencia**: el upsert por fecha permite re-ejecutar el pipeline (o recargar un rango)
  sin duplicados. Por eso cada corrida descarga los Ãºltimos 10 dÃ­as y no solo "hoy".
- **VariaciÃ³n desde la BD**: se calcula con el histÃ³rico guardado, asÃ­ el lunes se compara con el
  viernes y los feriados no rompen el cÃ¡lculo.
- **Fallar de forma visible**: si la API falla tras 3 reintentos, el job termina con error
  (GitHub lo marca en rojo) y se envÃ­a una alerta por los canales configurados.
- **Secretos fuera del cÃ³digo**: toda la configuraciÃ³n entra por variables de entorno; el token de
  Telegram nunca se escribe en los logs.
- **InyecciÃ³n de dependencias**: `run()` recibe `fetch` y `notifier` como parÃ¡metros, lo que
  permite probar el pipeline completo sin red.

## PrÃ³ximas mejoras

- Agregar otras fuentes (SUNAT, tipo de cambio paralelo por scraping) y comparar.
- Tabla de auditorÃ­a con cada ejecuciÃ³n (fecha, filas, duraciÃ³n, estado).
- GrÃ¡fico de la Ãºltima semana adjunto al mensaje de Telegram.
