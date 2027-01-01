# Referencia de datos: ProsperoMgr

Consulta al repositorio de referencia realizada sobre su implementación y
README. Revisión de código indexada identificada: 
15cd01f4d8ae4f361d4d8ca60055924323b30a03. La instalación del usuario puede
corresponder a una versión diferente; no se presupone que todos los
endpoints estén disponibles.

## Interfaces confirmadas

- [API frontend](https://github.com/notmaj0r/ProsperoMgr/blob/15cd01f4d8ae4f361d4d8ca60055924323b30a03/source/frontend/src/lib/api.js):
  los tres recursos GET de telemetría.
- [Modelo SystemInfo](https://github.com/notmaj0r/ProsperoMgr/blob/15cd01f4d8ae4f361d4d8ca60055924323b30a03/source/backend/include/system_info.hpp):
  datos que define el backend.
- [Serialización JSON](https://github.com/notmaj0r/ProsperoMgr/blob/15cd01f4d8ae4f361d4d8ca60055924323b30a03/source/backend/src/api_routes.cpp):
  claves consultadas para normalización.
- [Interfaz de hardware](https://github.com/notmaj0r/ProsperoMgr/blob/15cd01f4d8ae4f361d4d8ca60055924323b30a03/source/frontend/src/components/HardwareTab.jsx):
  carga y frecuencias disponibles.
- [README y licencia](https://github.com/notmaj0r/ProsperoMgr).

| Recurso HTTP | Claves usadas |
|---|---|
| GET /api/system/info | platform, model, firmware, sdk_version, ram_total, ram_free, storage: kind/index/path/total/free |
| GET /api/thermal | ok, cpu_c, soc_c, m2_c, hottest_c, fan_duty_percent |
| GET /api/hwinfo | load_percent, cpu_mhz, core_mhz, gpu_mhz, memory_mhz, fabric_mhz |

Las capacidades de almacenamiento son bytes; no se suman todos los montajes
porque pueden representar el mismo filesystem. Se elige el volumen interno
(o el volumen user solo como fallback) y el USB de índice 0 de forma independiente. Los valores negativos,
no numéricos o físicamente inválidos se consideran desconocidos. No se
confunde la frecuencia GPU con utilización de GPU ni con FPS.

Se excluyen explícitamente las APIs de ejecución/instalación de payloads,
procesos, archivos, perfiles y control térmico. No se copia código original;
solo se consulta el contrato de los recursos HTTP de lectura.

## Contrato observado en firmware 14.42

Los tres endpoints respondieron en una consola con este firmware. Se confirmaron
las temperaturas, el porcentaje del ventilador y las frecuencias reportadas
por CPU/núcleo/GPU/memoria/fabric. RAM total/libre devolvió 0/0; carga CPU y
RAM de hardware usaron -1. Estos valores se consideran no disponibles.
La fixture de pruebas es sintética: no almacena capturas ni datos privados.
