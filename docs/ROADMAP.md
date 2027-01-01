# Roadmap

## Fase 1 — contrato de datos y núcleo portable

- [x] Analizar la interfaz de telemetría de ProsperoMgr.
- [x] Normalizar datos válidos y omitir campos privados.
- [x] Dispositivo MQTT Discovery en Home Assistant.
- [x] Disponibilidad por fuente, por métrica y por puente.
- [x] Planificador C con temporización independiente y sin ráfagas de recuperación.
- [x] Pruebas locales de lógica y HTTP simulado.
- [x] Pruebas con esquema de datos 14.42 y valores faltantes, almacenamiento separado y desconexión de USB.
- [x] Binario Linux de prueba MQTT con CONNECT, QoS 1 y PUBACK; broker simulado.
- [x] Confirmar respuestas reales de los tres endpoints en PS5 con firmware 14.42.
- [x] Prueba host de publicación real a MQTT con PUBACK (resultado reportado).
- [ ] Validar el puente completo con MQTT Discovery y las lecturas de la consola.
- [ ] Validar el comportamiento al apagar la PS5, entrar en reposo o cerrar ProsperoMgr.

## Fase 2 — arquitectura nativa

Definir una interfaz documentada y autorizada de proveedor de telemetría de
solo lectura, desacoplada de la publicación. Validar compatibilidad de
herramientas y APIs específicas de la plataforma antes de afirmar que existe
un ELF funcional para PS5. La base C es de host y no carga ni ejecuta código
en la consola. Mantener únicamente telemetría necesaria, sin control remoto
ni manipulación de componentes del sistema.

## Fase 3 — recursos y estabilidad

Comparar sesiones del mismo juego con monitor desactivado y activado, misma
zona del juego, resolución, limitación de FPS y temperatura ambiente aproximada.
Registrar tiempo de observación, CPU/RAM del monitor cuando sea medible,
latencia de lectura y red. Distinguir caída de servicio, desconexión y consola
apagada; no reportar valores inventados. Probar reconexión del broker,
fallos HTTP y varias horas de funcionamiento. Reducir frecuencias si hay
impacto medible o errores de lectura.

Objetivos orientativos, no mediciones: CPU media del monitor nativo menor
al 0.5 %, tráfico medio menor a 1 KB/s y sin escrituras rutinarias en SSD.
Hasta que exista ejecución nativa autorizada y se mida en consola, no se
afirma cumplimiento.
