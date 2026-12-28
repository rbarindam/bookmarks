import Foundation
import LocalAuthentication

struct AuthResult: Codable {
    let ok: Bool
    let authenticated: Bool
    let method: String?
    let cancelled: Bool?
    let error: String?
}

func emit(_ result: AuthResult) {
    let encoder = JSONEncoder()
    if let data = try? encoder.encode(result), let text = String(data: data, encoding: .utf8) {
        print(text)
    } else {
        print("{\"ok\":false,\"authenticated\":false,\"error\":\"Encoding failed\"}")
    }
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
