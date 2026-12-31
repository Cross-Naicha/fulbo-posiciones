# Fulbo — etapa 3: modelo y procesamiento de datos

## Flujo propuesto

Decisión confirmada por el administrador: la base operacional de MySQL (`jugadores`, `reuniones` y `actividad`) es la fuente única de verdad. Fulbo Posiciones, la web original, será la interfaz de todas las métricas; el dashboard Streamlit y SQLite fueron experimentos temporales y no serán dependencias de producción. La copia SQLite de `fulbo-dashboard` observada termina el 25/02/2026, mientras que la web publica partidos hasta el 16/09/2026. Se conserva únicamente para reproducir pruebas del motor; no se debe usar para sustituir la temporada publicada. No se eliminó el proyecto hermano.

En esta etapa se implementó el siguiente flujo local, sin escrituras sobre la fuente ni la web:

```
MySQL (fuente confirmada) -> export SQLite anterior (adaptador de prueba)
                              -> canonical.json por temporada y procedencia
                              -> vistas previas reproducibles
                                 posiciones / forma / partidos / combinaciones
                                 analítica individual y relaciones
                              -> revisión humana
                              -> publicación / API (pendiente, no automática)
```

Arquitectura objetivo: MySQL -> backend/API que consulte la base y aplique las reglas de acceso -> web original de Fulbo, con una única experiencia para tabla, perfiles, análisis de compañeros/rivales, rachas y filtros por temporada y competición. Para la parte pública pueden mantenerse instantáneas de exportación mientras se desarrolla el backend. Las estadísticas de miembros requieren un acceso autenticado y autorizado desde el servidor; nunca conectar el navegador directamente a MySQL ni distribuir sus credenciales. La elección de tecnología y alojamiento del backend queda pendiente.

`tools/data_catalog.json` identifica los archivos publicados, los respaldos identificados por sus nombres y el archivo histórico de 2025. La procedencia de las tablas actuales no se deduce de sus nombres, ni de la clasificación de Git: queda sin verificar. Los archivos con nombres `-real` no se mezclan con la tabla publicada. La información sobre temporadas y clasificación se mantiene en las herramientas y las vistas previas; no se cambió la UI pública.

## Modelo canónico (versión 1)

| Entidad | Campos principales |
| --- | --- |
| Temporada | ID estable definido explícitamente, código de competición en origen, clasificación (`real`, `simulation` o `unverified`), fecha de corte. |
| Jugador | ID de la base, apodo, indicador bot. Los nombres reales y comentarios no se exportan. |
| Jornada | ID de reunión, fecha ISO, número de fecha de competición e histórico, IDs de equipos, diferencia de gol. |
| Participación | IDs de jugadores en cada equipo de la jornada; el jugador puede estar ausente. |
| Procedencia | Tipo y nombre del archivo de origen, cobertura temporal y por competición, huella SHA-256 de los registros seleccionados. |

Los IDs de jugador son las claves estables; el apodo no es un identificador. Los bots participan en los equipos, pero no en las estadísticas individuales, clasificaciones ni combinaciones humanas.

En la base heredada, `resultado` es la **diferencia de gol no negativa** en favor de `equipo_1`; cero es empate. No se interpreta como el marcador completo ni se inventan goles de cada equipo. Ante un valor negativo, equipos mezclados, participantes inexistentes, fechas/IDs duplicados o jornadas fuera de orden, la importación falla. La compatibilidad actual de `partidos.json` usa la fecha como clave: si en una temporada hubiera dos partidos el mismo día se debe ampliar el esquema antes de exportar, nunca reemplazar uno por otro.

## Uso (desde la raíz del repositorio)

Python 3.10+ y su biblioteca estándar; no se requiere instalar dependencias.

### 1. Auditar lo publicado

```powershell
python tools/data_pipeline.py audit
```

Comprueba aritmética de las posiciones (`PTS = 3 G + E`, `J = G + E + P`), IDs repetidos y estructura de resultados y forma. Los avisos entre archivos con posibles alcances distintos son informativos; no cambia valores ni intenta reconciliar datos sin una fuente actualizada. Por ejemplo, `ultima_jornada.json` y `partidos.json` no coincidían en la última fecha al iniciar esta etapa.

### 2. Importar una temporada y obtener vistas previas

La siguiente es una prueba reproducible con la copia antigua del dashboard; no es una receta para publicar la liga actual:

```powershell
python tools/data_pipeline.py preview --source ../fulbo-dashboard/liga.db --competition 3 --season comp-3-prueba --classification unverified
```

Elegir explícitamente `--competition` según la base, un identificador `--season` y una clasificación de procedencia. No asumir que un número de competición corresponde a un nombre de liga sin verificarlo. `--as-of AAAA-MM-DD` permite reproducir un corte anterior. La clasificación es una declaración del operador, no una certificación de autenticidad automática.

Cada ejecución crea una carpeta nueva bajo el directorio temporal del sistema (`fulbo-previews`, fuera del repositorio y del Live Server). La ruta exacta aparece en la consola. Las salidas son revisables y reproducibles; por seguridad no se incorporan a Git, no se publican y pueden eliminarse cuando no se necesiten.

```text
canonical.json        # registro normalizado único, por temporada y procedencia
posiciones.json       # candidato de tabla en el formato web heredado
ultimos_5_todos.json  # candidato de forma reciente en formato heredado
partidos.json         # candidato de historial de jornadas en formato heredado
combinaciones.json    # candidato de combinaciones ganadoras/perdedoras
analytics.json        # nuevo modelo de analítica individual (no publicar)
```

Los archivos con formato heredado son candidatos de **la competición seleccionada**, no sustitutos del histórico global. Para reproducirlos desde el mismo registro sin volver a consultar SQLite:

```powershell
python tools/data_pipeline.py rebuild --ledger "RUTA_IMPRESA/canonical.json"
```

Se verifica la huella de los registros seleccionados y se abre una nueva carpeta, sin sobrescribir el archivo canónico original.

## Reglas de cálculo

- Victoria: 3 puntos; empate: 1; derrota o ausencia: 0. Solo los presentes cuentan como partido disputado.
- Orden: puntos descendentes, partidos disputados descendentes, diferencia de gol descendente, coherente con la vista SQL de posiciones. Si persiste igualdad absoluta, el ID ascendente es un desempate técnico determinista de la vista previa. No se modificó el criterio publicado.
- Diferencia de gol: la ventaja/derrota se suma con su signo. Efectividad: puntos sobre los máximos posibles (`3 × J`), redondeados a dos decimales como MySQL; se devuelve cero si no hubo partidos.
- Delta: diferencia entre la posición completa antes y después de la última jornada, o sin cambio en la primera. La vista antigua limitaba algunas variaciones a puestos de la tabla visible; esta candidata usa la posición completa y requiere aprobación antes de publicación.
- Forma: últimas cinco fechas de la competición, en orden inverso, incluyendo ausencias (`A`).
- Rachas deportivas: calculadas entre partidos disputados (las ausencias no cortan la secuencia). Las de asistencia/ausencia cuentan jornadas consecutivas. Se distingue la racha actual de la más larga dentro del alcance seleccionado.
- Compañeros y rivales: por ID, encuentros compartidos u opuestos, victorias, empates, derrotas y balance de victorias menos derrotas. Las combinaciones cuentan grupos de 2 a 4 humanos en equipos ganadores o perdedores; no cuentan los empates ni bots.

El nuevo `analytics.json` está pensado para la futura API protegida. No se convierte aún al esquema heredado `data/players/<id>.json`: los perfiles antiguos combinan estadísticas de distintos alcances, rachas históricas, paternidad/filiación y ratings, cuyas reglas y equivalencia histórica deben verificarse. Elo/rating, títulos, competiciones de copa, portadas, figuritas y predicciones no se modificaron ni se recalculan con este motor.

## Pruebas

```powershell
python -m unittest discover -s tests -p 'test_data_pipeline.py' -v
node tests/verify-structure.mjs
node tests/verify-shared.mjs
```

Las pruebas utilizan una pequeña base SQLite ficticia y verifican que no cambie, separación de competiciones, aritmética, desempates, ausencia/bots, empates, rachas, relaciones, regeneración y rechazo de duplicados o datos alterados. También se auditó lo publicado y se ejecutó una vista previa de ocho reuniones de la competición 3 de la copia SQLite disponible, con corte al 25/02/2026.

## Pendientes antes del flujo productivo

1. Obtener acceso de solo lectura a MySQL o una exportación completa reciente; acordar el mapeo entre competiciones y temporadas y qué registros son reales/simulados. Incorporar un adaptador directo a MySQL, sin depender de la copia SQLite.
2. Comparar los resultados de este motor con las vistas SQL vigentes usando la **misma** fuente y el mismo corte; validar las discrepancias de alcance y los desempates con el administrador.
3. Cambiar la carga de resultados para registrar cada jornada una sola vez en la fuente confirmada. Todavía no se alteró la carga JSONBin ni se conectó MySQL en vivo.
4. Definir una promoción validada de los conjuntos públicos, y una API autenticada para los datos de membresía. Todavía no hay un comando de publicación automática; el frontend sigue leyendo los JSON existentes.
5. Integrar las métricas útiles de Fulbo Analytics (comparaciones cara a cara, sinergias, compañeros y rivales, últimas jornadas y filtros) en los módulos `analytics/` de la web original, preservando las reglas de acceso que se acuerden.

Para la monetización, las estadísticas privadas no deben estar en el repositorio público, el directorio servido por Live Server/GitHub Pages ni la caché pública. Una eventual migración debe también revisar los perfiles ya publicados y su historial Git; una pantalla de pago no oculta un archivo JSON público.
