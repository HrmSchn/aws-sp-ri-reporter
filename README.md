# AWS SP/RI Reporter

Herramienta de línea de comandos que genera el **reporte de estado de
Savings Plans (SP) y Reserved Instances (RI) de AWS**. A partir de unos
pocos datos de entrada calcula, para cada compromiso y por empresa:

- costo mensual **sin plan** (On-Demand) y **con plan**;
- **ahorro mensual**, **ahorro anual** y **porcentaje de ahorro**;
- **fecha de fin** y estado de **vencimiento** (OK, POR VENCER, VENCIDO);
- **oportunidades** de reserva todavía no compradas y su ahorro potencial;
- **validaciones** que detectan datos inconsistentes.

El resultado se muestra en consola y se exporta a un Excel con una hoja
por sección.

> Trabajo Final de Programación 1 — Tecnicatura en Soporte de
> Infraestructuras, ISTEA (2026).

## ¿Por qué existe?

El reporte de estado de SP y RI se suele armar a mano en una planilla:
se cargan precios, cantidades y fechas, y se calculan costos y ahorros
con fórmulas. Es fácil equivocarse: un precio de otra familia de
instancia, una fecha de fin mal tipeada o un porcentaje que no coincide
con el ahorro.

Este programa invierte el enfoque: **solo se cargan los datos de
entrada** (qué se compró, cuándo, cuánto) y **todo lo demás se calcula**.
Los precios salen de un catálogo, y si un valor cargado a mano no
coincide, el programa lo avisa.

## Requisitos

- Python 3.10 o superior
- Las dependencias de `requirements.txt`:

| Librería | Para qué se usa |
|---|---|
| [pandas](https://pandas.pydata.org/) | Leer los CSV y hacer los cálculos sobre tablas |
| [rich](https://rich.readthedocs.io/) | Tablas con colores en la consola |
| [openpyxl](https://openpyxl.readthedocs.io/) | Generar y dar formato al Excel |

## Instalación

```bash
git clone https://github.com/HrmSchn/aws-sp-ri-reporter.git
cd aws-sp-ri-reporter

python -m venv venv
venv\Scripts\activate          # Windows
source venv/bin/activate       # Linux / macOS

pip install -r requirements.txt
```

El entorno virtual (`venv`) aísla las dependencias del proyecto: cada
persona que clona el repositorio instala exactamente las mismas
versiones, sin afectar al Python del sistema.

## Uso

Con los datos de ejemplo incluidos:

```bash
python main.py
```

Con otros archivos, fecha de referencia o destino:

```bash
python main.py --savings-plans mis_sp.csv --reservas mis_ri.csv \
               --precios precios.csv --fecha 2026-12-31 \
               --salida output/reporte_diciembre.xlsx
```

| Argumento | Descripción | Por defecto |
|---|---|---|
| `--savings-plans` | CSV de Savings Plans | `data/savings_plans.csv` |
| `--reservas` | CSV de Reserved Instances | `data/reserved_instances.csv` |
| `--exports` | Carpeta con exports de AWS CLI (reemplaza a los dos anteriores) | — |
| `--cuentas` | CSV con los datos de cada cuenta (con `--exports`) | `data/cuentas.csv` |
| `--oportunidades` | CSV con reservas no compradas (con `--exports`) | `data/oportunidades.csv` |
| `--precios` | CSV con el catálogo de precios | `data/catalogo_precios.csv` |
| `--salida` | Excel a generar | `output/reporte_sp_ri.xlsx` |
| `--fecha` | Fecha para evaluar vencimientos (AAAA-MM-DD) | hoy |

`python main.py --help` muestra la ayuda.

### Desde exports de AWS (sin carga manual)

En lugar de cargar los CSV a mano, el programa puede leer los JSON que
devuelve [AWS CLI](https://docs.aws.amazon.com/cli/). Se arma una
carpeta por cuenta, con el ID de la cuenta como nombre:

```
exports/
└── 111111111111/
    ├── savings_plans.json          ← aws savingsplans describe-savings-plans
    ├── sp_utilizacion.json         ← aws ce get-savings-plans-utilization-details
    ├── rds_reservas.json           ← aws rds describe-reserved-db-instances
    ├── opensearch_reservas.json    ← aws opensearch describe-reserved-instances
    └── elasticache_reservas.json   ← aws elasticache describe-reserved-cache-nodes
```

Todos los archivos son opcionales: cada cuenta tiene solo los de los
servicios que usa. Para generarlos, se agrega `--output json` al
comando y se redirige la salida, por ejemplo:

```bash
aws rds describe-reserved-db-instances --output json > exports/111111111111/rds_reservas.json
```

Después:

```bash
python main.py --exports data/exports
```

- **De AWS** salen las fechas, el plazo, la forma de pago, la cantidad,
  el precio reservado, el commit de cada Savings Plan y su costo
  On-Demand equivalente. Solo se importan los compromisos activos.
- **El precio On-Demand** de las reservas se toma del catálogo de
  precios, como en el modo CSV.
- **Lo que AWS no conoce** se carga una sola vez en `cuentas.csv`
  (nombre, empresa, ambiente, owner y comprador de cada cuenta), y las
  reservas que todavía no se compraron, en `oportunidades.csv`.

> ⚠️ Los exports de `data/exports/` son **ficticios**: tienen el formato
> de AWS CLI pero datos inventados. Los exports reales contienen IDs y
> ARN de cuentas: no deben subirse al repositorio.

### Ejemplo de salida

```
                        Resumen por empresa
┌────────────────┬──────────────────────┬──────────────────────┬──────────────┬──────────────┬──────────┐
│ Empresa        │ Costo sin plan / mes │ Costo con plan / mes │ Ahorro / mes │ Ahorro / año │ % ahorro │
├────────────────┼──────────────────────┼──────────────────────┼──────────────┼──────────────┼──────────┤
│ Banca Norte    │           $ 3.966,12 │           $ 3.028,77 │     $ 937,35 │  $ 11.248,20 │   23,6 % │
│ Logistica Este │           $ 3.448,04 │           $ 1.918,11 │   $ 1.529,93 │  $ 18.359,20 │   44,4 % │
│ Retail Sur     │           $ 2.751,37 │           $ 2.076,12 │     $ 675,25 │   $ 8.103,00 │   24,5 % │
│ TOTAL          │          $ 10.165,53 │           $ 7.023,00 │   $ 3.142,53 │  $ 37.710,40 │   30,9 % │
└────────────────┴──────────────────────┴──────────────────────┴──────────────┴──────────────┴──────────┘
```

El Excel generado tiene las hojas **Resumen**, **Savings Plans**,
**Reserved Instances**, **Oportunidades** y **Validaciones**.

## Archivos de entrada

Todos son CSV separados por comas, con fechas en formato `AAAA-MM-DD`.

### `savings_plans.csv`

| Columna | Descripción |
|---|---|
| `cuenta`, `empresa` | Cuenta de AWS y negocio al que pertenece |
| `fecha_inicio` | Fecha de compra |
| `plazo_anios` | 1 o 3 |
| `tipo_sp` | `Compute`, `EC2 Instance`, etc. |
| `pago` | `No Upfront`, `Partial Upfront` o `All Upfront` |
| `upfront` | Monto pagado por adelantado (0 si no hubo) |
| `commit_hora` | Compromiso en USD por hora |
| `costo_on_demand_mensual` | Costo estimado del uso cubierto sin el plan |
| `owner`, `comprador` | Responsable del uso y quien realizó la compra |

### `reserved_instances.csv`

| Columna | Descripción |
|---|---|
| `cuenta`, `empresa`, `ambiente` | Cuenta, negocio y ambiente (PROD, QA…) |
| `nombre_reserva`, `nombre_instancia` | Identificación de la reserva |
| `fecha_inicio` | Fecha de compra (vacía si no se compró) |
| `plazo_anios`, `pago`, `upfront` | Igual que en Savings Plans |
| `estado` | `COMPRADO`, o cualquier otro valor para una oportunidad |
| `servicio` | `RDS`, `OpenSearch`, `ElastiCache`, etc. |
| `tipo_instancia`, `motor`, `multi_az` | Identifican el precio en el catálogo |
| `edicion`, `licencia` | Datos informativos de la licencia |
| `cantidad` | Cantidad de instancias reservadas |
| `precio_on_demand_hora`, `precio_reservado_hora` | **Opcionales**: si quedan vacíos se toman del catálogo |
| `owner` | Responsable del uso |

### `catalogo_precios.csv`

Un precio On-Demand y uno reservado por hora para cada combinación de
`servicio`, `tipo_instancia`, `motor`, `multi_az`, `plazo_anios` y `pago`.

> ⚠️ **Los datos incluidos en `data/` son ficticios** y los precios son
> aproximados, solo para demostrar el funcionamiento. Para uso real hay
> que reemplazar el catálogo por los precios publicados por AWS, con el
> mismo formato.

## Cálculos

AWS factura con un estándar de **730 horas por mes**.

| Valor | Fórmula |
|---|---|
| Costo sin plan (RI) | precio On-Demand/h × cantidad × 730 |
| Costo con plan (RI) | precio reservado/h × cantidad × 730 + upfront mensual |
| Costo con plan (SP) | commit/h × 730 + upfront mensual |
| Upfront mensual | upfront ÷ (plazo en años × 12) |
| Ahorro mensual | costo sin plan − costo con plan |
| Ahorro anual | ahorro mensual × 12 |
| % de ahorro | ahorro mensual ÷ costo sin plan × 100 |
| Fecha de fin | fecha de inicio + plazo en años |
| Vencimiento | VENCIDO si ya pasó; POR VENCER si faltan 30 días o menos |

Todos los valores son **estimaciones**: el uso real puede variar durante
el plazo del compromiso.

## Validaciones

| Nivel | Situación detectada |
|---|---|
| ERROR | El plan no genera ahorro (costo con plan ≥ costo sin plan) |
| ERROR | Reserva sin precio cargado ni en el catálogo |
| ERROR | Reserva en estado COMPRADO sin fecha de inicio |
| AVISO | Precio cargado a mano distinto al del catálogo |
| AVISO | Compromiso vencido o por vencer |

Si un archivo de entrada no existe, le faltan columnas o tiene valores
inválidos, el programa termina con un mensaje claro en lugar de un error
técnico.

## Estructura del proyecto

```
aws-sp-ri-reporter/
├── main.py                  # Punto de entrada: argumentos y flujo general
├── savings/                 # Paquete propio
│   ├── __init__.py
│   ├── loader.py            # Lectura y validación de formato de los CSV
│   ├── importer.py          # Conversión de exports de AWS CLI
│   ├── pricing.py           # Búsqueda de precios en el catálogo
│   ├── calculator.py        # Costos, ahorros, vencimientos y resumen
│   ├── validator.py         # Reglas de detección de inconsistencias
│   ├── report.py            # Tablas en consola y exportación a Excel
│   └── formatting.py        # Formato de números (1.234,56)
├── data/                    # Datos de ejemplo (ficticios)
│   └── exports/             # Exports de AWS CLI de ejemplo, por cuenta
├── output/                  # Reportes generados (ignorado por git)
├── requirements.txt         # Dependencias del programa
└── requirements-dev.txt     # Herramientas de desarrollo (flake8, pydocstyle)
```

Cada módulo tiene una sola responsabilidad, y el flujo de datos es lineal:

```
loader (CSV) ─┐
              ├→ pricing → calculator → validator → report
importer (AWS)┘
```

`loader` e `importer` entregan exactamente las mismas columnas, por eso
el resto del programa no sabe ni necesita saber de dónde vienen los
datos.

## Calidad del código

El código sigue **PEP 8** (estilo) y **PEP 257** (docstrings). Para
verificarlo:

```bash
pip install -r requirements-dev.txt
flake8 main.py savings/
pydocstyle main.py savings/
```

## Mejoras futuras

- Conversor que lea el archivo completo de precios de la AWS Price List
  y genere el catálogo automáticamente.
- Archivo de configuración para parámetros como los días de aviso de
  vencimiento o el formato de salida.
- Detección automática de oportunidades a partir del uso On-Demand
  exportado de Cost Explorer.
- Generar los exports directamente desde Python con `boto3` (la
  librería oficial de AWS), en modo solo lectura.
- Una interfaz web con Streamlit para usar el programa sin terminal.

## Autor

Hermann Marino — Programación 1, ISTEA.
