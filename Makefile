#!/usr/bin/make -f
# Kick9 top-level Makefile
all: dpf/Makefile.plugins.mk plugins/Kick9/EmbeddedSamples.hpp
	$(MAKE) -C plugins/Kick9

plugins/Kick9/EmbeddedSamples.hpp: $(wildcard samples/*.wav) tools/wav2header.py
	python3 tools/wav2header.py samples $@

dpf/Makefile.plugins.mk:
	git clone --depth 1 --recursive https://github.com/DISTRHO/DPF.git dpf
	python3 tools/patch_dpf.py dpf

test:
	mkdir -p build/renders
	$(CXX) -O2 -std=c++17 tools/render_test.cpp -o build/render_test
	./build/render_test build/renders

clean:
	$(MAKE) -C plugins/Kick9 clean
	rm -rf bin build

.PHONY: all test clean
