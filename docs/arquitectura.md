# Fulbo — reorganización estructural (etapa 1)

## Entrada y publicación

El proyecto conserva la publicación estática desde la raíz del repositorio en GitHub Pages. No requiere un framework, un proceso de compilación ni una configuración de servidor. `index.html`, `manifest.json` y `sw.js` permanecen en la raíz.

Las páginas funcionales están agrupadas por dominio. Los antiguos archivos HTML de la raíz son redirecciones compatibles con enlaces anteriores (conservan query string y fragmento cuando JavaScript está habilitado). No son copias de las páginas: editar siempre la nueva ubicación.

## Estructura

| Directorio | Contenido |
| --- | --- |
| `competicion/` | Copas, tabla histórica y fechas. |
| `analytics/` | Métricas, fichas de jugadores y combinaciones. |
| `entretenimiento/mundial/` | Mundial, grupos, partidos y prode. |
| `entretenimiento/figuritas/` | Figuritas, álbumes e intercambios. |
| `entretenimiento/apuestas/` | Mercado de apuestas virtual. |
| `editorial/` | Noticias, oposición y salón de la fama. |
| `administracion/` | Generador de equipos y carga de resultados. |
| `shared/scripts/` | Scripts comunes y script principal histórico. |
| `shared/styles/` | Estilos globales. |
| `assets/images/` | Recursos visuales nuevos o migrados desde los estilos. |
| `data/` | Datos y recursos históricos existentes; rutas conservadas. |
| `tests/` | Comprobaciones locales sin dependencias externas. |

Los scripts y estilos específicos de cada módulo se encuentran en sus subdirectorios `scripts/` y `styles/`. El script `main.js` se mantiene en `shared/scripts/` porque aún lo comparten varias páginas; su modularización interna queda para la siguiente etapa.

Las páginas anidadas incluyen un `<base href="../">` (o `../../` según el nivel) que resuelve al directorio raíz del proyecto, incluso si GitHub Pages lo sirve bajo `/fulbo-posiciones/`. Escribir los enlaces, scripts, recursos y rutas de `fetch` partiendo de esa raíz, sin `/` inicial. En CSS, las rutas `url(...)` son relativas al archivo CSS y no al `<base>`.

## Datos y flujos externos

No se trasladaron los JSON ni los recursos existentes de `data/`: notebooks de los proyectos hermanos `figuritasMundial` y `prodeMundial` contienen rutas directas hacia archivos como `albums.json`, `packs.json`, `fixture_mundial.json` y `prode_results.json`. Moverlos sin coordinar dichos productores rompería el flujo de actualización. `textos.json`, `chiquinews/` y el icono de la PWA también conservan sus ubicaciones originales.

## Validación

Ejecutar desde la raíz:

```sh
node tests/verify-structure.mjs
```

La prueba verifica las rutas para una publicación bajo `/fulbo-posiciones/`, los enlaces de compatibilidad, la sintaxis de los JavaScript separados, las referencias estáticas, y el precache y manifest de la PWA. No contacta JSONBin ni otros servicios externos.

## Pendientes conocidos anteriores a la migración

- `data/players/index.json` no existe (consulta por slug); los perfiles por ID conservan sus archivos.
- `data/clasificacion_mundial.json` no existe; sí existe `clasificacion_mundial-1.json`. No se sustituyó porque es necesario confirmar qué datos se quieren publicar.
- El CSS global ya contenía dos referencias a fotos ausentes (`Chiqui.jpg`, `Naicha.jpg`).
- Se retiraron referencias HTML a los recursos inexistentes `CSS/titulo.css`, `CSS/btn-volver.css` y `js/btn-volver.js`; no se añadió un comportamiento nuevo.
- Las credenciales y la lógica de los servicios remotos no se modificaron. La protección de esas operaciones y la rotación de credenciales siguen pendientes.

## Etapa 2 — componentes y acceso compartidos

- `shared/config/site.js` reúne la tabla de rutas, las variantes de navegación, los accesos rápidos, los textos del pie de página, las rutas de los conjuntos de datos y los requisitos de acceso futuro. Para agregar o quitar un enlace común, editar aquí en lugar de editar los HTML de cada módulo.
- `shared/components/shell.js` renderiza los elementos compartidos a partir de los atributos `data-fulbo-nav`, `data-fulbo-fab` y `data-fulbo-footer`. Se mantienen las variantes de diseño vigentes. `shared/scripts/boton.js` controla la apertura, cierre y desplazamiento del menú flotante. Las páginas conservan un enlace de inicio sin JavaScript como alternativa mínima de navegación.
- `shared/services/data.js` centraliza las lecturas locales públicas. Usar `Fulbo.data.request('standings', { fresh: true })` cuando el módulo necesite manejar un `Response`, o `Fulbo.data.json('standings')` para obtener los datos ya parseados. Las opciones `fresh` y `cache` permiten preservar los comportamientos de caché existentes. `Fulbo.data.requestPlayer(id)` es el lugar de integración de la futura API de estadísticas personales. Por ahora **los datos siguen siendo públicos**.
- Las dos páginas editoriales emplean `editorial/scripts/noticias.js`, que selecciona el conjunto de datos mediante `data-news-source` en el cuerpo de la página. Las operaciones remotas de JSONBin no fueron integradas en el servicio público de lectura; mantienen su lógica existente.
- El script principal inicializa las métricas, la tabla de posiciones y los partidos solamente cuando sus contenedores existen. El service worker incorpora los nuevos recursos compartidos de la PWA.

Además de la comprobación de la estructura, ejecutar `node tests/verify-shared.mjs` para verificar la configuración, renderización de componentes, eventos del menú, selección del servicio de datos y rutas de publicación desde la raíz y páginas anidadas. Esta prueba usa un DOM de prueba, no un navegador real, y no contacta servicios externos.

## Etapa 3 — modelo y procesamiento de datos

Ver [datos.md](datos.md) para el modelo canónico versionado, el catálogo de instantáneas, la importación SQLite de solo lectura, las reglas de cálculo, la regeneración y las pruebas. El motor produce vistas previas fuera de la web y no cambia los JSON publicados. MySQL está confirmado como fuente operacional única; SQLite sólo es un adaptador de prueba con datos antiguos. La siguiente integración utilizará MySQL y llevará todas las métricas útiles del dashboard a la web original de Fulbo, que será su única interfaz de producción.

**Decisión actual de despliegue:** mantener Fulbo estático en GitHub Pages, sin servidor dedicado ni nuevo backend propio durante esta fase. MySQL y el procesamiento Python viven en el entorno de administración; los jugadores consultan las exportaciones JSON públicas publicadas y no dependen de que la computadora del administrador esté encendida. Se preservan las integraciones remotas existentes. El siguiente paso de datos será consolidar y automatizar la exportación de las consultas y métricas actuales, aprovechando `get_data.ipynb` y las vistas/procedimientos de MySQL. Un backend/API y la migración de alojamiento se posponen hasta que sean necesarios. No implementar una protección falsa de membresía sobre archivos públicos. En la fase abierta, los conjuntos estadísticos aprobados para el lanzamiento son públicos deliberadamente, aun si se prevé ofrecer esa funcionalidad a miembros más adelante.

## Etapa 3B - refactorización del notebook MySQL

El nuevo notebook `tools/export_mysql.ipynb` es la interfaz guiada del exportador `tools/mysql_export.py`. Centraliza lecturas en una transacción de solo lectura, adapta las salidas de las vistas/procedimientos vigentes a los formatos JSON existentes y genera candidatos fuera del sitio. Los perfiles individuales son opcionales y no se publican. Las escrituras de riesgo, editorial, copas y generación del service worker quedan fuera del exportador. Ver [exportacion_mysql.md](exportacion_mysql.md) para el mapa de celdas originales, contrato de archivos y pruebas. El notebook original y la web publicada no se modificaron; la primera validación local contra MySQL confirmó ocho de nueve JSON idénticos; las diferencias de rachas son coherentes con las reglas temporales de las vistas SQL conservadas, y los 17 perfiles activos coinciden en contenido estadístico. No se publicaron candidatos; queda definir procedencia y promoción controlada.

## Etapa 3C - preparación controlada de las actualizaciones públicas

El administrador confirmó que los datos en MySQL son reales. `tools/update_web.py --competition ID` reúne exportación real y revisión de diferencias sin tocar la web. Se requiere una vista previa pública íntegra (manifiesto versión 2 con huellas SHA-256) y `--apply` más confirmación explícita para reemplazar únicamente candidatos modificados, con respaldo local. No se admiten candidatos simulados/no verificados, archivos individuales, pérdida de fechas ni correcciones de partidos sin aprobación específica. No se ejecuta Git ni se publica en Pages automáticamente: el administrador revisa los cambios y hace commit/push. La primera actualización local autorizada (31/12/2026) reemplazó únicamente `data/rachas.json`, con respaldo verificado; los nueve candidatos públicos coinciden con el contenido local. GitHub Pages todavía no se verificó después del cambio. Ver [exportacion_mysql.md](exportacion_mysql.md) para el procedimiento, salvaguardas y limitaciones.

## Etapa 4A — Fulbo Analytics en la web original

Se rediseñó `analytics/metricas.html` como centro estadístico de Fulbo, sin crear una segunda web. El menú de inicio ahora enlaza Métricas directamente con este centro. Los módulos ya existentes de competición, jugadores, combinaciones y calendario permanecen disponibles.

- `analytics/scripts/metricas.js` carga, una única vez por conjunto, `standings`, `matches`, `streaks` y `combinations` a través de `Fulbo.data`. Reúne métricas de presentación: jornada actual (F), número de IDs en posiciones, cantidad de partidos del historial publicado y último resultado. No confunde el número de partidos históricos con la jornada de temporada ni la diferencia de goles con el marcador final.
- El selector de perfiles abre `analytics/jugador.html?id=ID`, a partir de la tabla actual (sin depender del índice de slugs ausente). Los 30 perfiles individuales están publicados en modo abierto; los 17 candidatos actuales y sus respaldos de actualización se verificaron antes de iniciar esta etapa.
- Rachas: filtro por categoría, orden por extensión, presentación de los días transcurridos exactamente como llegan del SQL. Combinaciones: filtros por ganadoras/perdedoras y tamaño, orden por frecuencia, seis resultados por página. Partidos recientes: últimas seis fechas, ambos equipos y diferencia de goles publicada. El panel conserva la información editorial de temporada y riesgo de `textos.json`.
- `analytics/styles/metricas.css` contiene el diseño responsivo específico del módulo, sobre la paleta oscura compartida. El service worker incorpora solamente los recursos de interfaz del nuevo panel; no guarda perfiles individuales como respaldo.
- No se cambian MySQL, el proceso de exportación, los resultados, las reglas de negocio ni los perfiles para construir el centro. No hay pago ni candados; todas las funciones de jugadores siguen abiertas. No se añaden pestañas de funcionalidades inexistentes: los enlaces navegan únicamente a módulos disponibles.

Pruebas: `node tests/verify-analytics.mjs` verifica KPIs con los JSON reales locales, selección de jugador, filtros de racha, paginación de combinaciones, partidos recientes y manejo independiente de fallos de carga. Las comprobaciones de estructura, shell compartido y disponibilidad de perfiles, y las 26 pruebas Python, siguen aprobadas. Se verificó también el nuevo panel y sus filtros en Live Server (`127.0.0.1:5510`) con un navegador real en tamaño de escritorio. Queda pendiente la prueba visual en móvil y la verificación del despliegue GitHub Pages. En la etapa 4B se incorporarán filtros temporales/de competición usando exportaciones con alcance explícito; no deben simularse esos filtros sobre datos agregados de alcance distinto. La comparación directa y la sinergia histórica se diseñarán después, reutilizando el mismo servicio de datos.

## Requisito de producto: monetización y control de acceso

Fulbo contempla una membresía de bajo costo, destinada inicialmente a cubrir los gastos de desarrollo y mantenimiento, incluida la suscripción de IA. **Decisión de lanzamiento (31/12/2026): todas las funciones destinadas a los jugadores estarán disponibles gratuitamente y sin bloqueos durante la primera etapa**, incluidas las estadísticas individuales que más adelante se ofrecerán a miembros. El propósito es atraer usuarios, permitirles descubrir el valor de la herramienta y reunir experiencia de uso antes de monetizar. La apertura de funciones para jugadores no implica abrir tareas administrativas, credenciales o datos personales no destinados a la web.

La clasificación interna vive en `shared/config/site.js` (`accessPlan.phase = open-launch`, `accessPlan.features`): cada función tiene un acceso `current` de tipo `public` durante el lanzamiento y una intención `future`. La competición y las métricas generales se proponen como públicas a futuro; las estadísticas individuales se confirman como `member-planned`; comparaciones personales y sinergias se clasifican inicialmente como `member-candidate`, a confirmar antes del lanzamiento de pago. El directorio de jugadores, entretenimiento y editorial quedan `undecided`. Esta clasificación no muestra candados ni impide el acceso, tampoco afirma que haya autenticación. La clasificación por sí sola no cambió ninguna función visible. Todo módulo nuevo debe declarar su clasificación y utilizar el servicio de datos compartido, no implementar bloqueos propios.

Tras la confirmación del administrador, se incorpora una fase intermedia de **membresía estática por publicación del perfil propio**: todos los jugadores tendrán perfil disponible al principio; más adelante, solo se subirán los JSON individuales de los IDs habilitados según un registro local mantenido por el administrador. Cualquier visitante podrá seguir abriendo los perfiles publicados. No se restringen las tablas generales ni se modifica MySQL en este flujo. `tools/update_profiles.py --mode open|members` prepara las actualizaciones de perfiles en un flujo separado del preparador general y exige confirmación explícita. La política de membresía todavía no está activa. Ver [perfiles.md](perfiles.md) para implementación, registro, pruebas y limitaciones.

El precio, la fecha de activación, las prestaciones restantes, el medio de cobro y el alojamiento definitivo aún están por definir. Durante la fase gratuita conviene comunicar que el acceso completo forma parte del lanzamiento, sin prometer que todas las funciones seguirán gratuitas indefinidamente.

Las próximas refactorizaciones deben separar la presentación, el acceso a datos y las reglas de autorización. Deben permitir distinguir, como mínimo, visitantes públicos, miembros y administradores. La visibilidad de los demás módulos se decidirá posteriormente: no se supone que sean de pago ni se restringirá su acceso sin aprobación.

Un paywall real no puede consistir en ocultar contenido mediante CSS o JavaScript. Durante el lanzamiento abierto, los perfiles y estadísticas que se autoricen a publicar se distribuyen como JSON públicos. Es información que los usuarios pueden descargar y conservar; no será posible volver inaccesibles de forma retroactiva las copias ya publicadas o descargadas, ni garantizar la desaparición de archivos del historial de Git. Antes de ofrecer acceso de pago será necesario retirar los conjuntos restringidos del alojamiento estático y la caché pública, revisar el historial Git y proteger las consultas nuevas y los datos futuros mediante un servicio con autenticación y autorización del lado del servidor. El servidor deberá comprobar la vigencia del acceso en cada operación protegida. No publicar credenciales de ese servicio, datos privados ni información de pago en el repositorio público o en el frontend; tampoco precargar o almacenar datos restringidos en la caché pública de la PWA.

GitHub Pages puede seguir sirviendo la web pública durante la transición. La infraestructura de la parte comercial y protegida se evaluará considerando los límites de uso de ese alojamiento. No se implementarán pagos, bloqueos, cambios en datos ni migraciones de infraestructura en esta etapa.
