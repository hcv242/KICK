#include <cstdio>
#include <cstring>
// KICK - DPF plugin wrapper
#include "DistrhoPlugin.hpp"
#include "extra/ScopedDenormalDisable.hpp"
#include "KickDSP.hpp"
#include "KickPresets.hpp"

START_NAMESPACE_DISTRHO

using namespace kick;

class KickPlugin : public Plugin
{
public:
    KickPlugin() : Plugin(kParamCount, kPresetCount, 1)   // 32 programs (preset slots), 1 state (the saved slots)
    {
        fEngine.setSampleRate(getSampleRate());
    }

protected:
    const char* getLabel() const override       { return "KICK"; }
    const char* getDescription() const override { return "Kick sampler: 9 embedded kicks + transients, amp/filter/pitch envelopes, multimode filter, tanh drive."; }
    const char* getMaker() const override       { return "KICK"; }
    const char* getLicense() const override     { return "ISC"; }
    uint32_t getVersion() const override        { return d_version(1, 0, 0); }

    void initAudioPort(bool input, uint32_t index, AudioPort& port) override
    {
        port.groupId = kPortGroupStereo;
        Plugin::initAudioPort(input, index, port);
    }

    void initParameter(uint32_t index, Parameter& p) override
    {
        const ParamInfo& info = kParamInfo[index];
        p.hints = kParameterIsAutomatable;
        if (info.integer) p.hints |= kParameterIsInteger;
        p.name = info.name;
        p.symbol = info.symbol;
        p.unit = info.unit;
        p.ranges.min = info.min;
        p.ranges.max = info.max;
        p.ranges.def = info.def;
        p.ranges.taper = info.taper;   // knob taper (see tools/patch_dpf.py)
        if (info.taper == 1.0f) p.hints |= kParameterIsLogarithmic;
        // bell freq / Q are fixed (300 Hz, Q 1) in the device: hide them from hosts too
        if (index == pBellFreq || index == pBellQ) p.hints |= kParameterIsHidden;

        auto setEnum = [&](int count, auto labelFn) {
            ParameterEnumerationValue* const v = new ParameterEnumerationValue[count];
            for (int i = 0; i < count; ++i) { v[i].value = float(i); v[i].label = labelFn(i); }
            p.enumValues.count = uint8_t(count);
            p.enumValues.restrictedMode = true;
            p.enumValues.values = v;
            p.hints |= kParameterIsInteger;
        };

        switch (index)
        {
        case pKick:        setEnum(kNumKicks, [](int i) { return String(kKicks[i].name); }); break;
        case pTrans:       setEnum(kNumTransients, [](int i) { return String(kTransients[i].name); }); break;
        case pTransRoute:
        case pDriveRoute:  setEnum(3, [](int i) { return String(kRouteNames[i]); }); break;
        case pFilterMode:  setEnum(kFiltModeCount, [](int i) { return String(kFilterModeNames[i]); }); break;
        case pFilterSlope: setEnum(2, [](int i) { return String(kSlopeNames[i]); }); break;
        case pDriveType:   setEnum(kDrvTypeCount, [](int i) { return String(kDriveTypeNames[i]); }); break;
        case pTriggerNote: // note names as Live shows them (60 = C3)
            setEnum(128, [](int i) {
                static const char* const n[12] = { "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B" };
                char buf[8]; std::snprintf(buf, sizeof(buf), "%s%d", n[i % 12], i / 12 - 2);
                return String(buf);
            });
            p.enumValues.restrictedMode = false;
            break;
        case pSavePreset:   // press to store the current sound in Save Slot (the host sees it spring back to off)
            p.hints |= kParameterIsBoolean | kParameterIsTrigger;
            break;
        case pPitchKeyTrack:
        case pKickPhase:
        case pTransPhase:
        case pOutPhase:
            p.hints |= kParameterIsBoolean;
            break;
        default: break;
        }
    }

    float getParameterValue(uint32_t index) const override { return fEngine.params[index]; }
    void setParameterValue(uint32_t index, float value) override
    {
        fEngine.params[index] = value;
        if (index == pSavePreset && value > 0.5f)
            fPresets.store(int(fEngine.params[pSaveSlot] + 0.5f) - 1, fEngine.params);
    }

    // ---- presets: 32 programs. MIDI program change 0..31 (mapped by the host to the program) recalls slot 1..32.
    void initProgramName(uint32_t index, String& name) override
    {
        char buf[16];
        std::snprintf(buf, sizeof(buf), "Slot %02u", unsigned(index + 1));
        name = buf;
    }

    void loadProgram(uint32_t index) override { fPresets.recall(int(index), fEngine.params); }

    // ---- state: the saved slots, so they are kept with the project
    void initState(uint32_t, State& state) override
    {
        state.key = "presets";
        state.defaultValue = "";
        state.label = "Saved preset slots";
        state.hints = kStateIsOnlyForDSP;
    }

    String getState(const char* key) const override
    {
        if (std::strcmp(key, "presets") != 0) return String();
        return String(fPresets.serialize().c_str());
    }

    void setState(const char* key, const char* value) override
    {
        if (std::strcmp(key, "presets") == 0) fPresets.deserialize(value);
    }

    void activate() override { fEngine.setSampleRate(getSampleRate()); }
    void sampleRateChanged(double sr) override { fEngine.setSampleRate(sr); }

    void run(const float**, float** outputs, uint32_t frames, const MidiEvent* midi, uint32_t midiCount) override
    {
        const ScopedDenormalDisable sdd;
        float* const L = outputs[0];
        float* const R = outputs[1];
        uint32_t pos = 0;

        for (uint32_t m = 0; m <= midiCount; ++m)
        {
            const uint32_t until = (m < midiCount) ? std::min(midi[m].frame, frames) : frames;
            if (until > pos) { fEngine.render(L + pos, until - pos); pos = until; }
            if (m == midiCount) break;

            const MidiEvent& ev = midi[m];
            if (ev.size < 1 || ev.size > MidiEvent::kDataSize) continue;
            const uint8_t status = ev.data[0] & 0xF0;
            if (status == 0x90 && ev.size >= 3 && ev.data[2] > 0)
                fEngine.noteOn(ev.data[1], ev.data[2]);
            else if (status == 0xB0 && ev.size >= 3 && (ev.data[1] == 120 || ev.data[1] == 123))
                fEngine.allNotesOff();
        }
        std::memcpy(R, L, sizeof(float) * frames);
    }

private:
    PresetBank fPresets;
    Engine fEngine;
    DISTRHO_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(KickPlugin)
};

Plugin* createPlugin() { return new KickPlugin(); }

END_NAMESPACE_DISTRHO
