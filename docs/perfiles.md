# Fulbo — publicación de perfiles por etapa de producto

## Decisión confirmada (31/12/2026)

Fulbo venderá inicialmente **la disponibilidad del perfil estadístico propio**, no el acceso privado de los miembros a los perfiles de todas las personas. Los perfiles publicados se podrán consultar por cualquier visitante; el administrador decide qué jugadores tienen su JSON propio publicado. Los jugadores sin perfil conservan su participación, sus partidos, las posiciones y demás métricas generales. Las estadísticas de todos se continúan calculando en MySQL. No se altera la lógica de resultados, ni habrá un paywall ficticio en JavaScript.

| Etapa | Publicación | Acceso |
| --- | --- | --- |
| Lanzamiento abierto (actual) | Todos los perfiles disponibles | Cualquier visitante |
| Membresía estática | Solo perfiles de socios habilitados | Cualquier visitante puede consultar los perfiles publicados |
| Plataforma con backend (futura) | API autenticada según las reglas que se decidan | Acceso personalizado |

La configuración pública `shared/config/site.js` describe la etapa abierta y el modelo futuro. **No es un sistema de autenticación.** La decisión de publicación reside en el flujo Python local; el preparado de métricas generales (`tools/update_web.py`) sigue separado y rechaza candidatos con perfiles.

## Uso durante el lanzamiento gratuito

1. Actualizar y revisar los datos generales con `tools/update_web.py` como antes.
2. Generar un nuevo candidato de perfiles y revisar el informe desde la raíz del repositorio:

```powershell
python tools/update_profiles.py --competition 5 --mode open
```

La competición 5 es la verificada actualmente. Debe cambiarse cuando se actualice la competición activa en MySQL. La herramienta obtiene las métricas y perfiles con el exportador de solo lectura y compara sus archivos de posiciones, partidos y últimos cinco con los datos generales locales. Si no coinciden, pide actualizar primero los datos generales; no se promueven perfiles de una jornada incompatible.

El candidato incluye los perfiles de todos los jugadores de la tabla actual, según el contrato de las vistas SQL. Se verifica procedencia real, hashes SHA-256 del manifiesto, nombres de archivo, esquema y correspondencia de identidad, apodo y puntos. Solo se actualizan los perfiles cuyo contenido estadístico y formato difieren del JSON actual, o los que todavía no existen. Los perfiles históricos existentes fuera de la tabla actual se conservan sin recalcularlos, porque el exportador actual no produce perfiles históricos completos.

Para aplicar una revisión aprobada, reutilizar la carpeta impresa y el mismo modo:

```powershell
python tools/update_profiles.py --from-preview "RUTA_IMPRESA" --mode open --apply
```

Confirmar escribiendo `ACTUALIZAR PERFILES`. Se respaldan los archivos anteriores, se preparan únicamente cambios locales y se revisa el diff antes de commit y push. El modo abierto nunca elimina perfiles. Se puede combinar generación, informe y confirmación en una sola ejecución agregando `--apply` al primer comando. No se escribió ni eliminó ningún perfil real al implementar esta funcionalidad.

## Futuro: habilitar perfiles por membresía (no activar durante el lanzamiento)

Cuando el administrador decida comenzar a cobrar, podrá mantener un registro local en una carpeta **fuera de `fulbo-posiciones`**. Por ejemplo, un archivo `memberships.json` de esta forma:

```json
{
  "active_player_ids": [1, 2, 3]
}
```

Los IDs son solamente un ejemplo de estructura, **no representan miembros reales**. El administrador los obtiene de MySQL o del directorio y los mantiene según los pagos que registre. El fichero no incluye montos, fechas de pago, correos, claves ni otros datos de facturación y no se sube ni se sirve con Live Server o GitHub Pages. Esta primera propuesta usa una lista manual de IDs activos, no un sistema automático de pagos o vencimientos; el administrador debe actualizarla cuando una membresía se activa o vence.

Para simular el resultado sin escribir archivos:

```powershell
python tools/update_profiles.py --competition 5 --mode members --members-file "RUTA_FUERA_DEL_REPO/memberships.json"
```

El informe presenta cuáles se crearían/actualizarían, cuáles se retirarían de `data/players/` y cuántos perfiles históricos seguirían publicados sin recalcular. Solo se admiten IDs positivos únicos y conocidos (candidato actual o perfil publicado). Una lista vacía se bloquea por seguridad salvo con `--allow-empty-members` explícito. El modo siempre debe indicarse, para evitar volver a abrir accidentalmente los perfiles una vez que exista una modalidad de miembros.

Para aplicar cuando se tome esa decisión, usar `--from-preview` con el mismo modo y la misma lista, y `--apply`. Se pide escribir `APLICAR MEMBRESIAS`. Los archivos históricos aprobados se conservan; los que no estén habilitados se retiran también, con respaldo temporal previo. Para recuperar un histórico retirado que no se genera en MySQL actual, se requiere recuperar el respaldo autorizado o implementar un procesamiento histórico. Los resultados de todos los jugadores siguen en las métricas generales. La publicación en Pages sucede exclusivamente después de que el administrador haga commit, push y merge si corresponde.

El proceso revalida el candidato, la lista local y los archivos de destino inmediatamente antes de escribir, limita operaciones a nombres numéricos de perfil, conserva los demás archivos (incluido el índice si existe), respalda las versiones anteriores fuera de la web e intenta revertir los cambios ante un fallo. No accede a servicios de pago ni a Git directamente.

## Experiencia del jugador y límites

- La página individual solicita el archivo JSON del jugador sin caché HTTP; si no existe (HTTP 404), presenta un mensaje neutral de perfil no publicado y no muestra secciones estadísticas vacías. Otros fallos de red se muestran como errores de carga, no como falta de membresía.
- El service worker no utiliza una copia en caché como alternativa para los archivos de perfiles. Esto evita un respaldo obsoleto de la propia app, pero **no revoca** copias descargadas, clones, archivos de versiones anteriores, cachés de terceros o información que otros jugadores hayan guardado. Tampoco oculta los datos que aparecen en tablas, resultados o perfiles de otros miembros (por ejemplo, estadísticas de compañeros). Los perfiles publicados son públicos; la membresía estática controla exclusivamente su publicación, no la privacidad o la identidad del visitante.
- Si más adelante la membresía debe restringir quién ve cada dato, hará falta un backend autenticado, retirar los conjuntos restringidos de Pages y revisar el historial de Git. No se garantiza la desaparición retroactiva de datos ya publicados.

## Pruebas y siguientes pasos

```powershell
python -m unittest discover -s tests -p 'test_update_profiles.py' -v
node tests/verify-profile-availability.mjs
```

Se probaron creación y actualización durante el modo abierto, conservación de históricos, selección de miembros, respaldo al retirar perfiles, rechazo de datos simulados/alterados/incompatibles, protección ante listas inválidas o vacías y reversión ante fallos en un entorno aislado. Se verificó la respuesta del perfil ausente y la estrategia sin caché en un DOM y service worker de prueba. La primera revisión real se ejecutó desde VS Code (31/12/2026) con `update_profiles.py --competition 5 --mode open`. El informe superó las validaciones y se reprodujo de forma independiente en solo lectura: competición 5, último partido 16/09/2026; 17 candidatos actuales y 30 perfiles publicados, 13 históricos conservados sin recalcular; se actualizarían exclusivamente `30.json`, `41.json` y `42.json`, sin retirar archivos. Las tres diferencias son únicamente la normalización de la clave `puntos_acumulados` a `puntos acumulados` en rachas vacías, con valor cero y sin cambios estadísticos. La revisión verificó las huellas y la coherencia con los datos generales. El administrador aplicó posteriormente la revisión en modo abierto. Se verificaron las tres huellas de respaldo y las tres de los archivos locales, los 17 candidatos coinciden con sus perfiles en `data/players/` y se mantienen los 30 perfiles. No hubo retiros ni cambios de estadística; no se activó la membresía estática. Commit y push de estos cambios siguen a cargo del administrador.
