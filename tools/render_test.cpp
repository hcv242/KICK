// Offline test: renders the engine with several settings into WAV files and prints stats.
// Build: g++ -O2 -std=c++17 tools/render_test.cpp -o render_test && ./render_test out_dir
#include "../plugins/KICK/KickDSP.hpp"
#include <cstdio>
#include <vector>
#include <string>
#include <utility>
using namespace kick;

static void writeWav(const std::string& path, const std::vector<float>& x, int sr)
{
    FILE* f = fopen(path.c_str(), "wb");
    if (!f) return;
    auto w32 = [&](uint32_t v){ fwrite(&v, 4, 1, f); };
    auto w16 = [&](uint16_t v){ fwrite(&v, 2, 1, f); };
    fwrite("RIFF", 1, 4, f); w32(uint32_t(36 + x.size() * 2)); fwrite("WAVEfmt ", 1, 8, f);
    w32(16); w16(1); w16(1); w32(sr); w32(sr * 2); w16(2); w16(16);
    fwrite("data", 1, 4, f); w32(uint32_t(x.size() * 2));
    for (float v : x) { int s = int(std::max(-1.f, std::min(1.f, v)) * 32767); w16(uint16_t(int16_t(s))); }
    fclose(f);
}

struct Test { std::string name; std::vector<std::pair<int, float>> p; std::vector<int> notes; bool cycleKicks; };

int main(int argc, char** argv)
{
    const std::string dir = argc > 1 ? argv[1] : ".";
    const int sr = 48000;
    const int step = sr / 2;   // one hit every 500 ms
    std::vector<Test> tests = {
        {"01_all_9_kicks", {}, {}, true},
        {"02_pitch_env_+24st", {{pPitchDepth, 24}, {pPDecay, 40}, {pPDecayCurve, 70}}, {}, false},
        {"03_amp_short_decay", {{pAmpDecay, 120}, {pAmpDecayCurve, -80}}, {}, false},
        {"04_lp24_env_sweep", {{pFilterMode, kFiltLP}, {pCutoff, 80}, {pResonance, 60}, {pFilterEnvAmt, 72}, {pFDecay, 150}}, {}, false},
        {"05_ladder_drive_post", {{pFilterMode, kFiltLadder}, {pCutoff, 300}, {pResonance, 70}, {pDrive, 18}, {pDriveRoute, kRoutePostFilter}}, {}, false},
        {"06_hp12", {{pFilterMode, kFiltHP}, {pFilterSlope, 0}, {pCutoff, 150}, {pResonance, 40}}, {}, false},
        {"07_bp24", {{pFilterMode, kFiltBP}, {pCutoff, 120}, {pResonance, 50}}, {}, false},
        {"08_comb_pos", {{pFilterMode, kFiltCombPos}, {pCutoff, 196}, {pResonance, 85}}, {}, false},
        {"09_formant_env", {{pFilterMode, kFiltFormant}, {pCutoff, 200}, {pResonance, 60}, {pFilterEnvAmt, 60}, {pFDecay, 300}}, {}, false},
        {"10_transient_mix_prefilter", {{pTransLevel, -3}, {pTrans, 2}}, {}, false},
        {"11_drive_preamp_36db", {{pDrive, 36}, {pDriveRoute, kRoutePreAmp}}, {}, false},
        {"12_keytrack_notes", {}, {31, 33, 35, 36, 38}, false},
        {"13_notch24", {{pFilterMode, kFiltNotch}, {pCutoff, 60}, {pResonance, 30}}, {}, false},
        {"14_comb_neg_24", {{pFilterMode, kFiltCombNeg}, {pCutoff, 98}, {pResonance, 90}}, {}, false},
        {"15_fast_retrigger", {}, {31, 31, 31, 31, 31, 31, 31, 31}, false},
    };

    int failures = 0;
    for (auto& t : tests)
    {
        Engine e;
        e.setSampleRate(sr);
        for (auto& kv : t.p) e.params[kv.first] = kv.second;
        std::vector<int> notes = t.notes;
        if (notes.empty()) notes.assign(t.cycleKicks ? kNumKicks : 4, kRootNote);
        const int hitStep = (t.name == "15_fast_retrigger") ? sr / 16 : step;
        std::vector<float> out(size_t(hitStep * notes.size() + sr), 0.0f);
        size_t pos = 0;
        for (size_t i = 0; i < notes.size(); ++i)
        {
            if (t.cycleKicks) e.params[pKick] = float(i);
            if (t.name == "10_transient_mix_prefilter") e.params[pTrans] = float(i % kNumTransients);
            e.noteOn(notes[i], 110);
            const size_t end = (i + 1 < notes.size()) ? pos + hitStep : out.size();
            for (size_t p = pos; p < end; p += 64)
                e.render(&out[p], uint32_t(std::min<size_t>(64, end - p)));
            pos = end;
        }
        float peak = 0; bool bad = false; double maxJump = 0;
        for (size_t i = 0; i < out.size(); ++i)
        {
            if (!std::isfinite(out[i])) bad = true;
            peak = std::max(peak, std::fabs(out[i]));
            if (i) maxJump = std::max(maxJump, double(std::fabs(out[i] - out[i - 1])));
        }
        if (bad || peak > 4.0f) ++failures;
        printf("%-30s peak %6.3f (%+5.1f dB)  max step %.3f  %s\n", t.name.c_str(), peak,
               20 * std::log10(std::max(peak, 1e-9f)), maxJump, bad ? "NaN!" : "");
        writeWav(dir + "/" + t.name + ".wav", out, sr);
    }
    printf(failures ? "FAILURES: %d\n" : "all ok\n", failures);
    return failures;
}
