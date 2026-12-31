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

**Decisión actual de despliegue:** mantener Fulbo estático en GitHub Pages, sin servidor dedicado ni nuevo backend propio durante esta fase. MySQL y el procesamiento Python viven en el entorno de administración; los jugadores consultan las exportaciones JSON públicas publicadas y no dependen de que la computadora del administrador esté encendida. Se preservan las integraciones remotas existentes. El siguiente paso de datos será consolidar y automatizar la exportación de las consultas y métricas actuales, aprovechando `get_data.ipynb` y las vistas/procedimientos de MySQL. Un backend/API y la migración de alojamiento se posponen hasta que sean necesarios. No implementar una protección falsa de membresía sobre archivos públicos.

## Etapa 3B - refactorización del notebook MySQL

El nuevo notebook `tools/export_mysql.ipynb` es la interfaz guiada del exportador `tools/mysql_export.py`. Centraliza lecturas en una transacción de solo lectura, adapta las salidas de las vistas/procedimientos vigentes a los formatos JSON existentes y genera candidatos fuera del sitio. Los perfiles individuales son opcionales y no se publican. Las escrituras de riesgo, editorial, copas y generación del service worker quedan fuera del exportador. Ver [exportacion_mysql.md](exportacion_mysql.md) para el mapa de celdas originales, contrato de archivos y pruebas. El notebook original y la web publicada no se modificaron; la primera validación local contra MySQL confirmó ocho de nueve JSON idénticos; las diferencias de rachas son coherentes con las reglas temporales de las vistas SQL conservadas, y los 17 perfiles activos coinciden en contenido estadístico. No se publicaron candidatos; queda definir procedencia y promoción controlada.

## Etapa 3C - preparación controlada de las actualizaciones públicas

El administrador confirmó que los datos en MySQL son reales. `tools/update_web.py --competition ID` reúne exportación real y revisión de diferencias sin tocar la web. Se requiere una vista previa pública íntegra (manifiesto versión 2 con huellas SHA-256) y `--apply` más confirmación explícita para reemplazar únicamente candidatos modificados, con respaldo local. No se admiten candidatos simulados/no verificados, archivos individuales, pérdida de fechas ni correcciones de partidos sin aprobación específica. No se ejecuta Git ni se publica en Pages automáticamente: el administrador revisa los cambios y hace commit/push. La primera actualización local autorizada (31/12/2026) reemplazó únicamente `data/rachas.json`, con respaldo verificado; los nueve candidatos públicos coinciden con el contenido local. GitHub Pages todavía no se verificó después del cambio. Ver [exportacion_mysql.md](exportacion_mysql.md) para el procedimiento, salvaguardas y limitaciones.

## Requisito de producto: monetización y control de acceso

Fulbo contempla una membresía de bajo costo, destinada inicialmente a cubrir los gastos de desarrollo y mantenimiento, incluida la suscripción de IA. El requisito confirmado es que las estadísticas individuales de los jugadores sean una función reservada a miembros con acceso vigente. El precio, el resto de las prestaciones de la membresía, la forma de cobro y el alojamiento definitivo aún están por definir.

Las próximas refactorizaciones deben separar la presentación, el acceso a datos y las reglas de autorización. Deben permitir distinguir, como mínimo, visitantes públicos, miembros y administradores. La visibilidad de los demás módulos se decidirá posteriormente: no se supone que sean de pago ni se restringirá su acceso sin aprobación.

Un paywall real no puede consistir en ocultar contenido mediante CSS o JavaScript. Los perfiles y estadísticas actualmente se distribuyen como JSON públicos, por lo que antes de ofrecer acceso de pago será necesario proteger las consultas y los datos privados mediante un servicio con autenticación y autorización del lado del servidor. El servidor deberá comprobar la vigencia del acceso en cada operación protegida. No publicar credenciales de ese servicio, datos privados ni información de pago en el repositorio público o en el frontend; tampoco precargar o almacenar datos restringidos en la caché pública de la PWA.

GitHub Pages puede seguir sirviendo la web pública durante la transición. La infraestructura de la parte comercial y protegida se evaluará considerando los límites de uso de ese alojamiento. No se implementarán pagos, bloqueos, cambios en datos ni migraciones de infraestructura en esta etapa.
