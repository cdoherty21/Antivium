# Host build of the firmware core (Linux/macOS, any C11 compiler).
CC ?= cc
CFLAGS ?= -O2 -std=c11 -Wall -Wextra -Wno-unused-parameter
CORE = ../core/farm.c ../core/appliance.c ../core/render.c ../core/save.c ../core/device.c

all: antivium-host simdump

antivium-host: main_host.c $(CORE) ../core/*.h
	$(CC) $(CFLAGS) -o $@ main_host.c $(CORE) -lm

simdump: simdump.c ../core/farm.c ../core/appliance.c ../core/*.h
	$(CC) $(CFLAGS) -o $@ simdump.c ../core/farm.c ../core/appliance.c -lm

clips-bin: clips.c $(CORE) ../core/*.h
	$(CC) $(CFLAGS) -o $@ clips.c $(CORE) -lm

# Reference clips: 5 s at midday on days 1, 5, 15 and 30, as media/antivium-day-NN.mp4 (needs ffmpeg; use -j4).
CLIPS = ../../media/antivium-day-01.mp4 ../../media/antivium-day-05.mp4 ../../media/antivium-day-15.mp4 ../../media/antivium-day-30.mp4
clips: $(CLIPS)
../../media/antivium-day-%.mp4: clips-bin
	./clips-bin 7 $$(echo $* | sed 's/^0//') | ffmpeg -loglevel error -y -f rawvideo -pix_fmt rgb24 -s 1024x600 -r 30 -i - -c:v libx264 -pix_fmt yuv420p -crf 18 -movflags +faststart $@

test: antivium-host
	./antivium-host test

clean:
	rm -f antivium-host simdump clips-bin *.ppm

.PHONY: all test clips clean
