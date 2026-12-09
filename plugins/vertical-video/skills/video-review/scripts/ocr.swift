// On-screen text reader for video-review: Apple Vision OCR, local, no network.
// Usage: ocr <image>... > ocr.jsonl
// One JSON object per image: {"file", "width", "height", "lines": [{"text", "conf", "x", "y", "w", "h"}]}
// Boxes are in pixels, top-left origin. Language correction is OFF on purpose: the review must see
// the text as it is drawn, typos included, not as Vision thinks it should read.
import Foundation
import Vision
import AppKit

func jsonString(_ s: String) -> String {
    let data = try! JSONSerialization.data(withJSONObject: [s], options: [])
    let arr = String(data: data, encoding: .utf8)!
    return String(arr.dropFirst().dropLast())
}

for path in CommandLine.arguments.dropFirst() {
    guard let img = NSImage(contentsOfFile: path),
          let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
        FileHandle.standardError.write("cannot read \(path)\n".data(using: .utf8)!)
        continue
    }
    let W = Double(cg.width), H = Double(cg.height)
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.usesLanguageCorrection = false
    req.recognitionLanguages = ["fr-FR", "en-US"]
    req.minimumTextHeight = 0.008
    let handler = VNImageRequestHandler(cgImage: cg, options: [:])
    try? handler.perform([req])
    var lines: [String] = []
    for obs in (req.results ?? []) {
        guard let cand = obs.topCandidates(1).first else { continue }
        let b = obs.boundingBox
        let x = b.origin.x * W, w = b.size.width * W
        let h = b.size.height * H, y = (1.0 - b.origin.y - b.size.height) * H
        lines.append(String(format: "{\"text\": %@, \"conf\": %.2f, \"x\": %.0f, \"y\": %.0f, \"w\": %.0f, \"h\": %.0f}",
                            jsonString(cand.string), cand.confidence, x, y, w, h))
    }
    print("{\"file\": \(jsonString(path)), \"width\": \(cg.width), \"height\": \(cg.height), \"lines\": [\(lines.joined(separator: ", "))]}")
}
