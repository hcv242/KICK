#!/usr/bin/make -f
NAME = Kick9
FILES_DSP = Kick9Plugin.cpp
DPF_PATH ?= ../../dpf
DPF_TARGET_DIR = ../../bin
DPF_BUILD_DIR = ../../build/Kick9
include $(DPF_PATH)/Makefile.plugins.mk
BUILD_CXX_FLAGS += -std=gnu++17
TARGETS += vst3 vst2 clap lv2_dsp
all: $(TARGETS)
