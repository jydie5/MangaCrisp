// In-process, on-device Speech bridge. C status: 0 idle, 1 starting,
// 2 listening, 3 next (one-shot), 4 previous (one-shot), 5 error (one-shot).
import AVFoundation
import Foundation
import Speech

private enum VoiceStatus: Int32 { case idle = 0, starting = 1, listening = 2, next = 3, previous = 4, error = 5 }

private final class ReaderVoice: NSObject {
    static let shared = ReaderVoice()
    private var heardThrough: TimeInterval = -1
    // State is confined to DispatchQueue.main. Speech callbacks always hop
    // there before touching state, so cancellation cannot deadlock a lock.
    private var status: VoiceStatus = .idle
    private var generation = 0
    private var recognizer: SFSpeechRecognizer?
    private var request: SFSpeechAudioBufferRecognitionRequest?
    private var task: SFSpeechRecognitionTask?
    private var engine: AVAudioEngine?
    private var nextPhrases: Set<String> = []
    private var previousPhrases: Set<String> = []

    func start(_ localePointer: UnsafePointer<CChar>?, _ nextPointer: UnsafePointer<CChar>?, _ previousPointer: UnsafePointer<CChar>?) -> Int32 { onMain { [self] in
        let locale = string(localePointer, fallback: "ja-JP")
        stopSession(); generation += 1
        let token = generation
        nextPhrases = phrases(string(nextPointer, fallback: "次へ,next"))
        previousPhrases = phrases(string(previousPointer, fallback: "戻る,back"))
        heardThrough = -1
        status = .starting
        // This is the only entry point that asks privacy permissions.
        SFSpeechRecognizer.requestAuthorization { [weak self] authorization in
            DispatchQueue.main.async { self?.authorized(authorization, locale: locale, token: token) }
        }
        return VoiceStatus.starting.rawValue
    }}

    func stop() { onMain { [self] in generation += 1; stopSession(); status = .idle } }

    func poll() -> Int32 { onMain { [self] in
        let result = status
        if result == .next || result == .previous { status = engine == nil ? .idle : .listening }
        else if result == .error { status = .idle }
        return result.rawValue
    }}

    private func authorized(_ authorization: SFSpeechRecognizerAuthorizationStatus, locale: String, token: Int) {
        guard token == generation, authorization == .authorized else { fail(token); return }
        switch AVCaptureDevice.authorizationStatus(for: .audio) {
        case .authorized: begin(locale, token)
        case .notDetermined:
            AVCaptureDevice.requestAccess(for: .audio) { [weak self] granted in
                DispatchQueue.main.async { granted ? self?.begin(locale, token) : self?.fail(token) }
            }
        case .denied, .restricted: fail(token)
        @unknown default: fail(token)
        }
    }

    private func begin(_ locale: String, _ token: Int) {
        guard token == generation,
              let recognizer = SFSpeechRecognizer(locale: Locale(identifier: locale)),
              recognizer.isAvailable, recognizer.supportsOnDeviceRecognition else { fail(token); return }
        let request = SFSpeechAudioBufferRecognitionRequest()
        request.requiresOnDeviceRecognition = true
        request.shouldReportPartialResults = true
        request.contextualStrings = Array(nextPhrases.union(previousPhrases).prefix(16))
        let engine = AVAudioEngine(), input = engine.inputNode, format = input.outputFormat(forBus: 0)
        guard format.sampleRate > 0, format.channelCount > 0 else { fail(token); return }
        input.installTap(onBus: 0, bufferSize: 1_024, format: format) { [weak request] buffer, _ in request?.append(buffer) }
        do { engine.prepare(); try engine.start() }
        catch { input.removeTap(onBus: 0); fail(token); return }
        guard token == generation else { input.removeTap(onBus: 0); engine.stop(); return }
        self.recognizer = recognizer; self.request = request; self.engine = engine; status = .listening
        task = recognizer.recognitionTask(with: request) { [weak self] result, error in
            DispatchQueue.main.async {
                guard let self, token == self.generation else { return }
                if let result {
                    self.recognized(result.bestTranscription.segments, token)
                    if result.isFinal { self.finished(token) }
                } else if error != nil { self.fail(token) }
            }
        }
    }

    private func recognized(_ segments: [SFTranscriptionSegment], _ token: Int) {
        // Speech sends a cumulative transcript. Never replay the first
        // command when a later utterance extends or revises that transcript.
        guard token == generation, status == .listening,
              let last = segments.last, last.timestamp >= heardThrough else { return }
        var phrase = ""
        for segment in segments.suffix(6).reversed() where segment.timestamp >= heardThrough {
            phrase = normalize(segment.substring) + phrase
            let forward = nextPhrases.contains(phrase)
            let previous = previousPhrases.contains(phrase)
            if forward && previous { return }
            if forward || previous {
                heardThrough = last.timestamp + max(0.6, last.duration)
                status = forward ? .next : .previous
                return
            }
        }
    }

    private func finished(_ token: Int) {
        guard token == generation else { return }
        generation += 1 // Ignore the cancellation callback produced below.
        stopSession()
        if status == .listening { status = .idle }
    }

    private func fail(_ token: Int) {
        guard token == generation else { return }
        generation += 1
        stopSession()
        // An event already delivered to Qt must survive a late task error.
        if status != .next && status != .previous { status = .error }
    }

    private func stopSession() {
        request?.endAudio(); task?.cancel()
        if let engine { engine.inputNode.removeTap(onBus: 0); engine.stop(); engine.reset() }
        task = nil; request = nil; engine = nil; recognizer = nil
    }

    private func string(_ pointer: UnsafePointer<CChar>?, fallback: String) -> String {
        guard let pointer, let text = String(validatingUTF8: pointer), !text.isEmpty else { return fallback }
        return text
    }
    private func phrases(_ text: String) -> Set<String> { Set(text.split(separator: ",").map { normalize(String($0)) }.filter { !$0.isEmpty }) }
    private func normalize(_ text: String) -> String {
        text.folding(options: [.caseInsensitive, .widthInsensitive], locale: .current)
            .filter { !$0.isWhitespace && !$0.isPunctuation }
    }

    private func onMain<T>(_ body: @escaping () -> T) -> T { Thread.isMainThread ? body() : DispatchQueue.main.sync(execute: body) }
}

@_cdecl("mc_voice_start") public func mc_voice_start(_ locale: UnsafePointer<CChar>?, _ next: UnsafePointer<CChar>?, _ previous: UnsafePointer<CChar>?) -> Int32 { ReaderVoice.shared.start(locale, next, previous) }
@_cdecl("mc_voice_stop") public func mc_voice_stop() { ReaderVoice.shared.stop() }
@_cdecl("mc_voice_poll") public func mc_voice_poll() -> Int32 { ReaderVoice.shared.poll() }
