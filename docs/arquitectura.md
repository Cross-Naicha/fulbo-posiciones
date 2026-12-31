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

La siguiente etapa podrá centralizar la navegación, los componentes, el acceso a datos y la configuración sin alterar las rutas públicas de las páginas.
