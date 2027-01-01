# PS5 Assistant — instrucciones del proyecto

- Mantener la arquitectura de telemetría solo lectura.
- No modificar ProsperoMgr ni otros repositorios.
- El puente es externo, el ELF actual es exclusivamente de host.
- No copiar código de upstream sin revisar licencia y atribución.
- No incluir credenciales, IP privadas del usuario ni archivos .env en commits.
- No implementar comandos de modificación ni acceso privilegiado.
- Preservar disponibilidad diferenciada entre puente, API y campos.
- Antes de cambiar contratos, actualizar fixtures y ejecutar make test.
- No afirmar compatibilidad con PS5 o impacto en FPS sin medidas reales.
