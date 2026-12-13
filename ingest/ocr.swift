// Reads text from images with Apple's Vision framework and prints one JSON line per text box:
// {"file", "text", "confidence", "x", "y", "w", "h"} with coordinates as fractions of the image, origin top left.
// Usage: swift ingest/ocr.swift image1.png image2.png ...
import Foundation
import Vision
import AppKit

for path in CommandLine.arguments.dropFirst() {
    guard let image = NSImage(contentsOfFile: path),
          let cg = image.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
        FileHandle.standardError.write("cannot read \(path)\n".data(using: .utf8)!)
        continue
    }
    let request = VNRecognizeTextRequest()
    request.recognitionLevel = .accurate
    request.usesLanguageCorrection = false
    let handler = VNImageRequestHandler(cgImage: cg, options: [:])
    try handler.perform([request])
    for obs in request.results ?? [] {
        guard let top = obs.topCandidates(1).first else { continue }
        let b = obs.boundingBox
        let row: [String: Any] = ["file": (path as NSString).lastPathComponent, "text": top.string,
                                  "confidence": top.confidence, "x": b.minX, "y": 1 - b.maxY, "w": b.width, "h": b.height]
        let data = try JSONSerialization.data(withJSONObject: row, options: [.sortedKeys])
        print(String(data: data, encoding: .utf8)!)
    }
}
