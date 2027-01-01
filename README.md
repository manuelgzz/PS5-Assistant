# PS5 Assistant

Monitorización MQTT de una PlayStation 5 para Home Assistant, inspirada en la
telemetría ya expuesta por [ProsperoMgr](https://github.com/notmaj0r/ProsperoMgr).
Proyecto independiente, no oficial, exclusivamente de lectura.

**Estado: 0.1.0-dev.** Hay un puente de telemetría externo (Python) y un núcleo
C portable de temporización con pruebas. El ELF del núcleo es un ejecutable de
pruebas para Linux, **no** un payload ejecutable en PS5. No se han probado el
broker MQTT real ni la consola. No sustituye ProsperoMgr.

## Arquitectura inicial

    PS5 / ProsperoMgr -> GET (solo tres recursos de telemetría)
                       -> puente PS5 Assistant (Linux)
                       -> MQTT local -> Home Assistant

El puente sirve para validar el contrato de sensores, disponibilidad y carga
de consultas antes de integrar cualquier proveedor nativo de telemetría con
interfaces de lectura autorizadas. El núcleo C, separado del host, ya define la
cadencia de los tres grupos sin ciclos de espera activa ni consultas de sistema.

### Información validada en el código de ProsperoMgr

| Grupo | Datos expuestos | Intervalo inicial |
|---|---|---|
| Sistema | Modelo, firmware, SDK, RAM total/libre/usada, número de volúmenes, capacidad libre/total del volumen seleccionado | 30 s |
| Térmico | Temperatura CPU, SoC, M.2; solo si válida | 30 s |
| Hardware | Carga CPU y frecuencias GPU, memoria y fabric; solo si presentes | 60 s |

El estado API accesible es un indicador de conectividad, **no** un sensor
fiable de encendido de la consola. Si el servicio deja de responder, los
sensores de ese grupo quedan no disponibles y no se inventa un valor cero.
La disponibilidad del puente MQTT es independiente.

No se exponen información de perfiles, identificadores personales ni nombres
de usuario. No se implementan comandos de control remoto ni acceso a memoria
privilegiada, juego activo, registros o manipulación de la consola.

## Ejecutar el puente externo (Linux o Raspberry Pi)

1. Habilitar/confirmar la API de lectura que ya utiliza el usuario en ProsperoMgr.
2. Preparar el entorno Python:

       python3 -m venv .venv
       . .venv/bin/activate
       python -m pip install -r requirements.txt
       cp .env.example .env

3. Editar .env con la URL e IP del broker propios. No publicar ese archivo.
   Configurar TLS si el broker lo admite. MQTT sin TLS no cifra credenciales.
   Para almacenamiento, indicar una ruta exacta de volumen, de lo contrario
   los sensores de capacidad permanecen no disponibles.
4. Iniciar desde el directorio del proyecto:

       set -a
       . ./.env
       set +a
       python -m bridge.assistant

Con Home Assistant y la integración MQTT Discovery habilitada, deberá aparecer
el dispositivo PS5 Assistant. No utiliza un puerto de escucha en el equipo
donde corre el puente. Para terminar, Ctrl+C.

Los estados y configuración Discovery se publican con QoS 1 y retain; la
disponibilidad del puente utiliza Last Will. Las lecturas solo se publican
cuando cambian. Al reconectar se invalida primero la disponibilidad anterior
y se repueblan estados válidos.

## Núcleo nativo experimental (solo host)

    make
    ./build/ps5-assistant-host.elf

El resultado es un ejecutable ELF del host Linux. Simula el plan de consultas
y marca todas las lecturas no disponibles. No hay acceso a hardware de PS5.
**No se debe cargar en la consola.**

## Prueba mínima MQTT compilada (Linux x86-64)

El ejecutable de prueba verifica una conexión MQTT 3.1.1 y una publicación
QoS 1 confirmada por el broker. Es independiente de ProsperoMgr y termina
después de recibir el PUBACK; no escribe en disco ni se suscribe a comandos.

    make
    export PS5A_MQTT_HOST=IP_DEL_BROKER
    export PS5A_MQTT_PORT=1883
    export PS5A_DEVICE_ID=host_test
    ./build/ps5-assistant-mqtt-smoke-linux.elf

Usar solo con el broker propio en una red de confianza. Las variables
PS5A_MQTT_USER y PS5A_MQTT_PASSWORD son opcionales; esta prueba no soporta
TLS, por lo que, si se requiere cifrado, usar el puente Python. El tópico
de prueba es ps5_assistant/host_test/smoke_test, sin retain. Este ejecutable
**no es un binario PS5**: permite aislar la comunicación MQTT antes de
cualquier prueba nativa. Los tests usan un broker simulado de loopback,
no una PS5 ni el broker real.

## Validación local

    make test

Prueba la cadencia del núcleo en C, el contrato de datos, validaciones,
filtrado de datos privados, MQTT Discovery, publicaciones por cambios y
disponibilidad, y la política HTTP de solo lectura mediante un servidor local
simulado. El cliente MQTT real necesita Paho y un broker local para la prueba
de integración final. Ver [plan de trabajo](docs/ROADMAP.md).

## Referencia upstream

Se revisaron las interfaces HTTP y los modelos de datos de ProsperoMgr, sin
copiar su implementación. El código de ProsperoMgr está bajo GPLv3; cualquier
reutilización futura de código deberá cumplir su licencia. No se incluyen
componentes del proyecto original.
