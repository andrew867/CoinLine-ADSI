// Ordinary voice qualification through PJSUA2, with synthetic PCM only.
#include <pjsua2.hpp>
#include <nlohmann/json.hpp>
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <mutex>
#include <stdexcept>

using Clock = std::chrono::steady_clock;
using Json = nlohmann::json;
constexpr double pi = 3.14159265358979323846;

class Audio : public pj::AudioMediaPort {
public:
    std::mutex mutex;
    unsigned long received = 0, nonzero = 0, toneFrames = 0, sent = 0;

    void onFrameRequested(pj::MediaFrame &frame) override {
        frame.type = PJMEDIA_FRAME_TYPE_AUDIO;
        frame.buf.resize(frame.size);
        for (unsigned i = 0; i + 1 < frame.size; i += 2, ++sent) {
            // First second sends an actual in-band digit 5; the rest is 660 Hz.
            double value = sent < 8000
                ? 4000 * (std::sin(2 * pi * 770 * sent / 8000) + std::sin(2 * pi * 1336 * sent / 8000))
                : 6000 * std::sin(2 * pi * 660 * sent / 8000);
            auto sample = static_cast<int16_t>(std::lround(value));
            frame.buf[i] = sample & 255;
            frame.buf[i + 1] = (static_cast<uint16_t>(sample) >> 8) & 255;
        }
    }

    void onFrameReceived(pj::MediaFrame &frame) override {
        if (frame.type != PJMEDIA_FRAME_TYPE_AUDIO) return;
        double power = 0, real = 0, imag = 0;
        unsigned nz = 0, samples = static_cast<unsigned>(frame.buf.size() / 2);
        for (unsigned i = 0; i < samples; ++i) {
            auto sample = static_cast<int16_t>(frame.buf[2*i] | (frame.buf[2*i+1] << 8));
            power += static_cast<double>(sample) * sample;
            real += sample * std::cos(2 * pi * 440 * i / 8000);
            imag += sample * std::sin(2 * pi * 440 * i / 8000);
            nz += sample != 0;
        }
        std::lock_guard<std::mutex> guard(mutex);
        received += samples;
        nonzero += nz;
        // A pure matching sinusoid accounts for approximately half N*power.
        if (samples && power / samples > 1000000 && (real*real + imag*imag) / (samples * power) > .4)
            ++toneFrames;
    }

    Json snapshot() {
        std::lock_guard<std::mutex> guard(mutex);
        return {{"received_samples", received}, {"nonzero_samples", nonzero}, {"tone_440_frames", toneFrames}};
    }
};

class Call : public pj::Call {
public:
    Audio &audio;
    bool confirmed = false, disconnected = false, mediaConnected = false;
    unsigned status = 0;
    Clock::time_point answered;
    Json stream;
    std::string error;
    explicit Call(pj::Account &account, Audio &port) : pj::Call(account), audio(port) {}

    void onCallState(pj::OnCallStateParam &) override {
        auto info = getInfo();
        status = info.lastStatusCode;
        if (info.state == PJSIP_INV_STATE_CONFIRMED && !confirmed) {
            confirmed = true;
            answered = Clock::now();
        }
        if (info.state == PJSIP_INV_STATE_DISCONNECTED) disconnected = true;
    }

    void onCallMediaState(pj::OnCallMediaStateParam &) override {
        try {
            auto info = getInfo();
            for (auto &item : info.media) {
                if (item.type != PJMEDIA_TYPE_AUDIO || item.status != PJSUA_CALL_MEDIA_ACTIVE || mediaConnected) continue;
                auto medium = getAudioMedia(item.index);
                auto details = getStreamInfo(item.index);
                stream = {{"codec", details.codecName}, {"rate", details.codecClockRate},
                          {"tx_payload", details.txPt}, {"rx_payload", details.rxPt},
                          {"remote_rtp", details.remoteRtpAddress}};
                medium.startTransmit(audio);
                audio.startTransmit(medium);
                mediaConnected = true;
            }
        } catch (const pj::Error &failure) { error = failure.info(); }
    }
};

int main(int argc, char **argv) {
    Json result = {{"complete", false}, {"probe", "PJSUA2 ordinary voice"}};
    try {
        if (argc != 4) throw std::runtime_error("Usage: voice-probe host extension caller|reject|watchdog");
        std::string host = argv[1], extension = argv[2], mode = argv[3];
        if (mode != "caller" && mode != "reject" && mode != "watchdog") throw std::runtime_error("Unknown mode");
        const char *secret = std::getenv("ADSI_SIP_PASSWORD");
        if (!secret || !*secret) throw std::runtime_error("Missing SIP credential environment");
        pj::Endpoint endpoint;
        endpoint.libCreate();
        pj::EpConfig options;
        options.uaConfig.threadCnt = 0;
        options.logConfig.level = 0;
        options.logConfig.consoleLevel = 0;
        options.medConfig.clockRate = 8000;
        options.medConfig.sndClockRate = 8000;
        options.medConfig.noVad = true;
        endpoint.libInit(options);
        pj::TransportConfig transport;
        transport.port = 0;
        endpoint.transportCreate(PJSIP_TRANSPORT_UDP, transport);
        endpoint.libStart();
        endpoint.audDevManager().setNullDev();
        for (auto &codec : endpoint.codecEnum2())
            endpoint.codecSetPriority(codec.codecId, codec.codecId == "PCMU/8000/1" ? 255 : 0);
        {
            Audio audio;
            pj::MediaFormatAudio format;
            format.init(PJMEDIA_FORMAT_PCM, 8000, 1, 20000, 16);
            audio.createPort("synthetic-voice", format);
            pj::AccountConfig config;
            config.idUri = "sip:lab@" + host;
            config.mediaConfig.transportConfig.port = 0;
            config.sipConfig.authCreds.emplace_back("digest", "*", "lab", 0, secret);
            pj::Account account;
            account.create(config);
            Call call(account, audio);
            pj::CallOpParam operation(true);
            operation.opt.videoCount = 0;
            auto started = Clock::now();
            call.makeCall("sip:" + extension + "@" + host, operation);
            bool hungup = false;
            auto deadline = started + std::chrono::seconds(mode == "watchdog" ? 75 : 12);
            while (!call.disconnected && Clock::now() < deadline) {
                endpoint.libHandleEvents(20);
                if (call.confirmed && mode == "caller" && !hungup &&
                    Clock::now() - call.answered >= std::chrono::seconds(3)) {
                    call.hangup(operation);
                    hungup = true;
                }
            }
            result.update({{"confirmed", call.confirmed}, {"disconnected", call.disconnected},
                           {"last_status", call.status}, {"caller_hangup", hungup}, {"stream", call.stream},
                           {"elapsed_seconds", std::chrono::duration<double>(Clock::now() - started).count()},
                           {"audio", audio.snapshot()}, {"media_error", call.error}, {"mode", mode}});
            if (!call.disconnected) {
                call.hangup(operation);
                for (int i = 0; i < 100 && !call.disconnected; ++i) endpoint.libHandleEvents(20);
                throw std::runtime_error("Call did not clear within the probe bound");
            }
            if (!call.error.empty()) throw std::runtime_error("Audio media attachment failed");
            if (mode == "reject") {
                if (call.confirmed || call.status < 400 || audio.received)
                    throw std::runtime_error("Negative call was not rejected before media");
            } else {
                auto observed = audio.snapshot();
                if (!call.confirmed || !call.mediaConnected || call.stream["codec"] != "PCMU" ||
                    call.stream["rate"] != 8000 || call.stream["tx_payload"] != 0 ||
                    observed["tone_440_frames"].get<unsigned>() < 10)
                    throw std::runtime_error("Answered PCMU/440 Hz voice was not observed");
                if (mode == "watchdog" && (Clock::now() - call.answered < std::chrono::seconds(60) || hungup))
                    throw std::runtime_error("Unexpected early watchdog release");
            }
            result["complete"] = true;
        }
        endpoint.libDestroy();
    } catch (const pj::Error &error) { result["error"] = error.info(); }
      catch (const std::exception &error) { result["error"] = error.what(); }
    std::cout << result.dump() << std::endl;
    return result["complete"] == true ? 0 : 1;
}
