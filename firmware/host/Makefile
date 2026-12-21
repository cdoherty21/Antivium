# Host build of the firmware core (Linux/macOS, any C11 compiler).
CC ?= cc
CFLAGS ?= -O2 -std=c11 -Wall -Wextra -Wno-unused-parameter
CORE = ../core/farm.c ../core/appliance.c ../core/render.c ../core/save.c ../core/device.c

all: antivium-host simdump

antivium-host: main_host.c $(CORE) ../core/*.h
	$(CC) $(CFLAGS) -o $@ main_host.c $(CORE) -lm

simdump: simdump.c ../core/farm.c ../core/appliance.c ../core/*.h
	$(CC) $(CFLAGS) -o $@ simdump.c ../core/farm.c ../core/appliance.c -lm

test: antivium-host
	./antivium-host test

clean:
	rm -f antivium-host simdump *.ppm

.PHONY: all test clean
