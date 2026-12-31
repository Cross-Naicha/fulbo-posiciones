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

**Despliegue confirmado para la fase actual:** MySQL local -> procesamiento Python (vistas y procedimientos existentes; consolidación de `get_data.ipynb`) -> exportaciones JSON validadas -> web original estática en GitHub Pages. La página debe seguir disponible con la computadora del administrador apagada. No se contratará infraestructura ni desarrollará un backend propio en esta etapa; se conservan las integraciones remotas existentes y se prioriza automatizar el procesamiento y la publicación de las métricas públicas. La interfaz única seguirá siendo Fulbo Web, con tabla, perfiles, análisis de compañeros/rivales, rachas y filtros por temporada y competición.

**Cambio de producto — lanzamiento abierto:** todas las métricas aprobadas para jugadores serán accesibles gratuitamente en la etapa inicial; las futuras funciones de membresía se clasifican internamente en `shared/config/site.js`. Los conjuntos de prueba no se publican automáticamente, pero se podrán preparar exportaciones específicas de datos estadísticos reales para esta fase. No hay un paywall ni una restricción de perfiles durante el lanzamiento. El preparador general excluye deliberadamente los perfiles. `tools/update_profiles.py` gestiona la publicación explícita separada tanto durante el lanzamiento abierto como en la futura membresía estática (IDs habilitados en registro local; perfiles publicados visibles para cualquiera). Ver [perfiles.md](perfiles.md). La primera revisión real del preparador de perfiles abierto (31/12/2026) conservó los 30 perfiles y propuso tres correcciones de formato, sin cambios estadísticos ni retiros. La aplicación local abierta fue autorizada y verificada: respaldo correcto, 17 candidatos equivalentes, los 30 perfiles conservados. No se activó el modo members.

Arquitectura futura, cuando se necesite la membresía: MySQL -> backend/API con autenticación y autorización -> web original. Las estadísticas reservadas requieren acceso protegido en el servidor; no implementar un paywall aparente sobre JSON públicos. Nunca conectar el navegador directamente a MySQL ni distribuir sus credenciales. La elección de tecnología y alojamiento del backend se pospone.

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

## Etapa 3B: exportación desde las vistas MySQL existentes

Se añadió `tools/mysql_export.py` y el notebook guiado `tools/export_mysql.ipynb`. El nuevo flujo consulta las vistas existentes y genera nueve archivos en los esquemas heredados, con perfiles individuales opcionales, siempre en una carpeta temporal ajena al sitio. No sustituye el motor de prueba canónico ni cambia las reglas SQL. La competición indicada se contrasta con las fechas y jornadas de `v_actual`; no modifica el alcance de las otras vistas. No se ejecutan escrituras en MySQL ni se publica automáticamente. La estructura, el mapa de las 34 celdas originales, las correcciones y el uso están en [exportacion_mysql.md](exportacion_mysql.md). La primera exportación real (31/12/2026) confirmó competición 5 y ocho de nueve JSON idénticos a lo publicado; las 10 rachas compartidas conservan su extensión, con diferencias temporales coherentes con `CURDATE()` y la caducidad de ausencias en el SQL local. En la segunda prueba, los 17 perfiles activos coincidieron estadísticamente con los publicados, con tres diferencias solo de nombre de clave. El administrador confirmó posteriormente que los resultados actuales de MySQL son reales. Quedan pendientes la decisión sobre rachas en receso y la primera actualización local real (ver registro de validación en la documentación de exportación).

## Pendientes antes del flujo productivo

1. La competición 5 y los formatos del exportador directo se validaron contra MySQL; el administrador confirmó que los datos actuales son reales. Pendiente: usar una cuenta restringida y acordar el mapeo de todas las competiciones/temporadas. La generación de un ledger canónico directamente desde MySQL sigue pendiente; el exportador de etapa 3B usa las vistas SQL existentes sin depender de SQLite.
2. Comparar los resultados de este motor con las vistas SQL vigentes usando la **misma** fuente y el mismo corte; validar las discrepancias de alcance y los desempates con el administrador.
3. Cambiar la carga de resultados para registrar cada jornada una sola vez en la fuente confirmada. Todavía no se alteró la carga JSONBin ni se conectó MySQL en vivo.
4. El preparador `tools/update_web.py` pasó la primera revisión real versión 2 y la actualización local autorizada el 31/12/2026. Se modificó únicamente `data/rachas.json`, con respaldo e integridad verificados. Los nueve JSON coinciden con los candidatos aprobados; resta el commit/push y comprobar el despliegue en GitHub Pages. Una API autenticada para membresía queda fuera de la fase estática.
5. Integrar las métricas útiles de Fulbo Analytics (comparaciones cara a cara, sinergias, compañeros y rivales, últimas jornadas y filtros) en los módulos `analytics/` de la web original, preservando las reglas de acceso que se acuerden.

Cuando se active la membresía, los nuevos datos reservados no deben estar en el repositorio público, el directorio servido por Live Server/GitHub Pages ni la caché pública. Durante el lanzamiento, los datos estadísticos aprobados y accesibles gratuitamente podrán estar publicados intencionadamente, incluidas las métricas clasificadas como futuras prestaciones Premium. No se puede impedir retroactivamente el acceso a copias descargadas o versiones anteriores; una eventual migración debe retirar los archivos restringidos del sitio y revisar el historial Git. Una pantalla de pago no oculta un archivo JSON público.
