# Builds for QNX 8.0 on 64-bit ARM (aarch64le) with qcc, the QNX compiler driver.
# qMora runs this inside its Linux build container, where the QNX SDP lives.
CC      = qcc -Vgcc_ntoaarch64le
CFLAGS  = -Wall -O2 -g
LDLIBS  = -lm -lsocket
BUILD   = build/aarch64le
HEADERS = $(wildcard src/*.h)

PROGRAMS = $(BUILD)/winky $(BUILD)/lampd $(BUILD)/intentd

all: $(PROGRAMS) assets

$(BUILD)/%: src/%.c $(HEADERS) | $(BUILD)
	$(CC) $(CFLAGS) -o $@ $< $(LDLIBS)

# winky serves these from the folder it runs in. The dashboard may not exist yet: a placeholder
# keeps the copy to the target working. Phony so a newer web/ or data/ file is always taken.
assets: | $(BUILD)
	cp data/route.json data/route.txt $(BUILD)/
	if [ -f web/dashboard.html ]; then cp web/dashboard.html $(BUILD)/; \
	else echo '<!doctype html><p>Winky: web/dashboard.html is not built yet. Try <a href="/state">/state</a>.</p>' > $(BUILD)/dashboard.html; fi

$(BUILD):
	mkdir -p $@

clean:
	rm -rf build

.PHONY: all assets clean
