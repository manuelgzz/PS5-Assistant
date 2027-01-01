# Estado del proyecto — EN PAUSA

**Fecha de cierre:** 2027-01-01  
**Versión de desarrollo:** 0.1.2-dev  
**Motivo:** el objetivo de ejecutar PS5 Assistant de forma independiente en la consola permanece pendiente; se pausa el desarrollo por decisión del propietario.

## Resultado disponible

El puente externo de solo lectura funciona con la API HTTP de ProsperoMgr y MQTT Discovery de Home Assistant. No es una aplicación nativa de PS5. Se conserva todo el código y las pruebas para reanudar el proyecto en el futuro.

## Validaciones

| Prueba | Resultado |
|---|---|
| Compilación del núcleo y de la prueba MQTT para Linux x86-64 | Correcta |
| Suite local (14 pruebas Python y prueba de temporización en C) | Superada |
| Conexión y publicación QoS 1 con un broker MQTT real | Confirmada mediante PUBACK reportado |
| Tres endpoints de telemetría en firmware PS5 14.42 | Confirmados por respuestas reportadas |
| Creación automática de dispositivo en Home Assistant | Confirmada mediante captura reportada |
| Actualización automática de los sensores | Confirmada por el usuario |
| Apagado de PS5: sensores pasan a no disponibles | Confirmada por el usuario |
| Encendido e inicio de ProsperoMgr: sensores recuperados | Confirmada por el usuario |

El puente define 34 sensores MQTT y una entidad de conectividad. Algunas entidades son opcionales o quedan no disponibles según los datos que informe ProsperoMgr. Los valores sentinela de RAM y CPU no se presentan como medidas válidas. No se almacena información individual de perfiles ni credenciales.

## Pendiente / límites

- No existe un ELF compilado para ejecutar de forma nativa en PS5. Los ELF actuales son para Linux y no se deben cargar en la consola.
- El puente necesita ProsperoMgr activo y un host Linux con Python/Paho MQTT.
- El sensor de conectividad indica disponibilidad de la API, no el estado eléctrico inequívoco de la consola.
- La entrada/salida de reposo, el cierre aislado de ProsperoMgr, las desconexiones prolongadas del broker y el impacto sobre rendimiento no se han medido.
- No se ha elegido una licencia de distribución para el código del proyecto. El código de ProsperoMgr no se copió; se consultó su contrato de API de lectura.

## Reanudar

La referencia estable de desarrollo queda en la rama principal `main`. Si se decide retomar, crear una rama de desarrollo desde `main`, revisar [README](../README.md) y [roadmap](ROADMAP.md) y ejecutar `make test` antes de introducir cambios. El puente externo puede seguir usándose conforme a las instrucciones del README. El repositorio queda conservado, no abandonado ni eliminado.
