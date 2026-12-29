import AppKit
import CoreLocation
import Foundation
import MapKit

// Usage:
//   bookmarks-map snapshot <lat> <lon> <out_png> [title] [span_meters]
//   bookmarks-map lookup <lat> <lon> [query]

func emitJSON(_ obj: [String: Any]) {
    if let data = try? JSONSerialization.data(withJSONObject: obj, options: []),
       let text = String(data: data, encoding: .utf8) {
        print(text)
    } else {
        print("{\"ok\":false,\"error\":\"JSON encoding failed\"}")
    }
}

func categoryLabel(_ cat: MKPointOfInterestCategory?) -> String {
    guard let raw = cat?.rawValue else { return "" }
    let prefix = "MKPOICategory"
    let stripped = raw.hasPrefix(prefix) ? String(raw.dropFirst(prefix.count)) : raw
    // Split CamelCase into words (e.g. "FoodMarket" -> "Food market", "Cafe" -> "Cafe")
    var out = ""
    let chars = Array(stripped)
    for i in 0..<chars.count {
        let ch = chars[i]
        if i > 0 && ch.isUppercase {
            let prev = chars[i - 1]
            let nextIsLower = (i + 1 < chars.count) && chars[i + 1].isLowercase
            if prev.isLowercase || nextIsLower {
                out.append(" ")
            }
        }
        out.append(ch)
    }
    let clean = out.trimmingCharacters(in: .whitespacesAndNewlines)
    if clean.isEmpty { return "" }
    if clean == "ATM" || clean == "EV Charger" { return clean }
    return clean.prefix(1).uppercased() + clean.dropFirst().lowercased()
}

func formattedAddress(_ pm: MKPlacemark) -> String {
    var parts: [String] = []
    if let sub = pm.subThoroughfare, let thor = pm.thoroughfare {
        parts.append("\(sub) \(thor)")
    } else if let thor = pm.thoroughfare {
        parts.append(thor)
    }
    if let subLoc = pm.subLocality, !parts.contains(subLoc) {
        parts.append(subLoc)
    }
    if let loc = pm.locality {
        parts.append(loc)
    }
    if let area = pm.administrativeArea, area != pm.locality {
        parts.append(area)
    }
    if let postal = pm.postalCode {
        parts.append(postal)
    }
    if let country = pm.country {
        parts.append(country)
    }
    return parts.joined(separator: ", ")
}

func drawPinMarker(at point: CGPoint, in size: CGSize, title: String) {
    guard let ctx = NSGraphicsContext.current?.cgContext else { return }
    let x = point.x
    let y = point.y // NSImage coordinates: origin at bottom-left, tip sits at (x, y)

    ctx.saveGState()

    // Subtle translucent halo ring at the exact coordinate
    let haloRadius: CGFloat = 24
    let haloRect = CGRect(x: x - haloRadius, y: y - haloRadius * 0.45, width: haloRadius * 2, height: haloRadius * 0.9)
    ctx.setFillColor(NSColor(calibratedRed: 0.88, green: 0.11, blue: 0.28, alpha: 0.18).cgColor)
    ctx.fillEllipse(in: haloRect)
    ctx.setStrokeColor(NSColor(calibratedRed: 0.88, green: 0.11, blue: 0.28, alpha: 0.35).cgColor)
    ctx.setLineWidth(1.5)
    ctx.strokeEllipse(in: haloRect)

    // Pin dimensions (classic map teardrop pointing right down to (x, y))
    let pinHeight: CGFloat = 58
    let headRadius: CGFloat = 21
    let headCenter = CGPoint(x: x, y: y + pinHeight - headRadius)

    let path = CGMutablePath()
    path.move(to: CGPoint(x: x, y: y))
    path.addCurve(
        to: CGPoint(x: headCenter.x - headRadius, y: headCenter.y),
        control1: CGPoint(x: x - 4, y: y + 18),
        control2: CGPoint(x: headCenter.x - headRadius, y: headCenter.y - headRadius * 0.95)
    )
    path.addArc(
        center: headCenter,
        radius: headRadius,
        startAngle: .pi,
        endAngle: 0,
        clockwise: true
    )
    path.addCurve(
        to: CGPoint(x: x, y: y),
        control1: CGPoint(x: headCenter.x + headRadius, y: headCenter.y - headRadius * 0.95),
        control2: CGPoint(x: x + 4, y: y + 18)
    )
    path.closeSubpath()

    // Soft drop shadow
    ctx.setShadow(offset: CGSize(width: 0, height: -4), blur: 10, color: NSColor(calibratedWhite: 0, alpha: 0.34).cgColor)
    ctx.addPath(path)
    ctx.setFillColor(NSColor(calibratedRed: 0.90, green: 0.14, blue: 0.24, alpha: 1.0).cgColor)
    ctx.fillPath()

    // Crisp white border
    ctx.setShadow(offset: .zero, blur: 0, color: nil)
    ctx.addPath(path)
    ctx.setStrokeColor(NSColor.white.cgColor)
    ctx.setLineWidth(3.0)
    ctx.strokePath()

    // White inner dot
    let innerR: CGFloat = 8.0
    ctx.setFillColor(NSColor.white.cgColor)
    ctx.fillEllipse(in: CGRect(x: headCenter.x - innerR, y: headCenter.y - innerR, width: innerR * 2, height: innerR * 2))

    ctx.restoreGState()

    // Optional clean label pill right above the pin
    let trimmed = title.trimmingCharacters(in: .whitespacesAndNewlines)
    if !trimmed.isEmpty {
        let displayTitle = trimmed.count > 38 ? String(trimmed.prefix(37)) + "…" : trimmed
        let font = NSFont.systemFont(ofSize: 20, weight: .semibold)
        let attrs: [NSAttributedString.Key: Any] = [
            .font: font,
            .foregroundColor: NSColor(calibratedWhite: 0.10, alpha: 1.0),
        ]
        let attrStr = NSAttributedString(string: displayTitle, attributes: attrs)
        let textSize = attrStr.size()
        let padX: CGFloat = 14
        let padY: CGFloat = 7
        let pillW = textSize.width + padX * 2
        let pillH = textSize.height + padY * 2
        var pillX = x - pillW / 2
        pillX = max(16, min(size.width - pillW - 16, pillX))
        let pillY = min(size.height - pillH - 16, y + pinHeight + 10)
        let pillRect = CGRect(x: pillX, y: pillY, width: pillW, height: pillH)
        let pillPath = NSBezierPath(roundedRect: pillRect, xRadius: pillH / 2, yRadius: pillH / 2)

        ctx.saveGState()
        ctx.setShadow(offset: CGSize(width: 0, height: -2), blur: 8, color: NSColor(calibratedWhite: 0, alpha: 0.22).cgColor)
        NSColor(calibratedWhite: 1.0, alpha: 0.94).setFill()
        pillPath.fill()
        ctx.restoreGState()

        NSColor(calibratedWhite: 0.0, alpha: 0.10).setStroke()
        pillPath.lineWidth = 1.0
        pillPath.stroke()

        attrStr.draw(at: CGPoint(x: pillX + padX, y: pillY + padY))
    }
}

func runSnapshot(args: [String]) -> Int32 {
    guard args.count >= 5,
          let lat = Double(args[2]),
          let lon = Double(args[3]),
          lat >= -90, lat <= 90, lon >= -180, lon <= 180 else {
        emitJSON(["ok": false, "error": "Invalid snapshot arguments"])
        return 2
    }
    let outPath = args[4]
    let title = args.count >= 6 ? args[5] : ""
    let spanMeters = (args.count >= 7 ? Double(args[6]) : nil) ?? 650.0
    let clampedSpan = max(120.0, min(50000.0, spanMeters))

    let coord = CLLocationCoordinate2D(latitude: lat, longitude: lon)
    let opts = MKMapSnapshotter.Options()
    let imgW: CGFloat = 1280
    let imgH: CGFloat = 800
    let aspect = Double(imgW / imgH)
    opts.region = MKCoordinateRegion(
        center: coord,
        latitudinalMeters: clampedSpan,
        longitudinalMeters: clampedSpan * aspect
    )
    opts.size = CGSize(width: imgW, height: imgH)
    opts.mapType = .standard
    opts.pointOfInterestFilter = .includingAll
    opts.showsBuildings = true

    var done = false
    var snapResult: MKMapSnapshotter.Snapshot?
    var snapError: Error?

    let snapshotter = MKMapSnapshotter(options: opts)
    snapshotter.start { snapshot, error in
        snapResult = snapshot
        snapError = error
        done = true
    }

    let deadline = Date().addingTimeInterval(20)
    while !done && Date() < deadline {
        RunLoop.main.run(mode: .default, before: Date().addingTimeInterval(0.05))
    }

    guard let snapshot = snapResult else {
        emitJSON(["ok": false, "error": snapError?.localizedDescription ?? "Map snapshot timed out"])
        return 1
    }

    let baseImg = snapshot.image
    let size = opts.size
    let finalImg = NSImage(size: size)
    finalImg.lockFocus()
    baseImg.draw(in: CGRect(origin: .zero, size: size))
    let rawPt = snapshot.point(for: coord)
    // MapKit returns top-left origin points; AppKit NSImage drawing uses bottom-left origin.
    let drawPt = CGPoint(x: rawPt.x, y: size.height - rawPt.y)
    drawPinMarker(at: drawPt, in: size, title: title)
    finalImg.unlockFocus()

    guard let tiff = finalImg.tiffRepresentation,
          let rep = NSBitmapImageRep(data: tiff),
          let png = rep.representation(using: .png, properties: [:]) else {
        emitJSON(["ok": false, "error": "PNG encoding failed"])
        return 1
    }

    do {
        try png.write(to: URL(fileURLWithPath: outPath), options: .atomic)
        emitJSON(["ok": true, "lat": lat, "lon": lon, "width": Int(size.width), "height": Int(size.height)])
        return 0
    } catch {
        emitJSON(["ok": false, "error": error.localizedDescription])
        return 1
    }
}

func distanceMeters(_ a: CLLocationCoordinate2D, _ b: CLLocationCoordinate2D) -> Double {
    CLLocation(latitude: a.latitude, longitude: a.longitude).distance(from: CLLocation(latitude: b.latitude, longitude: b.longitude))
}

func normText(_ s: String) -> String {
    s.lowercased().components(separatedBy: CharacterSet.alphanumerics.inverted).filter { !$0.isEmpty }.joined(separator: " ")
}

func runLookup(args: [String]) -> Int32 {
    guard args.count >= 4,
          let lat = Double(args[2]),
          let lon = Double(args[3]),
          lat >= -90, lat <= 90, lon >= -180, lon <= 180 else {
        emitJSON(["ok": false, "error": "Invalid lookup arguments"])
        return 2
    }
    let query = args.count >= 5 ? args[4].trimmingCharacters(in: .whitespacesAndNewlines) : ""
    let coord = CLLocationCoordinate2D(latitude: lat, longitude: lon)
    let region = MKCoordinateRegion(center: coord, latitudinalMeters: 600, longitudinalMeters: 600)

    var done = false
    var items: [MKMapItem] = []
    var searchErr: Error?

    let req = MKLocalSearch.Request()
    req.region = region
    if !query.isEmpty {
        req.naturalLanguageQuery = query
        req.resultTypes = [.pointOfInterest, .address]
    } else {
        req.resultTypes = [.pointOfInterest]
    }

    let finish: (MKLocalSearch.Response?, Error?) -> Void = { resp, err in
        if let list = resp?.mapItems { items = list }
        searchErr = err
        done = true
    }

    if !query.isEmpty {
        MKLocalSearch(request: req).start(completionHandler: finish)
    } else {
        let poiReq = MKLocalPointsOfInterestRequest(center: coord, radius: 120)
        MKLocalSearch(request: poiReq).start(completionHandler: finish)
    }

    let deadline = Date().addingTimeInterval(15)
    while !done && Date() < deadline {
        RunLoop.main.run(mode: .default, before: Date().addingTimeInterval(0.05))
    }

    guard !items.isEmpty else {
        emitJSON(["ok": false, "error": searchErr?.localizedDescription ?? "No matching place found"])
        return 1
    }

    let qNorm = normText(query)
    let qTokens = Set(qNorm.split(separator: " ").map(String.init))

    var best: MKMapItem?
    var bestScore = -1_000_000.0
    for item in items {
        let itemCoord = item.placemark.coordinate
        let dist = distanceMeters(coord, itemCoord)
        let iName = normText(item.name ?? "")
        var score = -min(dist, 2000.0) / 10.0
        if !qNorm.isEmpty {
            if iName == qNorm {
                score += 200
            } else if iName.contains(qNorm) || qNorm.contains(iName) {
                score += 120
            } else {
                let iTokens = Set(iName.split(separator: " ").map(String.init))
                let overlap = qTokens.intersection(iTokens).count
                score += Double(overlap) * 25.0
            }
        }
        if dist <= 150 { score += 40 }
        if score > bestScore {
            bestScore = score
            best = item
        }
    }

    guard let picked = best else {
        emitJSON(["ok": false, "error": "No matching place found"])
        return 1
    }
    let pm = picked.placemark
    let dist = distanceMeters(coord, pm.coordinate)
    // Reject absurdly distant or unrelated matches when we had a specific query
    if dist > 1500 && !qNorm.isEmpty && !normText(picked.name ?? "").contains(qNorm) {
        emitJSON(["ok": false, "error": "Closest match too far from pin"])
        return 1
    }

    var payload: [String: Any] = [
        "ok": true,
        "name": picked.name ?? "",
        "category": categoryLabel(picked.pointOfInterestCategory),
        "phone": picked.phoneNumber ?? "",
        "website": picked.url?.absoluteString ?? "",
        "address": formattedAddress(pm),
        "lat": pm.coordinate.latitude,
        "lon": pm.coordinate.longitude,
        "distance_m": round(dist),
    ]
    if let tz = picked.timeZone?.identifier {
        payload["time_zone"] = tz
    }
    emitJSON(payload)
    return 0
}

let args = CommandLine.arguments
guard args.count >= 2 else {
    emitJSON(["ok": false, "error": "Usage: bookmarks-map <snapshot|lookup> ..."])
    exit(2)
}

let cmd = args[1].lowercased()
if cmd == "snapshot" {
    exit(runSnapshot(args: args))
} else if cmd == "lookup" {
    exit(runLookup(args: args))
} else {
    emitJSON(["ok": false, "error": "Unknown subcommand: \(cmd)"])
    exit(2)
}
