import Foundation
import AppKit
import LocalAuthentication

struct AuthResult: Codable {
    let ok: Bool
    let authenticated: Bool
    let method: String?
    let cancelled: Bool?
    let error: String?
}

struct LockEvent: Codable {
    let event: String
    let source: String?
    let locked: Bool?
}

func emit<T: Encodable>(_ value: T) {
    let encoder = JSONEncoder()
    if let data = try? encoder.encode(value), let text = String(data: data, encoding: .utf8) {
        print(text)
        fflush(stdout)
    }
}

func isScreenCurrentlyLocked() -> Bool {
    guard let dict = CGSessionCopyCurrentDictionary() as? [String: Any] else {
        return false
    }
    return (dict["CGSSessionScreenIsLocked"] as? Bool) == true
}

func runWatchLock() -> Never {
    // Emit initial status so the parent knows the watcher is live.
    emit(LockEvent(event: "ready", source: "startup", locked: isScreenCurrentlyLocked()))

    let emitLocked: (String) -> Void = { source in
        emit(LockEvent(event: "locked", source: source, locked: true))
    }
    let emitUnlocked: (String) -> Void = { source in
        emit(LockEvent(event: "unlocked", source: source, locked: false))
    }

    let dnc = DistributedNotificationCenter.default()
    let wnc = NSWorkspace.shared.notificationCenter

    var tokens: [NSObjectProtocol] = []
    tokens.append(
        dnc.addObserver(
            forName: NSNotification.Name("com.apple.screenIsLocked"),
            object: nil,
            queue: .main
        ) { _ in
            emitLocked("screen_locked")
        }
    )
    tokens.append(
        dnc.addObserver(
            forName: NSNotification.Name("com.apple.screenIsUnlocked"),
            object: nil,
            queue: .main
        ) { _ in
            emitUnlocked("screen_unlocked")
        }
    )
    tokens.append(
        wnc.addObserver(
            forName: NSWorkspace.sessionDidResignActiveNotification,
            object: nil,
            queue: .main
        ) { _ in
            emitLocked("session_resigned")
        }
    )
    tokens.append(
        wnc.addObserver(
            forName: NSWorkspace.willSleepNotification,
            object: nil,
            queue: .main
        ) { _ in
            emitLocked("system_sleep")
        }
    )

    // Exit cleanly when the parent process closes stdin or terminates.
    let stdinSource = DispatchSource.makeReadSource(fileDescriptor: STDIN_FILENO, queue: .main)
    var readBuf = [UInt8](repeating: 0, count: 64)
    stdinSource.setEventHandler {
        let n = read(STDIN_FILENO, &readBuf, readBuf.count)
        if n <= 0 {
            for t in tokens {
                dnc.removeObserver(t)
                wnc.removeObserver(t)
            }
            exit(0)
        }
    }
    stdinSource.setCancelHandler {
        exit(0)
    }
    stdinSource.resume()

    signal(SIGTERM) { _ in exit(0) }
    signal(SIGINT) { _ in exit(0) }

    RunLoop.main.run()
    exit(0)
}

func biometryLabel(_ type: LABiometryType) -> String {
    switch type {
    case .touchID:
        return "touch_id"
    case .faceID:
        return "face_id"
    case .opticID:
        return "optic_id"
    default:
        return "device_owner"
    }
}

let args = CommandLine.arguments
if args.count > 1 && args[1] == "--watch-lock" {
    runWatchLock()
}

let reason = args.count > 1 && !args[1].trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
    ? args[1]
    : "Authenticate to show private bookmarks."

let context = LAContext()
context.localizedFallbackTitle = "Use Password"

var canEvalError: NSError?
guard context.canEvaluatePolicy(.deviceOwnerAuthentication, error: &canEvalError) else {
    let msg = canEvalError?.localizedDescription ?? "Device authentication is not available."
    emit(AuthResult(ok: false, authenticated: false, method: nil, cancelled: false, error: msg))
    exit(1)
}

let method = biometryLabel(context.biometryType)
var done = false
var finalResult = AuthResult(ok: false, authenticated: false, method: nil, cancelled: false, error: "Authentication did not complete.")

context.evaluatePolicy(.deviceOwnerAuthentication, localizedReason: reason) { success, evalError in
    if success {
        finalResult = AuthResult(ok: true, authenticated: true, method: method, cancelled: nil, error: nil)
    } else {
        let nsErr = evalError as NSError?
        let code = nsErr.map { LAError.Code(rawValue: $0.code) } ?? nil
        let isCancel = code == .userCancel || code == .systemCancel || code == .appCancel
        let msg = isCancel
            ? "Authentication cancelled."
            : (nsErr?.localizedDescription ?? "Authentication failed.")
        finalResult = AuthResult(ok: false, authenticated: false, method: method, cancelled: isCancel, error: msg)
    }
    done = true
}

let deadline = Date().addingTimeInterval(120)
while !done && Date() < deadline {
    RunLoop.current.run(mode: .default, before: Date().addingTimeInterval(0.05))
}

emit(finalResult)
exit(finalResult.authenticated ? 0 : 1)
