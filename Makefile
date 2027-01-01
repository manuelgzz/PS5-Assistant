CC ?= cc
CFLAGS ?= -std=c11 -O2 -Wall -Wextra -Werror -pedantic
.PHONY: all test clean
all: build/ps5-assistant-host.elf build/ps5-assistant-mqtt-smoke-linux.elf
build:
	mkdir -p build
build/ps5-assistant-host.elf: native/main.c native/telemetry.c native/telemetry.h | build
	$(CC) $(CFLAGS) -Inative native/main.c native/telemetry.c -o $@
build/ps5-assistant-mqtt-smoke-linux.elf: native/mqtt_smoke.c | build
	$(CC) $(CFLAGS) native/mqtt_smoke.c -o $@
build/test-native: tests/test_native.c native/telemetry.c native/telemetry.h | build
	$(CC) $(CFLAGS) -Inative tests/test_native.c native/telemetry.c -o $@
test: all build/test-native
	./build/test-native
	python3 -m unittest discover -s tests -v
clean:
	rm -rf build
