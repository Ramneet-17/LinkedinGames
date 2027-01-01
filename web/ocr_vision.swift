import AppKit
import Foundation
import Vision

struct OCRToken: Codable {
    let text: String
    let x: Double
    let y: Double
    let w: Double
    let h: Double
    let confidence: Float
}

guard CommandLine.arguments.count >= 2 else {
    fputs("Usage: ocr_vision.swift <image-path>\n", stderr)
    exit(2)
}

let imagePath = CommandLine.arguments[1]
let imageURL = URL(fileURLWithPath: imagePath)

guard let nsImage = NSImage(contentsOf: imageURL),
      let cgImage = nsImage.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
    fputs("Failed to load image\n", stderr)
    exit(1)
}

let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false
request.minimumTextHeight = 0.01

let handler = VNImageRequestHandler(cgImage: cgImage, options: [:])
do {
    try handler.perform([request])
} catch {
    fputs("Vision OCR failed: \(error.localizedDescription)\n", stderr)
    exit(1)
}

var tokens: [OCRToken] = []
if let observations = request.results {
    for obs in observations {
        guard let candidate = obs.topCandidates(1).first else { continue }
        let box = obs.boundingBox
        // Convert Vision bottom-left origin to top-down normalized coordinates.
        let centerX = Double(box.origin.x + box.size.width / 2.0)
        let centerY = Double(1.0 - (box.origin.y + box.size.height / 2.0))
        tokens.append(
            OCRToken(
                text: candidate.string.trimmingCharacters(in: .whitespacesAndNewlines),
                x: centerX,
                y: centerY,
                w: Double(box.size.width),
                h: Double(box.size.height),
                confidence: candidate.confidence
            )
        )
    }
}

let encoder = JSONEncoder()
if let data = try? encoder.encode(tokens), let json = String(data: data, encoding: .utf8) {
    print(json)
} else {
    fputs("Failed to encode OCR tokens\n", stderr)
    exit(1)
}
