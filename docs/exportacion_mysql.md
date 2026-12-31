# Exportación desde MySQL — etapa 3B

## Objetivo

El notebook administrativo `../get_data.ipynb` (fuera de este repositorio) concentra muchas tareas independientes y depende del estado de celdas anteriores. Esta refactorización separa las consultas de MySQL, las transformaciones, la generación de archivos y la revisión de resultados. El exportador no publica automáticamente; se incorporó un preparador independiente para actualizar los archivos públicos de forma controlada. El original se conserva intacto como referencia y respaldo.

MySQL es la fuente de verdad. El navegador nunca se conecta a MySQL: consume los JSON públicos que se publican en GitHub Pages. La computadora local solo tiene que estar encendida cuando el administrador procesa una actualización, no durante las consultas de los jugadores.

## Archivos nuevos

| Archivo | Responsabilidad |
| --- | --- |
| `tools/export_mysql.ipynb` | Interfaz de administración comentada: preparación, selección, ejecución y revisión. |
| `tools/mysql_export.py` | Conexión de solo lectura, consultas, adaptación a formatos heredados, validación y exportación de candidatos temporales. |
| `tests/test_mysql_export.py` | Pruebas sin conexión a una base real, sobre resultados de consulta ficticios. |
| `tools/update_web.py` | Revisión y preparación controlada de los cambios públicos de `data/`, sin Git ni escritura en MySQL. |
| `tests/test_update_web.py` | Pruebas de validación, respaldo, actualización selectiva y reversión en una carpeta aislada. |

Las reglas deportivas no se reescribieron: el exportador usa las vistas y procedimientos existentes. El motor Python de `tools/data_pipeline.py` continúa separado para pruebas de cálculo; no se utiliza SQLite para publicar.

## Mapa del notebook anterior

La numeración corresponde al orden de las 34 celdas de código del notebook inspeccionado, no al contador de ejecución de Jupyter.

| Celdas | Función original | Destino/decisión |
| --- | --- | --- |
| 1 | Importaciones generales de librerías | Dependencias mínimas en el módulo Python. |
| 2–3 | Configuración de temporada, textos y fechas restantes | Calendario/editorial manual, pendiente de separar. ID y procedencia pasan a configuración explícita. |
| 4 | Exploración de suavizado de efectividad | Exploración analítica, no es parte del exportador normal. |
| 5–6 | Tablas de posiciones actual e histórica, exportadas directamente | Una función `standings`, dos vistas; conserva las claves que espera la web. |
| 7 | Construir instrucción de actualización de riesgo | Excluida: operación administrativa con escritura. |
| 8–9 | Abrir conexión, inicializar acumuladores y consultar vistas/tablas | Una lectura de solo lectura y una tabla de consultas. Fechas seleccionadas para contrastar la competición; riesgo y clasificación a copas se excluyen. |
| 10 | Datos básicos de perfil | `build_profiles`, opcional. |
| 11–13 | Rachas de puntos, derrotas y presencia | `build_profiles`; mismos órdenes de selección SQL, valores vacíos coherentes. |
| 14 | Últimos cinco individuales | `sp_ultimo_5`, opcional. |
| 15 | Balance contra rivales | `sp_veces_total`, usando apodo, como antes. |
| 16–17 | Mejores/peores compañeros | `sp_mejor_compañero`, `sp_peor_compañero`, usando ID. |
| 18–19 | Paternidad/filiación | `sp_veces_ganadas`, `sp_veces_perdidas`, usando nombre. |
| 20–26 | Siete archivos públicos (rachas, partidos, combinaciones, listas, todos los partidos y forma reciente) | `build_public`: formatos existentes y chequeos de columnas. |
| 27 | Un JSON por jugador | Candidatos locales opcionales, nunca enviados a la web. |
| 28–29 | Actualizar riesgo, confirmar escritura y cerrar conexión | Se elimina toda escritura del flujo nuevo; cierre y rollback en rutas de éxito/error. |
| 30 | Clasificación a copas/Mundial | Pendiente: usa criterios y archivo de otra competición, requiere confirmar vigencia. |
| 31 | Actualizar textos de la web | Pendiente: herramienta editorial separada. |
| 32–33 | Cuartos de final y llaves de copa | Pendiente: módulo específico de competiciones. |
| 34 | Generador del service worker | Fuera de la exportación; depende de la estructura web, no de MySQL. |

## Contrato de intercambio

| Candidato público | Fuente MySQL | Transformación/alcance |
| --- | --- | --- |
| `posiciones.json` | `v_promedio_actual_extendido_pagina` | Objetos con ID, F, N, Δ, PTS, JUG, J, G, GOL, E, P, EFE; Decimal se convierte a texto como antes. |
| `posiciones_historicas.json` | `v_promedio_historico_extendido_pagina` | Mismo esquema, alcance histórico según vista. |
| `rachas.json` | `v_rachas_pagina` | Lista de racha, jugador, extensión, días e inicio. |
| `partidos.json` | `v_partidos_pagina` | Diccionario por fecha, con dos equipos y diferencia de gol. |
| `combinaciones.json` | `v_combinaciones` | Filas de siete campos; no recalcula combinaciones. |
| `lista_jugadores.json` | `v_rating_actual` | Filas de cuatro campos; no recalcula rating. |
| `lista_equipos.json` | `equipos` | Nombres de equipos con `situacion <> 1`. |
| `todos_partidos.json` | `v_partidos_todos_pagina` | Filas de cinco campos; alcance original de la vista. |
| `ultimos_5_todos.json` | `v_actividad_historica_ultimos_5` | Diccionario por jugador y posición 1–5, con fecha y situación G/E/P/A. |

El parámetro competición **no cambia ni filtra las vistas históricas**. Contrasta las fechas/jornadas de `v_actual` con `reuniones` de la competición indicada y compara F de posiciones con la última jornada. La definición SQL local de `v_actual` inspeccionada fija la competición internamente; puede no corresponder a la instalada en MySQL. No se cambia ninguna vista en esta etapa. La comprobación detecta incompatibilidades evidentes, pero no certifica el alcance de todas las vistas ni los datos reales/simulados.

Se detectaron dos errores en las celdas originales: la ausencia de racha de derrotas se comprobaba usando la clave de victorias; además el nombre del campo de puntos acumulados cambiaba cuando no había racha. Se conservan los nombres de las claves de los perfiles con datos (`puntos acumulados`), con cero para rachas ausentes. Se inicializan también los diccionarios de relaciones y últimos cinco vacíos. Las rachas repetidas siguen el orden SQL anterior: se conserva la última fila (mayor extensión, desempates por actual y fecha final); no equivale necesariamente a la racha vigente. Los procedimientos se consultan solo para IDs con perfil en la tabla actual, y solo al activar `--include-profiles`.

La copia SQL local de `v_actividad_historica_ultimos_5` parece devolver cuatro columnas; el notebook y los archivos publicados necesitan el índice `n` como quinto campo. La versión que esté realmente instalada debe verificarse. Si devuelve cuatro, el exportador se detiene con un mensaje explícito; no inventa ni renumera los partidos.

## Cómo usarlo en VS Code

1. Abrir `tools/export_mysql.ipynb` y elegir el kernel Python de trabajo.
2. Verificar que MySQL esté iniciado y que el conector `mysql-connector-python` esté disponible en ese kernel. Si falta: `python -m pip install mysql-connector-python` en ese entorno.
3. Indicar el ID de la competición actual (consultar MySQL antes; el notebook viejo tenía ID 5, que no se asume vigente), la clasificación y si se desea revisar perfiles localmente.
4. Ejecutar las celdas en orden. El usuario y contraseña se solicitan localmente. Preferir una cuenta con permisos SELECT sobre las vistas/tablas y, solo si se necesitan perfiles, EXECUTE sobre los procedimientos de lectura correspondientes. No conceder permisos de escritura al usuario exportador. No guardar configuraciones con credenciales en el repositorio ni pegar contraseñas en celdas.
5. Abrir la carpeta indicada y revisar `manifest.json` y los JSON.

Alternativa por consola, desde la raíz del repositorio:

```powershell
python tools/mysql_export.py --help
# EJEMPLO: sustituir 5 por el ID correcto; unverified hasta confirmar la procedencia.
python tools/mysql_export.py --competition 5 --classification unverified
# Opcional; solo para revisión privada, fuera del sitio.
python tools/mysql_export.py --competition 5 --classification unverified --include-profiles
```

Variables locales opcionales: `FULBO_DB_HOST` (por defecto localhost), `FULBO_DB_PORT` (3306), `FULBO_DB_USER`, `FULBO_DB_PASSWORD` (si no existe, la contraseña se solicita). El esquema es `fulbo`, como en las consultas originales. La transacción se inicia explícitamente con `READ ONLY`, snapshot consistente y aislamiento `REPEATABLE READ`. Se hace rollback al terminar, aun si una consulta falla; no se ejecuta `commit` ni el procedimiento de actualización de riesgo. La cuenta restringida es una segunda barrera importante, especialmente para procedimientos almacenados que pueden ejecutarse con permisos de su definidor.

## Resultados y revisión

Cada ejecución completa genera una nueva carpeta bajo el directorio temporal del sistema (`fulbo-mysql-previews/mysql-*`), cuya ubicación se imprime. No hay escritura en `data/`, en GitHub, en archivos de copas, en el service worker ni en MySQL. El `manifest.json` registra procedencia declarada, competición, fechas, si el candidato es anterior al último partido publicado y los archivos generados. Un candidato antiguo o simulado **no debería sustituir automáticamente** a lo publicado. La revisión manual sigue siendo obligatoria; el nuevo preparador local, separado del exportador, se describe a continuación.

Los perfiles individuales se generan únicamente si se solicitan, en una carpeta fuera del sitio web, y se revisan separadamente. Los perfiles que ya están publicados no se eliminaron ni quedaron protegidos por este cambio. Según la decisión posterior de lanzamiento abierto, las estadísticas individuales aprobadas podrán ser de acceso público durante esa fase; existe un preparador específico `tools/update_profiles.py` para publicar ese conjunto de forma explícita y separada (ver [perfiles.md](perfiles.md)). No publicar exportaciones sin validar ni información que no esté destinada a los jugadores.

## Cómo ampliar el exportador

1. Definir primero el resultado esperado y qué vista/procedimiento lo obtiene (documentar unidades, temporada y población).
2. Agregar la consulta a `QUERIES` o `PROFILE_QUERIES` si corresponde.
3. Añadir la transformación como función pura o extensión de `build_public`/`build_profiles`; evitar nuevas consultas dispersas en el notebook.
4. Agregar pruebas con ejemplos normales, ausencia de datos y estructura inválida; actualizar esta tabla de contratos.
5. Incorporar la exportación al manifiesto y revisar un candidato real antes de publicar.

## Validación y próximos pasos

```powershell
python -m unittest discover -s tests -p 'test_mysql_export.py' -v
```

### Primera prueba real — 31/12/2026

El administrador ejecutó el exportador desde su terminal VS Code, con `--competition 5 --classification unverified` y sin perfiles. La conexión a MySQL funcionó localmente; se generó el manifiesto y los nueve candidatos. Se revisaron sus contenidos desde la carpeta temporal, sin publicar:

- Competición 5: 12 jornadas del 24/06/2026 al 16/09/2026; todas las fechas/jornadas de la competición coinciden con `v_actual`.
- La fecha del último partido publicado y candidato coincide (16/09/2026); no hay retroceso de fecha.
- Ocho de nueve archivos son idénticos al comparar los valores JSON: posiciones (17), históricas (17), partidos (34), últimos cinco (17), combinaciones (144), rating/lista de jugadores (14), equipos (20) y todos los partidos (10).
- `rachas.json` tiene 10 filas frente a 11 publicadas. En las 10 coincidentes no cambia su extensión ni inicio, pero el campo `dias` aumenta 99 días. La definición local de `v_rachas` usa `CURDATE()` para calcular días desde el inicio, una explicación consistente con la diferencia observada. Falta confirmar la definición instalada de la vista. La fila de ausencia de Chicho (3 jornadas desde el 02/09/2026) no aparece en la candidata; requiere revisión antes de publicar. No se cambió la regla ni se forzó la restitución de esa fila.
- En esa primera exportación la clasificación era `unverified`: la coincidencia con la web no prueba que los resultados sean reales. Los perfiles individuales no se ejecutaron en esta prueba.

La ejecución local se hizo con la cuenta `root` y una transacción de solo lectura. Para el flujo habitual conviene crear más adelante una cuenta de permisos restringidos. El entorno del asistente no pudo conectarse al puerto local, por lo que las consultas reales se ejecutaron desde la terminal del administrador y se revisaron sus salidas.

### Segunda prueba real — 31/12/2026: perfiles individuales

El administrador repitió la ejecución con `--include-profiles`, manteniendo la competición 5 y `unverified`. Los nueve candidatos públicos reproducen exactamente la comparación anterior (ocho iguales y rachas con la misma diferencia).

- Se generaron 17 perfiles, correspondientes exactamente a los 17 IDs de la tabla de posiciones actual. En el sitio existen 30 archivos individuales; los 13 restantes no pertenecen a esa tabla actual y no se regeneran ni eliminan en esta operación. El alcance de los perfiles históricos debe definirse separadamente.
- 14 perfiles son idénticos a los publicados; en los tres restantes (IDs 30, 41 y 42), la única diferencia es la clave del acumulado de puntos de una racha vacía (`puntos_acumulados` pasa a `puntos acumulados`). Ambos valores son cero. El frontend en `analytics/scripts/jugador.js` admite ambas variantes. Por lo tanto, **los 17 perfiles coinciden en contenido estadístico** tras corregir esa inconsistencia de nombres. No se incorporó ningún dato individual al repositorio ni se eliminó un perfil existente.
- La forma reciente confirma tres ausencias consecutivas de Chicho (02, 09 y 16 de septiembre). La definición local de `v_rachas.sql` y `v_rachas (beta).sql` excluye rachas de ausencia cuando transcurren 30 días o más desde el inicio (`CURDATE()` y `TO_DAYS()`). Esto explica de forma consistente con las definiciones conservadas por qué, al 31/12/2026, la fila de ausencia que figuraba en el JSON previo ya no se exporta. La definición instalada aún no se ha inspeccionado directamente; no se modificó la lógica usando una suposición.

La validación funcional del exportador de métricas para esta competición queda completada. La causa de la diferencia de rachas es coherente con las reglas temporales del SQL local, no con cambios observados en otras métricas ni en los datos de asistencia. Si se desea que los días de racha se congelen al terminar la temporada, o que una ausencia de más de 30 días permanezca visible, debe acordarse como cambio de regla independiente.

El administrador confirmó posteriormente que **todos los resultados contenidos actualmente en MySQL son reales** (31/12/2026). Esta es una confirmación de procedencia por parte de la autoridad de datos, no una inferencia a partir de los archivos. Las vistas previas anteriores permanecen `unverified` y no se retocan; las nuevas exportaciones destinadas a preparar la web se clasifican como `real`. Los respaldos antiguos y la copia SQLite mantienen sus propias clasificaciones.

## Etapa 3C: preparar una actualización de GitHub Pages

El flujo separa tres acciones: (1) consultar MySQL y revisar candidatos, (2) autorizar la actualización local de `data/`, y (3) hacer commit y push desde VS Code. Esta última acción continúa siendo manual. El sitio web seguirá funcionando aun cuando la computadora del administrador esté apagada.

Ejecución habitual desde la raíz del repositorio:

```powershell
python tools/update_web.py --competition 5
```

Consulta las vistas de MySQL con la misma transacción de solo lectura. Usa la clasificación `real` confirmada por el administrador. Genera una carpeta temporal con los nueve JSON públicos y muestra un informe con cantidad anterior/candidata, archivos iguales o cambiados, fecha del último partido y fechas nuevas/corregidas. La competición 5 es la comprobada en la prueba del 31/12/2026; cambiarla cuando corresponda a la competición vigente. Este comando no modifica `data/`.

Una vez revisados los datos, reutilizar la carpeta indicada **sin volver a consultar MySQL**:

```powershell
python tools/update_web.py --from-preview "RUTA_IMPRESA" --apply
```

Es necesario escribir `ACTUALIZAR` en la terminal. También se puede hacer generación, revisión y confirmación en una sola ejecución con `python tools/update_web.py --competition 5 --apply`. Se copian únicamente los JSON públicos cuyo contenido cambió. El programa crea un respaldo de los originales reemplazados dentro de la carpeta temporal candidata (`backup-*`) y reemplaza cada archivo de manera atómica. Si falla algún reemplazo, intenta restaurar los anteriores y muestra la ubicación del respaldo; si una modificación concurrente impide restaurar, identifica los archivos pendientes. Revisar luego Source Control en VS Code; no hay `git add`, `commit`, `push` ni publicación en GitHub dentro del script.

### Controles de seguridad de la preparación local

- Se exige la clasificación `real`, procedencia MySQL, una competición válida y los nueve nombres exactos de los archivos públicos. Una vista previa con perfiles individuales se rechaza; tampoco se actualizan perfiles antiguos. Los resultados simulados pueden seguir generándose con `mysql_export.py --classification simulation`, pero no se promueven con este preparador.
- El manifiesto versión 2 incorpora SHA-256 de cada archivo. Esto detecta modificaciones accidentales después de la generación; no es una firma de autenticidad. Las vistas previas anteriores de validación deben regenerarse antes de aplicar.
- Se comprueban formato general y cantidad, esquema de posiciones e IDs, cobertura de jornadas y forma reciente. Se bloquea la pérdida de fechas previamente publicadas y las discrepancias entre `v_actual` y la competición. El cambio a una competición nueva o correcciones especiales pueden requerir revisar estos criterios, no se insertan excepciones silenciosas.
- Los cambios en partidos ya publicados se muestran y solo se admiten con `--allow-match-corrections` más la confirmación explícita; las eliminaciones de fechas no se permiten. No se modifica la lógica SQL de rachas: se avisa cuando cambian, incluyendo días naturales transcurridos y posibles expiraciones de ausencias. La regla de receso se decidirá por separado.
- Se vuelven a comprobar las huellas del candidato y los archivos locales antes de escribir. Si cambiaron durante la revisión, se detiene el proceso. El respaldo queda fuera del sitio y nunca se incorpora a Git.
- Los perfiles individuales ya existentes en `data/players` siguen siendo públicos; este paso no los añade, actualiza ni protege. La protección real de membresía sigue dependiendo de una futura API autenticada.

Si se necesitan perfiles solo para revisión local, mantener el comando `python tools/mysql_export.py --competition 5 --classification real --include-profiles`. No pasar esa carpeta a `update_web.py`; para revisar su publicación separada, usar `update_profiles.py --from-preview "RUTA_IMPRESA" --mode open`.

### Validación del preparador

```powershell
python -m unittest discover -s tests -v
```

Las pruebas del preparador contrastan archivos de muestra aislados, verifican rechazo de procedencia no real, perfiles, candidatos alterados, fechas omitidas, correcciones no autorizadas y cambios concurrentes; también comprueban respaldo, escritura selectiva y reversión ante un fallo. No se han actualizado datos reales ni ejecutado una promoción en el repositorio durante la implementación.

### Primera revisión real del preparador — 31/12/2026

El administrador ejecutó `python tools/update_web.py --competition 5` desde VS Code. La vista previa versión 2 (clasificación `real`) pasó las validaciones, incluidas las huellas de los nueve archivos. Una revisión independiente en solo lectura de esa misma carpeta, utilizando la ubicación temporal de la sesión del administrador, reprodujo el informe. Ocho archivos siguen idénticos; el único candidato que cambiaría es `rachas.json` (11 → 10), con 99 días adicionales en las diez rachas comunes y sin cambios de extensión ni fechas de inicio. La ausencia caducada de Chicho es la única fila retirada; no hay nuevos partidos ni correcciones de partidos existentes. Los perfiles individuales están excluidos. No se ejecutó `--apply`, a la espera de decidir si se desea actualizar las rachas durante el receso. La carpeta temporal de VS Code difiere de la del entorno aislado del asistente, por lo que la aplicación debe ejecutarse desde la misma sesión local en la que se generó la vista previa. Después pueden separarse calendario/textos, copas y riesgo en procesos propios; no hay nuevo backend ni servidor dedicado.


### Primera actualización local confirmada — 31/12/2026

El administrador ejecutó el preparador con `--from-preview` y `--apply` y escribió `ACTUALIZAR`. Se modificó exclusivamente `data/rachas.json` (11 → 10 filas). La comprobación posterior verificó que el respaldo corresponde a la huella SHA-256 anterior, que el archivo local tiene la huella del candidato aprobado y que los nueve candidatos públicos coinciden ahora en contenido con `data/`. El respaldo permanece en la carpeta temporal, fuera del repositorio; ningún perfil individual fue modificado. La primera actualización local completa confirma el flujo de revisión, autorización, respaldo y actualización selectiva con MySQL real. El commit, push, merge y despliegue en GitHub Pages siguen pendientes de la acción del administrador y no se han verificado.


### Política de acceso del lanzamiento abierto (decisión posterior)

Todas las funciones destinadas a los jugadores tendrán acceso gratuito en la primera etapa, incluso aquellas clasificadas para una futura membresía. El registro central está en `shared/config/site.js`. El preparador `update_web.py` **sigue excluyendo los perfiles individuales** en esta versión: no se cambió la lista segura de archivos ni los datos publicados como consecuencia de esta decisión. El nuevo `tools/update_profiles.py` proporciona ese flujo separado, con los modos `open` y `members`. En modo abierto no retira perfiles; en la futura modalidad estática publica únicamente los de IDs habilitados en un registro fuera del repositorio. El modo de pago no está activo, y la publicación por perfil no constituye autenticación. Ver [perfiles.md](perfiles.md). Cuando se habilite el pago, se retirarán los conjuntos restringidos del sitio estático y la caché pública y las nuevas consultas se servirán por una API autorizada; las copias ya descargadas no se podrán revocar.
